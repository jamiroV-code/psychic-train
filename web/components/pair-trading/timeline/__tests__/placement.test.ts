// Mark placement (frozen 9.4; TT-7, TT-8, TT-9 placement half), ported with the prototype's checks and cases.
import { describe, expect, it } from "vitest";
import {
  CAP, D, LEADER_MIN_PX, RADII, cluster, layoutRow, packIntervals, pavaBlocks, type RowLayout,
} from "@/components/pair-trading/timeline/placement";
import { gen, modeOf, rng } from "./prng";

/** The prototype's `check`: every point in exactly one target, no overlap, bounded span, radius at most 60, the
 *  leader flag exactly where the target moved more than 1 px. Plain comparisons (millions of targets); the first
 *  broken rule is returned by name. */
function check(xs: number[], out: RowLayout): { maxDisp: number; broken: string | null } {
  let next = 0;
  let maxDisp = 0;
  for (let t = 0; t < out.targets.length; t++) {
    const g = out.targets[t];
    if (g.first !== next || g.last < g.first) return { maxDisp, broken: "every point in exactly one target" };
    next = g.last + 1;
    if (xs[g.last] - xs[g.first] > g.radius + 1e-9) return { maxDisp, broken: "span within its radius" };
    if (g.radius > 60) return { maxDisp, broken: "radius at most 60 px" };
    if (Math.abs(g.x - (xs[g.first] + xs[g.last]) / 2) > 1e-9) return { maxDisp, broken: "centre at the span midpoint" };
    if (t > 0 && g.y - out.targets[t - 1].y < D - 1e-6) return { maxDisp, broken: "targets at least 30 px apart" };
    if (g.displaced !== Math.abs(g.y - g.x) > LEADER_MIN_PX) return { maxDisp, broken: "leader flag" };
    maxDisp = Math.max(maxDisp, Math.abs(g.y - g.x));
  }
  return { maxDisp, broken: next === xs.length ? null : "every point in exactly one target" };
}

describe("placement (TT-7, TT-8)", () => {
  it("PAVA gives the isotonic least-squares fit", () => {
    const { z, count } = pavaBlocks([1, 3, 2, 2, 5, 0]);
    expect(Array.from(z)).toEqual([1, 7 / 3, 7 / 3, 7 / 3, 2.5, 2.5]);
    expect(count).toBe(3);
  });

  it("10,000 random rows over a 3W domain: no overlap, one target per point, displacement within the cap", () => {
    const r = rng(7);
    const rounds = new Map<number, number>();
    const modes = { uniform: 0, bursty: 0, chain: 0 };
    let points = 0;
    let maxDisp = 0;
    let offscreen = 0;
    for (let row = 0; row < 10_000; row++) {
      const W = r.pick([320, 640, 960, 1400]);
      const perW = r.pick([1, 2, 5, 20, 80, 220, 600]);
      const mode = modeOf(r);
      modes[mode]++;
      const xs = gen(r, W, -W, 2 * W, perW, mode);
      points += xs.length;
      const out = layoutRow(xs);
      const c = check(xs, out);
      if (c.broken) expect.fail(`row ${row} (${mode}, W ${W}): ${c.broken}`);
      maxDisp = Math.max(maxDisp, c.maxDisp);
      rounds.set(out.rounds, (rounds.get(out.rounds) ?? 0) + 1);
      offscreen += out.targets.filter((t) => t.y < 0 || t.y > W).length;
    }
    expect(maxDisp).toBeLessThanOrEqual(CAP + 1e-6);
    expect(Math.max(...rounds.keys())).toBeLessThanOrEqual(12);
    expect(offscreen).toBeGreaterThan(0);                        // no viewport bounds: off-screen targets stay off-screen
    expect(modes.uniform && modes.bursty && modes.chain).toBeTruthy();
    expect(points).toBeGreaterThan(1_000_000);
  });

  it("the research chain: 48 marks 20 px apart give 24 targets of at most 2 with zero displacement", () => {
    const xs = Array.from({ length: 48 }, (_, i) => 10 + 20 * i);
    const out = layoutRow(xs);
    expect(out.targets).toHaveLength(24);
    expect(Math.max(...out.targets.map((t) => t.last - t.first + 1))).toBe(2);
    expect(Math.max(...out.targets.map((t) => Math.abs(t.y - t.x)))).toBe(0);
    expect(out.targets.some((t) => t.displaced)).toBe(false);
  });

  it("points at different levels merge: 1 px apart at levels 1 and 0 give one target", () => {
    expect(cluster([0, 1], [1, 0]).count).toBe(1);
  });

  it("a block that breaks the cap raises its levels and is clustered again at a larger radius", () => {
    // Thirteen points 27 px apart: at 26 px each is its own target, 3 px too close to the next, and spreading the
    // run moves its ends 18 px, past the cap; at 40 px they pair up 54 px apart.
    const xs = Array.from({ length: 13 }, (_, i) => 100 + 27 * i);
    const first = cluster(xs, new Uint8Array(xs.length));
    expect(first.count).toBeGreaterThan(3);
    const out = layoutRow(xs);
    expect(out.rounds).toBeGreaterThan(1);
    expect(Math.max(...out.targets.map((t) => t.radius))).toBeGreaterThan(RADII[0]);
    expect(check(xs, out).broken).toBeNull();
    expect(Math.max(...out.targets.map((t) => Math.abs(t.y - t.x)))).toBeLessThanOrEqual(CAP + 1e-9);
  });

  it("a lone point far outside the view keeps its own x (no viewport bounds)", () => {
    const out = layoutRow([-5_000, 400, 401, 9_000]);
    expect(out.targets[0].y).toBe(-5_000);
    expect(out.targets.at(-1)!.y).toBe(9_000);
  });

  it("the leader flag is set exactly for targets moved more than 1 px", () => {
    const out = layoutRow([0, 27, 55, 300]);
    for (const t of out.targets) expect(t.displaced).toBe(Math.abs(t.y - t.x) > 1);
    expect(out.targets.some((t) => t.displaced)).toBe(true);
    expect(out.targets.at(-1)!.displaced).toBe(false);
  });
});

describe("pan stability (TT-9, placement half)", () => {
  it("shifting every point by a constant shifts every target by it and keeps every membership", () => {
    const r = rng(23);
    for (let row = 0; row < 2_000; row++) {
      const W = r.pick([320, 640, 960, 1400]);
      const xs = gen(r, W, -W, 2 * W, r.pick([1, 5, 20, 80, 220]), modeOf(r));
      const shift = r.uniform(-W, W);
      const a = layoutRow(xs);
      const b = layoutRow(xs.map((x) => x + shift));
      expect(b.targets.length).toBe(a.targets.length);
      const moved = a.targets.findIndex((t, i) => b.targets[i].first !== t.first || b.targets[i].last !== t.last
        || Math.abs(b.targets[i].y - (t.y + shift)) > 1e-6);
      if (moved !== -1) expect.fail(`row ${row}: target ${moved} changed under a shift of ${shift} px`);
    }
  });
});

describe("span packing", () => {
  it("keeps a 4 px gap on a track and opens a track for an overlap", () => {
    const { track, tracks } = packIntervals([{ id: "a", x0: 0, x1: 100 }, { id: "b", x0: 102, x1: 200 },
                                             { id: "c", x0: 104, x1: 150 }, { id: "d", x0: 50, x1: 60 }]);
    expect(tracks).toBe(2);
    expect(track.d).not.toBe(track.a);       // overlaps a
    expect(track.b).not.toBe(track.a);       // 2 px after a's end: closer than the 4 px gap
    expect(track.c).toBe(track.a);           // exactly 4 px after a's end
  });
});
