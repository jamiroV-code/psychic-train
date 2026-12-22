"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { toError } from "@/components/pair-trading/shared/BlockState";
import {
  fetchCoMovement,
  fetchCoMovementGrid,
  type CoMoveQuery,
} from "@/lib/api/pair-trading/co-movement";
import type { Brush } from "@/lib/pair-trading/co-movement";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { useAskAgain } from "@/lib/pair-trading/use-ask-again";
import type { CoMoveGridResponse, CoMoveResponse } from "@/lib/types/pair-trading/co-movement";

export interface CoMoveState {
  data: CoMoveResponse | null;
  error: Error | null;
  failedAt: string | null;
  loading: boolean;
  /** Brushed rectangle of the scatter (view state, not the URL); filters the coin list. */
  brush: Brush | null;
  setBrush: (b: Brush | null) => void;
  fetchGrid: (symbol: string) => Promise<CoMoveGridResponse>;
  /** Sends the request again (the failure note's Retry). */
  reload: () => void;
}

const CoMoveContext = createContext<CoMoveState | null>(null);

export interface CoMoveProviderProps {
  children: ReactNode;
  fetchData?: (q: CoMoveQuery, signal?: AbortSignal) => Promise<CoMoveResponse>;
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
  const [error, setError] = useState<Error | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [brush, setBrush] = useState<Brush | null>(null);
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
  const leg = selection.long ?? selection.short;
  const key = JSON.stringify([selection.cm, narr, leg]);

  useEffect(() => {
    if (!ready) return;
    let live = true;
    const ctl = new AbortController();               // leaving the tab aborts the request (PT-UI-2a D-P2-3)
    const [cm, n, w] = JSON.parse(key) as [string, string[], string | null];
    setLoading(true);
    fetchData({ cm, narr: n, with: w }, ctl.signal)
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

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  const value = useMemo(() => ({ data, error, failedAt, loading, brush, setBrush, fetchGrid, reload }),
    [data, error, failedAt, loading, brush, fetchGrid, reload]);
  return <CoMoveContext.Provider value={value}>{children}</CoMoveContext.Provider>;
}

/** The co-movement state, or null outside a `CoMoveProvider` (the coin list then shows no co-movement columns). */
export function useCoMove(): CoMoveState | null {
  return useContext(CoMoveContext);
}
