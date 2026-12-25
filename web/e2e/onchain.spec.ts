/**
 * End-to-end proof for /onchain Quant Workbench (AC-1..AC-14).
 *
 * Real browser, real Next.js page, real API client, real FastAPI
 * `/api/onchain/growth`, real DuckDB reads. Wired to `./offline-fixture` and
 * `readFixtureManifest()` inside `web/playwright.config.ts`.
 */
import { expect, humanHover, test } from "./test-base";
import type { Page, Response } from "@playwright/test";
import { readFixtureManifest } from "./fixture-config";

interface ChainFact {
  label: string;
  launch_date: string;
  pre_launch_points: number;
  state: string;
  has_transactions: boolean;
}

interface OnchainFacts {
  seed_today: string;
  default_start: string;
  start_2y: string;
  live_ids: string[];
  unavailable_ids: string[];
  chains: Record<string, ChainFact>;
  designed: { chain: string; events: { floor_date: string; ramp_date: string }[] };
  gap: { chain: string; gap_before_date: string };
  stale: { chain: string; days: number };
  limited: { chain: string; gate_met_on: string; history_days: number; rebase_date: string };
  cross_check: { chains: string[]; divergence_pct: number };
  no_tx_archive: { chain: string; reason: string };
  spike: { chain: string; peak_date: string; peak_value: number; peak_value_tx: number };
  attribution: string;
  attribution_url: string;
}

interface GrowthResponse {
  metric: string;
  grid_dates: string[];
  chains: {
    id: string;
    status: string;
    unavailable_reason: string | null;
    floor_ramp: { state: string; events: { floor_date: string; ramp_date: string }[] } | null;
  }[];
  comparison: { start_date: string; statistical_method?: string };
}

const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

const getFacts = () => readFixtureManifest<{ onchain: OnchainFacts }>().onchain;
const isGrowth = (r: Response) => r.url().includes("/api/onchain/growth");

async function openOnchain(page: Page): Promise<GrowthResponse> {
  const responsePromise = page.waitForResponse(isGrowth);
  await page.goto("/onchain");
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  await expect(page.getByTestId("onchain-dashboard")).toBeVisible();
  return (await response.json()) as GrowthResponse;
}

async function refetchVia(page: Page, testId: string): Promise<{ url: URL; body: GrowthResponse }> {
  const responsePromise = page.waitForResponse(isGrowth);
  await page.getByTestId(testId).click();
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  await expect(page.getByTestId("onchain-refetching")).toHaveCount(0);
  return { url: new URL(response.url()), body: (await response.json()) as GrowthResponse };
}

test("1. page loads from a real request with the method note in the collapsible drawer", async ({ page }) => {
  const facts = getFacts();
  const body = await openOnchain(page);
  await expect(page.getByTestId("onchain-dashboard")).toHaveAttribute("data-metric", "active_addresses");
  expect(body.grid_dates.at(-1)).toBe(facts.seed_today);

  const drawer = page.getByTestId("onchain-provenance-drawer");
  await expect(drawer).not.toHaveAttribute("open", "");
  await drawer.locator("summary").click();
  await expect(drawer).toHaveAttribute("open", "");

  const note = page.getByTestId("onchain-method-note");
  await expect(note).toContainText("28-day EMA");
  await expect(note).toContainText("180-day low");
  await expect(note).toContainText("25% above that floor held for 14 days");
  await expect(note).toContainText("194 days of history");
  await expect(page.getByTestId("onchain-error")).toHaveCount(0);
  await expect(page.getByTestId("onchain-empty")).toHaveCount(0);
});

test("2. six live panels with singular shared provenance and zero per-card source boilerplate", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  const cards = page.getByTestId("onchain-panels").locator("> section");
  await expect(cards).toHaveCount(facts.live_ids.length);
  for (const id of facts.live_ids) {
    const card = page.getByTestId(`onchain-panel-${id}`);
    await expect(card).toContainText(facts.chains[id].label);
    expect(await card.evaluate((el) => el.children.length)).toBe(4);
    await expect(page.getByTestId(`onchain-panel-${id}-source`)).toHaveCount(0);
  }
  const shared = page.getByTestId("onchain-shared-provenance");
  await expect(shared).toBeVisible();
  await expect(shared).toContainText("Source: growthepie");
  await expect(shared).toContainText("Method: unique addresses active per UTC day");
});

test("3. pre-launch shading is labelled on every seeded chain", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  for (const id of facts.live_ids) {
    expect(facts.chains[id].pre_launch_points).toBeGreaterThan(0);
    await expect(page.getByTestId(`onchain-panel-${id}-prelaunch`)).toContainText(
      `before launch (${facts.chains[id].launch_date}), not used in analytics`,
    );
  }
});

test("4. floor/ramp markers only on the designed chain, at the seeded dates", async ({ page }) => {
  const facts = getFacts();
  const body = await openOnchain(page);
  for (const c of body.chains.filter((x) => x.floor_ramp)) {
    const expected = c.id === facts.designed.chain ? facts.designed.events : [];
    expect(c.floor_ramp!.events, c.id).toEqual(expected);
    await expect(page.getByTestId(`onchain-chart-${c.id}`)).toHaveAttribute("data-marker-count", String(expected.length * 2));
  }
  expect(facts.designed.events).toEqual([{ floor_date: "2026-03-01", ramp_date: "2026-04-14" }]);
});

test("5. current-state label per chain matches the manifest", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  for (const id of facts.live_ids) {
    await expect(page.getByTestId(`onchain-panel-${id}-state`)).toHaveAttribute("data-state", facts.chains[id].state);
  }
  await expect(page.getByTestId("onchain-panel-polygon-state")).toContainText("Near floor");
  await expect(page.getByTestId(`onchain-panel-${facts.limited.chain}-state`)).toContainText("Not enough history");
});

test("6. Robinhood shows its limited-history note with the gate date", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  await expect(page.getByTestId(`onchain-panel-${facts.limited.chain}-limited-history`)).toContainText(
    `floor/ramp markers from ${facts.limited.gate_met_on}`,
  );
  for (const id of facts.live_ids.filter((x) => x !== facts.limited.chain)) {
    await expect(page.getByTestId(`onchain-panel-${id}-limited-history`)).toHaveCount(0);
  }
});

test("7. comparison view: log index by default, % above low and 180d Std-Dev (σ) force linear", async ({ page }) => {
  const facts = getFacts();
  const body = await openOnchain(page);
  expect(body.comparison.start_date).toBe(facts.default_start);
  expect(body.comparison.statistical_method).toBe("rolling-180d-z-ema28");
  const comparison = page.getByTestId("onchain-comparison");
  await expect(comparison).toHaveAttribute("data-mode", "index");
  await expect(comparison).toHaveAttribute("data-log-scale", "true");
  await expect(page.getByTestId("onchain-comparison-log-toggle")).toBeEnabled();
  await expect(page.getByTestId("onchain-comparison-method")).toContainText(`Range start: ${facts.default_start}`);
  for (const id of facts.live_ids) {
    await expect(page.getByTestId(`onchain-legend-${id}`)).toBeVisible();
  }

  await page.getByTestId("onchain-comparison-mode-pct").click();
  await expect(comparison).toHaveAttribute("data-mode", "pct");
  await expect(comparison).toHaveAttribute("data-log-scale", "false");
  await expect(page.getByTestId("onchain-comparison-log-toggle")).toBeDisabled();
  await expect(page.getByTestId(`onchain-legend-${facts.designed.chain}`)).toContainText("%");

  await page.getByTestId("onchain-comparison-mode-z").click();
  await expect(comparison).toHaveAttribute("data-mode", "z");
  await expect(comparison).toHaveAttribute("data-log-scale", "false");
  await expect(page.getByTestId("onchain-comparison-log-toggle")).toBeDisabled();
  await expect(page.getByTestId(`onchain-legend-${facts.designed.chain}`)).toContainText("σ");

  await page.getByTestId("onchain-comparison-mode-index").click();
  await expect(comparison).toHaveAttribute("data-log-scale", "true");
});

test("8. late-start tag only on the chain rebased after the range start", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  await expect(page.getByTestId(`onchain-rebased-late-${facts.limited.chain}`)).toHaveText(
    `late start (${facts.limited.rebase_date})`,
  );
  for (const id of facts.live_ids.filter((x) => x !== facts.limited.chain)) {
    await expect(page.getByTestId(`onchain-rebased-late-${id}`)).toHaveCount(0);
  }
});

test("9. range picker re-fetches with ?start= and moves the visible range", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  await expect(page.getByTestId("onchain-range-1y")).toHaveAttribute("aria-checked", "true");
  const { url, body } = await refetchVia(page, "onchain-range-2y");
  expect(url.searchParams.get("start")).toBe(facts.start_2y);
  expect(body.comparison.start_date).toBe(facts.start_2y);
  await expect(page.getByTestId("onchain-range-2y")).toHaveAttribute("aria-checked", "true");
  await expect(page.getByTestId("onchain-comparison-method")).toContainText(`Range start: ${facts.start_2y}`);
  const visible = JSON.parse((await page.getByTestId("onchain-comparison-chart").getAttribute("data-visible-range")) ?? "{}");
  expect(visible.fromDate).toBe(facts.start_2y);
  expect(visible.toDate).toBe(facts.seed_today);
});

test("10. metric switch re-fetches transactions, updates shared provenance, and shows L2BEAT cross-check", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  for (const id of facts.cross_check.chains) {
    await expect(page.getByTestId(`onchain-panel-${id}-crosscheck`)).toHaveCount(0);
  }
  const { url, body } = await refetchVia(page, "onchain-metric-transactions");
  expect(url.searchParams.get("metric")).toBe("transactions");
  expect(body.metric).toBe("transactions");
  await expect(page.getByTestId("onchain-dashboard")).toHaveAttribute("data-metric", "transactions");
  await expect(page.getByTestId("onchain-shared-provenance")).toContainText("Method: transactions per UTC day");
  for (const id of facts.cross_check.chains) {
    const note = page.getByTestId(`onchain-panel-${id}-crosscheck`);
    await expect(note).toContainText("Cross-check vs L2BEAT (display only)");
    await expect(note).toContainText(`${facts.cross_check.divergence_pct.toFixed(1)}`);
    await expect(note).toContainText(`on ${facts.seed_today}`);
  }
  const missing = facts.no_tx_archive.chain;
  await expect(page.getByTestId(`onchain-panel-${missing}`)).toHaveCount(0);
  await expect(page.getByTestId(`onchain-unavailable-${missing}`)).toHaveAttribute("data-reason", facts.no_tx_archive.reason);
  for (const id of facts.live_ids.filter((x) => x !== missing)) {
    await expect(page.getByTestId(`onchain-panel-${id}`)).toBeVisible();
  }
});

test("11. stale series: panel badge and page banner", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  const id = facts.stale.chain;
  await expect(page.getByTestId(`onchain-panel-${id}-stale`)).toContainText(`last updated ${facts.stale.days} days ago`);
  await expect(page.getByTestId("onchain-stale-banner")).toContainText(
    `${facts.chains[id].label} last updated ${facts.stale.days} days ago`,
  );
  for (const other of facts.live_ids.filter((x) => x !== id)) {
    await expect(page.getByTestId(`onchain-panel-${other}-stale`)).toHaveCount(0);
  }
});

test("12. unavailable chains render as labelled cards, never a zero", async ({ page }) => {
  const facts = getFacts();
  const body = await openOnchain(page);
  for (const id of facts.unavailable_ids) {
    expect(body.chains.find((c) => c.id === id)?.status).toBe("unavailable");
    const card = page.getByTestId(`onchain-unavailable-${id}`);
    await expect(card).toHaveAttribute("data-reason", "source-unavailable");
    await expect(page.getByTestId(`onchain-panel-${id}`)).toHaveCount(0);
    expect((await card.textContent()) ?? "").not.toMatch(/(^|[^\d])0([^\d]|$)/);
  }
});

test("13. attribution footer carries growthepie string verbatim on shared bar even when drawer is closed", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  await expect(page.getByTestId("onchain-provenance-drawer")).not.toHaveAttribute("open", "");
  await expect(page.getByTestId("onchain-attribution")).toBeVisible();
  await expect(page.getByTestId("onchain-attribution-text")).toHaveText(facts.attribution);
  await expect(page.getByTestId("onchain-attribution-text").locator("a")).toHaveAttribute("href", facts.attribution_url);
  await expect(page.getByTestId("onchain-attribution")).toHaveCount(1);
});

test("14. home page links to /onchain", async ({ page }) => {
  await page.goto("/");
  const responsePromise = page.waitForResponse(isGrowth);
  await page.getByTestId("home-link-onchain").click();
  await expect(page).toHaveURL(/\/onchain$/);
  expect((await responsePromise).status()).toBe(200);
  await expect(page.getByTestId("onchain-dashboard")).toBeVisible();
});

test("15. the seeded hole breaks the line on its panel", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);
  const chart = page.getByTestId(`onchain-chart-${facts.gap.chain}`);
  await expect(chart).toHaveAttribute("data-gap-dates", new RegExp(facts.gap.gap_before_date));
  for (const id of facts.live_ids.filter((x) => x !== facts.gap.chain)) {
    await expect(page.getByTestId(`onchain-chart-${id}`)).toHaveAttribute("data-gap-count", "0");
  }
});

test("16. AC-10: bidirectional linked crosshair and readouts between Comparison and all panels", async ({ page }) => {
  const facts = getFacts();
  const body = await openOnchain(page);
  const id = facts.designed.chain;
  const readout = page.getByTestId(`onchain-panel-${id}-readout`);
  const compReadout = page.getByTestId("onchain-comparison-readout");
  await expect(readout).toContainText(`on ${facts.seed_today}`);

  // Hover panel -> updates panel readout, comparison readout, and crosshairs
  const canvas = page.getByTestId(`onchain-chart-${id}`).locator("canvas").first();
  await canvas.scrollIntoViewIfNeeded();
  const box = await canvas.boundingBox();
  expect(box).not.toBeNull();
  await page.mouse.move(box!.x + box!.width * 0.6, box!.y + box!.height / 2);
  await page.mouse.move(box!.x + box!.width * 0.35, box!.y + box!.height / 2, { steps: 6 });

  await expect(readout).not.toContainText(`on ${facts.seed_today}`);
  await expect(compReadout).toHaveAttribute("data-hovering", "true");
  // The last mouse steps may still be rendering, so each attempt reads the source date again.
  await expect(async () => {
    const hoveredFromPanel = /on (\d{4}-\d{2}-\d{2})/.exec((await readout.textContent()) ?? "")?.[1];
    expect(body.grid_dates).toContain(hoveredFromPanel);
    expect(await compReadout.textContent()).toContain(hoveredFromPanel!);
  }).toPass({ timeout: 15_000 });
  await expect(page.getByTestId("onchain-comparison-crosshair")).toHaveCount(1);
  await expect(page.getByTestId("onchain-panel-base-crosshair")).toHaveCount(1);

  // Hover Comparison -> updates comparison readout and panel readouts to matching date
  const compChart = page.getByTestId("onchain-comparison-chart").locator("svg").first();
  await compChart.scrollIntoViewIfNeeded();
  const cbox = await compChart.boundingBox();
  expect(cbox).not.toBeNull();
  await page.mouse.move(cbox!.x + cbox!.width * 0.45, cbox!.y + cbox!.height / 2, { steps: 6 });
  await expect(compReadout).toHaveAttribute("data-hovering", "true");
  await expect(async () => {
    const hoveredFromComp = /(\d{4}-\d{2}-\d{2})/.exec((await compReadout.textContent()) ?? "")?.[1];
    expect(body.grid_dates).toContain(hoveredFromComp);
    expect(await page.getByTestId("onchain-panel-ethereum-readout").textContent()).toContain(`on ${hoveredFromComp}`);
    expect(await page.getByTestId("onchain-panel-base-readout").textContent()).toContain(`on ${hoveredFromComp}`);
  }).toPass({ timeout: 15_000 });
});

test("17. AC-1: desktop 2-column subgrid aligns plot tops per row, ~220px plots, and uniform toolbar heights", async ({ page }) => {
  const facts = getFacts();
  await page.setViewportSize({ width: 1280, height: 900 });
  await openOnchain(page);

  const btnHeights = await page
    .getByTestId("onchain-filters")
    .locator("button")
    .evaluateAll((els) => els.map((e) => e.getBoundingClientRect().height));
  expect(btnHeights.length).toBeGreaterThanOrEqual(7);
  expect(Math.max(...btnHeights) - Math.min(...btnHeights)).toBeLessThanOrEqual(2);

  const ids = facts.live_ids;
  const boxes = [];
  for (const id of ids) {
    const box = await page.getByTestId(`onchain-chart-${id}`).boundingBox();
    expect(box).not.toBeNull();
    expect(box!.height).toBeGreaterThanOrEqual(200);
    expect(box!.height).toBeLessThanOrEqual(245);
    boxes.push(box!);
  }
  for (let row = 0; row < boxes.length; row += 2) {
    if (row + 1 < boxes.length) {
      expect(Math.abs(boxes[row].y - boxes[row + 1].y)).toBeLessThanOrEqual(2);
      expect(boxes[row + 1].x).toBeGreaterThan(boxes[row].x + boxes[row].width * 0.5);
    }
  }
});

test("18. AC-2: cohort filter, chain toggles, Solo isolation, y-axis rescale, and empty state", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);

  const comp = page.getByTestId("onchain-comparison-chart");
  await expect(comp.locator("g[data-series-key]")).toHaveCount(facts.live_ids.length);

  await page.getByTestId("onchain-cohort-core").click();
  await expect(page.getByTestId("onchain-legend-robinhood")).toHaveCount(0);
  await expect(comp.locator("g[data-series-key]")).toHaveCount(facts.live_ids.length - 1);

  await page.getByTestId("onchain-cohort-late").click();
  await expect(page.getByTestId("onchain-legend-robinhood")).toBeVisible();
  await expect(comp.locator("g[data-series-key]")).toHaveCount(1);

  await page.getByTestId("onchain-cohort-all").click();
  await expect(comp.locator("g[data-series-key]")).toHaveCount(facts.live_ids.length);

  const ticksAll = await comp.locator("svg text").allTextContents();
  await page.getByTestId("onchain-solo-ethereum").click();
  await expect(page.getByTestId("onchain-solo-ethereum")).toHaveAttribute("aria-pressed", "true");
  await expect(comp.locator("g[data-series-key]")).toHaveCount(1);
  const ticksSolo = await comp.locator("svg text").allTextContents();
  expect(ticksSolo).not.toEqual(ticksAll);

  // Un-solo, then toggle all chains off -> clean empty selection message
  await page.getByTestId("onchain-solo-ethereum").click();
  for (const id of facts.live_ids) {
    await page.getByTestId(`onchain-toggle-${id}`).click();
  }
  await expect(comp).toContainText("No active series in the current selection.");
});

test("19. AC-3 & AC-4: sparse non-overlapping log ticks, right-rail labels, and hover spotlight", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await openOnchain(page);

  const comp = page.getByTestId("onchain-comparison-chart");
  // Check right-rail buttons exist and do not overlap vertically
  const railBoxes = await comp.locator("foreignObject[data-chart-rail] button").evaluateAll((els) =>
    els
      .map((e) => {
        const r = e.getBoundingClientRect();
        return { key: e.getAttribute("data-series-key"), y: r.y, bottom: r.bottom };
      })
      .sort((a, b) => a.y - b.y),
  );
  expect(railBoxes.length).toBeGreaterThanOrEqual(4);
  for (let i = 1; i < railBoxes.length; i++) {
    expect(railBoxes[i].y).toBeGreaterThanOrEqual(railBoxes[i - 1].bottom - 1);
  }

  // Check left-axis tick text boxes do not overlap vertically
  const leftTickBoxes = await comp.evaluate((root) => {
    const svg = root.querySelector("svg");
    if (!svg) return [];
    const svgLeft = svg.getBoundingClientRect().left;
    return Array.from(svg.querySelectorAll("text"))
      .map((t) => {
        const r = t.getBoundingClientRect();
        return { x: r.left - svgLeft, y: r.y, bottom: r.bottom, text: t.textContent ?? "" };
      })
      .filter((b) => b.x < 75 && b.text.trim().length > 0)
      .sort((a, b) => a.y - b.y);
  });
  expect(leftTickBoxes.length).toBeGreaterThanOrEqual(2);
  for (let i = 1; i < leftTickBoxes.length; i++) {
    expect(leftTickBoxes[i].y).toBeGreaterThanOrEqual(leftTickBoxes[i - 1].bottom - 1);
  }

  // Hover spotlight dims non-hovered lines
  await humanHover(page, page.getByTestId("onchain-toggle-ethereum"));
  const ethOpacity = await comp.locator('g[data-series-key="ethereum"]').evaluate((el) => Number(el.getAttribute("opacity")));
  const baseOpacity = await comp.locator('g[data-series-key="base"]').evaluate((el) => Number(el.getAttribute("opacity")));
  expect(ethOpacity).toBe(1);
  expect(baseOpacity).toBeLessThan(0.5);
});

test("20. AC-6, AC-7, AC-9: trend-first EMA default, Raw & Log/Linear toggles, ceiling spike markers & Peak chip", async ({ page }) => {
  const facts = getFacts();
  await openOnchain(page);

  // Raw defaults off
  const ethCard = page.getByTestId("onchain-panel-ethereum");
  await expect(ethCard).toHaveAttribute("data-show-raw", "false");
  await expect(ethCard).toHaveAttribute("data-scale", "linear");
  await expect(page.getByTestId("onchain-panel-ethereum-raw-toggle")).toHaveAttribute("aria-pressed", "false");

  await page.getByTestId("onchain-panel-ethereum-raw-toggle").click();
  await expect(ethCard).toHaveAttribute("data-show-raw", "true");
  await page.getByTestId("onchain-panel-ethereum-scale-log").click();
  await expect(ethCard).toHaveAttribute("data-scale", "log");
  await page.getByTestId("onchain-panel-ethereum-scale-linear").click();
  await expect(ethCard).toHaveAttribute("data-scale", "linear");

  // Seeded spike on base: marker visible even while Raw is hidden, plus true Peak chip
  const baseChart = page.getByTestId(`onchain-chart-${facts.spike.chain}`);
  await expect(page.getByTestId(`onchain-panel-${facts.spike.chain}`)).toHaveAttribute("data-show-raw", "false");
  const spikeMarker = baseChart.getByTestId("onchain-spike-marker");
  await expect(spikeMarker).toHaveCount(1);
  await expect(spikeMarker).toHaveAttribute("data-spike-date", facts.spike.peak_date);
  await expect(page.getByTestId(`onchain-panel-${facts.spike.chain}-peak`)).toContainText("1.5M");
  await expect(page.getByTestId(`onchain-panel-${facts.spike.chain}-peak`)).toContainText(facts.spike.peak_date);
});

test("21. AC-11: modifier-gated wheel zoom, independent scopes, drag-pan, and double-click reset", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await openOnchain(page);

  const compChart = page.getByTestId("onchain-comparison-chart");
  const ethChart = page.getByTestId("onchain-chart-ethereum");
  const initialCompRange = await compChart.getAttribute("data-visible-range");
  const initialEthRange = await ethChart.getAttribute("data-visible-range");

  // 1. Plain wheel scrolls page without changing comparison range
  const box = await compChart.boundingBox();
  expect(box).not.toBeNull();
  await page.mouse.move(box!.x + box!.width * 0.5, box!.y + box!.height * 0.5);
  await page.mouse.wheel(0, 240);
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(0);
  expect(await compChart.getAttribute("data-visible-range")).toBe(initialCompRange);

  // Bring comparison chart cleanly into viewport, then Ctrl+wheel zooms ONLY comparison
  await compChart.scrollIntoViewIfNeeded();
  const cbox = await compChart.boundingBox();
  expect(cbox).not.toBeNull();
  await page.mouse.move(cbox!.x + cbox!.width * 0.5, cbox!.y + cbox!.height * 0.5);
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -350);
  await page.keyboard.up("Control");

  const zoomedCompRange = await compChart.getAttribute("data-visible-range");
  expect(zoomedCompRange).not.toBe(initialCompRange);
  expect(await ethChart.getAttribute("data-visible-range")).toBe(initialEthRange);

  // Drag-pan shifts comparison range, dblclick resets it
  const zParsed = JSON.parse(zoomedCompRange!);
  await page.mouse.move(cbox!.x + cbox!.width * 0.4, cbox!.y + cbox!.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(cbox!.x + cbox!.width * 0.65, cbox!.y + cbox!.height * 0.5, { steps: 6 });
  await page.mouse.up();
  const pannedParsed = JSON.parse((await compChart.getAttribute("data-visible-range")) ?? "{}");
  expect(pannedParsed.fromDate).not.toBe(zParsed.fromDate);

  await page.mouse.dblclick(cbox!.x + cbox!.width * 0.5, cbox!.y + cbox!.height * 0.5);
  const resetParsed = JSON.parse((await compChart.getAttribute("data-visible-range")) ?? "{}");
  expect(resetParsed.toDate).toBe(JSON.parse(initialCompRange!).toDate);

  // Ctrl+wheel on ethereum panel zooms all chain panels without changing comparison
  const compAfterReset = await compChart.getAttribute("data-visible-range");
  await ethChart.scrollIntoViewIfNeeded();
  const ebox = await ethChart.boundingBox();
  expect(ebox).not.toBeNull();
  await page.mouse.move(ebox!.x + ebox!.width * 0.5, ebox!.y + ebox!.height * 0.5);
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -350);
  await page.keyboard.up("Control");

  expect(await ethChart.getAttribute("data-visible-range")).not.toBe(initialEthRange);
  expect(await page.getByTestId("onchain-chart-base").getAttribute("data-visible-range")).toBe(
    await ethChart.getAttribute("data-visible-range"),
  );
  expect(await compChart.getAttribute("data-visible-range")).toBe(compAfterReset);
});

test("22. AC-13: visible /onchain text contains zero FORBIDDEN_WORDS", async ({ page }) => {
  await openOnchain(page);
  await page.getByTestId("onchain-provenance-drawer").locator("summary").click();
  const mainText = await page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
  for (const word of FORBIDDEN_WORDS) {
    expect(mainText, `forbidden word "${word}" found on /onchain`).not.toContain(word);
  }
});
