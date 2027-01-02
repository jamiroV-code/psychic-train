import { describe, expect, it } from "vitest";
import { buildBacktestStackModel, combineTrialSeries, isMadeUpPrices } from "@/lib/backtest-chart";
import {
  explainCode,
  formatCondition,
  sortCampaignsNewestFirst,
} from "@/lib/backtest-text";
import type { CampaignRow, TrialDetailResponse, VerdictCondition } from "@/lib/types/backtest";

const BANNED_UI_WORDS = /\b(?:alpha|edge|robust|significant|aggressive|delta[- ]neutral|passive|bullish|bearish)\b/i;

describe("backtest-text helpers", () => {
  it("sorts campaigns newest first regardless of input order", () => {
    const rows: CampaignRow[] = [
      {
        campaign_id: "oldest",
        name: "Oldest",
        question: "Q1?",
        stage: 1,
        created_utc: "2027-01-01T10:00:00Z",
        period_start: "2023-01-01",
        period_end: "2026-12-31",
        tries: 2,
        looked: 2,
        decided: true,
      },
      {
        campaign_id: "newest",
        name: "Newest",
        question: "Q3?",
        stage: 1,
        created_utc: "2027-01-25T10:00:00Z",
        period_start: "2023-01-01",
        period_end: "2026-12-31",
        tries: 3,
        looked: 1,
        decided: false,
      },
      {
        campaign_id: "middle",
        name: "Middle",
        question: "Q2?",
        stage: 1,
        created_utc: "2027-01-15T10:00:00Z",
        period_start: "2023-01-01",
        period_end: "2026-12-31",
        tries: 4,
        looked: 4,
        decided: false,
      },
    ];
    expect(sortCampaignsNewestFirst(rows).map((r) => r.campaign_id)).toEqual([
      "newest",
      "middle",
      "oldest",
    ]);
  });

  it("explains every known error_code, proof_refused, and worker why_not in plain English without banned words", () => {
    const codes = [
      "research_worker_off",
      "research_worker_offline",
      "worker-offline",
      "ledger-broken",
      "ledger-moved",
      "tries-never-run",
      "still-running",
      "campaign-decided",
      "nothing-to-repeat",
      "funding-gap",
      "execution-bars-gap",
      "lease_lost",
      "stopped",
      "lake_busy",
      "not-applicable-short-history",
      "not-applicable-low-n",
      "candidate-without-a-result",
      "yardstick-not-possible",
      "source-not-for-trading",
      "not-before-step-9",
      "unknown-brand-new-code",
    ];
    for (const code of codes) {
      const text = explainCode(code);
      expect(text.length).toBeGreaterThan(10);
      expect(text).not.toBe(code);
      expect(text).not.toMatch(BANNED_UI_WORDS);
    }
  });

  it("formats every grade condition with unit, period, line, and Met / Not met", () => {
    const period = "2024-01-01 to 2026-01-01";
    const conditions: VerdictCondition[] = [
      { code: "better-than-luck", met: true, numbers: { p: 0.042, line: 0.1, distance: 2.15 } },
      { code: "earns-after-costs", met: true, numbers: { net: 1850, "net_at_1.5x_costs": 1240 } },
      { code: "still-alive", met: false, numbers: { beyond_the_yardstick_in_the_last_year: -320 } },
      {
        code: "no-hidden-crash",
        met: true,
        numbers: { days: -0.02, days_line: -0.06, five_days: -0.01, five_days_line: -0.09 },
      },
      { code: "never-closed-by-force", met: false, numbers: { at_2x_costs_on: ["2025-02-03"] } },
      { code: "source-for-trading", met: true, numbers: { not_allowed: [] } },
      { code: "has-a-result", met: false, numbers: { why: "funding-gap" } },
    ];

    for (const cond of conditions) {
      const out = formatCondition(cond, period);
      expect(out.statusLabel).toBe(cond.met ? "Met" : "Not met");
      expect(out.line.length).toBeGreaterThan(3);
      expect(`${out.title} ${out.measured} ${out.line}`).not.toMatch(BANNED_UI_WORDS);
      if (cond.code !== "has-a-result") {
        expect(out.measured).toContain(period);
      }
    }
  });
});

describe("backtest-chart adapter", () => {
  const baseTrial: TrialDetailResponse = {
    trial_id: "t-1",
    campaign_id: "c-1",
    name: "Trend legs",
    role: "candidate",
    state: "completed",
    error_code: null,
    sealed: false,
    runs: ["taker-1x/perps", "taker-1x/spot", "slow-mix/perps", "slow-mix/spot"],
    numbers: { label: "hypothetical", marks: ["mark-proxy"] },
    spec: {},
    series: {
      "taker-1x/perps": { first_day: "2025-01-01", start: 6000, daily: [100, -150, 80] },
      "taker-1x/spot": { first_day: "2025-01-01", start: 4000, daily: [50, -50, 20] },
      "slow-mix/perps": { first_day: "2025-01-01", start: 6000, daily: [30, -20, 10] },
      "slow-mix/spot": { first_day: "2025-01-01", start: 4000, daily: [10, -10, 5] },
    },
    chart_health: { state: "current", reasons: [] },
  };

  it("adds perps and spot pockets and computes cumulative USD and fall from top", () => {
    const combined = combineTrialSeries(baseTrial.series, "taker-1x");
    expect(combined).not.toBeNull();
    expect(combined!.start).toBe(10_000);
    // Daily sums: [150, -200, 100] -> cum: [150, -50, 50]
    expect(combined!.cumulative).toEqual([150, -50, 50]);
    // Peak cum: [150, 150, 150] -> fall: [0, -200, -100]
    expect(combined!.fallFromTop).toEqual([0, -200, -100]);
    expect(combined!.deepestFallUsd).toBe(-200);
    expect(combined!.firstDay).toBe("2025-01-01");
    expect(combined!.lastDay).toBe("2025-01-03");
  });

  it("builds a two-pane Step 3 SyncedStack model and returns null for sealed trials", async () => {
    const model = buildBacktestStackModel(baseTrial);
    expect(model).not.toBeNull();
    expect(model!.panes.map((p) => p.paneId)).toEqual(["backtest-cumulative", "backtest-drawdown"]);
    expect(model!.panes[0].series.map((s) => s.unit)).toEqual(["USD", "USD"]);
    expect(model!.panes[1].series.map((s) => s.unit)).toEqual(["USD", "USD"]);

    const ans = await model!.queryFetcher(
      { from_ms: model!.fromMs, to_ms: model!.toMs, viewport_px: 800, panes: [] },
      new AbortController().signal,
    );
    expect(ans.panes).toHaveLength(2);
    expect(ans.panes[0].series[0].values).toEqual([150, -50, 50]);
    expect(ans.panes[0].series[1].values).toEqual([40, 10, 25]);
    expect(ans.panes[1].series[0].values).toEqual([0, -200, -100]);

    expect(buildBacktestStackModel({ ...baseTrial, sealed: true })).toBeNull();
  });

  it("detects made-up prices cleanly and never flags sealed or real trials", () => {
    expect(isMadeUpPrices(baseTrial)).toBe(false);
    expect(isMadeUpPrices({ ...baseTrial, numbers: { made_up: true } })).toBe(true);
    expect(isMadeUpPrices({ ...baseTrial, numbers: { marks: ["made-up-prices"] } })).toBe(true);
    expect(isMadeUpPrices({ ...baseTrial, numbers: { inputs: ["ohlcv:made_up_store:BTC:1d:close"] } })).toBe(true);
    expect(isMadeUpPrices({ ...baseTrial, sealed: true, numbers: { made_up: true } })).toBe(false);
  });
});
