import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { TimelineStudyView, studyErrorPhrase, studyHeader } from "@/components/pair-trading/timeline/TimelineStudyView";
import { TimelineExportMenu } from "@/components/pair-trading/timeline/TimelineExportMenu";
import { TimelineEventLedger, type DetailedEvent, type LedgerControls } from "@/components/pair-trading/timeline/TimelineEventLedger";
import { filterParams, LAYERS, readSettings } from "@/components/pair-trading/timeline/TimelineSection";
import { measuredText, pct } from "@/components/pair-trading/timeline/footprint-copy";
import { STUDY_DEFAULT, getTimelineLedger, getTimelineStudy, timelineExportUrl } from "@/lib/api/pair-trading/timeline";
import { PairTradingFetchError } from "@/lib/api/pair-trading/client";
import type { EventStudyResponse } from "@/lib/types/pair-trading/timeline";

// TT-62: the study copy names none of these (on top of the section's forbidden list).
const STUDY_WORDS = ["expected", "likely", "will", "signal", "edge", "abnormal"];
function studyWords(root: HTMLElement): string[] {
  const text = (root.textContent ?? "").toLowerCase();
  return STUDY_WORDS.filter((w) => new RegExp(`\\b${w}\\b`).test(text));
}

function study(over: Partial<EventStudyResponse> = {}): EventStudyResponse {
  const offs = [-2, -1, 0, 1, 2];
  return {
    range: { start: "2026-11-01", end: "2026-11-30", default: false, max_days: 731 },
    asof: null, offsets_h: offs,
    cohort: { n: 6, excluded: { known_after_alignment: 2, day_precision_in_hourly_view: 1 }, excluded_total: 3,
              overlapping_windows: 4, align_by: "effective_at", orient: "long_minus_short", preset: "24h_72h", step_h: 1,
              subject: "pair", include_day: false, known_after: false },
    paths: { event_ids: ["a", "b"], values: [[-0.01, 0, 0, 0.02, null], [0.01, 0.005, 0, -0.01, null]] },
    paths_omitted: false, paths_step_h: 1, paths_offsets_h: offs,
    stats: { n: [6, 6, 6, 6, 0], missing: { horizon_not_reached: [0, 0, 0, 0, 6] },
             median: [0.001, 0.002, 0, 0.004, null], q25: [-0.002, -0.001, 0, -0.003, null],
             q75: [0.003, 0.004, 0, 0.006, null], quantile_method: "linear", min_n: 5,
             below_min_reason: "fewer_than_min_paths" },
    headlines_stored_from: null, generated_at: "2026-12-01T00:00:00Z", sources: [], ...over,
  };
}

describe("event-aligned view (TT-56, TT-57, TT-62)", () => {
  it("states n, the exclusions by code and the overlapping windows in the header", () => {
    expect(studyHeader(study())).toBe(
      "n = 6 events · excluded 3 (first seen after the alignment time 2, date known only to the day; left out of hourly views 1)"
      + " · 4 overlapping windows · aligned by effective time · long minus short");
  });

  it("says when the selection was capped to its newest 1,000 events", () => {
    const r = study({ cohort: { ...study().cohort, n: 990, excluded_total: 10, selected: 2421 } });
    expect(studyHeader(r)).toContain("the newest 1,000 of 2,421 selected events");
    expect(studyHeader(study({ cohort: { ...study().cohort, selected: 9 } }))).not.toContain("newest");
  });

  it("renders the served statistics, breaks lines at missing offsets and keeps the copy clean", async () => {
    const fetchStudy = vi.fn().mockResolvedValue(study());
    const { container } = render(<TimelineStudyView query={{ long: "PEPE", short: "SHIB" }} hasLegs options={STUDY_DEFAULT}
                                                     onOptions={() => undefined} fetchStudy={fetchStudy} />);
    await screen.findByTestId("pt-tl-study-header");
    const median = screen.getByTestId("pt-tl-study-median").getAttribute("d")!;
    expect(median.match(/[ML]/g)).toHaveLength(4);                        // the fifth offset has no value: no segment
    expect(median.startsWith("M")).toBe(true);
    const paths = screen.getByTestId("pt-tl-study-paths").querySelectorAll("path");
    expect(paths).toHaveLength(2);
    for (const p of paths) expect((p.getAttribute("d")!.match(/[ML]/g) ?? []).length).toBe(4);
    expect(forbiddenIn(container)).toEqual([]);
    expect(studyWords(container)).toEqual([]);
  });

  it("names the code where fewer than 5 paths have a value", async () => {
    const r = study();
    render(<TimelineStudyView query={{}} hasLegs options={STUDY_DEFAULT} onOptions={() => undefined}
                              fetchStudy={() => Promise.resolve(r)} />);
    const chart = await screen.findByTestId("pt-tl-study-chart");
    chart.getBoundingClientRect = () => ({ left: 0, width: 720, top: 0, height: 260, right: 720, bottom: 260, x: 0, y: 0,
                                           toJSON: () => ({}) });
    if (!("PointerEvent" in window)) {                    // jsdom: pointer events carry clientX only as mouse events
      Object.defineProperty(window, "PointerEvent", { value: class extends MouseEvent {}, configurable: true });
    }
    fireEvent.pointerMove(chart, { clientX: 715 });
    expect(screen.getByTestId("pt-tl-study-readout").textContent).toContain("fewer than 5 paths here");
    expect(screen.getByTestId("pt-tl-study-readout").textContent).toContain("this window has not closed yet 6");
  });

  it("without legs the pair subject is off and the coin subject is asked", async () => {
    const fetchStudy = vi.fn().mockResolvedValue(study({ cohort: { ...study().cohort, subject: "coin" } }));
    render(<TimelineStudyView query={{}} hasLegs={false} options={STUDY_DEFAULT} onOptions={() => undefined}
                              fetchStudy={fetchStudy} />);
    await waitFor(() => expect(fetchStudy).toHaveBeenCalled());
    expect(fetchStudy.mock.calls[0][1].subject).toBe("coin");
    expect((screen.getByTestId("pt-tl-study-subject-pair") as HTMLButtonElement).disabled).toBe(true);
  });

  it("a refusal is phrased in words, never as the request URL", async () => {
    const refusal = new PairTradingFetchError({ kind: "http", path: "/api/pair-trading/timeline/study?x=1", status: 422,
                                                detail: "cohort_too_large", timeoutMs: 30_000 },
                                              "API request failed: /api/pair-trading/timeline/study?x=1 -> 422: cohort_too_large");
    render(<TimelineStudyView query={{}} hasLegs options={STUDY_DEFAULT} onOptions={() => undefined}
                              fetchStudy={vi.fn().mockRejectedValue(refusal)} />);
    const box = await screen.findByTestId("pt-tl-study-error");
    expect(box.textContent).toContain("more than 1,000 events; narrow the filters");
    expect(box.textContent).not.toMatch(/\/api\/|422/);
    expect(studyErrorPhrase(new PairTradingFetchError({ kind: "http", path: "/api/x", status: 500, timeoutMs: 1 }, "x")))
      .toBe("the server refused (500)");
  });

  it("asks the server with only the non-default settings", async () => {
    const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(study())));
    await getTimelineStudy({ long: "PEPE", short: "SHIB" }, { ...STUDY_DEFAULT, preset: "14d_30d", orient: "event_leg_minus_other",
                                                             include_day: true });
    const url = String(fetch.mock.calls[0][0]);
    expect(url).toContain("/api/pair-trading/timeline/study?");
    expect(url).toContain("preset=14d_30d") ;
    expect(url).toContain("orient=event_leg_minus_other");
    expect(url).toContain("include_day=true");
    expect(url).not.toContain("align_by");
    fetch.mockRestore();
  });
});

describe("ledger footprint columns (TT-48)", () => {
  const rows: DetailedEvent[] = ["e1", "e2"].map((id) => ({
    ev: { id, kind: "listing", who: "PEPE", startMs: Date.parse("2026-11-02T00:00:00Z"), endMs: null, precision: "instant",
          basis: { announced: true, scheduled: false, observed: false }, flags: 0 } as unknown as DetailedEvent["ev"],
    detail: null, missing: false,
  }));
  const controls = (over: Partial<LedgerControls> = {}): LedgerControls => ({
    whole: false, onWhole: () => undefined, shown: 2, ofTotal: 2, sort: "pair.change_post_24h", dir: "asc",
    onSort: vi.fn(), facetCounts: {}, facets: [], onFacet: () => undefined,
    footprint: { hasLegs: true, alignBy: "known_at", orient: "event_leg_minus_other", onAlign: vi.fn(), onOrient: vi.fn(),
                 values: [{ value: 0.0144, reason: null }, { value: null, reason: "horizon_not_reached" }] },
    ...over,
  });

  it("shows the served value or its phrase, in server order, with no rank number", () => {
    const { container } = render(<TimelineEventLedger rows={rows} selectedId={null} onSelect={() => undefined} controls={controls()} />);
    expect(screen.getByTestId("pt-tl-ledger-fp-e1").textContent).toBe(pct(0.0144));
    expect(screen.getByTestId("pt-tl-ledger-fp-e2").textContent).toBe("this window has not closed yet");
    expect(container.querySelector("caption")!.textContent).toContain("aligned by known time, event leg minus the other leg");
    expect(container.textContent).not.toMatch(/#\s*\d|\brank\b/i);
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("picking a column asks the server to sort by it", () => {
    const c = controls({ sort: "date" });
    render(<TimelineEventLedger rows={rows} selectedId={null} onSelect={() => undefined} controls={c} />);
    fireEvent.change(screen.getByTestId("pt-tl-ledger-fp-sort"), { target: { value: "coin.change_pre_7d" } });
    expect(c.onSort).toHaveBeenCalledWith("coin.change_pre_7d");
    fireEvent.change(screen.getByTestId("pt-tl-ledger-fp-orient"), { target: { value: "long_minus_short" } });
    expect(c.footprint!.onOrient).toHaveBeenCalledWith("long_minus_short");
  });

  it("sends align_by and orient with the ledger request only when not the default", async () => {
    const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}"));
    await getTimelineLedger({}, 1, undefined, { sort: "pair.change_post_24h", dir: "desc", facets: [], align_by: "known_at",
                                                orient: "long_minus_short" });
    const url = String(fetch.mock.calls[0][0]);
    expect(url).toContain("sort=pair.change_post_24h");
    expect(url).toContain("align_by=known_at");
    expect(url).not.toContain("orient=");
    fetch.mockRestore();
  });

  it("formats each unit and never writes 0 for a missing value", () => {
    expect(measuredText("ratio", 3, null)).toBe("3.00×");
    expect(measuredText("days", 1.234, null)).toBe("1.23 days");
    expect(measuredText("correlation_diff", -0.1, null)).toBe("−0.100");
    expect(measuredText("log_return", null, "zero_variance")).toBe("the values do not vary in this window");
  });
});

describe("export menu and URL keys", () => {
  it("links the three formats with the view's filters and keeps the copy clean", () => {
    const { container } = render(<TimelineExportMenu query={{ long: "PEPE", short: "SHIB", asof: "2026-11-12T00:00:00Z" }}
                                                     tf="4h" alignBy="announced_at" orient="long_minus_short" hedge="ols"
                                                     zFit="same" anchor={null} preset="7d_14d" />);
    const csv = screen.getByTestId("pt-tl-export-csv").getAttribute("href")!;
    expect(csv).toContain("format=csv");
    expect(csv).toContain("asof=2026-11-12T00%3A00%3A00Z");
    expect(csv).toContain("align_by=announced_at");
    expect(csv).toContain("hedge=ols");
    expect(screen.getByTestId("pt-tl-export-parquet").getAttribute("href")).toContain("format=parquet");
    expect(forbiddenIn(container)).toEqual([]);
    expect(studyWords(container)).toEqual([]);
    // A full API URL: the browser opens it itself, so a bare path went to the website (20-12-26).
    expect(timelineExportUrl({}, "json")).toMatch(/^https?:\/\/[^/]+\/api\/pair-trading\/timeline\/export\?format=json$/);
  });

  it("reads and writes the Slice 6 keys, dropping values outside their lists", () => {
    const s = readSettings(new URLSearchParams("tl_mode=study&tl_align=known_at&tl_orient=event_leg_minus_other&tl_study_h=14d_30d&tl_subject=coin&tl_span_h=24"));
    expect([s.mode, s.align, s.orient, s.studyH, s.subject, s.spanH]).toEqual(
      ["study", "known_at", "event_leg_minus_other", "14d_30d", "coin", 24]);
    const out = Object.fromEntries(filterParams([...LAYERS], s));
    expect(out).toMatchObject({ tl_mode: "study", tl_align: "known_at", tl_study_h: "14d_30d", tl_span_h: "24" });
    const bad = readSettings(new URLSearchParams("tl_mode=chart&tl_span_h=500&tl_study_h=30d"));
    expect([bad.mode, bad.spanH, bad.studyH]).toEqual(["lanes", 48, "7d_14d"]);
  });
});
