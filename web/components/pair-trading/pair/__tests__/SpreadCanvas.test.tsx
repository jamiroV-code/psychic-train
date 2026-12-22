// UI-29 (UI spec 7.7): the Pair canvas's spread z, β and L1b values equal `/timeline/context` for the same parameters.
// The canvas asks the timetable's endpoint with the timetable's parameters and draws the served tiles with the
// timetable's own merge and geometry: no second computation in the web and no second Python path.
import { STRIP_NAME } from "@/components/pair-trading/timeline/TimelineCoMovementStrip";
import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { SPREAD_CHANNELS, SpreadCanvas, tierOf } from "@/components/pair-trading/pair/SpreadCanvas";
import { contextTiles, lastAt, mergeTiles, valueAt } from "@/components/pair-trading/timeline/context-tiles";
import { contextGeometry } from "@/components/pair-trading/timeline/TimelineContextLayer";
import { readSettings } from "@/components/pair-trading/timeline/TimelineSection";
import { DAY_MS } from "@/components/pair-trading/timeline/layout";
import type { ContextQuery } from "@/lib/types/pair-trading/timeline-context";
import { contextAnswer } from "@/components/pair-trading/timeline/__tests__/context-fixtures";

const NOW = Date.UTC(2026, 11, 9, 12);

function mount(url: string) {
  const s = readSettings(new URLSearchParams(url));
  const query = { tf: tierOf(null), anchor: s.anchor, long: "PEPE", short: "SHIB", z_l: s.zL, c_l: s.cL, hedge: s.hedge,
                  z_fit: s.zFit, asof: null };
  const calls: { q: ContextQuery; tile: string }[] = [];
  const fetchContext = vi.fn((q: ContextQuery, tile: string) => {
    calls.push({ q, tile });
    return Promise.resolve(contextAnswer(q, tile, NOW));
  });
  render(<SpreadCanvas query={query} now={NOW} fetchContext={fetchContext} />);
  return { calls, query };
}

describe("Spread z canvas (UI-29)", () => {
  it("asks /timeline/context with the timetable's parameters and tiles", async () => {
    const { calls } = mount("tl_z_l=90&tl_c_l=60&tl_hedge=ols&tl_z_fit=prior&tl_anchor=2026-12-01T00:00Z");
    await screen.findByTestId("pt-spread-readout");
    const want = contextTiles(NOW - 14 * DAY_MS, NOW, { from: NOW - 14 * DAY_MS, to: NOW }, "1h").map((t) => t.id);
    expect(calls.map((c) => c.tile)).toEqual(want);
    for (const { q } of calls) {
      expect(q).toEqual({ channels: SPREAD_CHANNELS, tf: "1h", anchor: "2026-12-01T00:00Z", long: "PEPE", short: "SHIB",
                          z_l: 90, c_l: 60, hedge: "ols", z_fit: "prior", asof: null });
    }
  });

  it("draws the served z with the timetable's geometry and reads the served z, β and strip at the last bar", async () => {
    const { calls } = mount("");
    await screen.findByTestId("pt-spread-readout");
    const merged = mergeTiles(calls.map((c) => contextAnswer(c.q, c.tile, NOW)));
    const z = merged.get("spread-standardized")!;
    const stage = screen.getByTestId("pt-spread-stage");
    const width = Number(stage.querySelector("svg")!.getAttribute("width"));
    const want = contextGeometry(z, { from: NOW - 14 * DAY_MS, to: NOW }, width, 220).paths.map((p) => p.d);
    await waitFor(() => expect([...screen.getByTestId("pt-spread-z").querySelectorAll("path")].map((p) => p.getAttribute("d"))).toEqual(want));
    const last = Math.max(...z.lines[0].t);
    expect(screen.getByTestId("pt-spread-readout-z").textContent).toBe(`z ${valueAt(z.lines[0], last, z.unit)!.text}`);
    const k = lastAt(z.lines[0].t, last);
    expect(screen.getByTestId("pt-spread-readout-beta").textContent).toBe(`β ${(z.extra.beta[k] as number).toFixed(3)}`);
    for (const key of ["corr", "vol-ratio", "hedge-ratio"] as const) {
      const ch = merged.get(key)!;
      expect(screen.getByTestId(`pt-spread-readout-${key}`).textContent).toBe(` · ${STRIP_NAME[key]} ${valueAt(ch.lines[0], last, ch.unit)!.text}`);
    }
    expect(stage).toHaveAttribute("data-board-surface", "comparison");
  });
});
