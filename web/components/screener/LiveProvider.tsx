"use client";

import { createContext, useContext, useEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { useOptionalFreshnessPoller } from "@/components/freshness/FreshnessProvider";
import { fetchRefreshStatus } from "@/lib/api/refresh";
import { LivePoller, type LiveData, type LiveStatus } from "@/lib/live-poll";
import type { RefreshStatus } from "@/lib/types/refresh";

/**
 * T43 / S11b + RFC-004 dual-mode LiveProvider:
 * - When mounted with custom test props (`fetchStatus`, `intervalMs`, `mono`) or
 *   when no root `FreshnessProvider` is present, runs an isolated `LivePoller`.
 * - When mounted without custom props inside a root `FreshnessProvider`, delegates
 *   to `FreshnessProvider` without creating a second polling loop.
 * - Without either provider nothing refetches on its own: `useLiveData` is
 *   `{tick: 0, dataVersion: 0}` and `useLiveClock` is null.
 */

export interface LiveProviderProps {
  children?: ReactNode;
  // Injectable for tests; default the real API client and cadence.
  fetchStatus?: (signal: AbortSignal) => Promise<RefreshStatus>;
  intervalMs?: number;
  mono?: () => number;
}

const LiveContext = createContext<LivePoller | null>(null);

const NO_DATA: LiveData = { tick: 0, dataVersion: 0 };
const NO_STATUS: LiveStatus = { phase: "waiting", failures: 0, lastGood: null };
const NO_CLOCK = { nowMs: null };

function noSubscribe(): () => void {
  return () => {};
}

const getNoData = () => NO_DATA;
const getNoStatus = () => NO_STATUS;
const getNoClock = () => NO_CLOCK;

export function LiveProvider({ children, fetchStatus, intervalMs, mono }: LiveProviderProps) {
  const rootFreshness = useOptionalFreshnessPoller();
  const hasCustom = fetchStatus !== undefined || intervalMs !== undefined || mono !== undefined;
  const shouldIsolate = hasCustom || rootFreshness === null;

  const ref = useRef<LivePoller | null>(null);
  if (shouldIsolate && ref.current === null) {
    ref.current = new LivePoller({
      fetchStatus: fetchStatus ?? fetchRefreshStatus,
      intervalMs,
      mono,
    });
  }
  const poller = shouldIsolate ? ref.current : null;

  useEffect(() => {
    if (!poller) return;
    poller.start();
    return () => poller.stop();
  }, [poller]);

  if (!shouldIsolate) {
    return <>{children}</>;
  }
  return <LiveContext.Provider value={poller}>{children}</LiveContext.Provider>;
}

export function useLivePoller(): LivePoller | null {
  return useContext(LiveContext);
}

export function useLiveData(): LiveData {
  const poller = useContext(LiveContext);
  const freshness = useOptionalFreshnessPoller();
  const active = poller ?? freshness;
  const get = active ? active.getData : getNoData;
  return useSyncExternalStore(active ? active.subscribe : noSubscribe, get, get);
}

export function useLiveStatus(): LiveStatus {
  const poller = useContext(LiveContext);
  const freshness = useOptionalFreshnessPoller();
  const active = poller ?? freshness;
  const get = active ? active.getStatus : getNoStatus;
  return useSyncExternalStore(active ? active.subscribe : noSubscribe, get, get);
}

/** The server clock in ms, or null with no provider or before a usable answer. */
export function useLiveClock(): number | null {
  const poller = useContext(LiveContext);
  const freshness = useOptionalFreshnessPoller();
  const active = poller ?? freshness;
  const get = active ? active.getClock : getNoClock;
  return useSyncExternalStore(active ? active.subscribe : noSubscribe, get, get).nowMs;
}
