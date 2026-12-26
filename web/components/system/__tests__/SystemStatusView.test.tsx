import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SystemStatusView } from "@/components/system/SystemStatusView";
import type { SystemStatusResponse } from "@/lib/types/freshness";

const BANNED_STANCE = /\b(?:aggressive|delta-neutral|delta\s+neutral|passive|bullish|bearish)\b/i;

function makeStatus(overrides: Partial<SystemStatusResponse> = {}): SystemStatusResponse {
  return {
    server_time: "2026-11-27T17:30:00Z",
    freshness_revision: 4,
    bootstrapping: false,
    supervisor: {
      running: true,
      state: "running",
      disabled_reason: null,
      last_heartbeat_utc: "2026-11-27T17:29:50Z",
      heartbeat_age_seconds: 10,
      heartbeat_threshold_seconds: 120,
      last_refresh_utc: "2026-11-27T17:15:00Z",
      next_refresh_utc: "2026-11-27T17:45:00Z",
      collector_running: true,
      collector_last_heartbeat_utc: "2026-11-27T17:29:45Z",
      route_feeder_last_heartbeat_utc: "2026-11-27T17:29:40Z",
    },
    heartbeats: [
      {
        worker_name: "freshness-supervisor",
        pid: 4242,
        started_at_utc: "2026-11-27T16:00:00Z",
        last_tick_utc: "2026-11-27T17:29:50Z",
        bootstrapping: false,
        active_jobs: [],
        revision: 4,
        last_digest_date_brussels: "2026-11-27",
      },
    ],
    datasets: [
      {
        dataset_id: "screener_ohlcv",
        domain: "screener",
        provider: "binance",
        data_day: "2026-11-27",
        status: "current",
        reason: null,
        recovery_mode: "auto",
        calendar_profile: "crypto_24_7",
        breaker_state: "closed",
        upstream_dataset_id: null,
        last_success_utc: "2026-11-27T17:15:00Z",
        last_attempt_utc: "2026-11-27T17:15:00Z",
        last_bar_utc: "2026-11-27T17:00:00Z",
        next_refresh_utc: "2026-11-27T17:45:00Z",
        next_attempt_utc: null,
        budget_unlock_utc: null,
        action_required: null,
        consecutive_failures: 0,
        auto_healed_count_24h: 2,
        internal_gaps: [],
        permanent_gaps: [],
        schema_version: "1",
      },
      {
        dataset_id: "pt:venue:binance",
        domain: "pair_trading",
        provider: "binance",
        data_day: "2026-11-27",
        status: "warning",
        reason: "stale",
        recovery_mode: "observe_only",
        calendar_profile: "crypto_24_7",
        breaker_state: "closed",
        upstream_dataset_id: null,
        last_success_utc: "2026-11-27T16:00:00Z",
        last_attempt_utc: "2026-11-27T16:00:00Z",
        last_bar_utc: "2026-11-27T16:00:00Z",
        next_refresh_utc: null,
        next_attempt_utc: null,
        budget_unlock_utc: null,
        action_required: null,
        consecutive_failures: 1,
        auto_healed_count_24h: 0,
        internal_gaps: [],
        permanent_gaps: [],
        schema_version: "1",
      },
    ],
    circuit_breakers: [
      {
        provider: "binance",
        state: "closed",
        consecutive_failures: 0,
        failure_threshold: 3,
        cooldown_seconds: 120,
        opened_at_utc: null,
        cooldown_until_utc: null,
        last_error_code: null,
        probe_in_flight: false,
        updated_at_utc: "2026-11-27T17:15:00Z",
      },
    ],
    rolling_budgets: [
      {
        budget_key: "bg-etf",
        window_seconds: 86400,
        max_units: 60,
        used_units: 12,
        remaining_units: 48,
        window_started_utc: "2026-11-27T00:00:00Z",
        unlock_at_utc: "2026-11-28T00:00:00Z",
        last_attempt_utc: "2026-11-27T17:00:00Z",
        locked: false,
      },
    ],
    quarantine_log: [
      {
        id: 1,
        dataset_id: "etf_daily",
        provider: "bg",
        reason: "schema_drift",
        quarantine_path: "quarantine/etf_daily/2026-11-27.json",
        payload_sha256: "abc123",
        created_at_utc: "2026-11-27T16:40:00Z",
      },
    ],
    auto_healed_count_24h: 2,
    retention: {
      quarantine_count: 1,
      quarantine_bytes: 2048,
      log_files: 3,
      log_bytes: 4096,
    },
    ...overrides,
  };
}

describe("SystemStatusView", () => {
  it("renders all telemetry sections, blocks observe-only retry, triggers retry on auto datasets, and emits zero banned stance words", async () => {
    const fetchStatus = vi.fn(async () => makeStatus());
    const triggerRetry = vi.fn(async () => ({ accepted: true }));

    const { container } = render(<SystemStatusView fetchStatus={fetchStatus} triggerRetry={triggerRetry} />);

    await waitFor(() => expect(screen.getByTestId("system-revision")).toHaveTextContent("r4"));

    expect(screen.getByTestId("system-auto-healed")).toHaveTextContent("2");
    expect(screen.getByTestId("system-heartbeat-freshness-supervisor")).toBeInTheDocument();
    expect(screen.getByTestId("system-dataset-screener_ohlcv")).toBeInTheDocument();
    expect(screen.getByTestId("system-dataset-pt:venue:binance")).toBeInTheDocument();
    expect(screen.getByTestId("system-breaker-binance")).toBeInTheDocument();
    expect(screen.getByTestId("system-budget-bg-etf")).toBeInTheDocument();
    expect(screen.getByTestId("system-quarantine-row-1")).toBeInTheDocument();

    expect(screen.getByTestId("system-retry-pt:venue:binance")).toBeDisabled();
    const autoBtn = screen.getByTestId("system-retry-screener_ohlcv");
    expect(autoBtn).toBeEnabled();

    fireEvent.click(autoBtn);
    await waitFor(() => expect(triggerRetry).toHaveBeenCalledWith("screener_ohlcv"));
    expect(screen.getByTestId("system-retry-note")).toHaveTextContent("Queued refresh for screener_ohlcv.");

    fireEvent.change(screen.getByTestId("system-domain-filter"), { target: { value: "pair_trading" } });
    expect(screen.queryByTestId("system-dataset-screener_ohlcv")).toBeNull();
    expect(screen.getByTestId("system-dataset-pt:venue:binance")).toBeInTheDocument();

    expect(container.textContent ?? "").not.toMatch(BANNED_STANCE);
  });

  it("renders companion workers and turned-off / cascade pause states with retry blocked", async () => {
    const fetchStatus = vi.fn(async () =>
      makeStatus({
        datasets: [
          {
            ...makeStatus().datasets[0],
            dataset_id: "narrative_proxies",
            domain: "narrative",
            display_name: "Narrative Category Trends (Google Trends / CoinGecko / Exchange)",
            serves_sections: ["/narrative"],
            status: "turned_off_manual",
            reason: "due for fixing - choice by creator",
          },
        ],
        workers: [
          {
            worker_id: "mysite_collector",
            display_name: "X & Reddit Social Collector",
            report_group: "Social & Proxy Collectors",
            serves_sections: ["/narrative"],
            depends_on: [],
            state: "turned_off_manual",
            enabled: false,
            reason: "due for fixing - choice by creator",
            root_system_id: "mysite_collector",
            root_display_name: "X & Reddit Social Collector",
            root_reason: "due for fixing - choice by creator",
            heartbeat_worker_name: "attention-collector",
            last_tick_utc: null,
            running: false,
          },
          {
            worker_id: "mysite_route_feeder",
            display_name: "Free-Proxy Route Feeder",
            report_group: "Social & Proxy Collectors",
            serves_sections: ["/narrative"],
            depends_on: ["mysite_collector"],
            state: "turned_off_cascade",
            enabled: false,
            reason: "auto-paused: X & Reddit Social Collector is turned off (due for fixing - choice by creator)",
            root_system_id: "mysite_collector",
            root_display_name: "X & Reddit Social Collector",
            root_reason: "due for fixing - choice by creator",
            heartbeat_worker_name: "route-feeder",
            last_tick_utc: null,
            running: false,
          },
        ],
      }),
    );

    const { container } = render(<SystemStatusView fetchStatus={fetchStatus} />);
    await waitFor(() => expect(screen.getByTestId("system-worker-mysite_collector")).toBeInTheDocument());
    expect(screen.getByTestId("system-worker-mysite_route_feeder")).toHaveTextContent("auto-paused (cascade)");
    expect(screen.getByTestId("system-retry-narrative_proxies")).toBeDisabled();
    expect(container.textContent ?? "").not.toMatch(BANNED_STANCE);
  });

  it("shows lost slots of the last 7 days and the slot time of intraday data (Step V V-0a)", async () => {
    const base = makeStatus().datasets[0];
    const fetchStatus = vi.fn(async () =>
      makeStatus({
        server_time: "2026-12-26T09:00:00Z",
        datasets: [
          {
            ...base,
            dataset_id: "direction_option_marks",
            domain: "research_lake",
            data_day: "2026-12-26",
            last_bar_utc: "2026-12-26T08:10:00Z",
            permanent_gaps: ["2026-12-17T04:10:00Z", "2026-12-24T04:10:00Z"],
          },
          { ...base, dataset_id: "daily_feed", data_day: "2026-12-25", last_bar_utc: "2026-12-25T00:00:00Z" },
        ],
      }),
    );

    render(<SystemStatusView fetchStatus={fetchStatus} />);
    const marks = await screen.findByTestId("system-dataset-direction_option_marks");
    expect(screen.getByTestId("system-lost-direction_option_marks")).toHaveTextContent("Lost (7 days): 1 · 24 Dec 04:10");
    expect(screen.getByTestId("system-lost-direction_option_marks")).not.toHaveTextContent("17 Dec");
    expect(marks).toHaveTextContent("2026-12-26 08:10 UTC");
    const daily = screen.getByTestId("system-dataset-daily_feed");
    expect(screen.queryByTestId("system-lost-daily_feed")).toBeNull();
    expect(daily).toHaveTextContent("2026-12-25");
    expect(daily).not.toHaveTextContent("00:00 UTC");
  });
});
