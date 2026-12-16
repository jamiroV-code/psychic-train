// PT-UI-3 (UI spec 7.2, 7.3; UI-23, UI-28): the Pairs tab places the served scan (no rank, nulls with their phrases,
// sort and pages asked of the server, links that open the pair both ways) and the Co-movement tab places the served
// matrix in its served order with a readout, the inspector's links and the twin table.
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { MatrixTab, cellReadout, ordered } from "@/components/pair-trading/co-movement/MatrixTab";
import { PairsTab, scanSet, shareSentence } from "@/components/pair-trading/pairs/PairsTab";
import type { CoMoveMatrixResponse, PairScanQuery, PairScanResponse, PairScanRow, ScanCorr } from "@/lib/types/pair-trading/pairs";

const nav = vi.hoisted(() => ({ query: "long=AAA&short=BBB&pt_set=CCC", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: nav.replace, push: vi.fn() }),
}));

const corr = (r: number | null, code: string | null = null): ScanCorr =>
  ({ r, low: r === null ? null : r - 0.1, high: r === null ? null : r + 0.1, bars_used: 80, bars_expected: 90, code });

function row(long: string, short: string, over: Partial<PairScanRow> = {}): PairScanRow {
  return {
    long, short, sources: ["binance-spot"], corr_20d: corr(0.71), corr_60d: corr(0.6), corr_90d: corr(0.5),
    corr_change_20d_vs_90d: { value: 0.21, code: null }, spread_vol_per_day: { value: 0.0123, code: null },
    spread_standardized: { value: -1.25, code: null },
    share_below: { value: 0.62, code: null, z_latest: -1.25, days_with_z: 300, days: 365,
                   dist: { min: -3, q25: -1, median: 0, q75: 1, max: 3, n: 300 } },
    hedge_ratio: { value: 0.93, code: null }, ratio_change_since_anchor: { value: 0.034, code: null },
    coverage: corr(0.5), ratio_spark: [1, 1.01, null, 1.03], ...over,
  };
}

function scan(rows: PairScanRow[], over: Partial<PairScanResponse> = {}): PairScanResponse {
  return {
    generated_at: "2026-11-18T12:30:00Z", sources: [], tf: "1d", z_l: 60, hedge: "unit", z_fit: "same", asof: null,
    newest_close: "2026-11-18T00:00:00Z", newest_daily_close: "2026-11-18T00:00:00Z",
    anchor_resolved: { instant: "2026-11-01T00:00:00Z", kind: "month", requested: "month", rounded: false, tf: "1d" },
    symbols: ["AAA", "BBB", "CCC"], unknown: [], sort: "pair", dir: "asc", page: 1, pages: 2, total: 3, rows,
    codes: { distribution_short_history: "fewer than 180 days of z values in the past 365 days",
             window_coverage_below_80pct: "fewer than 80 % of the bars in this window" }, ...over,
  };
}

beforeEach(() => {
  nav.query = "long=AAA&short=BBB&pt_set=CCC";
  nav.replace.mockReset();
});

describe("Pairs tab", () => {
  it("the set is the legs then pt_set, each once, at most 30", () => {
    expect(scanSet({ long: "AAA", short: "BBB" }, ["CCC", "AAA", "DDD"])).toEqual(["AAA", "BBB", "CCC", "DDD"]);
    expect(scanSet({ long: null, short: null }, Array.from({ length: 40 }, (_, i) => `C${i}`))).toHaveLength(30);
  });

  it("places the served rows: no rank, nulls read their phrase, ⇄ opens the other way round, links keep the state", async () => {
    const fetchData = vi.fn((_q: PairScanQuery) => Promise.resolve(scan([
      row("AAA", "BBB"),
      row("AAA", "CCC", { corr_20d: corr(null, "window_coverage_below_80pct"),
                          share_below: { ...row("A", "B").share_below, value: null, code: "distribution_short_history",
                                         days_with_z: 120 } }),
    ])));
    const { container } = render(<PairsTab fetchData={fetchData} />);
    const r1 = await screen.findByTestId("pt-scan-row-AAA-BBB");
    expect(fetchData.mock.calls[0][0]).toMatchObject({ set: ["AAA", "BBB", "CCC"], tf: "1d", sort: "pair", page: 1 });
    expect(within(r1).getByTestId("pt-scan-AAA-BBB-corr_20d")).toHaveTextContent("0.71");
    expect(within(r1).getByTestId("pt-scan-AAA-BBB-share")).toHaveTextContent(
      "62 % of this pair's z values in the past 365 days were lower (of 300 daily bars)");
    expect(screen.getByTestId("pt-scan-AAA-CCC-corr_20d")).toHaveTextContent("fewer than 80 % of the bars in this window");
    expect(screen.getByTestId("pt-scan-AAA-CCC-share")).toHaveTextContent("fewer than 180 days of z values in the past 365 days");
    expect(screen.getByTestId("pt-scan-swap-AAA-BBB").getAttribute("href")).toBe("/pair-trading/pair?long=BBB&short=AAA");
    expect(screen.getByTestId("pt-scan-timeline-AAA-BBB").getAttribute("href")).toMatch(/^\/pair-trading\/timeline\?long=AAA&short=BBB/);
    expect(container.textContent).not.toMatch(/\brank\b|#1|\btop\b/i);
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("a column header asks the server to sort (descending first, then ascending) and the pager asks for page 2", async () => {
    const fetchData = vi.fn((q: PairScanQuery) => Promise.resolve(scan([row("AAA", "BBB")], { sort: q.sort, dir: q.dir, page: q.page })));
    render(<PairsTab fetchData={fetchData} />);
    await screen.findByTestId("pt-scan-row-AAA-BBB");
    fireEvent.click(screen.getByTestId("pt-scan-sort-share_below"));
    await waitFor(() => expect(fetchData.mock.calls.at(-1)![0]).toMatchObject({ sort: "share_below", dir: "desc", page: 1 }));
    fireEvent.click(screen.getByTestId("pt-scan-sort-share_below"));
    await waitFor(() => expect(fetchData.mock.calls.at(-1)![0]).toMatchObject({ sort: "share_below", dir: "asc" }));
    fireEvent.click(within(screen.getByTestId("pt-scan-pager")).getByRole("button", { name: "Next" }));
    await waitFor(() => expect(fetchData.mock.calls.at(-1)![0]).toMatchObject({ page: 2 }));
  });

  it("shareSentence states the count; a missing share has none", () => {
    expect(shareSentence(row("A", "B"))).toBe("62 % of this pair's z values in the past 365 days were lower (of 300 daily bars)");
    expect(shareSentence(row("A", "B", { share_below: { ...row("A", "B").share_below, value: null } }))).toBeNull();
  });

  it("fewer than two coins asks nothing and says what to do", () => {
    nav.query = "long=AAA";
    const fetchData = vi.fn();
    render(<PairsTab fetchData={fetchData} />);
    expect(screen.getByTestId("pt-scan-empty")).toHaveTextContent("Choose both legs");
    expect(fetchData).not.toHaveBeenCalled();
  });
});

function matrix(over: Partial<CoMoveMatrixResponse> = {}): CoMoveMatrixResponse {
  return {
    generated_at: "2026-11-18T12:30:00Z", sources: [], tf: "1h", window: "30d", diff: false, order_name: "aoe", asof: null,
    end: "2026-11-18T12:00:00Z", end_earlier: null, coverage_rule: "80% of expected returns",
    symbols: ["AAA", "BBB", "CCC"], unknown: [], order: [2, 0, 1],
    r: [[1, 0.71, -0.3], [0.71, 1, null], [-0.3, null, 1]],
    low: [[1, 0.63, -0.4], [0.63, 1, null], [-0.4, null, 1]],
    high: [[1, 0.78, -0.2], [0.78, 1, null], [-0.2, null, 1]],
    bars_used: [[720, 708, 700], [708, 720, 100], [700, 100, 720]], bars_expected: 720,
    states: [[null, null, null], [null, null, "window_coverage_below_80pct"], [null, "window_coverage_below_80pct", null]],
    codes: { window_coverage_below_80pct: "fewer than 80 % of the bars in this window" }, ...over,
  };
}

describe("Co-movement tab", () => {
  it("places the matrix in the served order with the twin table; the readout names r, its range and the bars", async () => {
    const fetchData = vi.fn(() => Promise.resolve(matrix()));
    render(<MatrixTab fetchData={fetchData} />);
    const table = await screen.findByTestId("pt-matrix-table");
    expect([...table.querySelectorAll("thead th[scope='col']")].slice(1).map((t) => t.textContent)).toEqual(["CCC", "AAA", "BBB"]);
    expect(fetchData.mock.calls[0]).toEqual([{ cm: "1h-30d", set: ["AAA", "BBB", "CCC"], order: "aoe", diff: false, asof: null },
                                             expect.anything()]);
    const m = ordered(matrix());
    expect(cellReadout(matrix(), m, 1, 2)).toBe("AAA × BBB · r 0.71 · 95 % 0.63 to 0.78 · 708 of 720 bars");
    expect(cellReadout(matrix(), m, 0, 2)).toBe("CCC × BBB · fewer than 80 % of the bars in this window");
    expect(within(table).getAllByText("fewer than 80 % of the bars in this window")).toHaveLength(2);
  });

  it("arrow keys move the readout; Enter opens the inspector with Open pair and Open in timetable", async () => {
    render(<MatrixTab fetchData={() => Promise.resolve(matrix())} />);
    const stage = await screen.findByTestId("pt-matrix-stage");
    act(() => { stage.focus(); });
    fireEvent.keyDown(stage, { key: "ArrowRight" });
    fireEvent.keyDown(stage, { key: "ArrowDown" });
    expect(screen.getByTestId("pt-matrix-cell-readout")).toHaveTextContent("AAA × AAA · r 1.00");
    fireEvent.keyDown(stage, { key: "ArrowRight" });
    expect(screen.getByTestId("pt-matrix-cell-readout")).toHaveTextContent("AAA × BBB · r 0.71");
    fireEvent.keyDown(stage, { key: "Enter" });
    const open = await screen.findByTestId("pt-matrix-open-pair");
    expect(open.getAttribute("href")).toMatch(/^\/pair-trading\/pair\?long=AAA&short=BBB/);
    expect(screen.getByTestId("pt-matrix-open-timeline").getAttribute("href")).toMatch(/^\/pair-trading\/timeline\?long=AAA&short=BBB/);
  });

  it("difference mode: the legend states the |Δr| bins and the readout reads Δr against 90 days earlier", async () => {
    nav.query = "long=AAA&short=BBB&pt_set=CCC&pt_cmd=1";
    const d = matrix({ diff: true, end_earlier: "2026-08-20T12:00:00Z", low: [[null, null, null], [null, null, null], [null, null, null]],
                       high: [[null, null, null], [null, null, null], [null, null, null]], r: [[0, 0.2, -0.5], [0.2, 0, null], [-0.5, null, 0]] });
    render(<MatrixTab fetchData={() => Promise.resolve(d)} />);
    await screen.findByTestId("pt-matrix-table");
    expect(screen.getByTestId("pt-matrix-legend")).toHaveTextContent("|Δr| in five equal bins: below 0.15, from 0.15, 0.3, 0.45 and 0.6");
    expect(cellReadout(d, ordered(d), 1, 2)).toBe("AAA × BBB · Δr +0.20 (90 days earlier to now) · 708 of 720 bars");
    const cells = [...screen.getByTestId("pt-matrix-table").querySelectorAll("td")];
    expect(cells.filter((c) => c.dataset.hatch === "sign").length).toBe(2);        // Δr < 0 carries the sign hatch
  });

  it("the order and the mode are written to pt_cmo and pt_cmd", async () => {
    render(<MatrixTab fetchData={() => Promise.resolve(matrix())} />);
    await screen.findByTestId("pt-matrix-table");
    fireEvent.click(screen.getByTestId("pt-matrix-order-cluster"));
    expect(nav.replace.mock.calls.at(-1)![0]).toContain("pt_cmo=cluster");
    fireEvent.click(screen.getByTestId("pt-matrix-mode-diff"));
    expect(nav.replace.mock.calls.at(-1)![0]).toContain("pt_cmd=1");
  });
});
