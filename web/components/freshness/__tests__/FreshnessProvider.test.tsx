import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FreshnessProvider, useFreshnessState } from "@/components/freshness/FreshnessProvider";
import { useLiveData } from "@/components/screener/LiveProvider";
import { notifyMutation } from "@/lib/api/freshness";
import type { FreshnessSummaryResponse } from "@/lib/types/freshness";

function makeSummary(overrides: Partial<FreshnessSummaryResponse> = {}): FreshnessSummaryResponse {
  return {
    status: "pass",
    server_time: "2026-10-03T12:03:00Z",
    supervisor_alive: true,
    supervisor_heartbeat_at: "2026-10-03T12:02:55Z",
    freshness_revision: 1,
    in_flight: false,
    in_flight_datasets: [],
    bootstrapping: false,
    supervisor: {
      running: true,
      state: "running",
      disabled_reason: null,
      last_heartbeat_utc: "2026-10-03T12:02:55Z",
      heartbeat_age_seconds: 5,
      heartbeat_threshold_seconds: 120,
      last_refresh_utc: "2026-10-03T12:01:00Z",
      next_refresh_utc: "2026-10-03T12:15:00Z",
      collector_running: true,
      collector_last_heartbeat_utc: "2026-10-03T12:02:50Z",
      route_feeder_last_heartbeat_utc: "2026-10-03T12:02:50Z",
    },
    global_banner: "ok",
    degraded_count: 0,
    unavailable_count: 0,
    domains: {
      screener: {
        status: "current",
        last_refresh_utc: "2026-10-03T12:01:00Z",
        next_refresh_utc: "2026-10-03T12:15:00Z",
        budget_unlock_utc: null,
        retry_allowed: true,
        retry_cooldown_seconds: 0,
        retry_blocked_reason: null,
        action_required: null,
        alerts: [],
        datasets: ["screener_ohlcv"],
      },
    },
    ...overrides,
  };
}

function Probe() {
  const { tick, dataVersion } = useLiveData();
  const freshness = useFreshnessState();
  return (
    <div>
      <span data-testid="tick">{tick}</span>
      <span data-testid="data-version">{dataVersion}</span>
      <span data-testid="phase">{freshness?.phase ?? "none"}</span>
      <span data-testid="banner">{freshness?.summary?.global_banner ?? "none"}</span>
    </div>
  );
}

describe("FreshnessProvider", () => {
  let monoNow = 0;

  beforeEach(() => {
    vi.useFakeTimers();
    monoNow = 0;
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("keeps tick strictly on the 60s idle poll while 1.5s fast-poll only advances dataVersion on revision or in_flight completion", async () => {
    let rev = 1;
    let inFlight = false;
    const fetchSummary = vi.fn(async () => makeSummary({ freshness_revision: rev, in_flight: inFlight }));

    render(
      <FreshnessProvider fetchSummary={fetchSummary} mono={() => monoNow} intervalMs={60_000} fastIntervalMs={1_500}>
        <Probe />
      </FreshnessProvider>,
    );

    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByTestId("tick").textContent).toBe("0");
    expect(screen.getByTestId("data-version").textContent).toBe("0");

    // Simulate a mutation response starting an in-flight refresh.
    inFlight = true;
    await act(async () => {
      notifyMutation(new Headers({ "X-Freshness-Revision": "1", "X-Freshness-In-Flight": "true" }));
      await Promise.resolve();
    });

    // Advance 1.5s: fast poll fires, in_flight stays true -> tick MUST remain 0, dataVersion stays 0.
    await act(async () => {
      monoNow += 1_500;
      await vi.advanceTimersByTimeAsync(1_500);
    });
    expect(fetchSummary).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId("tick").textContent).toBe("0");
    expect(screen.getByTestId("data-version").textContent).toBe("0");

    // Refresh completes: in_flight true -> false, revision advances to 2 -> dataVersion increments, tick STILL stays 0!
    inFlight = false;
    rev = 2;
    await act(async () => {
      monoNow += 1_500;
      await vi.advanceTimersByTimeAsync(1_500);
    });
    expect(screen.getByTestId("data-version").textContent).toBe("1");
    expect(screen.getByTestId("tick").textContent).toBe("0");

    // Fast-poll stops once in_flight is false; advancing another 5s triggers no fast polls.
    const callsAfterSettle = fetchSummary.mock.calls.length;
    await act(async () => {
      monoNow += 5_000;
      await vi.advanceTimersByTimeAsync(5_000);
    });
    expect(fetchSummary).toHaveBeenCalledTimes(callsAfterSettle);

    // Idle 60s timer completes -> tick advances to 1.
    await act(async () => {
      monoNow += 52_000;
      await vi.advanceTimersByTimeAsync(52_000);
    });
    expect(screen.getByTestId("tick").textContent).toBe("1");
  });

  it("enters failed phase when API summary fetch rejects", async () => {
    const fetchSummary = vi.fn(async () => {
      throw new Error("Failed to fetch");
    });

    render(
      <FreshnessProvider fetchSummary={fetchSummary} mono={() => monoNow} intervalMs={60_000} fastIntervalMs={1_500}>
        <Probe />
      </FreshnessProvider>,
    );

    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByTestId("phase").textContent).toBe("failed");
  });
});
