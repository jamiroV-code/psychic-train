// Placement at commit for 20,000 events in the query range (frozen 10.6: ≤ 8 ms, recorded, not a CI gate).
// Run: pnpm exec vitest bench --run components/pair-trading/timeline/__tests__/placement.bench.ts
import { bench, describe } from "vitest";
import { layoutRow } from "@/components/pair-trading/timeline/placement";
import { gen, modeOf, rng } from "./prng";

const r = rng(3);
const W = 1112;
const rows: number[][] = [];
for (let total = 0; total < 20_000;) {
  const xs = gen(r, W, -W, 2 * W, r.pick([5, 20, 80, 220]), modeOf(r)).slice(0, 20_000 - total);
  rows.push(xs);
  total += xs.length;
}

describe("placement, 20,000 events", () => {
  bench(`${rows.length} rows`, () => {
    for (const xs of rows) layoutRow(xs);
  });
});
