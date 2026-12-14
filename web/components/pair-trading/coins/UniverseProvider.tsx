"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { toError } from "@/components/pair-trading/shared/BlockState";
import { fetchUniverse } from "@/lib/api/pair-trading/universe";
import type { UniverseResponse } from "@/lib/types/pair-trading/universe";

export interface UniverseState {
  /** The last list that loaded; kept when a later reload fails. */
  data: UniverseResponse | null;
  /** The last failure (a `PairTradingFetchError` from the client), phrased by `BlockFailed`; null after a success. */
  error: Error | null;
  /** When the last failed request ended (ISO-8601), shown next to the kept list. */
  failedAt: string | null;
  loading: boolean;
  /** Symbols of the loaded list; undefined until the first load, so a leg is not dropped while loading. */
  symbols: ReadonlySet<string> | undefined;
  reload: () => void;
}

const UniverseContext = createContext<UniverseState | null>(null);

export interface UniverseProviderProps {
  children: ReactNode;
  fetchData?: () => Promise<UniverseResponse>;
}

/** Loads `/universe` once for the section shell and the coin list; a failed reload keeps the last list. */
export function UniverseProvider({ children, fetchData = fetchUniverse }: UniverseProviderProps) {
  const [data, setData] = useState<UniverseResponse | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    fetchData()
      .then((d) => {
        setData(d);
        setError(null);
        setFailedAt(null);
      })
      .catch((err: unknown) => {
        setError(toError(err));
        setFailedAt(new Date().toISOString());
      })
      .finally(() => setLoading(false));
  }, [fetchData]);

  useEffect(() => {
    load();
  }, [load]);

  const symbols = useMemo(() => (data ? new Set(data.coins.map((c) => c.symbol)) : undefined), [data]);
  const value = useMemo(
    () => ({ data, error, failedAt, loading, symbols, reload: load }),
    [data, error, failedAt, loading, symbols, load],
  );
  return <UniverseContext.Provider value={value}>{children}</UniverseContext.Provider>;
}

export function useUniverse(): UniverseState {
  const ctx = useContext(UniverseContext);
  if (!ctx) throw new Error("useUniverse must be used inside UniverseProvider");
  return ctx;
}

/** The list state, or null outside a UniverseProvider (a block rendered on its own, as in its tests). */
export function useUniverseOptional(): UniverseState | null {
  return useContext(UniverseContext);
}
