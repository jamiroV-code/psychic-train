import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { CONTEXT_RETRY_MS, STATUS_MS, TimelineSection } from "@/components/pair-trading/timeline/TimelineSection";
import { AsofBanner, AsofControl, AsofProvider } from "@/components/pair-trading/shared/AsofControl";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { timeline, LISTING } from "./fixtures";
import { eventsAnswer, ledgerAnswer, timelineV2, toV2 } from "./fixtures-v2";
import { ANCHOR_ISO, contextAnswer } from "./context-fixtures";
import { DAY_MS, toMs } from "@/components/pair-trading/timeline/layout";
import type { LedgerPage, TimelineQuery, TimelineResponse, TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import type { LedgerOptions } from "@/lib/api/pair-trading/timeline";
import type { ContextQuery, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";

const nav = vi.hoisted(() => ({ query: "long=PEPE&short=SHIB", replace: (href: string) => { void href; } }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading/timeline",
  useRouter: () => ({ replace: (href: string) => nav.replace(href) }),
}));

interface Calls {
  timeline: TimelineQuery[];
  events: { ids: string[]; asof: string | null | undefined }[];
  ledger: { page: number; asof: string | null | undefined; q: TimelineQuery; opts?: LedgerOptions }[];
  context: { q: ContextQuery; tile: string }[];
}
let calls: Calls;
let replace: MockInstance<History["replaceState"]>;

function mount({ v1 = timeline(), data, reduced = false, pageSize = 100, contextImpl, shell = false, timelineImpl, ledgerImpl }: {
  v1?: TimelineResponse; data?: TimelineResponseV2; reduced?: boolean; pageSize?: number;
  contextImpl?: (q: ContextQuery, tile: string, call: number) => Promise<ContextSeriesResponse>;
  /** Mount with the section shell's "As known on" control and banner (PT-UI-2a D-P2-4). */
  shell?: boolean;
  /** The `/timeline` answer per query (default: `data`, or the v1 fixture as v2). */
  timelineImpl?: (q: TimelineQuery, base: TimelineResponseV2) => TimelineResponseV2;
  /** The `/timeline/ledger` answer per request (default: the stub order, `pageSize` a page). */
  ledgerImpl?: (q: TimelineQuery, page: number, opts: LedgerOptions | undefined, base: TimelineResponseV2) => LedgerPage;
} = {}) {
  const v2 = data ?? toV2(v1);
  calls = { timeline: [], events: [], ledger: [], context: [] };
  window.matchMedia = vi.fn().mockImplementation((q: string) => ({
    matches: reduced && q.includes("reduce"), media: q, addEventListener: vi.fn(), removeEventListener: vi.fn(),
    addListener: vi.fn(), removeListener: vi.fn(), onchange: null, dispatchEvent: vi.fn(),
  }));
  const section = () => (
    <TimelineSection
      fetchTimeline={(q) => { calls.timeline.push(q); return Promise.resolve(timelineImpl ? timelineImpl(q, v2) : v2); }}
      fetchEvents={(ids, _s, asof) => { calls.events.push({ ids: [...ids], asof }); return Promise.resolve(eventsAnswer(v1, ids)); }}
      fetchLedger={(q, page, _s, opts) => {
        calls.ledger.push({ page, asof: q.asof, q, opts });
        return Promise.resolve(ledgerImpl ? ledgerImpl(q, page, opts, v2) : ledgerAnswer(v2, page, pageSize));
      }}
      fetchContext={(q, tile) => {
        calls.context.push({ q, tile });
        return contextImpl ? contextImpl(q, tile, calls.context.length) : Promise.resolve(contextAnswer(q, tile));
      }}
    />
  );
  // A new element each time, so a rerender re-reads the mocked `useSearchParams` as the app router's context would.
  const tree = () => (shell ? <AsofProvider><AsofControl /><AsofBanner />{section()}</AsofProvider> : section());
  const r = render(tree());
  // The shell's `router.replace`: the URL changes and the page renders again without a remount, as in the app router.
  nav.replace = (href: string) => {
    nav.query = href.split("?")[1] ?? "";
    r.rerender(tree());
  };
  return r;
}

const windowText = () => screen.getByTestId("pt-tl-window").textContent;
const mark = (id: string) => screen.getByTestId(`pt-tl-mark-${id}`);
const lastUrl = () => String(replace.mock.calls.at(-1)?.[2]);
const requests = () => calls.timeline.length + calls.events.length + calls.ledger.length + calls.context.length;
const settle = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
// The ledger asks for its window 250 ms after the window changes (LEDGER_PAUSE_MS): a test that counts requests waits
// past it first, or a slow runner sees that request land inside the count.
const settleLedger = () => act(async () => { await new Promise((r) => setTimeout(r, 300)); });

beforeEach(() => {
  nav.query = "long=PEPE&short=SHIB";
  window.history.replaceState(null, "", "/pair-trading/timeline?long=PEPE&short=SHIB");
  replace = vi.spyOn(window.history, "replaceState");
});

afterEach(() => {
  replace.mockRestore();
});

describe("Timeline view", () => {
  it("draws L1, L1b and the three event lanes in order, legs pinned first in each, one sub-row per coin", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const lanes = screen.getAllByTestId(/^pt-tl-lane-(conditions|headlines|governance|supply)$/);
    expect(lanes.map((l) => l.dataset.lane)).toEqual(["headlines", "governance", "supply"]);
    expect(screen.getByTestId("pt-tl-l1")).toBeInTheDocument();
    expect(screen.getByTestId("pt-tl-l1b")).toBeInTheDocument();
    const head = within(screen.getByTestId("pt-tl-lane-headlines")).getAllByTestId(/^pt-tl-row-[a-z]+:/);
    expect(head.map((r) => r.dataset.label)).toEqual(["PEPE", "SHIB", "AAVE", "market-wide · Bybit announcements"]);
    expect(head.slice(0, 2).map((r) => r.dataset.pinned)).toEqual(["long", "short"]);
    const supply = within(screen.getByTestId("pt-tl-lane-supply")).getAllByTestId(/^pt-tl-row-[a-z]+:/);
    expect(supply.map((r) => r.dataset.label)).toEqual(["PEPE", "SHIB", "AAVE", "SUI"]);
    expect(calls.timeline[0]).toEqual({ long: "PEPE", short: "SHIB", narr: [], asof: null, scope: "all", news: "legs",
                                        span_h: 48 });
  });

  it("news for all coins: sent as news=all and kept in tl_news; news without legs says why (TT-41)", async () => {
    const first = mount();
    await screen.findByTestId("pt-tl-lanes");
    const toggle = screen.getByTestId("pt-tl-news-all");
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);
    await waitFor(() => expect(calls.timeline.at(-1)?.news).toBe("all"));
    await waitFor(() => expect(lastUrl()).toContain("tl_news=all"));
    expect(screen.getByTestId("pt-tl-news-all")).toHaveAttribute("aria-pressed", "true");
    first.unmount();
    nav.query = "";
    window.history.replaceState(null, "", "/pair-trading/timeline");
    mount({ data: timelineV2({ families: [{ family: "news", kinds: ["news"], state: "ok", drawn: "none",
                                            reason: "legs_not_chosen", sources: [] }] }) });
    expect(await screen.findByTestId("pt-tl-news-note")).toHaveTextContent("News is drawn for the chosen legs only");
  });

  it("scope: sent to the server with both legs, kept in tl_scope; without legs its options are disabled and say why (TT-37, TT-38)", async () => {
    const first = mount();
    await screen.findByTestId("pt-tl-lanes");
    fireEvent.click(screen.getByTestId("pt-tl-scope-legs"));
    await waitFor(() => expect(calls.timeline.at(-1)?.scope).toBe("legs"));
    expect(screen.getByTestId("pt-tl-scope-legs")).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(lastUrl()).toContain("tl_scope=legs"));
    first.unmount();
    replace.mockRestore();
    nav.query = "tl_scope=long";
    window.history.replaceState(null, "", "/pair-trading/timeline?tl_scope=long");
    replace = vi.spyOn(window.history, "replaceState");
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const legs = screen.getByTestId("pt-tl-scope-legs");
    expect(legs).toBeDisabled();
    expect(document.getElementById(legs.getAttribute("aria-describedby")!)).toHaveTextContent("choose both legs");
    expect(calls.timeline.at(-1)?.scope).toBe("all");               // no legs: the server gets All, never a 422
  });

  it("the polite status region names window, layer, scope and anchor changes once they settle (TT-36)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const region = screen.getByTestId("pt-tl-status");
    expect(region).toHaveAttribute("role", "status");
    expect(region).toHaveAttribute("aria-live", "polite");
    vi.useFakeTimers();
    try {
      fireEvent.click(screen.getByRole("button", { name: "30D" }));
      fireEvent.click(screen.getByTestId("pt-tl-layer-supply"));
      fireEvent.click(screen.getByTestId("pt-tl-scope-long"));
      act(() => { vi.advanceTimersByTime(STATUS_MS - 50); });
      expect(region.textContent).toBe("");                          // debounced
      act(() => { vi.advanceTimersByTime(100); });
      expect(region.textContent).toMatch(/^Window \d{4}-\d{2}-\d{2} to \d{4}-\d{2}-\d{2}\. Layers: [^.]+\. Scope: Long$/);
      expect(region.textContent).not.toContain("Supply");
    } finally {
      vi.useRealTimers();
    }
  });

  it("every tl_* filter round-trips through the URL; the filters-on marker resets them in one click (TT-39)", async () => {
    const q = "long=PEPE&short=SHIB&tl_lanes=l1,headlines&tl_scope=short&tl_ctx=leg-changes&tl_anchor=2026-12-01T00:00Z"
      + "&tl_l1b=corr,vol-ratio&tl_z_l=90&tl_c_l=60&tl_hedge=ols&tl_z_fit=prior";
    nav.query = q;
    window.history.replaceState(null, "", `/pair-trading/timeline?${q}`);
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await waitFor(() => expect(replace).toHaveBeenCalled());
    const written = new URL(lastUrl(), "http://x").searchParams;
    for (const [k, v] of new URLSearchParams(q)) expect(written.get(k), k).toBe(v);
    fireEvent.click(screen.getByTestId("pt-tl-filters-reset"));
    await waitFor(() => expect(screen.queryByTestId("pt-tl-filters-reset")).toBeNull());
    await waitFor(() => {
      const after = new URL(lastUrl(), "http://x").searchParams;
      expect([...after.keys()].filter((k) => k.startsWith("tl_") && k !== "tl_from" && k !== "tl_to")).toEqual([]);
    });
  });

  it("1Y asks once for the 731-day range and shows a year; the headlines and governance lanes hatch what is not kept (TT-72)", async () => {
    mount({
      data: toV2(timeline(), { headlines_retained_from: "2026-10-01T00:00:00Z" }),
      timelineImpl: (q, base) => (q.start && q.end
        ? { ...base, range: { start: q.start, end: q.end, default: false, max_days: 731 } } : base),
    });
    await screen.findByTestId("pt-tl-lanes");
    expect(screen.getByTestId("pt-tl-retention-note")).toHaveTextContent("headlines first seen more than 90 days ago are not kept");
    expect(screen.getByTestId("pt-tl-retention-headlines")).toBeInTheDocument();
    expect(screen.getByTestId("pt-tl-retention-governance")).toBeInTheDocument();
    expect(screen.queryByTestId("pt-tl-retention-supply")).toBeNull();
    fireEvent.click(within(screen.getByRole("group", { name: "Window presets" })).getByRole("button", { name: "All" }));
    expect(screen.getByTestId("pt-tl-retention-label-headlines")).toHaveTextContent("before 2026-10-01");
    const band = screen.getByTestId("pt-tl-retention-headlines");
    expect(Number(band.getAttribute("width"))).toBeGreaterThan(0);

    fireEvent.click(within(screen.getByRole("group", { name: "Window presets" })).getByRole("button", { name: "1Y" }));
    await waitFor(() => expect(calls.timeline.at(-1)?.start).toBeDefined());
    const q = calls.timeline.at(-1)!;
    expect((toMs(q.end!) - toMs(q.start!)) / DAY_MS).toBe(731);
    expect(q.end).toBe("2027-03-09");                                  // where the default range ends
    await waitFor(() => expect(windowText()).toBe("2026-03-09 to 2027-03-09"));
    expect(within(screen.getByRole("group", { name: "Window presets" })).getByRole("button", { name: "1Y" }))
      .toHaveAttribute("aria-pressed", "true");
    const wideCalls = calls.timeline.filter((t) => t.start).length;
    fireEvent.click(within(screen.getByRole("group", { name: "Window presets" })).getByRole("button", { name: "1Y" }));
    await settle();
    expect(calls.timeline.filter((t) => t.start).length).toBe(wideCalls);   // asked once
  });

  it("a URL window before the default range asks for the 731-day range and opens there", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_from=2026-01-01&tl_to=2026-02-01";
    mount({ timelineImpl: (q, base) => (q.start && q.end
      ? { ...base, range: { start: q.start, end: q.end, default: false, max_days: 731 } } : base) });
    await waitFor(() => expect(windowText()).toBe("2026-01-01 to 2026-02-01"));
    expect(calls.timeline.at(-1)?.start).toBe("2025-03-08");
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
                            fetchContext={(q, tile) => Promise.resolve(contextAnswer(q, tile))}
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

  it("the ledger follows the window's days by default, says N of M, and a toggle lists the whole range (TT-47)", async () => {
    const v2 = toV2(timeline());
    // The server's answer: the window's days hold the first three ids; the whole range all of them.
    mount({ ledgerImpl: (q, page) => {
      const ans = ledgerAnswer(v2, page);
      return q.start ? { ...ans, ids: v2.stubs.id.slice(0, 3), total: 3, in_window: 3 } : ans;
    } });
    await waitFor(() => expect(screen.getByTestId("pt-tl-ledger-count").textContent)
      .toBe(`3 of ${v2.stubs.id.length} in this window`));
    const last = calls.ledger.at(-1)!;
    const [from, to] = windowText()!.split(" to ").map((s) => s.slice(0, 10));
    // The visible window's UTC days: its end day is the last day it reaches into (a window ending at 00:00 excludes it).
    expect(last.q.start).toBe(from);
    expect([to, new Date(Date.parse(`${to}T00:00:00Z`) - DAY_MS).toISOString().slice(0, 10)]).toContain(last.q.end);
    expect(screen.getAllByTestId(/^pt-tl-ledger-row-/)).toHaveLength(3);
    fireEvent.click(screen.getByTestId("pt-tl-ledger-whole"));
    await waitFor(() => expect(screen.getByTestId("pt-tl-ledger-count").textContent)
      .toBe(`${v2.stubs.id.length} of ${v2.stubs.id.length} in the whole range`));
    expect(calls.ledger.at(-1)!.q.start).toBeUndefined();                         // the query range, as the stubs
  });

  it("sorting and facets are asked of the server; rows keep the served order (TT-73)", async () => {
    const v2 = toV2(timeline());
    mount({ ledgerImpl: (_q, page, opts) => {
      const ans = ledgerAnswer(v2, page);
      const ids = opts?.dir === "desc" ? [...v2.stubs.id].reverse() : v2.stubs.id;
      return { ...ans, ids, facet_counts: { kind: { listing: 2, unlock: 1 }, coin: { pepe: 2 } } };
    } });
    await screen.findByTestId("pt-tl-ledger-row-l-pepe");
    const rows = () => screen.getAllByTestId(/^pt-tl-ledger-row-/).map((r) => r.dataset.id);
    expect(screen.getByTestId("pt-tl-ledger-sort-date").closest("th")).toHaveAttribute("aria-sort", "ascending");
    fireEvent.click(screen.getByTestId("pt-tl-ledger-sort-coin"));
    const fp = { align_by: "effective_at", orient: "long_minus_short" };               // Slice 6 defaults, always sent
    await waitFor(() => expect(calls.ledger.at(-1)!.opts).toEqual({ sort: "coin", dir: "asc", facets: [], ...fp }));
    expect(rows()).toEqual(v2.stubs.id);                                          // as served, no client sort
    fireEvent.click(screen.getByTestId("pt-tl-ledger-sort-coin"));
    await waitFor(() => expect(calls.ledger.at(-1)!.opts).toEqual({ sort: "coin", dir: "desc", facets: [], ...fp }));
    await waitFor(() => expect(rows()).toEqual([...v2.stubs.id].reverse()));
    expect(screen.getByTestId("pt-tl-ledger-sort-coin").closest("th")).toHaveAttribute("aria-sort", "descending");
    fireEvent.click(screen.getByTestId("pt-tl-ledger-facet-kind-listing"));
    await waitFor(() => expect(calls.ledger.at(-1)!.opts?.facets).toEqual(["kind:listing"]));
    expect(calls.ledger.at(-1)!.page).toBe(1);
    expect(screen.getByTestId("pt-tl-ledger-facets").textContent).toContain("listing (2)");
    expect(forbiddenIn(screen.getByTestId("pt-tl-ledger"))).toEqual([]);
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
    expect(calls.ledger.map((l) => l.page)).toEqual([1, 2]);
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
    fireEvent.click(within(screen.getByRole("group", { name: "Window presets" })).getByRole("button", { name: "All" }));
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
    await settle();
    await settleLedger();
    const before = requests();
    fireEvent.click(screen.getByRole("button", { name: "governance" }));
    expect(screen.queryByTestId("pt-tl-lane-governance")).toBeNull();
    expect(screen.queryByTestId("pt-tl-ledger-row-v1")).toBeNull();
    await waitFor(() => expect(lastUrl()).toContain("tl_lanes=l1%2Cl1b%2Cheadlines%2Csupply"));
    expect(requests()).toBe(before);
  });

  it("no request on a pan or zoom inside the loaded tiles or on hover (T1b-6, T1b-9, T2-7)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await screen.findByTestId("pt-tl-ledger-row-l-pepe");
    await settle();
    expect(calls.timeline).toHaveLength(1);
    const tiles = calls.context.map((c) => c.tile);
    expect(new Set(tiles).size).toBe(tiles.length);                 // each tile once
    await settleLedger();
    const before = requests();
    fireEvent.click(screen.getByRole("button", { name: "Later" }));
    fireEvent.click(screen.getByRole("button", { name: "Earlier" }));
    fireEvent.pointerMove(screen.getByTestId("pt-tl-plot"), { clientX: 300 });
    await settle();
    expect(requests()).toBe(before);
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

  it("context tiles are calendar tiles at the window's tier, each carrying the L1 series and the L1b channels (D2-3, D2-15)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await settle();
    expect(screen.getByTestId("pt-tl-tier")).toHaveTextContent("4h bars");          // 90 days: 4h (D2-13)
    expect(calls.context.length).toBeGreaterThan(0);
    for (const c of calls.context) {
      expect(c.tile).toMatch(/^\d{4}-\d{2}$/);
      expect(c.q).toMatchObject({ tf: "4h", channels: ["pair-ratio", "corr"], long: "PEPE", short: "SHIB", z_l: 60, c_l: 20, hedge: "unit",
                                  z_fit: "same", anchor: null, asof: null });
    }
  });

  it("an L1 or L1b toggle makes no request; a picker change asks for that channel's tiles once (T2-7)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await settle();
    await settleLedger();
    const before = requests();
    fireEvent.click(screen.getByTestId("pt-tl-layer-l1"));
    fireEvent.click(screen.getByTestId("pt-tl-layer-l1b"));
    expect(screen.queryByTestId("pt-tl-l1")).toBeNull();
    expect(screen.queryByTestId("pt-tl-l1b")).toBeNull();
    fireEvent.click(screen.getByTestId("pt-tl-layer-l1"));
    await settle();
    expect(requests()).toBe(before);
    const n = calls.context.length;
    fireEvent.change(screen.getByTestId("pt-tl-ctx-series"), { target: { value: "spread-standardized" } });
    await settle();
    const asked = calls.context.slice(n);
    expect(asked.length).toBeGreaterThan(0);
    expect(new Set(asked.map((c) => c.tile)).size).toBe(asked.length);
    expect(asked.every((c) => c.q.channels[0] === "spread-standardized")).toBe(true);
    await waitFor(() => expect(lastUrl()).toContain("tl_ctx=spread-standardized"));
    expect(calls.timeline).toHaveLength(1);
  });

  it("the 60-day correlation window asks new tiles, never the stubs, and survives in the URL (D2-8)", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_c_l=60";
    window.history.replaceState(null, "", `/pair-trading/timeline?${nav.query}`);
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await settle();
    expect(calls.context.length).toBeGreaterThan(0);
    expect(calls.context.every((c) => c.q.c_l === 60)).toBe(true);
    expect(screen.getByTestId("pt-tl-ctx-cl")).toHaveValue("60");
    const n = calls.context.length;
    fireEvent.change(screen.getByTestId("pt-tl-ctx-cl"), { target: { value: "20" } });
    await settle();
    const asked = calls.context.slice(n);
    expect(asked.length).toBeGreaterThan(0);
    expect(asked.every((c) => c.q.c_l === 20)).toBe(true);
    expect(calls.timeline).toHaveLength(1);
    await waitFor(() => expect(lastUrl()).not.toContain("tl_c_l"));
  });

  it("a tier change asks only for that tier's tiles, never the stubs (T2-7, D2-4)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await settle();
    const n = calls.context.length;
    fireEvent.click(screen.getByRole("button", { name: "30D" }));
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));            // 30 d -> 15 d -> about a week: 1h
    await settle();
    expect(screen.getByTestId("pt-tl-tier")).toHaveTextContent("1h bars");
    const asked = calls.context.slice(n).filter((c) => c.q.tf === "1h");
    expect(asked.length).toBeGreaterThan(0);
    expect(asked.every((c) => /^\d{4}-W\d{2}$/.test(c.tile))).toBe(true);
    expect(calls.timeline).toHaveLength(1);
  });

  it("tl_asof goes on every request, shows the shell banner and survives in the URL (T2-6, TT-26)", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_asof=2026-12-05T00:00:00Z";
    window.history.replaceState(null, "", `/pair-trading/timeline?${nav.query}`);
    mount({ shell: true });
    await screen.findByTestId("pt-tl-lanes");
    await screen.findByTestId("pt-tl-ledger-row-l-pepe");
    await settle();
    expect(screen.getByTestId("pt-asof-banner")).toHaveTextContent(
      /^As known on 2026-12-05 00:00 UTC\. Events and values first seen later are hidden\.$/);
    expect(screen.queryByTestId("pt-tl-asof-banner")).toBeNull();
    expect(calls.timeline.every((q) => q.asof === "2026-12-05T00:00:00Z")).toBe(true);
    expect(calls.ledger.every((l) => l.asof === "2026-12-05T00:00:00Z")).toBe(true);
    expect(calls.events.length).toBeGreaterThan(0);
    expect(calls.events.every((e) => e.asof === "2026-12-05T00:00:00Z")).toBe(true);
    expect(calls.context.every((c) => c.q.asof === "2026-12-05T00:00:00Z")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));           // the Timeline's own writer runs
    await waitFor(() => expect(lastUrl()).toContain("tl_from="));
    expect(lastUrl()).toContain("tl_asof=2026-12-05T00%3A00%3A00Z");             // and leaves tl_asof as it is
  });

  it("the banner adds the share sentence while the Timeline shows the share (D-P2-4)", async () => {
    nav.query = "tl_asof=2026-12-05T00:00:00Z&tl_ctx=share-above-average";
    window.history.replaceState(null, "", `/pair-trading/timeline?${nav.query}`);
    mount({ shell: true });
    await screen.findByTestId("pt-tl-lanes");
    expect(screen.getByTestId("pt-asof-banner")).toHaveTextContent(
      /^As known on 2026-12-05 00:00 UTC\. Events and values first seen later are hidden\. The share uses today's coin list\.$/);
  });

  it("live sends no asof; the shell control sets and clears tl_asof and the Timeline follows without a remount (P2a-3, R3)", async () => {
    mount({ shell: true });
    await screen.findByTestId("pt-tl-ledger-row-l-pepe");
    await settle();
    expect(screen.queryByTestId("pt-asof-banner")).toBeNull();
    expect(calls.timeline.every((q) => !q.asof)).toBe(true);
    expect(calls.events.every((e) => !e.asof)).toBe(true);
    expect(calls.context.every((c) => c.q.asof === null)).toBe(true);
    expect(screen.queryByTestId("pt-tl-ctx-asof")).toBeNull();                  // one control only: the shell's
    const lanes = screen.getByTestId("pt-tl-lanes");
    fireEvent.change(screen.getByTestId("pt-asof-input"), { target: { value: "2026-12-03T10:00" } });
    fireEvent.click(screen.getByTestId("pt-asof-set"));
    await waitFor(() => expect(calls.timeline.at(-1)?.asof).toBe("2026-12-03T10:00:00Z"));
    await waitFor(() => expect(calls.context.at(-1)?.q.asof).toBe("2026-12-03T10:00:00Z"));
    expect(screen.getByTestId("pt-tl-lanes")).toBe(lanes);                      // the same mounted view
    fireEvent.click(screen.getByTestId("pt-asof-live"));
    await waitFor(() => expect(calls.timeline.at(-1)?.asof).toBeNull());
    expect(nav.query).not.toContain("tl_asof");
  });

  it("Anchor L1 here in the inspector writes tl_anchor at the event's t0 (TT-18, D2-11)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    fireEvent.click(mark("l-pepe"));                                             // 2026-12-05 10:00 UTC
    fireEvent.click(await screen.findByTestId("pt-tl-inspector-anchor"));
    await waitFor(() => expect(lastUrl()).toContain("tl_anchor=2026-12-05T10%3A00Z"));
    await waitFor(() => expect(calls.context.at(-1)?.q.anchor).toBe("2026-12-05T10:00Z"));
  });

  it("the twin table lists the window's bar closes with each drawn value or its phrase and the anchor row (TT-29)", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_from=2026-11-28&tl_to=2026-12-04";
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await settle();
    const table = screen.getByTestId("pt-tl-ctx-table");
    expect(table.tagName).toBe("DETAILS");
    expect(table).not.toHaveAttribute("open");
    const rows = within(table).getAllByTestId("pt-tl-ctx-table-row");
    expect(rows.length).toBeGreaterThan(20);
    expect(rows.every((r) => Number(r.dataset.t) >= Date.parse("2026-11-28") && Number(r.dataset.t) <= Date.parse("2026-12-05"))).toBe(true);
    expect(table).toHaveTextContent("not collected 2026-12-01 20:00 UTC to 2026-12-02 04:00 UTC");
    expect(table).toHaveTextContent(`${ANCHOR_ISO.slice(0, 16).replace("T", " ")} UTC (anchor: opens of the bar starting here)`);
  });

  it("the overview draws the L1 sparkline over the loaded tiles with its gap hatched (TT-30)", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await settle();
    expect(screen.getByTestId("pt-tl-minimap-spark").getAttribute("d")).toMatch(/^M[\d.]+ [\d.]+L/);
    expect(screen.getAllByTestId("pt-tl-minimap-gap").length).toBeGreaterThan(0);
  });

  it("the share series states today's coin list in its legend; corr names window, tier and return type (T2-15)", async () => {
    nav.query = "long=PEPE&short=SHIB&tl_ctx=share-above-average";
    mount();
    await screen.findByTestId("pt-tl-lanes");
    await settle();
    expect(screen.getByTestId("pt-tl-l1-note")).toHaveTextContent("today's coin list");
    expect(screen.getByTestId("pt-tl-l1b-label-corr")).toHaveTextContent("20 d · 4h bars · simple returns");
  });

  it("a failed context tile is retried once after 5 s and loaded tiles stay (D2-10)", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const failed = new Set<string>();
      mount({ contextImpl: (q, tile) => {
        if (!failed.has(tile)) {
          failed.add(tile);
          return Promise.reject(new Error("timed out"));
        }
        return Promise.resolve(contextAnswer(q, tile));
      } });
      await screen.findByTestId("pt-tl-lanes");
      await act(async () => { await Promise.resolve(); });
      const first = calls.context.length;
      await act(async () => { vi.advanceTimersByTime(CONTEXT_RETRY_MS); });
      await waitFor(() => expect(calls.context.length).toBe(2 * first));
      await waitFor(() => expect(screen.getByTestId("pt-tl-minimap-spark")).toBeInTheDocument());
    } finally {
      vi.useRealTimers();
    }
  });

  it("roving tabindex: one mark in the tab order; ], Ctrl+End and Ctrl+Home move focus", async () => {
    mount();
    await screen.findByTestId("pt-tl-lanes");
    const marks = screen.getAllByTestId(/^pt-tl-(mark|cluster)-/);
    expect(marks.filter((m) => m.tabIndex === 0)).toHaveLength(1);
    const first = marks.find((m) => m.tabIndex === 0)!;
    first.focus();
    fireEvent.keyDown(first, { key: "]" });
    expect(document.activeElement).not.toBe(first);
    expect((document.activeElement as HTMLElement).tabIndex).toBe(0);
    act(() => { fireEvent.keyDown(document.activeElement!, { key: "End", ctrlKey: true }); });
    const end = document.activeElement as HTMLElement;
    fireEvent.keyDown(end, { key: "ArrowRight" });
    expect(document.activeElement).toBe(end);
    act(() => { fireEvent.keyDown(end, { key: "Home", ctrlKey: true }); });
    expect(document.activeElement).toBe(first);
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
                            fetchContext={() => Promise.reject(new Error("x"))} />);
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
