"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import { ChartMarkerApiError, createChartMarker, getChartMarkers, removeChartMarker } from "@/lib/api/chart-markers";
import type { ChartMarkerCollection, ChartMarkerCreate } from "@/lib/types/chart-markers";
import type { SimpleLineMarker } from "@/lib/island-loader";
import { createTimeMarkerGuideStore, type TimeMarkerGuideStore } from "@/lib/time-marker-guide";

export interface ChartMarkersState {
  collection: ChartMarkerCollection | null;
  loading: boolean;
  pending: boolean;
  loadError: Error | null;
  mutationError: Error | null;
  open: boolean;
  contextTitle: string | undefined;
  guideStore: TimeMarkerGuideStore;
  openDialog: (title?: string) => void;
  closeDialog: () => void;
  clearMutationError: () => void;
  retry: () => Promise<void>;
  create: (input: Omit<ChartMarkerCreate, "revision">) => Promise<boolean>;
  remove: (id: string) => Promise<boolean>;
}
const Context = createContext<ChartMarkersState | null>(null);
const asError = (value: unknown) => value instanceof Error ? value : new Error("Marker request failed.");

export function ChartMarkersProvider({ children }: { children: ReactNode }) {
  const { tick } = useLiveData();
  const [collection, setCollection] = useState<ChartMarkerCollection | null>(null);
  const authority = useRef<ChartMarkerCollection | null>(null);
  const mounted = useRef(false);
  const request = useRef(0);
  const busy = useRef(false);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [loadError, setLoadError] = useState<Error | null>(null);
  const [mutationError, setMutationError] = useState<Error | null>(null);
  const [open, setOpen] = useState(false);
  const [contextTitle, setContextTitle] = useState<string>();
  const guideStore = useMemo(() => createTimeMarkerGuideStore(), []);
  const publish = useCallback((next: ChartMarkerCollection) => {
    if (!mounted.current || (authority.current && next.revision <= authority.current.revision)) return;
    authority.current = next;
    setCollection(next);
  }, []);
  const retry = useCallback(async () => {
    if (busy.current) return;
    const identity = ++request.current;
    setLoading(true);
    try {
      const next = await getChartMarkers();
      if (!mounted.current || request.current !== identity) return;
      publish(next);
      setLoadError(null);
    } catch (error) {
      if (mounted.current && request.current === identity) setLoadError(asError(error));
    } finally {
      if (mounted.current && request.current === identity) setLoading(false);
    }
  }, [publish]);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; ++request.current; };
  }, []);
  useEffect(() => { void retry(); }, [tick, retry]);
  const mutate = useCallback(async (operation: (revision: number) => Promise<ChartMarkerCollection>) => {
    if (busy.current) return false;
    if (!authority.current) {
      setMutationError(new Error("Load marker storage successfully before changing markers."));
      return false;
    }
    busy.current = true;
    const identity = ++request.current;
    setLoading(false);
    setPending(true);
    setMutationError(null);
    try {
      const next = await operation(authority.current.revision);
      if (!mounted.current || request.current !== identity) return false;
      publish(next);
      return true;
    } catch (error) {
      if (!mounted.current || request.current !== identity) return false;
      if (error instanceof ChartMarkerApiError && error.current) publish(error.current);
      setMutationError(asError(error));
      return false;
    } finally {
      busy.current = false;
      if (mounted.current) setPending(false);
    }
  }, [publish]);
  const create = useCallback((input: Omit<ChartMarkerCreate, "revision">) => mutate((revision) => createChartMarker({ ...input, revision })), [mutate]);
  const remove = useCallback((id: string) => mutate((revision) => removeChartMarker(id, revision)), [mutate]);
  const clearMutationError = useCallback(() => setMutationError(null), []);
  const openDialog = useCallback((title?: string) => {
    guideStore.setArmed(false);
    setMutationError(null);
    setContextTitle(title);
    setOpen(true);
  }, [guideStore]);
  const closeDialog = useCallback(() => setOpen(false), []);
  return <Context.Provider value={{ collection, loading, pending, loadError, mutationError, open, contextTitle, guideStore, openDialog, closeDialog, clearMutationError, retry, create, remove }}>{children}</Context.Provider>;
}

export function useChartMarkers(): ChartMarkersState {
  const state = useContext(Context);
  if (!state) throw new Error("Marker controls require ChartMarkersProvider.");
  return state;
}

export function useOptionalChartMarkers(): ChartMarkersState | null {
  return useContext(Context);
}

const EMPTY_USER_MARKERS: SimpleLineMarker[] = [];

/** Optional chart reads are empty outside a marker-enabled page, never fake mutations. */
export function useUserTimeMarkers(): SimpleLineMarker[] {
  const state = useContext(Context);
  const markers = state?.collection?.markers;
  return useMemo(() => {
    if (!markers || markers.length === 0) return EMPTY_USER_MARKERS;
    return markers.map((marker) => ({
      id: marker.id, kind: "manual" as const, timestamp: marker.timestamp, label: marker.label ?? "Time marker",
    }));
  }, [markers]);
}

