"use client";

// The Screen table's group 4 data (UI spec 5.3, 7.1; PT-UI-2b2 D-P2b2-4): one `GET /screen/events` while group 4 is
// open, for the Screen's resolved anchor to its newest bar close and the shell's `tl_asof`. A change of window or
// `asof`, closing the group or leaving the tab aborts the request; a late answer sets nothing.
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useScreen } from "@/components/pair-trading/screen/ScreenProvider";
import { toError } from "@/components/pair-trading/shared/BlockState";
import { useLiveData } from "@/components/screener/LiveProvider";
import { fetchScreenEvents, type ScreenEventsQuery } from "@/lib/api/pair-trading/screen-events";
import { readAsof } from "@/lib/pair-trading/view-params";
import type { ScreenEventsResponse } from "@/lib/types/pair-trading/screen";

export interface ScreenEventsState {
  data: ScreenEventsResponse | null;
  error: Error | null;
  failedAt: string | null;
  loading: boolean;
  retry: () => void;
}

/** The events query of the Screen's current answer, or null while there is none. */
export function useScreenEventsQuery(): ScreenEventsQuery | null {
  const screen = useScreen();
  const params = useSearchParams();
  const asof = readAsof(params).asof;
  const data = screen?.data ?? null;
  const start = data?.anchor_resolved.instant ?? null;
  const end = data?.times.at(-1) ?? null;
  return useMemo(() => (start && end && start < end ? { start, end, asof } : null), [start, end, asof]);
}

export function useScreenEvents(enabled: boolean, fetchData = fetchScreenEvents): ScreenEventsState {
  const query = useScreenEventsQuery();
  const { dataVersion } = useLiveData();
  const [data, setData] = useState<ScreenEventsResponse | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [failedAt, setFailedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const key = enabled && query ? JSON.stringify([query.start, query.end, query.asof]) : null;

  useEffect(() => {
    if (key === null) return;
    const [start, end, asof] = JSON.parse(key) as [string, string, string | null];
    let live = true;
    const ctl = new AbortController();
    setLoading(true);
    fetchData({ start, end, asof }, ctl.signal)
      .then((d) => {
        if (!live) return;
        setData(d);
        setError(null);
        setFailedAt(null);
      })
      .catch((err: unknown) => {
        if (!live) return;
        setError(toError(err));
        setFailedAt(new Date().toISOString());
      })
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
      ctl.abort();
    };
  }, [key, fetchData, dataVersion, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { data: key === null ? null : data, error: key === null ? null : error, failedAt, loading, retry };
}
