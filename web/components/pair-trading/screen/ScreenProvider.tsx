"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { toError } from "@/components/pair-trading/shared/BlockState";
import { fetchScreen, type ScreenQuery } from "@/lib/api/pair-trading/screen";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { useAskAgain } from "@/lib/pair-trading/use-ask-again";
import type { ScreenResponse } from "@/lib/types/pair-trading/screen";

export interface ScreenState {
  /** The last response that loaded; kept (and dated) when a later request fails. */
  data: ScreenResponse | null;
  error: Error | null;
  failedAt: string | null;
  loading: boolean;
  /** Coins hidden with their own toggle (view state, not the URL; never changes `coverage`). */
  hidden: ReadonlySet<string>;
  toggle: (key: string) => void;
  /** Sends the request again (the failure note's Retry). */
  reload: () => void;
}

const ScreenContext = createContext<ScreenState | null>(null);

export interface ScreenProviderProps {
  children: ReactNode;
  fetchData?: (q: ScreenQuery, signal?: AbortSignal) => Promise<ScreenResponse>;
}

/**
 * Loads `/screen` for the chart and the coin list's "Since anchor" column. Only the narrative ids the universe
 * knows are sent (a stale id in the URL gets the coin list's note, not a chart refusal). Must render inside
 * `<Suspense>` (reads the selection from the URL).
 */
export function ScreenProvider({ children, fetchData = fetchScreen }: ScreenProviderProps) {
  const universe = useUniverse();
  const { selection } = usePairSelection(universe.symbols);
  const [data, setData] = useState<ScreenResponse | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [hidden, setHidden] = useState<ReadonlySet<string>>(new Set());
  const { dataVersion } = useLiveData();
  const [attempt, setAttempt] = useState(0);
  const ask = useAskAgain(setAttempt);

  const ready = universe.data !== null || universe.error !== null;
  const narr = useMemo(() => {
    const u = universe.data;
    if (!u || u.narratives_as_of.value === null) return [];  // a failed source keeps its last list
    const known = new Set([...u.narratives.map((n) => n.id), "unassigned"]);
    return selection.narr.filter((id) => known.has(id));
  }, [universe.data, selection.narr]);
  const key = JSON.stringify([selection.anchor, selection.tf, selection.mode, narr]);

  useEffect(() => {
    if (!ready) return;
    let live = true;
    const ctl = new AbortController();               // leaving the tab aborts the request (PT-UI-2a D-P2-3)
    const [anchor, tf, mode, n] = JSON.parse(key) as [string | null, string | null, string, string[]];
    setLoading(true);
    fetchData({ anchor, tf, mode, narr: n }, ctl.signal)
      .then((d) => {
        if (!live) return;
        setData(d);
        setError(null);
        setFailedAt(null);
        ask.answered(key, d);
      })
      .catch((err: unknown) => {
        if (!live) return;
        setError(toError(err));
        setFailedAt(new Date().toISOString());
        ask.failed(key, err);
      })
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
      ctl.abort();
      ask.stop();
    };
  }, [key, ready, fetchData, dataVersion, attempt, ask]);

  const toggle = useCallback((k: string) => {
    setHidden((prev) => {
      const next = new Set(prev);
      if (next.has(k)) next.delete(k);
      else next.add(k);
      return next;
    });
  }, []);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  const value = useMemo(() => ({ data, error, failedAt, loading, hidden, toggle, reload }),
    [data, error, failedAt, loading, hidden, toggle, reload]);
  return <ScreenContext.Provider value={value}>{children}</ScreenContext.Provider>;
}

/** The Screen state, or null outside a `ScreenProvider` (the coin list then shows no Screen column). */
export function useScreen(): ScreenState | null {
  return useContext(ScreenContext);
}
