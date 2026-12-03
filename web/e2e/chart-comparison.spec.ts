import { expect, test } from "./offline-fixture";
import type { Page } from "@playwright/test";
import type { SimpleLinesProps, SimpleLinesHandle } from "../lib/island-loader";
import { readFileSync } from "node:fs";
import path from "node:path";
import { API_BASE_URL, E2E_CACHE_ROOT, E2E_EPOCH, fixtureAction, readFixtureManifest } from "./fixture-config";

const timeframes = ["15m", "1h", "4h", "1d", "1w"] as const;
declare global {
  interface Window {
    comparisonProof: { handle: SimpleLinesHandle; props: SimpleLinesProps };
  }
}

async function selectPalette(page: Page, palette: "paper" | "dusk") {
  const button = page.getByRole("group", { name: "Color palette", exact: true }).getByRole("button", { name: palette === "paper" ? "Paper" : "Dusk", exact: true });
  // Wait for ThemeToggle hydration (aria-pressed is undefined before client mount).
  await expect(button).toHaveAttribute("aria-pressed", /^(true|false)$/);
  await button.click();
  await expect(button).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("html")).toHaveAttribute("data-palette", palette);
  expect(await page.evaluate(() => localStorage.getItem("justowling.palette"))).toBe(palette);
  await page.evaluate(() => document.fonts.ready);
}

/** Mount the shipped core, not a parallel renderer or a mocked geometry helper. */
async function mountCore(page: Page, props: SimpleLinesProps) {
  await page.goto("/screener");
  await expect(page.getByTestId("coin-panel-BTC")).toBeVisible();
  await page.evaluate(async props => {
    const url = "/islands/spread-chart.js";
    // Browser-only Vite artifact: a static Node import cannot mount this bundle.
    const { mountSimpleLines } = await import(url);
    const host = document.createElement("section");
    host.id = "comparison-proof";
    host.style.cssText = "width:100%;max-width:900px";
    document.querySelector("main")!.prepend(host);
    const handle = mountSimpleLines(host, props);
    window.comparisonProof = { handle, props };
    await document.fonts.ready;
  }, props);
  return page.locator("#comparison-proof .simple-lines");
}
test.afterEach(() => {
  const attempts = readFileSync(path.join(E2E_CACHE_ROOT, "attempts.jsonl"), "utf8");
  expect(attempts.trim(), "offline provider boundary must remain untouched").toBe("");
  fixtureAction("baseline");
});

for (const route of ["/screener", "/equities"]) for (const theme of ["paper", "dusk"] as const) for (const width of [375, 768, 1568]) {
  test(`mounted axes, finite endpoints and measured rail: ${route} ${theme} ${width}`, async ({ page }, info) => {
    test.setTimeout(180000);
    fixtureAction("crowded30");
    const manifest = readFixtureManifest<{ scenarios: { crowded30: { coins: string[]; equities: string[]; references: string[] } } }>();
    await page.setViewportSize({ width, height: 1000 });
    await page.goto(route);
    await selectPalette(page, theme);
    const comparison = page.getByTestId("spaghetti-chart").locator('[data-chart-profile="comparison"]');
    for (const tf of timeframes) {
      await page.getByTestId(`timeframe-button-${tf}`).click();
      await expect(comparison.locator("[data-price-path]")).toHaveCount(route === "/screener" ? manifest.scenarios.crowded30.coins.length + manifest.scenarios.crowded30.references.length : manifest.scenarios.crowded30.equities.length);
      await page.evaluate(() => document.fonts.ready);
      const geometry = await comparison.evaluate(root => {
        const rootBox = root.getBoundingClientRect();
        const paths = Array.from(root.querySelectorAll<SVGPathElement>("[data-price-path]"));
        const tags = Array.from(root.querySelectorAll<HTMLButtonElement>("button[data-series-key]"));
        return {
          box: { width: rootBox.width, height: rootBox.height },
          paths: paths.map(p => ({ key: p.dataset.seriesKey, d: p.getAttribute("d"), fill: p.getAttribute("fill"), length: p.getTotalLength(), end: (() => { const q = p.getPointAtLength(p.getTotalLength()); return { x: q.x, y: q.y }; })() })),
          tags: tags.map(tag => { const b = tag.getBoundingClientRect(); return { key: tag.dataset.seriesKey, x: b.x - rootBox.x, y: b.y - rootBox.y, width: b.width, height: b.height, overflow: tag.scrollWidth > tag.clientWidth || tag.scrollHeight > tag.clientHeight }; }),
          connectors: Array.from(root.querySelectorAll<SVGPathElement>("[data-connector]")).map(p => ({ key: p.dataset.seriesKey, d: p.getAttribute("d"), start: (() => { const q = p.getPointAtLength(0); return { x: q.x, y: q.y }; })() })),
          ticks: Array.from(root.querySelectorAll("svg text")).map(t => t.textContent ?? "").filter(text => text.endsWith("%")),
        };
      });
      expect(geometry.box.width).toBeGreaterThan(200);
      expect(geometry.paths.length).toBe(geometry.tags.length);
      expect(geometry.connectors.length).toBe(geometry.tags.length);
      expect(geometry.ticks.length).toBeGreaterThanOrEqual(2);
      expect(new Set(geometry.ticks).size).toBe(geometry.ticks.length);
      for (const p of geometry.paths) {
        expect(p.fill).toBe("none");
        expect(p.d).not.toMatch(/NaN|Infinity/);
        expect(p.length).toBeGreaterThan(0);
        const connector = geometry.connectors.find(c => c.key === p.key)!;
        expect(connector.start.x).toBeCloseTo(p.end.x, 2);
        expect(connector.start.y).toBeCloseTo(p.end.y, 2);
      }
      const sorted = geometry.tags.sort((a, b) => a.y - b.y);
      for (let i = 0; i < sorted.length; i++) {
        const tag = sorted[i];
        expect(tag.overflow).toBe(false);
        expect(tag.x).toBeGreaterThan(0);
        expect(tag.x + tag.width).toBeLessThanOrEqual(geometry.box.width + 1);
        expect(tag.y).toBeGreaterThanOrEqual(0);
        expect(tag.y + tag.height).toBeLessThanOrEqual(geometry.box.height + 1);
        if (i) {
          const previous = sorted[i - 1];
          expect(tag.y, `${tag.key} overlaps ${previous.key}: current=${tag.y}, previous=${previous.y}+${previous.height}`).toBeGreaterThanOrEqual(previous.y + previous.height);
        }
      }
      await info.attach(`${theme}-${width}-${tf}`, { body: await comparison.screenshot(), contentType: "image/png" });
      const compact = page.getByTestId(`coin-panel-${route === "/screener" ? manifest.scenarios.crowded30.coins[0] : manifest.scenarios.crowded30.equities[0]}`).locator('[data-chart-profile="compact"]');
      const canvas = compact.locator("canvas").first();
      await expect(canvas).toBeVisible();
      expect(await canvas.evaluate(c => { if (!(c instanceof HTMLCanvasElement)) throw new Error("expected canvas"); const b = c.getBoundingClientRect(); return Math.abs(c.width / b.width - devicePixelRatio); })).toBeLessThan(.1);
      const plot = await compact.locator("clipPath rect").first().evaluate(r => ({ width: Number(r.getAttribute("width")), height: Number(r.getAttribute("height")) }));
      const box = (await compact.boundingBox())!;
      expect(plot.width / box.width).toBeGreaterThan(.6);
      expect(plot.height / box.height).toBeGreaterThan(.6);
      const clippedTicks = await compact.evaluate(root => {
        const box = root.getBoundingClientRect();
        return Array.from(root.querySelectorAll("svg text")).filter(t => {
          const b = t.getBoundingClientRect();
          return b.left < box.left - .5 || b.right > box.right + .5 || b.top < box.top - .5 || b.bottom > box.bottom + .5;
        }).map(t => t.textContent);
      });
      expect(clippedTicks).toEqual([]);
    }
  });
}

test("identity changes presentation only; keyboard and rail gestures cannot change the view", async ({ page }) => {
  await page.goto("/screener");
  const root = page.getByTestId("spaghetti-chart").locator('[data-chart-profile="comparison"]');
  const tag = root.getByRole("button", { name: /^Highlight / }).first();
  await expect(tag).toBeVisible();
  await root.scrollIntoViewIfNeeded();
  const before = await root.evaluate(r => ({ from: r.getAttribute("data-visible-from"), to: r.getAttribute("data-visible-to"), paths: Array.from(r.querySelectorAll("[data-price-path]")).map(p => p.getAttribute("d")) }));
  const nodes = await root.locator("[data-price-path]").elementHandles();
  const writes: string[] = [];
  page.on("request", request => { if (request.method() !== "GET" && request.url().includes("/api/")) writes.push(request.url()); });
  const hit = root.locator("[data-price-hit]").last();
  const point = await hit.evaluate(el => {
    const path = el as SVGPathElement;
    const p = path.getPointAtLength(path.getTotalLength() * .45).matrixTransform(path.getScreenCTM()!);
    return { x: p.x, y: p.y };
  });
  await page.mouse.move(point.x, point.y);
  await expect(root).toHaveAttribute("data-highlight", (await hit.getAttribute("data-series-key"))!);
  await page.mouse.move(0, 0);
  await expect(root).not.toHaveAttribute("data-highlight");
  const key = await tag.getAttribute("data-series-key");
  await tag.focus();
  await expect(root).toHaveAttribute("data-highlight", key!);
  const other = root.getByRole("button", { name: /^Highlight / }).nth(1);
  await other.hover();
  await expect(root).toHaveAttribute("data-highlight", (await other.getAttribute("data-series-key"))!);
  await page.mouse.move(0, 0);
  await expect(root).toHaveAttribute("data-highlight", key!);
  await tag.hover();
  await page.mouse.move(0, 0);
  await expect(root).toHaveAttribute("data-highlight", key!);
  await page.keyboard.press("Enter");
  await expect(tag).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("Space");
  await expect(root).toHaveAttribute("data-highlight", key!);
  await other.hover();
  await other.dispatchEvent("pointercancel", { pointerType: "mouse" });
  await expect(root).toHaveAttribute("data-highlight", key!);
  await page.keyboard.press("Escape");
  await expect(root).not.toHaveAttribute("data-highlight");
  await tag.hover();
  await expect(root).toHaveAttribute("data-highlight", key!);
  await tag.dblclick();
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -300);
  await page.keyboard.up("Control");
  const tagBox = (await tag.boundingBox())!;
  await page.mouse.move(tagBox.x + tagBox.width / 2, tagBox.y + tagBox.height / 2);
  await page.mouse.down();
  await page.mouse.move(tagBox.x - 30, tagBox.y + tagBox.height / 2, { steps: 5 });
  await page.mouse.up();
  const after = await root.evaluate(r => ({ from: r.getAttribute("data-visible-from"), to: r.getAttribute("data-visible-to"), paths: Array.from(r.querySelectorAll("[data-price-path]")).map(p => p.getAttribute("d")) }));
  expect(after).toEqual(before);
  for (const node of nodes) expect(await node.evaluate(el => el.isConnected)).toBe(true);
  expect(writes).toEqual([]);
  await page.mouse.move(0, 0);
  await tag.evaluate(el => (el as HTMLElement).blur());
  await expect(root).not.toHaveAttribute("data-highlight");
});

test("one mounted standard Narrative regression retains Canvas and independent navigation", async ({ page }) => {
  const mk = (base: number) => Array.from({ length: 10 }, (_, k) => ({ date: `2026-10-${String(k + 1).padStart(2, "0")}`, value: base + k * 2 + (k % 3) }));
  const src = (source: string, raw: number) => ({ source, raw, ratio: raw / 50, rank: 1, state: "ok" as const });
  await page.route("**/baskets/attention*", (route) =>
    route.fulfill({
      json: {
        window: 30,
        as_of: "2026-10-16",
        membership_as_of: "2026-10-10",
        baskets: [
          { id: "majors", name: "Majors", score: 72.4, change: 12.5, breadth: 0.8, coverage: "covers 2 of 2", series: mk(40), coins: [{ symbol: "BTC", score: 80.2, sources_used: 2, sources_total: 2, sources: [src("trends", 61), src("wiki", 42)] }], status: "ok", reason: "", universe_size: 2 },
          { id: "layer2", name: "Layer2", score: 48.1, change: -3.2, breadth: 0.5, coverage: "covers 1 of 1", series: mk(20), coins: [{ symbol: "THIN", score: 48.1, sources_used: 2, sources_total: 2, sources: [src("trends", 30), src("wiki", 22)] }], status: "ok", reason: "", universe_size: 2 },
        ],
      },
    }),
  );
  try {
    await page.goto("/narrative");
    await page.getByRole("button", { name: "Majors", exact: true }).last().click();
    const plot = page.locator(".simple-lines").first();
    await expect(plot.locator("canvas").first()).toBeVisible();
    await expect(plot.locator("[data-price-path]")).toHaveCount(0);
    await expect(plot.locator("[data-marker-kind=manual]")).toHaveCount(0);
    const box = (await plot.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.keyboard.down("Control");
    await page.mouse.wheel(0, -300);
    await page.keyboard.up("Control");
    await expect(plot).toHaveAttribute("data-zoomed", "true");
  } finally {
    await page.unroute("**/baskets/attention*");
  }
});

test("real global marker CRUD persists across pages, browsers and a fresh guarded process; CAS never replays", async ({ page, browser, request }) => {
  const initialResponse = await request.get(`${API_BASE_URL}/api/chart-markers`);
  expect(initialResponse.ok()).toBe(true);
  const initial = await initialResponse.json();
  await page.goto("/screener");
  await page.getByRole("button", { name: /^Time markers \(/ }).click();
  const dialog = page.getByRole("dialog", { name: "Time markers", exact: true });
  await dialog.getByLabel("Date and time", { exact: true }).fill("2026-11-26T12:15:00.123");
  await dialog.getByLabel("Time zone", { exact: true }).selectOption("UTC");
  const label = `proof-${initial.revision}`;
  await dialog.getByLabel("Label (optional, 128 characters)", { exact: true }).fill(label);
  const created = page.waitForResponse(r => r.url().endsWith("/api/chart-markers") && r.request().method() === "POST");
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  expect((await created).ok()).toBe(true);
  await expect(dialog.getByRole("button", { name: `Delete marker ${label}`, exact: true })).toBeVisible();
  const authority = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
  const marker = authority.markers.find((m: { label: string }) => m.label === label);
  expect(marker.timestamp).toBe("2026-11-26T12:15:00.123Z");
  expect(authority.revision).toBe(initial.revision + 1);
  expect(JSON.parse(fixtureAction("marker-authority"))).toEqual(authority);
  const stale = await request.delete(`${API_BASE_URL}/api/chart-markers/${marker.id}?revision=${initial.revision}`);
  expect(stale.status()).toBe(409);
  expect(await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).toEqual(authority);
  await dialog.getByRole("button", { name: "Close time markers" }).click();
  const projection = page.locator(`[data-marker-id="${marker.id}"]`).first();
  await expect(projection).toHaveAttribute("data-timestamp", marker.timestamp);
  await expect(projection).toHaveAttribute("data-marker-kind", "manual");
  const x = await projection.evaluate(line => {
    const root = line.closest("[data-visible-from]")!;
    const clip = root.querySelector("clipPath rect")!;
    const from = Date.parse(root.getAttribute("data-visible-from")!);
    const to = Date.parse(root.getAttribute("data-visible-to")!);
    return { actual: Number(line.getAttribute("x1")), expected: (Date.parse(line.getAttribute("data-timestamp")!) - from) / (to - from) * Number(clip.getAttribute("width")) };
  });
  expect(x.actual).toBeCloseTo(x.expected, 3);
  await page.getByTestId("open-drilldown-BTC").click();
  for (const chart of [
    page.getByTestId("btc-leg-chart-container"),
    page.getByTestId("coin-panel-BTC").getByTestId("mini-chart"),
    page.getByTestId("spaghetti-chart"),
    page.getByTestId("drilldown-view").getByTestId("mini-chart"),
    page.getByTestId("drilldown-rsi-chart"),
  ]) {
    const line = chart.locator(`[data-marker-id="${marker.id}"]`);
    await expect(line).toBeVisible();
    const position = await line.evaluate(el => {
      const root = el.closest("[data-visible-from]")!;
      const from = Date.parse(root.getAttribute("data-visible-from")!), to = Date.parse(root.getAttribute("data-visible-to")!);
      const width = Number(root.querySelector("clipPath rect")!.getAttribute("width"));
      return { x: Number(el.getAttribute("x1")), expected: (Date.parse(el.getAttribute("data-timestamp")!) - from) / (to - from) * width };
    });
    expect(position.x).toBeCloseTo(position.expected, 3);
  }
  const context = await browser.newContext();
  try {
    const other = await context.newPage();
    await other.clock.install({ time: new Date(E2E_EPOCH) });
    await other.goto("/equities");
    await other.getByRole("button", { name: /^Time markers \(/ }).click();
    const otherDialog = other.getByRole("dialog", { name: "Time markers", exact: true });
    await expect(otherDialog.getByRole("button", { name: `Delete marker ${label}`, exact: true })).toBeVisible();
    await other.reload();
    await other.getByRole("button", { name: /^Time markers \(/ }).click();
    await otherDialog.getByRole("button", { name: `Delete marker ${label}`, exact: true }).click();
    await expect(otherDialog.getByRole("button", { name: `Delete marker ${label}`, exact: true })).toHaveCount(0);
    const removed = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
    expect(removed.revision).toBe(authority.revision + 1);
    expect(removed.markers).toEqual(initial.markers);
    expect(JSON.parse(fixtureAction("marker-authority"))).toEqual(removed);
    await page.clock.runFor(60000);
    await expect(page.locator(`[data-marker-id="${marker.id}"]`)).toHaveCount(0);
  } finally { await context.close(); }
});

test("Brussels gaps reject without rounding; folds require explicit exact choice and preserve the draft", async ({ page, request }) => {
  await page.goto("/screener");
  await page.getByRole("button", { name: /^Time markers \(/ }).click();
  const dialog = page.getByRole("dialog", { name: "Time markers", exact: true });
  const before = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
  await dialog.getByLabel("Date and time", { exact: true }).fill("2026-03-29T02:30:00.123");
  await dialog.getByLabel("Label (optional, 128 characters)", { exact: true }).fill("fold-proof");
  const gap = page.waitForResponse(r => r.url().endsWith("/api/chart-markers") && r.request().method() === "POST");
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  expect((await gap).status()).toBe(422);
  await expect(dialog.getByLabel("Date and time", { exact: true })).toHaveValue("2026-03-29T02:30:00.123");
  expect(await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).toEqual(before);
  await dialog.getByLabel("Date and time", { exact: true }).fill("2026-10-25T02:30:00.123");
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  await expect(dialog.getByRole("radio")).toHaveCount(2);
  await expect(dialog.getByRole("button", { name: "Add marker", exact: true })).toBeDisabled();
  await dialog.getByRole("radio").nth(1).check();
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  await expect(dialog.getByText("2026-10-25T01:30:00.123Z", { exact: true })).toBeVisible();
  await dialog.getByRole("button", { name: "Delete marker fold-proof", exact: true }).click();
  await expect(dialog.getByRole("button", { name: "Delete marker fold-proof", exact: true })).toHaveCount(0);
});

test("authoritative source transition resolves entry once and explicit unsupported interval never silently falls back", async ({ page, request }) => {
  fixtureAction("primary");
  await page.goto("/equities");
  await expect(page.getByTestId("timeframe-button-4h")).toHaveAttribute("aria-pressed", "true");
  const primary = await (await request.get(`${API_BASE_URL}/api/equities/board`)).json();
  expect(primary.timeframe).toBe("4h");
  expect(primary.coins[0].chart.source).toBe("hyperliquid");
  fixtureAction("secondary");
  await page.reload();
  await expect(page.getByTestId("timeframe-button-1d")).toHaveAttribute("aria-pressed", "true");
  const fallback = await (await request.get(`${API_BASE_URL}/api/equities/board`)).json();
  expect(fallback.timeframe).toBe("1d");
  expect(fallback.available_timeframes).toEqual(["1d", "1w"]);
  const explicit = await (await request.get(`${API_BASE_URL}/api/equities/board?timeframe=4h`)).json();
  expect(explicit.timeframe).toBe("4h");
  expect(explicit.coins[0].chart.reason).toBe("unsupported-timeframe");
  fixtureAction("primary");
  await page.reload();
  await page.getByTestId("timeframe-button-15m").click();
  fixtureAction("secondary");
  await page.getByRole("button", { name: "Refresh board", exact: true }).click();
  await expect(page.getByTestId("coin-panel-NVDA").getByTestId("chart-unavailable")).toHaveAttribute("data-reason", "unsupported-timeframe");
  await page.getByTestId("coin-panel-NVDA").getByRole("button", { name: /1D/i }).click();
  await expect(page.getByTestId("timeframe-button-1d")).toHaveAttribute("aria-pressed", "true");
  fixtureAction("primary");
});

test("daily civil180, full history, pan and refresh use common absolute mini ranges; hidden-all retains time", async ({ page, request }) => {
  await page.goto("/screener");
  await page.getByTestId("timeframe-button-1d").click();
  const plots = page.getByTestId("mini-chart").locator('[data-chart-profile="compact"]');
  await expect(plots.first()).toHaveAttribute("data-visible-from", "2026-05-31T22:00:00Z");
  await expect(plots.first()).toHaveAttribute("data-visible-to", "2026-11-27T23:00:00Z");
  const initial = await plots.evaluateAll(els => els.map(el => [el.getAttribute("data-visible-from"), el.getAttribute("data-visible-to")]));
  for (const domain of initial) expect(domain).toEqual(initial[0]);
  const board = await (await request.get(`${API_BASE_URL}/api/screener/board?timeframe=1d`)).json();
  const times: number[] = board.coins.flatMap((coin: { chart: { price: { timestamp: string }[] } }) => coin.chart.price.map(p => Date.parse(p.timestamp)));
  await page.getByRole("button", { name: "Full history", exact: true }).click();
  await expect.poll(async () => Date.parse((await plots.first().getAttribute("data-visible-from"))!)).toBe(Math.min(...times));
  await expect.poll(async () => Date.parse((await plots.first().getAttribute("data-visible-to"))!)).toBe(Math.max(...times));
  const box = (await plots.first().boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -300);
  await page.keyboard.up("Control");
  await page.mouse.move(box.x + box.width * .5, box.y + box.height * .4);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * .6, box.y + box.height * .4, { steps: 5 });
  await page.mouse.up();
  const custom = await plots.evaluateAll(els => els.map(el => [el.getAttribute("data-visible-from"), el.getAttribute("data-visible-to")]));
  for (const domain of custom) expect(domain).toEqual(custom[0]);
  expect(custom).not.toEqual(initial);
  const refreshed = page.waitForResponse(r => r.url().includes("/api/screener/board?timeframe=1d"));
  await page.getByRole("button", { name: "Refresh board", exact: true }).click();
  await refreshed;
  expect(await plots.evaluateAll(els => els.map(el => [el.getAttribute("data-visible-from"), el.getAttribute("data-visible-to")]))).toEqual(custom);
  const comparison = page.getByTestId("spaghetti-chart").locator('[data-chart-profile="comparison"]');
  const before = await comparison.evaluate(r => [r.getAttribute("data-visible-from"), r.getAttribute("data-visible-to")]);
  const toggles = page.getByTestId("spaghetti-legend").locator('button[aria-pressed="true"]');
  while (await toggles.count()) await toggles.first().click();
  await expect(comparison.locator("[data-price-path]")).toHaveCount(0);
  await expect(comparison.getByRole("button", { name: /^Highlight / })).toHaveCount(0);
  expect(await comparison.evaluate(r => [r.getAttribute("data-visible-from"), r.getAttribute("data-visible-to")])).toEqual(before);
  await expect(comparison.locator("svg text").first()).toBeVisible();
  while (await page.getByTestId("spaghetti-legend").locator('button[aria-pressed="false"]').count()) await page.getByTestId("spaghetti-legend").locator('button[aria-pressed="false"]').first().click();
});

test("touch identity exits on outside touch/cancel and rail never captures a pan", async ({ browser }) => {
  const context = await browser.newContext({ hasTouch: true, viewport: { width: 375, height: 900 } });
  try {
    const page = await context.newPage();
    await page.clock.install({ time: new Date(E2E_EPOCH) });
    await page.goto("/screener");
    const root = page.getByTestId("spaghetti-chart").locator('[data-chart-profile="comparison"]');
    const tag = root.getByRole("button", { name: /^Highlight / }).first();
    await expect(tag).toBeVisible();
    const domain = await root.evaluate(r => [r.getAttribute("data-visible-from"), r.getAttribute("data-visible-to")]);
    await tag.tap();
    await expect(root).toHaveAttribute("data-highlight", (await tag.getAttribute("data-series-key"))!);
    await tag.tap();
    expect(await root.evaluate(r => [r.getAttribute("data-visible-from"), r.getAttribute("data-visible-to")])).toEqual(domain);
    await page.getByRole("heading", { level: 1 }).tap();
    await expect(root).not.toHaveAttribute("data-highlight");
    await tag.tap();
    // Cancel the touch owner independently from keyboard focus ownership.
    await tag.evaluate(el => (el as HTMLButtonElement).blur());
    await tag.dispatchEvent("pointercancel", { pointerType: "touch" });
    await expect(root).not.toHaveAttribute("data-highlight");
    expect(await root.evaluate(r => [r.getAttribute("data-visible-from"), r.getAttribute("data-visible-to")])).toEqual(domain);
  } finally { await context.close(); }
});

test("manual/session/BTC kinds retain separate identities at exact collocated instants, including empty y", async ({ page, request }) => {
  fixtureAction("primary");
  const board = await (await request.get(`${API_BASE_URL}/api/equities/board?timeframe=4h`)).json();
  expect(board.cash_sessions.XNYS.status).toBe("ok");
  const session = board.cash_sessions.XNYS.sessions.at(-1);
  expect(session.open).toBeTruthy();
  const initial = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
  const create = await request.post(`${API_BASE_URL}/api/chart-markers`, { data: { revision: initial.revision, wall_time: session.open.replace(/Z$/, ""), zone: "UTC", label: "session-collocation" } });
  expect(create.ok()).toBe(true);
  const authority = await create.json();
  const marker = authority.markers.find((m: { label: string }) => m.label === "session-collocation");
  try {
    await page.goto("/equities");
    const comparison = page.getByTestId("spaghetti-chart").locator('[data-chart-profile="comparison"]');
    const manual = comparison.locator(`[data-marker-id="${marker.id}"]`);
    const cash = comparison.locator(`[data-marker-kind="session-open"][data-timestamp="${session.open}"]`);
    await expect(manual).toBeVisible();
    await expect(cash).toBeVisible();
    expect(await manual.getAttribute("x1")).toBe(await cash.getAttribute("x1"));
    expect(await manual.getAttribute("data-marker-id")).not.toBe(await cash.getAttribute("data-marker-id"));
    const styles = await comparison.locator("[data-marker-kind]").evaluateAll(lines => lines.map(line => {
      const css = getComputedStyle(line);
      return { kind: line.getAttribute("data-marker-kind"), dash: css.strokeDasharray, opacity: Number(css.opacity), color: css.stroke };
    }));
    const manualStyle = styles.find(s => s.kind === "manual")!;
    const openStyle = styles.find(s => s.kind === "session-open")!;
    const closeStyle = styles.find(s => s.kind === "session-close")!;
    expect(manualStyle.dash).toBe("none");
    expect(openStyle.dash).not.toBe(closeStyle.dash);
    expect(openStyle.opacity).toBeLessThan(manualStyle.opacity);
    expect(closeStyle.opacity).toBeLessThan(manualStyle.opacity);
    expect(openStyle.color).not.toBe(manualStyle.color);
    const toggle = page.getByTestId("spaghetti-toggle-NVDA");
    await toggle.click();
    await expect(comparison.locator("[data-price-path]")).toHaveCount(0);
    await expect(manual).toBeVisible();
    await expect(cash).toBeVisible();
    await toggle.click();
    await page.getByTestId("timeframe-button-1d").click();
    await expect(comparison.locator('[data-marker-kind^="session-"]')).toHaveCount(0);
    const btc = await (await request.get(`${API_BASE_URL}/api/regime/btc-legs`)).json();
    expect(btc.boundaries.length).toBeGreaterThan(0);
    await page.goto("/screener");
    const btcPlot = page.getByTestId("btc-leg-chart-container").locator(".simple-lines");
    await expect(btcPlot.locator('[data-marker-kind="existing-BTC-boundary"]').first()).toBeVisible();
    const boundaries = await btcPlot.locator('[data-marker-kind="existing-BTC-boundary"]').evaluateAll(lines => lines.map(line => ({ id: line.getAttribute("data-marker-id"), time: line.getAttribute("data-timestamp") })));
    expect(new Set(boundaries.map(b => b.id)).size).toBe(boundaries.length);
    expect(boundaries.every(b => b.id?.startsWith("btc-boundary:") && btc.boundaries.some((source: { date: string }) => b.time?.startsWith(source.date)))).toBe(true);
  } finally {
    const current = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
    expect((await request.delete(`${API_BASE_URL}/api/chart-markers/${marker.id}?revision=${current.revision}`)).ok()).toBe(true);
    fixtureAction("primary");
  }
});

test("actual SVG crossing, early endpoint, singleton hit and empty-y annotation share clipped scales", async ({ page }) => {
  const day = 86400000;
  const from = Date.parse(E2E_EPOCH) - 10 * day, to = from + 5 * day;
  const point = (time: number, value: number, breakBefore = false) => ({ timestamp: new Date(time).toISOString(), value, breakBefore });
  const props: SimpleLinesProps = {
    profile: "comparison", axisKind: "percent", timeframe: "4h", height: 220, label: "Clipped real comparison",
    linkedRange: { from, to }, sharedDataExtent: { from: from - day, to: to + day },
    markers: [{ id: "gap-manual", kind: "manual", timestamp: new Date(from + 2 * day).toISOString(), label: "Exact gap" }],
    series: [
      { key: "cross", label: "Crossing without interior samples", color: "#2a78d6", points: [point(from - day, -3), point(to + day, 4)] },
      { key: "early", label: "Early endpoint", color: "#a33", points: [point(from + day, 1), point(from + 2 * day, 2)] },
      { key: "point", label: "A genuine singleton", color: "#397", points: [point(from + 3 * day, 0)] },
      { key: "outside", color: "#333", points: [point(to + day, 1)] },
      { key: "broken", color: "#333", points: [point(from - day, 0), point(to + day, 3, true)] },
    ],
  };
  const root = await mountCore(page, props);
  await expect(root.getByRole("button", { name: /^Highlight / })).toHaveCount(3);
  const clip = root.locator("clipPath rect");
  const plotWidth = Number(await clip.getAttribute("width"));
  expect(plotWidth).toBeGreaterThan(0);
  const crossing = await root.locator('[data-price-path][data-series-key="cross"]').evaluate(el => {
    const p = el as SVGPathElement;
    return { start: p.getPointAtLength(0).x, end: p.getPointAtLength(p.getTotalLength()).x };
  });
  expect(crossing.start).toBeCloseTo(0, 3);
  expect(crossing.end).toBeCloseTo(plotWidth, 3);
  const earlyX = await root.locator('[data-connector][data-series-key="early"]').evaluate(el => (el as SVGPathElement).getPointAtLength(0).x);
  expect(earlyX).toBeCloseTo(plotWidth * 2 / 5, 3);
  for (const key of ["outside", "broken"]) {
    await expect(root.locator(`[data-price-path][data-series-key="${key}"]`)).toHaveAttribute("d", "");
    await expect(root.locator(`button[data-series-key="${key}"]`)).toHaveCount(0);
  }
  const target = root.locator('circle[data-series-key="point"]');
  await expect(target).toHaveAttribute("r", "6");
  await target.hover();
  await expect(root).toHaveAttribute("data-highlight", "point");
  const hit = root.locator('[data-price-hit][data-series-key="cross"]');
  await expect(hit).toHaveAttribute("pointer-events", "stroke");
  await expect(hit).toHaveAttribute("fill", "none");
  const finite = await root.locator("[data-price-path],[data-connector]").evaluateAll(paths => paths.every(p => !/NaN|Infinity/.test(p.getAttribute("d") ?? "")));
  expect(finite).toBe(true);
  await page.evaluate(() => {
    const state = window.comparisonProof;
    state.props = { ...state.props, series: [] };
    if (!state.handle.update) throw new Error("Shipped live update handle missing");
    state.handle.update(state.props);
  });
  await expect(root.getByRole("button", { name: /^Highlight / })).toHaveCount(0);
  await expect(root).not.toHaveAttribute("data-highlight");
  const marker = root.locator('[data-marker-id="gap-manual"]');
  await expect(marker).toBeVisible();
  expect(Number(await marker.getAttribute("x1"))).toBeCloseTo(Number(await clip.getAttribute("width")) * 2 / 5, 3);
  await expect(root.locator("canvas")).toHaveCount(0);
  await expect(root.locator("svg text").first()).toBeVisible();
  await expect(root).toHaveAttribute("data-visible-from", new Date(from).toISOString().replace(".000Z", "Z"));
});

test("late real GET cannot roll back create/delete; conflict keeps a draft until explicit resubmission", async ({ page, request }) => {
  await page.goto("/screener");
  await page.getByRole("button", { name: /^Time markers \(/ }).click();
  const dialog = page.getByRole("dialog", { name: "Time markers", exact: true });
  await expect(dialog.getByRole("heading", { name: /^Saved markers/ })).toBeVisible();
  const initial = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
  let release: (() => void) | undefined;
  let captured = false;
  const held = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/api/chart-markers", async route => {
    if (route.request().method() !== "GET") return route.continue();
    const response = await route.fetch();
    captured = true;
    await held;
    await route.fulfill({ response });
  });
  await page.clock.runFor(60000);
  await expect.poll(() => captured).toBe(true);
  await dialog.getByLabel("Time zone", { exact: true }).selectOption("UTC");
  await dialog.getByLabel("Date and time", { exact: true }).fill("2026-11-27T16:15:00.123");
  await dialog.getByLabel("Label (optional, 128 characters)", { exact: true }).fill("monotonic-create");
  let posts = 0;
  page.on("request", r => { if (r.method() === "POST" && r.url().endsWith("/api/chart-markers")) posts++; });
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  await expect(dialog.getByRole("button", { name: "Delete marker monotonic-create", exact: true })).toBeVisible();
  release!();
  await page.unrouteAll({ behavior: "wait" });
  await expect(dialog.getByRole("button", { name: "Delete marker monotonic-create", exact: true })).toBeVisible();
  // Another browser/process mutates actual authority without changing market metadata.
  const latest = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
  const external = await request.post(`${API_BASE_URL}/api/chart-markers`, { data: { revision: latest.revision, wall_time: "2026-11-27T15:00:00", zone: "UTC", label: "external-CAS" } });
  expect(external.ok()).toBe(true);
  await dialog.getByLabel("Date and time", { exact: true }).fill("2026-11-27T16:20:00.456");
  await dialog.getByLabel("Label (optional, 128 characters)", { exact: true }).fill("retained-draft");
  const conflict = page.waitForResponse(r => r.request().method() === "POST" && r.url().endsWith("/api/chart-markers"));
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  expect((await conflict).status()).toBe(409);
  await expect(dialog.getByLabel("Date and time", { exact: true })).toHaveValue("2026-11-27T16:20:00.456");
  await expect(dialog.getByLabel("Label (optional, 128 characters)", { exact: true })).toHaveValue("retained-draft");
  await expect(dialog.getByRole("button", { name: "Delete marker external-CAS", exact: true })).toBeVisible();
  expect(posts).toBe(2);
  expect((await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).markers.some((m: { label: string }) => m.label === "retained-draft")).toBe(false);
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  await expect(dialog.getByRole("button", { name: "Delete marker retained-draft", exact: true })).toBeVisible();
  expect(posts).toBe(3);
  // Capture a real GET before a deletion, then deliver it after the DELETE reply.
  captured = false;
  const deletionGet = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/api/chart-markers", async route => {
    if (route.request().method() !== "GET") return route.continue();
    const response = await route.fetch();
    captured = true;
    await deletionGet;
    await route.fulfill({ response });
  });
  await page.clock.runFor(60000);
  await expect.poll(() => captured).toBe(true);
  await dialog.getByRole("button", { name: "Delete marker monotonic-create", exact: true }).click();
  await expect(dialog.getByRole("button", { name: "Delete marker monotonic-create", exact: true })).toHaveCount(0);
  release!();
  await page.unrouteAll({ behavior: "wait" });
  await expect(dialog.getByRole("button", { name: "Delete marker monotonic-create", exact: true })).toHaveCount(0);
  for (const label of ["external-CAS", "retained-draft"]) {
    await dialog.getByRole("button", { name: `Delete marker ${label}`, exact: true }).click();
    await expect(dialog.getByRole("button", { name: `Delete marker ${label}`, exact: true })).toHaveCount(0);
  }
  expect((await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).markers).toEqual(initial.markers);
});

test("all 128 retained exact markers remain usable; capacity rejects without eviction and deletion frees a slot", async ({ page, request }) => {
  test.setTimeout(300000);
  const initial = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
  let current = initial;
  const owned: string[] = [];
  try {
    for (let i = initial.markers.length; i < 128; i++) {
      const label = `${i}-` + "😀".repeat(120);
      const reply = await request.post(`${API_BASE_URL}/api/chart-markers`, { data: { revision: current.revision, wall_time: "2026-11-26T12:15:00.123", zone: "UTC", label } });
      expect(reply.ok()).toBe(true);
      const next = await reply.json();
      owned.push(next.markers.find((m: { label: string }) => m.label === label).id);
      expect(next.revision).toBe(current.revision + 1);
      current = next;
    }
    expect(current.markers).toHaveLength(128);
    const refused = await request.post(`${API_BASE_URL}/api/chart-markers`, { data: { revision: current.revision, wall_time: "2026-11-27T16:16:00", zone: "UTC", label: "must-not-evict" } });
    expect(refused.status()).toBe(409);
    expect(await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).toEqual(current);
    await page.setViewportSize({ width: 375, height: 900 });
    await page.goto("/screener");
    const comparison = page.getByTestId("spaghetti-chart").locator('[data-chart-profile="comparison"]');
    await expect(comparison.locator('[data-marker-kind="manual"]')).toHaveCount(128);
    await page.getByRole("button", { name: /^Time markers \(/ }).click();
    const dialog = page.getByRole("dialog", { name: "Time markers", exact: true });
    await expect(dialog.getByRole("button", { name: "Add marker", exact: true })).toBeDisabled();
    const deleteLast = dialog.getByRole("button", { name: /^Delete marker/ }).last();
    await deleteLast.scrollIntoViewIfNeeded();
    await expect(deleteLast).toBeVisible();
    await deleteLast.click();
    await expect(dialog.getByRole("button", { name: "Add marker", exact: true })).toBeEnabled();
    expect((await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).markers).toHaveLength(127);
    await dialog.getByLabel("Date and time", { exact: true }).fill("2026-11-27T16:16:00.789");
    await dialog.getByLabel("Time zone", { exact: true }).selectOption("UTC");
    await dialog.getByLabel("Label (optional, 128 characters)", { exact: true }).fill("freed-slot");
    await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
    await expect(dialog.getByRole("button", { name: "Delete marker freed-slot", exact: true })).toBeVisible();
    current = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
    owned.push(current.markers.find((m: { label: string }) => m.label === "freed-slot").id);
    expect(current.markers).toHaveLength(128);
    expect(JSON.parse(fixtureAction("marker-authority"))).toEqual(current);
  } finally {
    current = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
    for (const id of owned) {
      if (!current.markers.some((m: { id: string }) => m.id === id)) continue;
      const removed = await request.delete(`${API_BASE_URL}/api/chart-markers/${id}?revision=${current.revision}`);
      expect(removed.ok()).toBe(true);
      current = await removed.json();
    }
    expect(current.markers).toEqual(initial.markers);
  }
});

test("retained BTC bands keep alternate palette tints and native markers remain visually distinguishable", async ({ page }) => {
  await page.goto("/screener");
  const plot = page.getByTestId("btc-leg-chart-container").locator(".simple-lines");
  await expect(plot.locator("canvas").first()).toBeVisible();
  for (const [tint, variable, amount] of [[0, "--series-1", 12], [1, "--series-7", 14]] as const) {
    const band = plot.locator(`rect.simple-lines__band--${tint}`).first();
    await expect(band).toBeVisible();
    const paint = await band.evaluate((el, { variable, amount }) => {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      svg.style.fill = `color-mix(in srgb, var(${variable}) ${amount}%, transparent)`;
      el.parentElement!.append(svg);
      const expected = getComputedStyle(svg).fill;
      svg.remove();
      const actual = getComputedStyle(el);
      return { actual: actual.fill, expected, opacity: actual.opacity };
    }, { variable, amount });
    expect(paint.actual).toBe(paint.expected);
    expect(paint.opacity).toBe("1");
  }
});

test("thirty long equal-endpoint labels and references reflow without overlap across narrow-wide-narrow and font readiness", async ({ page }, info) => {
  const end = Date.parse(E2E_EPOCH), start = end - 86400000;
  await page.setViewportSize({ width: 375, height: 1000 });
  const root = await mountCore(page, {
    profile: "comparison", axisKind: "percent", timeframe: "1d", height: 180, label: "Dense real measured rail",
    series: Array.from({ length: 32 }, (_, i) => ({
      key: i < 30 ? `coin:${i}` : `reference:${i}`, label: `${i} Wide WWW instrument with a long readable name 😀`,
      color: "#2a78d6", width: i < 30 ? 2 : 3,
      points: [{ timestamp: new Date(start).toISOString(), value: -1 }, { timestamp: new Date(end).toISOString(), value: 1 }],
    })),
  });
  for (const theme of ["paper", "dusk"] as const) for (const width of [375, 1568, 768, 375]) {
    await selectPalette(page, theme);
    await page.setViewportSize({ width, height: 1000 });
    await page.evaluate(() => document.fonts.ready);
    await expect(root.getByRole("button", { name: /^Highlight / })).toHaveCount(32);
    await expect.poll(() => root.evaluate(r => {
      const root = r.getBoundingClientRect();
      const rows = Array.from(r.querySelectorAll("button[data-series-key]")).map(el => ({ el, b: el.getBoundingClientRect() })).sort((a, b) => a.b.top - b.b.top);
      return rows.every(({ el, b }, i) => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight &&
        b.left >= root.left && b.right <= root.right + .5 && b.top >= root.top && b.bottom <= root.bottom + .5 &&
        (i === 0 || b.top >= rows[i - 1].b.bottom - .5));
    })).toBe(true);
    expect(Number(await root.locator("clipPath rect").getAttribute("width"))).toBeGreaterThan(0);
    await info.attach(`long-equal-${theme}-${width}`, { body: await root.screenshot(), contentType: "image/png" });
  }
});

test("real compact axes retain tiny nonzero prices and distinct signed percentage ticks without clipped gutters", async ({ page }) => {
  const end = Date.parse(E2E_EPOCH), start = end - 86400000;
  for (const [axisKind, values] of [["price", [1e-12, 1.02e-12]], ["percent", [-.000000002, .000000002]]] as const) {
    const root = await mountCore(page, { profile: "compact", axisKind, timeframe: "4h", height: 120, label: "Real tiny axis", series: [{ key: "micro", color: "#2a78d6", points: [{ timestamp: new Date(start).toISOString(), value: values[0] }, { timestamp: new Date(end).toISOString(), value: values[1] }] }] });
    await expect(root.locator("canvas").first()).toBeVisible();
    const axis = await root.evaluate(r => {
      const box = r.getBoundingClientRect();
      const clip = r.querySelector<SVGRectElement>("clipPath rect")!;
      const matrix = clip.getScreenCTM()!;
      const topLeft = new DOMPoint(0, 0).matrixTransform(matrix);
      const bottomRight = new DOMPoint(Number(clip.getAttribute("width")), Number(clip.getAttribute("height"))).matrixTransform(matrix);
      const labels = Array.from(r.querySelectorAll("svg text")).filter(t => { const b = t.getBoundingClientRect(); return b.right <= topLeft.x + .5 && b.bottom <= bottomRight.y + .5; });
      return { labels: labels.map(t => t.textContent!), clipped: labels.some(t => { const b = t.getBoundingClientRect(); return b.left < box.left - .5 || b.top < box.top - .5 || b.bottom > box.bottom + .5; }) };
    });
    expect(axis.labels.length).toBeGreaterThanOrEqual(2);
    expect(new Set(axis.labels).size).toBe(axis.labels.length);
    expect(axis.clipped).toBe(false);
    if (axisKind === "percent") {
      expect(axis.labels.every(t => t.endsWith("%"))).toBe(true);
      expect(axis.labels.some(t => t.startsWith("-"))).toBe(true);
      expect(axis.labels.some(t => Number(t.slice(0, -1)) > 0)).toBe(true);
    } else {
      const numbers = axis.labels.map(Number);
      expect(numbers.every(n => n > .95e-12 && n < 1.1e-12)).toBe(true);
    }
  }
});

test("real marker load failure exposes retry outside Regroup and mutation failure preserves exact drafts", async ({ page, request }) => {
  const before = await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json();
  await page.route("**/api/chart-markers", route => route.abort("failed"));
  await page.goto("/screener");
  await expect(page.getByRole("button", { name: "Retry markers", exact: true })).toBeVisible();
  await expect(page.getByTestId("regroup-toggle")).toHaveAttribute("aria-pressed", "false");
  await page.unrouteAll({ behavior: "wait" });
  await page.getByRole("button", { name: "Retry markers", exact: true }).click();
  await expect(page.getByRole("button", { name: "Retry markers", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: /^Time markers \(/ }).click();
  const dialog = page.getByRole("dialog", { name: "Time markers", exact: true });
  await dialog.getByLabel("Date and time", { exact: true }).fill("2026-11-27T16:15:00.123");
  await dialog.getByLabel("Time zone", { exact: true }).selectOption("UTC");
  await dialog.getByLabel("Label (optional, 128 characters)", { exact: true }).fill("<plain text> 😀");
  await page.route("**/api/chart-markers", route => route.request().method() === "POST"
    ? route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: { code: "storage-unavailable", message: "Fixture storage unavailable" } }) })
    : route.continue());
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  await expect(dialog.getByRole("alert")).toContainText("draft is retained");
  await expect(dialog.getByLabel("Date and time", { exact: true })).toHaveValue("2026-11-27T16:15:00.123");
  await expect(dialog.getByLabel("Label (optional, 128 characters)", { exact: true })).toHaveValue("<plain text> 😀");
  expect(await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).toEqual(before);
  await page.unrouteAll({ behavior: "wait" });
  await dialog.getByRole("button", { name: "Add marker", exact: true }).click();
  await expect(dialog.getByRole("button", { name: "Delete marker <plain text> 😀", exact: true })).toBeVisible();
  await dialog.getByRole("button", { name: "Delete marker <plain text> 😀", exact: true }).click();
  await expect(dialog.getByRole("button", { name: "Delete marker <plain text> 😀", exact: true })).toHaveCount(0);
  expect((await (await request.get(`${API_BASE_URL}/api/chart-markers`)).json()).markers).toEqual(before.markers);
});
