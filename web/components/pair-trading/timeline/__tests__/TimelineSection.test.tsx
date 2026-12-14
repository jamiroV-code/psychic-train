import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { CONDITIONS_FAILED, CONDITIONS_LOADING, TimelineSection } from "@/components/pair-trading/timeline/TimelineSection";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { timeline, LISTING } from "./fixtures";
import { eventsAnswer, ledgerAnswer, toV2 } from "./fixtures-v2";
import type { TimelineQuery, TimelineResponse, TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import type { ConditionsResponse } from "@/lib/types/pair-trading/conditions";

const nav = vi.hoisted(() => ({ query: "long=PEPE&short=SHIB" }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading/timeline",
  useRouter: () => ({ replace: vi.fn() }),
}));

interface Calls {
  timeline: TimelineQuery[];
  events: string[][];
  ledger: number[];
  conditions: (string | null)[];
}
let calls: Calls;
let replace: MockInstance<History["replaceState"]>;

function mount({ v1 = timeline(), data, ctx = null, reduced = false, pageSize = 100, conditionsImpl }: {
  v1?: TimelineResponse; data?: TimelineResponseV2; ctx?: ConditionsResponse | null; reduced?: boolean; pageSize?: number;
  conditionsImpl?: (call: number) => Promise<ConditionsResponse>;
} = {}) {
  const v2 = data ?? toV2(v1);
  calls = { timeline: [], events: [], ledger: [], conditions: [] };
  window.matchMedia = vi.fn().mockImplementation((q: string) => ({
    matches: reduced && q.includes("reduce"), media: q, addEventListener: vi.fn(), removeEventListener: vi.fn(),
    addListener: vi.fn(), removeListener: vi.fn(), onchange: null, dispatchEvent: vi.fn(),
  }));
  return render(
    <TimelineSection
      fetchTimeline={(q) => { calls.timeline.push(q); return Promise.resolve(v2); }}
      fetchEvents={(ids) => { calls.events.push([...ids]); return Promise.resolve(eventsAnswer(v1, ids)); }}
      fetchLedger={(_q, page) => { calls.ledger.push(page); return Promise.resolve(ledgerAnswer(v2, page, pageSize)); }}
      fetchConditions={(tf) => {
        calls.conditions.push(tf);
        if (conditionsImpl) return conditionsImpl(calls.conditions.length);
        return ctx ? Promise.resolve(ctx) : Promise.reject(new Error("no figures"));
      }}
    />,
  );
}

function conditionsFixture(): ConditionsResponse {
  return {
    tf: "1d", btc_vs_average: [{ interval: "1d", length: 200, bars_used: 200,
      close: { value: 1, state: "ok", reason: "", prov: null, unavailable_since: null },
      average: { value: 1, state: "ok", reason: "", prov: null, unavailable_since: null },
      distance_pct: { value: 3.85, state: "ok", reason: "", prov: null, unavailable_since: null },
      bar_time: "2026-12-09T00:00:00Z", window: { interval: "1d", bars: 200, start: "2026-05-23T00:00:00Z", end: "2026-12-09T00:00:00Z" } }],
    share_above_average: { share: { value: 54.5, state: "ok", reason: "", prov: null, unavailable_since: null }, above: 6,
      computable: 11, left_out: 0, length: 200, coins: { used: 11, left_out: 0, left_out_states: {}, total: 11 },
      window: { interval: "1d", bars: 200, start: "2026-05-23T00:00:00Z", end: "2026-12-09T00:00:00Z" } },
    generated_at: "2026-12-09T12:00:00Z",
  } as unknown as ConditionsResponse;
}

const windowText = () => screen.getByTestId("pt-tl-window").textContent;
const mark = (id: string) => screen.getByTestId(`pt-tl-mark-${id}`);
const lastUrl = () => String(replace.mock.calls.at(-1)?.[2]);
const requests = () => calls.timeline.length + calls.events.length + calls.ledger.length + calls.conditions.length;

beforeEach(() => {
  nav.query = "long=PEPE&short=SHIB";
  window.history.replaceState(null, "", "/pair-trading/timeline?long=PEPE&short=SHIB");
  replace = vi.spyOn(window.history, "replaceState");
});

afterEach(() => {
  replace.mockRestore();
});

describe("Timeline view", () => {
  it("draws four lanes in order, legs pinned first in each, one sub-row per coin", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const lanes = screen.getAllByTestId(/^pt-tl-lane-(conditions|headlines|governance|supply)$/);
    expect(lanes.map((l) => l.dataset.lane)).toEqual(["conditions", "headlines", "governance", "supply"]);
    const head = within(screen.getByTestId("pt-tl-lane-headlines")).getAllByTestId(/^pt-tl-row-[a-z]+:/);
    expect(head.map((r) => r.dataset.label)).toEqual(["PEPE", "SHIB", "AAVE", "market-wide · Bybit announcements"]);
    expect(head.slice(0, 2).map((r) => r.dataset.pinned)).toEqual(["long", "short"]);
    const supply = within(screen.getByTestId("pt-tl-lane-supply")).getAllByTestId(/^pt-tl-row-[a-z]+:/);
    expect(supply.map((r) => r.dataset.label)).toEqual(["PEPE", "SHIB", "AAVE", "SUI"]);
    expect(calls.timeline[0]).toEqual({ long: "PEPE", short: "SHIB", narr: [] });
  });

  it("tells kinds apart by shape and date basis by outline, prints sizes, spans and revisions", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    expect(mark("l-pepe").dataset).toMatchObject({ kind: "listing", shape: "circle", basis: "filled" });
    expect(mark("d-aave").dataset).toMatchObject({ kind: "delisting", shape: "square", basis: "solid" });
    expect(mark("m-1").dataset).toMatchObject({ kind: "market-wide", shape: "tick", basis: "dashed" });
    expect(mark("v1").dataset).toMatchObject({ kind: "governance-vote", shape: "bar" });
    expect(mark("sui:e1").dataset).toMatchObject({ kind: "unlock", shape: "diamond", basis: "solid" });
    expect(mark("sui:e1")).toHaveTextContent("0.50% of circulating supply");
    expect(mark("sui:e2").dataset.shape).toBe("bracket");
    expect(mark("sui:e2")).toHaveTextContent("date: month");
    expect(mark("sui:e2")).toHaveTextContent("size unavailable");
    expect(mark("aave:q4")).toHaveTextContent("date: quarter");
    expect(mark("aave:q4")).toHaveTextContent("revised");
    expect(mark("aave:q4")).not.toHaveTextContent("revised:");        // the change itself is in the inspector (D1b-3)
    expect(mark("v1").dataset.track).not.toBe(mark("v2").dataset.track);   // overlapping periods never overlap
  });

  it("every mark is a button with its kind in words, date and coin, at least 24 px", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    expect(mark("l-pepe").tagName).toBe("BUTTON");
    expect(mark("l-pepe")).toHaveAccessibleName("listing, 2026-12-05 10:00 UTC, PEPE, observed");
    for (const b of screen.getAllByTestId(/^pt-tl-(mark|cluster)-/)) {
      expect(parseFloat(b.style.width)).toBeGreaterThanOrEqual(24);
      expect(parseFloat(b.style.height)).toBeGreaterThanOrEqual(24);
    }
  });

  it("groups close marks into a cluster badge that opens the inspector with its members (T1b-8)", async () => {
    mount();
    const badge = await screen.findByTestId("pt-tl-cluster-c1");
    expect(badge).toHaveTextContent("3");
    expect(badge.dataset.ids).toBe("c1 c2 c3");
    fireEvent.click(badge);
    const drawer = screen.getByTestId("pt-tl-inspector");
    expect(within(drawer).getAllByRole("button", { name: /^listing/ }).length).toBe(3);
    fireEvent.click(within(drawer).getByRole("button", { name: /2026-12-07 02:00/ }));
    expect(await within(screen.getByTestId("pt-tl-inspector")).findByTestId("pt-tl-inspector-title")).toHaveTextContent("Notice c2");
  });

  it("inspector shows source text, link and provenance; Escape closes it and returns focus to the mark (T1b-8)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const m = mark("l-pepe");
    m.focus();
    fireEvent.click(m);
    const drawer = screen.getByTestId("pt-tl-inspector");
    const title = await within(drawer).findByTestId("pt-tl-inspector-title");
    expect(title).toHaveTextContent("New Listing: PEPEUSDT perpetual");
    expect(title).toHaveAttribute("data-source-text");
    expect(within(drawer).getByTestId("pt-tl-inspector-link")).toHaveAttribute("href", "https://b.example/l-pepe");
    expect(within(drawer).getByTestId("pt-tl-inspector-prov")).toHaveTextContent("bybit-announcements");
    expect(within(drawer).getByTestId("pt-tl-inspector-prov")).toHaveTextContent("2026-12-05 11:00 UTC");
    fireEvent.keyDown(drawer, { key: "Escape" });
    expect(screen.queryByTestId("pt-tl-inspector")).toBeNull();
    expect(document.activeElement).toBe(mark("l-pepe"));
  });

  it("the inspector says the details are loading until they arrive, and names an id the index no longer holds", async () => {
    const v1 = timeline();
    const v2 = toV2(v1);
    let resolve: (() => void) | null = null;
    window.matchMedia = vi.fn().mockImplementation((q: string) => ({ matches: false, media: q, addEventListener: vi.fn(),
      removeEventListener: vi.fn() }));
    render(<TimelineSection fetchTimeline={() => Promise.resolve(v2)} fetchLedger={(_q, p) => Promise.resolve(ledgerAnswer(v2, p))}
                            fetchConditions={() => Promise.reject(new Error("x"))}
                            fetchEvents={(ids) => {
                              const answer = eventsAnswer(v1, ids.filter((id) => id !== "l-pepe"));
                              answer.missing_ids = ids.filter((id) => id === "l-pepe");
                              const { promise, resolve: done } = Promise.withResolvers<typeof answer>();
                              resolve = () => done(answer);
                              return promise;
                            }} />);
    await screen.findByTestId("pt-tl-lanes");
    fireEvent.click(mark("l-pepe"));
    expect(screen.getByTestId("pt-tl-inspector-loading")).toHaveTextContent("Loading the details…");
    await act(async () => { resolve?.(); });
    await waitFor(() => expect(screen.getByTestId("pt-tl-inspector-loading")).toHaveTextContent("no longer in the index"));
  });

  it("ledger lists page 1 of the date-sorted ids and syncs selection both ways (T1b-7)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await screen.findByTestId("pt-tl-ledger-row-l-pepe");
    const ledger = screen.getAllByTestId(/^pt-tl-ledger-row-/).map((r) => r.dataset.id);
    expect(ledger).toEqual(toV2(timeline()).stubs.id);
    expect(screen.getByTestId("pt-tl-ledger-page")).toHaveTextContent("page 1 of 1");
    const markIds = screen.getAllByTestId(/^pt-tl-(mark|cluster)-/).flatMap((b) => (b.dataset.ids ?? b.dataset.id ?? "").split(" "));
    expect([...markIds].sort()).toEqual([...ledger].sort());
    fireEvent.click(screen.getByTestId("pt-tl-ledger-row-d-aave"));
    expect(mark("d-aave")).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(mark("sui:e1"));
    expect(screen.getByTestId("pt-tl-ledger-row-sui:e1")).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("pt-tl-ledger-row-d-aave")).toHaveAttribute("aria-selected", "false");
    fireEvent.click(screen.getByTestId("pt-tl-ledger-row-c2"));
    expect(screen.getByTestId("pt-tl-cluster-c1")).toHaveAttribute("aria-pressed", "true");
  });

  it("the ledger moves between server pages and fetches each page's details (T1b-7)", async () => {
    mount({ pageSize: 4 });
    await screen.findByTestId("pt-tl-ledger-page");
    expect(screen.getByTestId("pt-tl-ledger-page")).toHaveTextContent("page 1 of 3");
    const ids = toV2(timeline()).stubs.id;
    expect(screen.getAllByTestId(/^pt-tl-ledger-row-/).map((r) => r.dataset.id)).toEqual(ids.slice(0, 4));
    fireEvent.click(screen.getByRole("button", { name: "Next page" }));
    await waitFor(() => expect(screen.getByTestId("pt-tl-ledger-page")).toHaveTextContent("page 2 of 3"));
    await waitFor(() => expect(screen.getAllByTestId(/^pt-tl-ledger-row-/).map((r) => r.dataset.id)).toEqual(ids.slice(4, 8)));
    expect(calls.ledger).toEqual([1, 2]);
    expect(screen.getByRole("button", { name: "Previous page" })).not.toBeDisabled();
  });

  it("presets, pan, zoom and Reset change the window with single clicks and write tl_from/tl_to", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    expect(windowText()).toBe("2026-10-25 to 2027-01-23");
    fireEvent.click(screen.getByRole("button", { name: "30D" }));
    expect(windowText()).toBe("2026-11-24 to 2026-12-24");
    expect(screen.getByRole("button", { name: "30D" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "Later" }));
    expect(windowText()).toBe("2026-12-01 to 2026-12-31");
    fireEvent.click(screen.getByRole("button", { name: "Earlier" }));
    expect(windowText()).toBe("2026-11-24 to 2026-12-24");
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
    expect(windowText()).toBe("2026-12-01 to 2026-12-16");
    fireEvent.click(screen.getByRole("button", { name: "Zoom out" }));
    expect(windowText()).toBe("2026-11-24 to 2026-12-24");
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    expect(windowText()).toBe("2026-09-10 to 2027-03-09");
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(windowText()).toBe("2026-10-25 to 2027-01-23");
    await waitFor(() => expect(lastUrl()).toContain("tl_from=2026-10-25"));
    expect(lastUrl()).toContain("tl_to=2027-01-23");
    expect(lastUrl()).toContain("long=PEPE");
  });

  it("brush click moves the window to the clicked time", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const mini = screen.getByTestId("pt-tl-minimap");
    fireEvent.click(mini, { clientX: 0 });
    expect(windowText()).toBe("2026-09-10 to 2026-12-09");
    fireEvent.keyDown(screen.getByTestId("pt-tl-minimap-window"), { key: "ArrowRight" });
    expect(windowText()).not.toBe("2026-09-10 to 2026-12-09");
  });

  it("reads tl_from, tl_to and tl_lanes from the URL; the request carries no lane kinds", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_from=2026-12-01&tl_to=2026-12-20&tl_lanes=headlines,supply";
    mount();
    await screen.findByTestId("pt-tl-lanes");
    expect(windowText()).toBe("2026-12-01 to 2026-12-20");
    expect(screen.queryByTestId("pt-tl-lane-governance")).toBeNull();
    expect(screen.queryByTestId("pt-tl-lane-conditions")).toBeNull();
    expect(Object.keys(calls.timeline[0])).not.toContain("kinds");
  });

  it.each([
    ["outside the data span", "tl_from=2031-01-01&tl_to=2031-02-01"],
    ["reversed", "tl_from=2026-12-20&tl_to=2026-12-01"],
    ["not a date", "tl_from=2026-12-01&tl_to=soon"],
  ])("a URL window %s falls back to the default window", async (_, q) => {
    nav.query = `long=PEPE&short=SHIB&${q}`;
    mount();
    await screen.findByTestId("pt-tl-lanes");
    expect(windowText()).toBe("2026-10-25 to 2027-01-23");
  });

  it("a lane toggle hides the lane at once, makes no request and keeps the URL in step (TT-15, DF-6)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await screen.findByTestId("pt-tl-ledger-row-l-pepe");
    await new Promise((r) => setTimeout(r, 0));
    const before = requests();
    fireEvent.click(screen.getByRole("button", { name: "governance" }));
    expect(screen.queryByTestId("pt-tl-lane-governance")).toBeNull();
    expect(screen.queryByTestId("pt-tl-ledger-row-v1")).toBeNull();
    await waitFor(() => expect(lastUrl()).toContain("tl_lanes=conditions%2Cheadlines%2Csupply"));
    expect(requests()).toBe(before);
  });

  it("no request on a pan or zoom inside the loaded range or on hover; the conditions figures once (T1b-6, T1b-9)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await screen.findByTestId("pt-tl-ledger-row-l-pepe");
    await new Promise((r) => setTimeout(r, 0));
    expect(calls.timeline).toHaveLength(1);
    expect(calls.conditions).toEqual(["1d"]);
    const before = requests();
    fireEvent.click(screen.getByRole("button", { name: "Later" }));
    fireEvent.click(screen.getByRole("button", { name: "Earlier" }));
    fireEvent.pointerMove(screen.getByTestId("pt-tl-plot"), { clientX: 300 });
    await new Promise((r) => setTimeout(r, 0));
    expect(requests()).toBe(before);
    expect(calls.conditions).toEqual(["1d"]);
    expect(calls.timeline).toHaveLength(1);
  });

  it("names missing coverage as a dashed band with its phrase, never 0", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const shibGov = screen.getByTestId("pt-tl-row-governance:shiba-inu");
    const gap = within(shibGov).getByTestId("pt-tl-gap");
    expect(gap).toHaveTextContent("no governance source for this coin");
    expect(gap.dataset.tone).toBe("uncovered");
    expect(within(screen.getByTestId("pt-tl-row-supply:pepe")).getByTestId("pt-tl-gap"))
      .toHaveTextContent("no unlock schedule in the source");
    expect(within(screen.getByTestId("pt-tl-row-supply:shiba-inu")).getByTestId("pt-tl-row-note"))
      .toHaveTextContent("schedule has no events");
    expect(screen.getByTestId("pt-tl-lanes").textContent).not.toMatch(/(^|\s)0(\s|$)/);
  });

  it("draws a repeated phrase once per row; the other stretches keep it for assistive tech", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const gaps = within(screen.getByTestId("pt-tl-row-headlines:shiba-inu")).getAllByTestId("pt-tl-gap")
      .filter((g) => g.textContent === "not covered");
    expect(gaps).toHaveLength(2);
    expect(gaps.filter((g) => g.dataset.drawn === "true")).toHaveLength(1);
    expect(gaps.filter((g) => g.classList.contains("visually-hidden"))).toHaveLength(1);
  });

  it("the stage sits on the comparison plot ground, so Dusk turns it dark", async () => {
    mount();
    const lanes = await screen.findByTestId("pt-tl-lanes");
    expect(lanes.closest("[data-board-surface]")).toHaveAttribute("data-board-surface", "comparison");
  });

  it("the conditions lane shows Phase 08 numbers at their own time and names what it does not carry (T1b-6)", async () => {
    const ctx = conditionsFixture();
    mount({ ctx });
    const lane = await screen.findByTestId("pt-tl-lane-conditions");
    const readout = await within(lane).findByTestId("pt-tl-conditions-readout");
    expect(readout).toHaveTextContent("BTC vs 200-bar average (1d): +3.85%");
    expect(readout).toHaveTextContent("share above own average: 54.5%");
    expect(within(lane).getByTestId("pt-tl-gap")).toHaveTextContent("not covered: no history carried");
  });

  it("the conditions lane without its figures reads source unavailable", async () => {
    const v1 = timeline();
    v1.lanes[0] = { ...v1.lanes[0], state: "source-unavailable", reason: "source_unavailable" };
    mount({ v1 });
    const lane = await screen.findByTestId("pt-tl-lane-conditions");
    expect(within(lane).getByTestId("pt-tl-gap")).toHaveTextContent("source unavailable");
  });

  it("the conditions lane reads loading while its request runs, not source unavailable", async () => {
    mount({ conditionsImpl: () => new Promise<ConditionsResponse>(() => {}) });
    const lane = await screen.findByTestId("pt-tl-lane-conditions");
    expect(within(lane).getByTestId("pt-tl-gap")).toHaveTextContent(CONDITIONS_LOADING);
    expect(within(lane).getByTestId("pt-tl-gap")).not.toHaveTextContent("source unavailable");
  });

  it("a failed conditions request is retried once after 5 s and its figures then show", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      mount({ conditionsImpl: (n) => (n === 1 ? Promise.reject(new Error("timed out")) : Promise.resolve(conditionsFixture())) });
      const lane = await screen.findByTestId("pt-tl-lane-conditions");
      await act(async () => { await Promise.resolve(); });
      expect(calls.conditions).toEqual(["1d"]);
      expect(within(lane).queryByTestId("pt-tl-conditions-readout")).toBeNull();
      await act(async () => { vi.advanceTimersByTime(5_000); });
      expect(calls.conditions).toEqual(["1d", "1d"]);
      expect(await within(lane).findByTestId("pt-tl-conditions-readout")).toHaveTextContent("BTC vs 200-bar average (1d): +3.85%");
    } finally {
      vi.useRealTimers();
    }
  });

  it("two failed conditions requests name the failed request, never a source state", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      mount({ conditionsImpl: () => Promise.reject(new Error("timed out")) });
      const lane = await screen.findByTestId("pt-tl-lane-conditions");
      await act(async () => { await Promise.resolve(); });
      await act(async () => { vi.advanceTimersByTime(5_000); });
      await waitFor(() => expect(within(lane).getByTestId("pt-tl-gap")).toHaveTextContent(CONDITIONS_FAILED));
      expect(calls.conditions).toEqual(["1d", "1d"]);
      await act(async () => { vi.advanceTimersByTime(60_000); });
      expect(calls.conditions).toEqual(["1d", "1d"]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("roving tabindex: one mark in the tab order, arrows, Home and End move focus", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const marks = screen.getAllByTestId(/^pt-tl-(mark|cluster)-/);
    expect(marks.filter((m) => m.tabIndex === 0)).toHaveLength(1);
    const first = marks.find((m) => m.tabIndex === 0)!;
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(document.activeElement).not.toBe(first);
    expect((document.activeElement as HTMLElement).tabIndex).toBe(0);
    act(() => { fireEvent.keyDown(document.activeElement!, { key: "End" }); });
    const end = document.activeElement as HTMLElement;
    fireEvent.keyDown(end, { key: "ArrowRight" });
    expect(document.activeElement).toBe(end);
    act(() => { fireEvent.keyDown(end, { key: "Home" }); });
    expect((document.activeElement as HTMLElement).dataset.mark).toBe("");
  });

  it("the readout strip names the window when no pointer is over the lanes, and the selected event after a pick", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    expect(screen.getByTestId("pt-tl-readout-strip-summary")).toHaveTextContent("2026-10-25 to 2027-01-23");
    fireEvent.click(mark("l-pepe"));
    expect(screen.getByTestId("pt-tl-readout-strip-summary")).toHaveTextContent("listing, 2026-12-05 10:00 UTC, PEPE, observed");
  });

  it("prefers-reduced-motion switches transitions off", async () => {
    mount({ reduced: true });
    expect((await screen.findByTestId("pt-timeline")).dataset.motion).toBe("reduced");
  });

  it("has ChartStatus, the counts line, no CoinGecko attribution and no listed word outside source text", async () => {
    const { container } = mount();
    await screen.findByTestId("pt-tl-lanes");
    expect(screen.getByTestId("pt-timeline-status")).toBeInTheDocument();
    expect(screen.getByTestId("pt-tl-counts")).toHaveTextContent(
      "4 coins shown, 3 with a schedule but nothing in range, 2 with no schedule source, 1 hidden by the narrative filter, of 10");
    expect(screen.queryByText(/Powered by CoinGecko/)).toBeNull();
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("a failed request keeps a stated note, never an empty chart", async () => {
    render(<TimelineSection fetchTimeline={() => Promise.reject(new Error("API request failed"))}
                            fetchConditions={() => Promise.reject(new Error("x"))} />);
    expect(await screen.findByTestId("pt-tl-error")).toHaveTextContent("Timeline unavailable");
  });

  it("selecting from the ledger brings an event outside the window into view", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_from=2027-01-01&tl_to=2027-01-20";
    mount();
    await screen.findByTestId("pt-tl-lanes");
    fireEvent.click(await screen.findByTestId(`pt-tl-ledger-row-${LISTING.record.id}`));
    expect(mark(LISTING.record.id)).toHaveAttribute("aria-pressed", "true");
  });
});
