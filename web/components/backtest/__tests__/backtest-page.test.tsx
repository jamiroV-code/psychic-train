import fs from "node:fs";
import path from "node:path";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BacktestDesk } from "@/components/backtest/BacktestDesk";
import { BacktestPicture } from "@/components/backtest/BacktestPicture";
import { AppNav } from "@/components/shell/AppNav";
import { BacktestApiError } from "@/lib/api/backtest";
import type {
  BacktestDeskResponse,
  CampaignDetailResponse,
  TrialDetailResponse,
} from "@/lib/types/backtest";

let mockSearchParams = new URLSearchParams();

vi.mock("next/navigation", () => ({
  useSearchParams: () => mockSearchParams,
  usePathname: () => "/backtest",
}));

const BANNED_UI_WORDS =
  /\b(?:alpha|edge|robust|significant|aggressive|delta[- ]neutral|passive|bullish|bearish)\b/i;

function makeFakeLwc() {
  const createChart = vi.fn(() => {
    const paneObjs = Array.from({ length: 4 }, () => ({
      setStretchFactor: vi.fn(),
      getHTMLElement: vi.fn(() => document.createElement("div")),
    }));
    return {
      addSeries: vi.fn(() => ({
        setData: vi.fn(),
        applyOptions: vi.fn(),
        attachPrimitive: vi.fn(),
        detachPrimitive: vi.fn(),
        priceToCoordinate: vi.fn(() => 50),
      })),
      removeSeries: vi.fn(),
      removePane: vi.fn(),
      clearCrosshairPosition: vi.fn(),
      setCrosshairPosition: vi.fn(),
      subscribeCrosshairMove: vi.fn(),
      timeScale: vi.fn(() => ({
        logicalToCoordinate: vi.fn((i: number) => 40 + i * 10),
        subscribeVisibleLogicalRangeChange: vi.fn(),
        fitContent: vi.fn(),
        getVisibleRange: vi.fn(() => ({ from: 1735689600, to: 1736035200 })),
        setVisibleRange: vi.fn(),
      })),
      priceScale: vi.fn(() => ({ applyOptions: vi.fn() })),
      panes: vi.fn(() => paneObjs),
      applyOptions: vi.fn(),
      remove: vi.fn(),
    };
  });

  return async () =>
    ({
      createChart,
      CandlestickSeries: "CandlestickSeries",
      LineSeries: "LineSeries",
      AreaSeries: "AreaSeries",
      ColorType: { Solid: "solid" },
      CrosshairMode: { Normal: 0 },
      LineType: { WithSteps: 1 },
      PriceScaleMode: { Normal: 0, Logarithmic: 1 },
    }) as unknown as typeof import("lightweight-charts");
}

function makeDesk(overrides: Partial<BacktestDeskResponse> = {}): BacktestDeskResponse {
  return {
    worker: { ready: true, why_not: null, last_seen_utc: "2027-01-20T09:00:00Z" },
    ledger: { state: "ok", campaigns: 2, looks: 5, sign: "abcdef1234567890" },
    campaigns: [
      {
        campaign_id: "camp-old",
        name: "Older campaign",
        question: "Does rule A hold?",
        stage: 1,
        created_utc: "2027-01-10T08:00:00Z",
        period_start: "2023-01-01",
        period_end: "2026-12-31",
        tries: 3,
        looked: 3,
        decided: true,
      },
      {
        campaign_id: "camp-new",
        name: "Newer campaign",
        question: "Does rule B hold after costs?",
        stage: 1,
        created_utc: "2027-01-20T08:00:00Z",
        period_start: "2023-06-01",
        period_end: "2026-12-31",
        tries: 4,
        looked: 2,
        decided: false,
      },
    ],
    chart_health: { state: "current", reasons: [] },
    ...overrides,
  };
}

function makeDecidedCampaign(): CampaignDetailResponse {
  return {
    campaign: {
      campaign_id: "camp-decided",
      name: "Trend legs stage 1",
      question: "Does trend legs hold net of costs?",
      stage: 1,
      created_utc: "2027-01-20T08:00:00Z",
      period_start: "2023-01-01",
      period_end: "2026-12-31",
      tries: 2,
      looked: 2,
      decided: true,
    },
    ingest_cutoff: 42,
    human_prior_cutoff: null,
    carried_from: null,
    carried_looks: 1,
    tries: [
      {
        name: "Trend legs",
        role: "candidate",
        spec_sha256: "sha-cand",
        state: "completed",
        error_code: null,
        trial_id: "trial-cand",
        job_id: "job-1",
        sealed: false,
      },
      {
        name: "Without compass",
        role: "explains",
        spec_sha256: "sha-exp",
        state: "completed",
        error_code: null,
        trial_id: "trial-exp",
        job_id: "job-2",
        sealed: false,
      },
    ],
    reports: [
      {
        report_id: "rep-1",
        kind: "decision",
        created_utc: "2027-01-20T10:00:00Z",
        method: { code: "abc123", draws: 10000 },
        results: {
          grade: 1,
          question: "Does trend legs hold net of costs?",
          first: "2025-01-01",
          last: "2026-12-31",
          before: 730,
          tries: 3,
          lost: 0,
          carried: 1,
          finds_an_edge_of_1: 0.54,
          beside: { block: 9, line_90: 1.65, line_95: 2.02 },
          grades: [
            {
              trial_id: "trial-cand",
              name: "Trend legs",
              passed: false,
              conditions: [
                { code: "better-than-luck", met: true, numbers: { p: 0.045, line: 0.1, distance: 2.01 } },
                { code: "earns-after-costs", met: true, numbers: { net: 4200, "net_at_1.5x_costs": 2900 } },
                { code: "still-alive", met: false, numbers: { beyond_the_yardstick_in_the_last_year: -450 } },
                {
                  code: "no-hidden-crash",
                  met: true,
                  numbers: { days: -0.01, days_line: -0.055, five_days: -0.02, five_days_line: -0.088 },
                },
                { code: "never-closed-by-force", met: true, numbers: { at_2x_costs_on: [] } },
                { code: "source-for-trading", met: true, numbers: { not_allowed: [] } },
              ],
              beside: {
                result: 4200,
                yardstick: 1800,
                sharpe_a_year: 1.25,
                sharpe_beyond_the_yardstick: 0.92,
                expect: 0.39,
                without_lots: { distance: 1.4, p: 0.14, borderline: true },
                two_months: {
                  blocks: [400, 900, -100, 600, 1200, 1200],
                  without_the_best: 3000,
                  mean_of_a_block: [120, 1280],
                },
                slope_against_holding: 0.35,
                n_raw: 3,
                n_eff: 2.4,
                dsr: 0.88,
                pbo: 0.18,
              },
            },
          ],
        },
      },
    ],
    proving: false,
    proof_refused: null,
    chart_health: { state: "current", reasons: [] },
  };
}

function makeOpenTrial(overrides: Partial<TrialDetailResponse> = {}): TrialDetailResponse {
  return {
    trial_id: "trial-cand",
    campaign_id: "camp-decided",
    name: "Trend legs",
    role: "candidate",
    state: "completed",
    error_code: null,
    sealed: false,
    runs: ["taker-1x", "slow-mix"],
    numbers: { label: "hypothetical", marks: ["mark-proxy"] },
    spec: {},
    series: {
      "taker-1x": { first_day: "2025-01-01", start: 10000, daily: [250, -100, 300, -50, 200] },
      "slow-mix": { first_day: "2025-01-01", start: 10000, daily: [80, -40, 60, -20, 50] },
    },
    chart_health: { state: "current", reasons: [] },
    ...overrides,
  };
}

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  mockSearchParams = new URLSearchParams();
});

describe("/backtest desk, campaigns, actions, sealed state, polling, and guards", () => {
  it("renders empty state with two plain-English sentences, 20 January, no create form, and worker-off reason", async () => {
    const fetchDesk = vi.fn(async () =>
      makeDesk({
        worker: { ready: false, why_not: "research_worker_off", last_seen_utc: null },
        ledger: { state: "empty", campaigns: 0, looks: 0, sign: null },
        campaigns: [],
        chart_health: { state: "unavailable", reasons: ["research_worker_off"] },
      }),
    );

    const { container } = render(<BacktestDesk fetchDesk={fetchDesk} loadCharts={makeFakeLwc()} />);

    const empty = await screen.findByTestId("backtest-empty");
    expect(empty.textContent).toContain("20 January");
    expect(empty.textContent).toContain("from a file");
    expect(container.querySelectorAll("form, input, textarea")).toHaveLength(0);

    expect(screen.getByTestId("backtest-ledger-state").textContent).toContain("Ledger empty");
    expect(screen.getByTestId("backtest-ledger-counts").textContent).toContain("0 campaigns, 0 looks");
    expect(screen.getByTestId("backtest-worker-state").textContent).toContain(
      "The calculation program is switched off.",
    );
    expect(screen.getByTestId("backtest-worker-state").textContent).toContain("research_worker_off");
    expect(container.textContent).not.toMatch(BANNED_UI_WORDS);
  });

  it("orders campaigns newest first with zero result numbers and never polls the desk", async () => {
    vi.useFakeTimers();
    const fetchDesk = vi.fn(async () => makeDesk());

    render(<BacktestDesk fetchDesk={fetchDesk} loadCharts={makeFakeLwc()} />);

    await act(async () => {
      await Promise.resolve();
    });

    const rows = screen.getAllByTestId(/^backtest-campaign-row-/);
    expect(rows.map((r) => r.getAttribute("data-testid"))).toEqual([
      "backtest-campaign-row-camp-new",
      "backtest-campaign-row-camp-old",
    ]);
    // No sort or filter controls by test numbers
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.queryByRole("searchbox")).toBeNull();
    expect(screen.getByTestId("backtest-ledger-sign").textContent).toContain("abcdef1234567890");

    // Advance 35s: desk must NEVER be polled
    await act(async () => {
      vi.advanceTimersByTime(35_000);
      await Promise.resolve();
    });
    expect(fetchDesk).toHaveBeenCalledTimes(1);
  });

  it("shows broken ledger warning loudly", async () => {
    const fetchDesk = vi.fn(async () =>
      makeDesk({
        ledger: { state: "broken", campaigns: 1, looks: 0, sign: null },
        chart_health: { state: "unavailable", reasons: ["ledger-broken"] },
      }),
    );

    render(<BacktestDesk fetchDesk={fetchDesk} loadCharts={makeFakeLwc()} />);

    const state = await screen.findByTestId("backtest-ledger-state");
    expect(state.getAttribute("role")).toBe("alert");
    expect(state.textContent).toContain("Ledger broken");
  });

  it("renders sealed tries with lock and sentence, zero numbers in sealed DOM, and never fetches sealed trial", async () => {
    mockSearchParams = new URLSearchParams("campaign=camp-sealed");
    const fetchDesk = vi.fn(async () => makeDesk());
    const fetchCampaign = vi.fn(async (): Promise<CampaignDetailResponse> => ({
      campaign: {
        campaign_id: "camp-sealed",
        name: "Sealed campaign",
        question: "Does it hold?",
        stage: 1,
        created_utc: "2027-01-20T08:00:00Z",
        period_start: "2023-01-01",
        period_end: "2026-12-31",
        tries: 1,
        looked: 1,
        decided: false,
      },
      ingest_cutoff: 12,
      human_prior_cutoff: null,
      carried_from: null,
      carried_looks: 0,
      tries: [
        {
          name: "Without compass",
          role: "explains",
          spec_sha256: "sha-sealed",
          state: "completed",
          error_code: null,
          trial_id: "trial-sealed-secret",
          job_id: "job-s",
          sealed: true,
        },
      ],
      reports: [],
      proving: false,
      proof_refused: null,
      chart_health: { state: "current", reasons: [] },
    }));
    const fetchTrial = vi.fn(async () => makeOpenTrial());

    render(
      <BacktestDesk
        fetchDesk={fetchDesk}
        fetchCampaign={fetchCampaign}
        fetchTrial={fetchTrial}
        loadCharts={makeFakeLwc()}
      />,
    );

    const sealedCell = await screen.findByTestId("backtest-try-sealed-0");
    expect(sealedCell.textContent).toContain("Opens when this campaign is decided.");
    expect(sealedCell.textContent).not.toMatch(/\d/);

    const sealedPicture = screen.getByTestId("backtest-picture-sealed");
    expect(sealedPicture.textContent).toContain("Opens when this campaign is decided.");
    expect(sealedPicture.textContent).not.toMatch(/\d/);
    expect(fetchTrial).not.toHaveBeenCalled();

    // Even if BacktestPicture is rendered directly with a sealed trial holding planted numbers,
    // zero numbers appear in the DOM.
    cleanup();
    const { container } = render(
      <BacktestPicture
        trial={makeOpenTrial({
          sealed: true,
          numbers: { change: 0.987654, result: 123456 },
        })}
        loadCharts={makeFakeLwc()}
      />,
    );
    expect(container.textContent).toContain("Opens when this campaign is decided.");
    expect(container.textContent).not.toMatch(/\d/);
    expect(container.textContent).not.toContain("987654");
    expect(container.textContent).not.toContain("123456");
  });

  it("renders lost look with Look again confirmation, Run/Prove explanations, also_unrun confirmation, and proof_refused in plain English", async () => {
    mockSearchParams = new URLSearchParams("campaign=camp-work");
    const fetchDesk = vi.fn(async () => makeDesk());
    const campaignPayload: CampaignDetailResponse = {
      campaign: {
        campaign_id: "camp-work",
        name: "Work in progress",
        question: "Does rule X hold?",
        stage: 1,
        created_utc: "2027-01-20T08:00:00Z",
        period_start: "2023-01-01",
        period_end: "2026-12-31",
        tries: 3,
        looked: 1,
        decided: false,
      },
      ingest_cutoff: 12,
      human_prior_cutoff: null,
      carried_from: null,
      carried_looks: 0,
      tries: [
        {
          name: "Candidate A",
          role: "candidate",
          spec_sha256: "sha-lost",
          state: "interrupted",
          error_code: "lease_lost",
          trial_id: "trial-lost-1",
          job_id: "job-lost-1",
          sealed: false,
        },
        {
          name: "Variant B",
          role: "registered",
          spec_sha256: "sha-unrun",
          state: "not_run",
          error_code: null,
          trial_id: null,
          job_id: null,
          sealed: false,
        },
        {
          name: "Variant C",
          role: "registered",
          spec_sha256: "sha-fail",
          state: "failed",
          error_code: "funding-gap",
          trial_id: "trial-fail-1",
          job_id: "job-fail-1",
          sealed: false,
        },
      ],
      reports: [
        {
          report_id: "note-1",
          kind: "note",
          created_utc: "2027-01-20T09:10:00Z",
          method: {},
          results: { no_answer: "not-applicable-short-history" },
        },
      ],
      proving: false,
      proof_refused: "ledger-moved",
      chart_health: { state: "current", reasons: [] },
    };

    const fetchCampaign = vi.fn(async () => campaignPayload);
    const runCampaign = vi.fn(async () => ({ jobs: ["j-new"] }));
    const proveCampaign = vi.fn(async () => ({ jobs: ["j-proof"] }));

    const { container } = render(
      <BacktestDesk
        fetchDesk={fetchDesk}
        fetchCampaign={fetchCampaign}
        runCampaign={runCampaign}
        proveCampaign={proveCampaign}
        loadCharts={makeFakeLwc()}
      />,
    );

    await screen.findByTestId("backtest-tries-table");

    // Registered never run says so; lost look says so with error explanation + code
    expect(screen.getByTestId("backtest-try-row-0").textContent).toContain("Lost look");
    expect(screen.getByTestId("backtest-try-row-0").textContent).toContain("lost contact");
    expect(screen.getByTestId("backtest-try-row-0").textContent).toContain("lease_lost");
    expect(screen.getByTestId("backtest-try-row-1").textContent).toContain("Registered, never run");
    expect(screen.getByTestId("backtest-try-row-2").textContent).toContain("Funding rate data had a gap");
    expect(screen.getByTestId("backtest-try-row-2").textContent).toContain("funding-gap");

    // proof_refused and note report rendered in plain English with code beside it
    const refused = screen.getByTestId("backtest-proof-refused");
    expect(refused.textContent).toContain("A new try was added while the proof was running");
    expect(refused.textContent).toContain("ledger-moved");
    expect(screen.getByTestId("backtest-notes-section").textContent).toContain("365 days");
    expect(screen.getByTestId("backtest-notes-section").textContent).toContain(
      "not-applicable-short-history",
    );

    // Look again asks once and states it costs one more look before posting
    fireEvent.click(screen.getByTestId("backtest-look-again-0"));
    const retryConfirm = screen.getByTestId("backtest-look-again-confirm-0");
    expect(retryConfirm.textContent).toContain("costs one more look");
    expect(runCampaign).not.toHaveBeenCalled();

    fireEvent.click(screen.getByTestId("backtest-look-again-submit-0"));
    await waitFor(() => expect(runCampaign).toHaveBeenCalledWith("camp-work", ["sha-lost"]));

    // Run & Prove descriptions are visible before clicking
    expect(screen.getByTestId("backtest-run-description").textContent).toContain("before any price is read");
    expect(screen.getByTestId("backtest-prove-description").textContent).toContain("closes the campaign for ever");

    // Run button calls runCampaign with []
    fireEvent.click(screen.getByTestId("backtest-run-button"));
    await waitFor(() => expect(runCampaign).toHaveBeenCalledWith("camp-work", []));

    // Prove with unrun tries asks confirmation before calling proveCampaign(id, true)
    fireEvent.click(screen.getByTestId("backtest-prove-button"));
    expect(proveCampaign).not.toHaveBeenCalled();
    const proveConfirm = screen.getByTestId("backtest-prove-unrun-confirm");
    expect(proveConfirm.textContent).toContain("counts as a lost look");
    expect(proveConfirm.textContent).toContain("closed for ever");

    fireEvent.click(screen.getByTestId("backtest-prove-unrun-submit"));
    await waitFor(() => expect(proveCampaign).toHaveBeenCalledWith("camp-work", true));

    expect(container.textContent).not.toMatch(BANNED_UI_WORDS);
  });

  it("renders decision conditions one by one, folded D20 section, Step 3 picture with hypothetical, and made-up prices large", async () => {
    mockSearchParams = new URLSearchParams("campaign=camp-decided");
    const fetchDesk = vi.fn(async () => makeDesk());
    const fetchCampaign = vi.fn(async () => makeDecidedCampaign());
    const fetchTrial = vi.fn(async () =>
      makeOpenTrial({
        numbers: { label: "hypothetical", made_up: true, marks: ["mark-proxy"] },
      }),
    );

    const { container } = render(
      <BacktestDesk
        fetchDesk={fetchDesk}
        fetchCampaign={fetchCampaign}
        fetchTrial={fetchTrial}
        loadCharts={makeFakeLwc()}
      />,
    );

    await screen.findByTestId("backtest-decision-section");

    // Conditions shown one by one with number, line, and Met / Not met
    const luckCond = screen.getByTestId("backtest-cond-Trend legs-better-than-luck");
    expect(luckCond.textContent).toContain("4.5%");
    expect(luckCond.textContent).toContain("At most 10.0%");
    expect(luckCond.textContent).toContain("Met");

    const aliveCond = screen.getByTestId("backtest-cond-Trend legs-still-alive");
    expect(aliveCond.textContent).toContain("-$450.00 USD");
    expect(aliveCond.textContent).toContain("Above $0 USD");
    expect(aliveCond.textContent).toContain("Not met");

    // D20 section is folded by default under its heading
    const beside = screen.getByTestId("backtest-beside-section") as HTMLDetailsElement;
    expect(beside.open).toBe(false);
    expect(beside.textContent).toContain("What stands beside the verdict and never decides");
    expect(beside.textContent).toContain("Borderline");
    expect(beside.textContent).toContain("0.39 / year");
    expect(beside.textContent).toContain("+$3,000 USD");

    // Picture renders with hypothetical always visible and large made-up prices banner
    await screen.findByTestId("backtest-picture");
    expect(screen.getByTestId("backtest-hypothetical-label").textContent).toContain("hypothetical");
    expect(screen.getByTestId("backtest-made-up-banner").textContent).toContain("Made-up prices");
    expect(screen.getByTestId("quant-synced-stack")).toBeTruthy();

    expect(container.textContent).not.toMatch(BANNED_UI_WORDS);
  });

  it("polls /campaigns/{id} every 10 seconds ONLY while something waits or runs, never when idle", async () => {
    vi.useFakeTimers();
    mockSearchParams = new URLSearchParams("campaign=camp-poll");
    const fetchDesk = vi.fn(async () => makeDesk());

    let running = true;
    const fetchCampaign = vi.fn(async (): Promise<CampaignDetailResponse> => ({
      campaign: {
        campaign_id: "camp-poll",
        name: "Running campaign",
        question: "Does it hold?",
        stage: 1,
        created_utc: "2027-01-20T08:00:00Z",
        period_start: "2023-01-01",
        period_end: "2026-12-31",
        tries: 1,
        looked: 1,
        decided: false,
      },
      ingest_cutoff: 12,
      human_prior_cutoff: null,
      carried_from: null,
      carried_looks: 0,
      tries: [
        {
          name: "Candidate",
          role: "candidate",
          spec_sha256: "sha-1",
          state: running ? "running" : "completed",
          error_code: null,
          trial_id: running ? null : "trial-1",
          job_id: "job-1",
          sealed: false,
        },
      ],
      reports: [],
      proving: false,
      proof_refused: null,
      chart_health: { state: "current", reasons: [] },
    }));
    const fetchTrial = vi.fn(async () => makeOpenTrial({ trial_id: "trial-1" }));

    render(
      <BacktestDesk
        fetchDesk={fetchDesk}
        fetchCampaign={fetchCampaign}
        fetchTrial={fetchTrial}
        loadCharts={makeFakeLwc()}
      />,
    );

    await act(async () => {
      await Promise.resolve();
    });
    expect(fetchDesk).toHaveBeenCalledTimes(1);
    expect(fetchCampaign).toHaveBeenCalledTimes(1);

    // 9s: not yet polled
    await act(async () => {
      vi.advanceTimersByTime(9_000);
      await Promise.resolve();
    });
    expect(fetchCampaign).toHaveBeenCalledTimes(1);

    // 10s: one failed refresh keeps the page that was there, and says so
    fetchCampaign.mockImplementationOnce(async () => {
      throw new BacktestApiError(503, "lake-maintenance", null);
    });
    await act(async () => {
      vi.advanceTimersByTime(1_500);
      await Promise.resolve();
    });
    expect(screen.getByTestId("backtest-refresh-failed").textContent).toContain("from the last answer");
    expect(screen.getByTestId("backtest-tries-table").textContent).toContain("Running now");

    // 20s: polled again, and transitions to completed
    running = false;
    await act(async () => {
      vi.advanceTimersByTime(10_000);
      await Promise.resolve();
    });
    expect(fetchCampaign).toHaveBeenCalledTimes(3);
    expect(screen.queryByTestId("backtest-refresh-failed")).toBeNull();

    // Another 30s while idle: MUST NOT poll again, and desk still called once
    await act(async () => {
      vi.advanceTimersByTime(30_000);
      await Promise.resolve();
    });
    expect(fetchCampaign).toHaveBeenCalledTimes(3);
    expect(fetchDesk).toHaveBeenCalledTimes(1);
  });

  it("shows API error in plain English with code beside it when campaign fetch fails", async () => {
    mockSearchParams = new URLSearchParams("campaign=missing-id");
    const fetchDesk = vi.fn(async () => makeDesk());
    const fetchCampaign = vi.fn(async () => {
      throw new BacktestApiError(404, "unknown-campaign", "There is no such campaign.");
    });

    render(<BacktestDesk fetchDesk={fetchDesk} fetchCampaign={fetchCampaign} />);
    const err = await screen.findByTestId("backtest-campaign-error");
    expect(err.textContent).toContain("There is no campaign with this address.");
    expect(err.textContent).toContain("unknown-campaign");
  });

  it("places /backtest in AppNav below monitoring routes and ships a 0px-shift budget file", () => {
    render(<AppNav />);
    const links = screen.getAllByRole("link").map((el) => el.getAttribute("href"));
    const backtestIdx = links.indexOf("/backtest");
    const systemIdx = links.indexOf("/system");
    const screenerIdx = links.indexOf("/screener");
    expect(backtestIdx).toBeGreaterThan(systemIdx);
    expect(backtestIdx).toBeGreaterThan(screenerIdx);

    const budgetPath = path.resolve(__dirname, "../../../e2e/budgets/backtest.json");
    const budget = JSON.parse(fs.readFileSync(budgetPath, "utf8")) as {
      route: string;
      question: string;
      main_surface_selector: string;
      max_layout_shift_px: number;
    };
    expect(budget.route).toBe("/backtest");
    expect(budget.question).toBe("Does this rule hold after costs, and after counting every try?");
    expect(budget.max_layout_shift_px).toBe(0);
  });
});
