"use client";

import { createContext, useContext, useEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { fetchFreshnessSummary, subscribeMutation } from "@/lib/api/freshness";
import { FreshnessPoller, type FreshnessState, type LiveClock, type LiveData, type LiveStatus } from "@/lib/live-poll";
import type { FreshnessSummaryResponse } from "@/lib/types/freshness";

export interface FreshnessProviderProps {
  children?: ReactNode;
  fetchSummary?: (signal: AbortSignal) => Promise<FreshnessSummaryResponse>;
  intervalMs?: number;
  fastIntervalMs?: number;
  mono?: () => number;
}

const FreshnessContext = createContext<FreshnessPoller | null>(null);

const NO_DATA: LiveData = { tick: 0, dataVersion: 0 };
const NO_STATUS: LiveStatus = { phase: "waiting", failures: 0, lastGood: null };
const NO_CLOCK: LiveClock = { nowMs: null };

function noSubscribe(): () => void {
  return () => {};
}

const getNoData = () => NO_DATA;
const getNoStatus = () => NO_STATUS;
const getNoClock = () => NO_CLOCK;
const getNullState = (): FreshnessState | null => null;

export function FreshnessProvider({
  children,
  fetchSummary = fetchFreshnessSummary,
  intervalMs,
  fastIntervalMs,
  mono,
}: FreshnessProviderProps) {
  const ref = useRef<FreshnessPoller | null>(null);
  if (ref.current === null) {
    ref.current = new FreshnessPoller({ fetchSummary, intervalMs, fastIntervalMs, mono });
  }
  const poller = ref.current;

  useEffect(() => {
    poller.start();
    const unsub = subscribeMutation(poller.notifyMutation);
    return () => {
      unsub();
      poller.stop();
    };
  }, [poller]);

  return <FreshnessContext.Provider value={poller}>{children}</FreshnessContext.Provider>;
}

export function useOptionalFreshnessPoller(): FreshnessPoller | null {
  return useContext(FreshnessContext);
}

export function useFreshnessState(): FreshnessState | null {
  const poller = useContext(FreshnessContext);
  const get = poller ? poller.getState : getNullState;
  return useSyncExternalStore(poller ? poller.subscribe : noSubscribe, get, get);
}

export function useFreshnessData(): LiveData {
  const poller = useContext(FreshnessContext);
  const get = poller ? poller.getData : getNoData;
  return useSyncExternalStore(poller ? poller.subscribe : noSubscribe, get, get);
}

export function useFreshnessStatus(): LiveStatus {
  const poller = useContext(FreshnessContext);
  const get = poller ? poller.getStatus : getNoStatus;
  return useSyncExternalStore(poller ? poller.subscribe : noSubscribe, get, get);
}

export function useFreshnessClock(): number | null {
  const poller = useContext(FreshnessContext);
  const get = poller ? poller.getClock : getNoClock;
  return useSyncExternalStore(poller ? poller.subscribe : noSubscribe, get, get).nowMs;
}
