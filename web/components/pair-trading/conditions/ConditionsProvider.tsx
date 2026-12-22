"use client";

// One `/conditions` request per load of `/pair-trading` (UI spec 7.1, UI-47; PT-UI-2a D-P2-3): the market context bar
// above the tabs and the Conditions tab read the same response. At the page's `tf` (from the selection). A request
// that a newer one supersedes, or that is still running when the page unmounts, is aborted and sets no state. The
// Pair page keeps its own fetch in `ConditionsStrip` until PT-UI-4.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { toError } from "@/components/pair-trading/shared/BlockState";
import { useLiveData } from "@/components/screener/LiveProvider";
import { fetchConditions } from "@/lib/api/pair-trading/conditions";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { useAskAgain } from "@/lib/pair-trading/use-ask-again";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";

export interface ConditionsLoad {
  tf: string;
  data: ConditionsResponse | null;
  error: Error | null;
  failedAt: string | null;
  retry: () => void;
}

const ConditionsContext = createContext<ConditionsLoad | null>(null);

/** The shared `/conditions` load, or null outside a `ConditionsProvider` (the Pair page). */
export function useConditions(): ConditionsLoad | null {
  return useContext(ConditionsContext);
}

export function ConditionsProvider({ children, fetchData = fetchConditions }: {
  children: ReactNode;
  fetchData?: (tf: string | null, signal?: AbortSignal) => Promise<ConditionsResponse>;
}) {
  const { selection } = usePairSelection();
  const tf = selection.tf ?? "1h";
  const { dataVersion } = useLiveData();
  const [data, setData] = useState<ConditionsResponse | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const ask = useAskAgain(setAttempt);

  useEffect(() => {
    let live = true;
    const ctl = new AbortController();
    fetchData(tf, ctl.signal)
      .then((d) => {
        if (!live) return;
        setData(d);
        setError(null);
        setFailedAt(null);
        ask.answered(tf, d);
      })
      .catch((err: unknown) => {
        if (!live) return;
        setError(toError(err));
        setFailedAt(new Date().toISOString());
        ask.failed(tf, err);
      });
    return () => {
      live = false;
      ctl.abort();
      ask.stop();
    };
  }, [fetchData, tf, dataVersion, attempt, ask]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return (
    <ConditionsContext.Provider value={{ tf, data, error, failedAt, retry }}>
      {children}
    </ConditionsContext.Provider>
  );
}
