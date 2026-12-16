// TT-49: the Pair page's compact five-layer timetable for the legs, the Timeline's own `Timetable` in compact mode,
// filling the Q4 slot with its frozen props; TT-51: its link keeps legs, window and anchor, and it adds no attribution.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { PairTimetable } from "@/components/pair-trading/pair/PairTimetable";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { timelineV2 } from "@/components/pair-trading/timeline/__tests__/fixtures-v2";
import { contextAnswer } from "@/components/pair-trading/timeline/__tests__/context-fixtures";
import type { TimelineQuery } from "@/lib/types/pair-trading/timeline";
import type { ContextQuery } from "@/lib/types/pair-trading/timeline-context";

const nav = vi.hoisted(() => ({ query: "long=PEPE&short=SHIB&tf=4h" }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading/pair",
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

const RANGE = { start: "2026-11-10", end: "2026-12-09" };
const NOW = Date.UTC(2026, 11, 9, 12);

function mount(anchor: string | null = null) {
  const timeline: TimelineQuery[] = [];
  const context: { q: ContextQuery; tile: string }[] = [];
  const onAnchorChange = vi.fn();
  render(<PairTimetable long="PEPE" short="SHIB" range={RANGE} anchor={anchor} onAnchorChange={onAnchorChange} now={() => NOW}
                        fetchTimeline={(q) => { timeline.push(q); return Promise.resolve(timelineV2()); }}
                        fetchContext={(q, tile) => { context.push({ q, tile }); return Promise.resolve(contextAnswer(q, tile, NOW)); }} />);
  return { timeline, context, onAnchorChange };
}

beforeEach(() => {
  nav.query = "long=PEPE&short=SHIB&tf=4h";
});

describe("PairTimetable (TT-49)", () => {
  it("draws the five layers in compact mode for the legs over the slot's range", async () => {
    const { timeline, context } = mount();
    const box = await screen.findByTestId("pt-pair-timetable");
    const lanes = await within(box).findByTestId("pt-tl-lanes");
    expect(lanes).toHaveClass("pt-tl-lanes--compact");
    await waitFor(() => expect(within(box).getByTestId("pt-tl-l1")).toBeInTheDocument());
    expect(within(box).getByTestId("pt-tl-l1b")).toBeInTheDocument();
    for (const l of ["headlines", "governance", "supply"]) expect(within(box).getByTestId(`pt-tl-lane-${l}`)).toBeInTheDocument();
    expect(timeline).toEqual([{ start: RANGE.start, end: RANGE.end, long: "PEPE", short: "SHIB", scope: "legs", asof: null }]);
    // L1 is the pair ratio since the anchor at the Pair page's tf; the strip's default channel rides along.
    expect(new Set(context.map((c) => JSON.stringify([c.q.channels, c.q.tf, c.q.anchor])))).toEqual(
      new Set([JSON.stringify([["pair-ratio", "corr"], "4h", null])]));
    expect(new Set(context.map((c) => c.tile)).size).toBe(context.length);
    expect(forbiddenIn(box)).toEqual([]);
    expect(box.textContent).not.toMatch(/CoinGecko/);                            // the page carries the one attribution
  });

  it("an anchor prop rides on the context; Shift+A on a mark writes the mark's minute back through onAnchorChange", async () => {
    const { context, onAnchorChange } = mount("2026-11-20T00:00Z");
    await screen.findByTestId("pt-tl-l1");
    expect(context.every((c) => c.q.anchor === "2026-11-20T00:00Z")).toBe(true);
    const mark = screen.getByTestId("pt-tl-mark-l-pepe");
    mark.focus();
    fireEvent.keyDown(mark, { key: "A", shiftKey: true });
    expect(onAnchorChange).toHaveBeenCalledTimes(1);
    const at = onAnchorChange.mock.calls[0][0] as string;
    expect(at).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z$/);
    expect(Math.abs(Date.parse(at) - Date.parse("2026-12-05T10:00:00Z"))).toBeLessThan(86_400_000);   // the listing's time
  });

  it("Open on the Timeline keeps the legs, the window and the anchor (TT-51)", async () => {
    nav.query = "long=PEPE&short=SHIB&tf=4h&pt_ev=events";
    mount("2026-11-20T00:00Z");
    const href = (await screen.findByTestId("pt-pair-timetable-link")).getAttribute("href")!;
    const u = new URL(href, "http://x");
    expect(u.pathname).toBe("/pair-trading/timeline");
    expect(Object.fromEntries(["long", "short", "tl_from", "tl_to", "tl_anchor"].map((k) => [k, u.searchParams.get(k)]))).toEqual(
      { long: "PEPE", short: "SHIB", tl_from: RANGE.start, tl_to: RANGE.end, tl_anchor: "2026-11-20T00:00Z" });
  });
});
