"use client";

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import {
  fetchCoMovement,
  fetchCoMovementGrid,
  type CoMoveQuery,
} from "@/lib/api/pair-trading/co-movement";
import type { Brush } from "@/lib/pair-trading/co-movement";
import { usePairSelection } from "@/lib/pair-trading/selection";
import type { CoMoveGridResponse, CoMoveResponse } from "@/lib/types/pair-trading/co-movement";

export interface CoMoveState {
  data: CoMoveResponse | null;
  error: string | null;
  failedAt: string | null;
  loading: boolean;
  /** Brushed rectangle of the scatter (view state, not the URL); filters the coin list. */
  brush: Brush | null;
  setBrush: (b: Brush | null) => void;
  fetchGrid: (symbol: string) => Promise<CoMoveGridResponse>;
}

const CoMoveContext = createContext<CoMoveState | null>(null);

export interface CoMoveProviderProps {
  children: ReactNode;
  fetchData?: (q: CoMoveQuery) => Promise<CoMoveResponse>;
  fetchGrid?: (symbol: string) => Promise<CoMoveGridResponse>;
}

/**
 * Loads `/screen/co-movement` at the `cm` value for the tab and the coin-list columns, whichever tab is open; the
 * chosen leg (long, else short) is sent as `with`. A failed request keeps the last data and is dated.
 */
export function CoMoveProvider({ children, fetchData = fetchCoMovement, fetchGrid = fetchCoMovementGrid }:
  CoMoveProviderProps) {
  const universe = useUniverse();
  const { selection } = usePairSelection(universe.symbols);
  const [data, setData] = useState<CoMoveResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [brush, setBrush] = useState<Brush | null>(null);
  const { dataVersion } = useLiveData();

  const ready = universe.data !== null || universe.error !== null;
  const narr = useMemo(() => {
    const u = universe.data;
    if (!u || u.narratives_as_of.state !== "ok") return [];
    const known = new Set([...u.narratives.map((n) => n.id), "unassigned"]);
    return selection.narr.filter((id) => known.has(id));
  }, [universe.data, selection.narr]);
  const leg = selection.long ?? selection.short;
  const key = JSON.stringify([selection.cm, narr, leg]);

  useEffect(() => {
    if (!ready) return;
    let live = true;
    const [cm, n, w] = JSON.parse(key) as [string, string[], string | null];
    setLoading(true);
    fetchData({ cm, narr: n, with: w })
      .then((d) => {
        if (!live) return;
        setData(d);
        setError(null);
        setFailedAt(null);
      })
      .catch((err: unknown) => {
        if (!live) return;
        setError(err instanceof Error ? err.message : String(err));
        setFailedAt(new Date().toISOString());
      })
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [key, ready, fetchData, dataVersion]);

  const value = useMemo(() => ({ data, error, failedAt, loading, brush, setBrush, fetchGrid }),
    [data, error, failedAt, loading, brush, fetchGrid]);
  return <CoMoveContext.Provider value={value}>{children}</CoMoveContext.Provider>;
}

/** The co-movement state, or null outside a `CoMoveProvider` (the coin list then shows no co-movement columns). */
export function useCoMove(): CoMoveState | null {
  return useContext(CoMoveContext);
}
