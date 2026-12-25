import { expect, test } from "./test-base";
import type { APIRequestContext, Locator, Page } from "@playwright/test";
import { API_BASE_URL, readFixtureManifest } from "./fixture-config";
import type { PerpHandoverResponse, PerpSeriesResponse } from "../lib/types/perp";

interface PerpFacts {
  closed_through: string; grid_start: string; grid_end: string; symbols: string[];
  gap: { venue: string; series_id: string; dates: string[] };
  marker: { venue: string; series_id: string; rule: string; dates: string[] };
  stale: { venue: string; series_id: string };
  unavailable: { venue: string; series_id: string };
  models: { id: string; name: string; reading: string; data_day: string; version: string }[];
  readout_samples: { venue: string; series_id: string; date: string; value: number }[];
}
function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function strings(value: unknown): value is string[] {
  return Array.isArray(value) && value.every(item => typeof item === "string");
}
function reference(value: unknown): value is Record<string, unknown> & { venue: string; series_id: string } {
  return record(value) && typeof value.venue === "string" && typeof value.series_id === "string";
}
function perpFacts(value: unknown): value is PerpFacts {
  return record(value)
    && ["closed_through", "grid_start", "grid_end"].every(field => typeof value[field] === "string")
    && strings(value.symbols)
    && reference(value.gap) && strings(value.gap.dates)
    && reference(value.marker) && strings(value.marker.dates) && typeof value.marker.rule === "string"
    && reference(value.stale) && reference(value.unavailable)
    && Array.isArray(value.models) && value.models.length === 2
    && value.models.every(model => record(model) && ["id", "name", "reading", "data_day", "version"].every(field => typeof model[field] === "string"))
    && Array.isArray(value.readout_samples)
    && value.readout_samples.every(sample => reference(sample) && typeof sample.date === "string" && typeof sample.value === "number" && Number.isFinite(sample.value));
}
let cachedFacts: PerpFacts | null = null;
function getFacts(): PerpFacts {
  if (!cachedFacts) {
    const manifest: unknown = readFixtureManifest<unknown>();
    if (!record(manifest) || !perpFacts(manifest.perp)) throw new Error("Missing or malformed Perp fixture manifest; run the isolated seeded browser stack.");
    cachedFacts = manifest.perp;
  }
  return cachedFacts;
}
const DAY = 86_400_000;
const gridLength = () => (Date.parse(getFacts().grid_end) - Date.parse(getFacts().grid_start)) / DAY + 1;
const key = (source: { venue: string; series_id: string }) => `${source.venue}:${source.series_id}`;
const dateBefore = (days: number) => new Date(Date.parse(`${getFacts().closed_through}T00:00:00Z`) - days * DAY).toISOString().slice(0, 10);
const plot = (page: Page, id: string) => page.getByTestId(`perp-pane-${id}`).locator(".perp-pane-plot");

async function ranges(page: Page): Promise<({ from: number; to: number } | null)[]> {
  return page.locator(".perp-pane-plot").evaluateAll(nodes => nodes.map(node => {
    const raw = node.getAttribute("data-visible-range");
    if (!raw) return null;
    const value = JSON.parse(raw);
    return { from: value.from as number, to: value.to as number };
  }));
}
async function expectRange(page: Page, from: number, to: number, count = 4) {
  await expect.poll(() => ranges(page)).toEqual(Array.from({ length: count }, () => ({ from, to })));
}
async function openWorkbench(page: Page) {
  await page.goto("/perp");
  await expect(page.locator(".perp-pane-plot")).toHaveCount(4);
  await expectRange(page, Math.max(0, gridLength() - 365), gridLength() - 1);
}
async function painted(pane: Locator) {
  await expect.poll(() => pane.locator("canvas").evaluateAll(canvases => canvases.some(canvas => {
    if (!(canvas instanceof HTMLCanvasElement)) return false;
    for (let node: Element | null = canvas; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.display === "none" || style.visibility === "hidden" || Number(style.opacity) === 0) return false;
    }
    const context = canvas.getContext("2d");
    if (!context || !canvas.width || !canvas.height) return false;
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
    let marks = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      const hi = Math.max(pixels[i], pixels[i + 1], pixels[i + 2]);
      const lo = Math.min(pixels[i], pixels[i + 1], pixels[i + 2]);
      if (pixels[i + 3] && hi > 70 && hi - lo > 40 && ++marks >= 8) return true;
    }
    return false;
  }))).toBe(true);
}
async function handover(request: APIRequestContext): Promise<PerpHandoverResponse> {
  const response = await request.get(`${API_BASE_URL}/api/perp/handover`);
  expect(response.ok()).toBe(true);
  return response.json();
}

test("navigation opens four painted defaults with stored-value provenance", async ({ page, request }) => {
  test.setTimeout(90_000);
  // Wait for `/` requests (including /api/perp/handover) to finish before navigating to `/perp`
  // so StrictMode dev requests don't exceed the 2-slot perp scan semaphore.
  await page.goto("/", { waitUntil: "networkidle" });
  await page.getByTestId("home-link-perp").click();
  await expect(page).toHaveURL(/\/perp$/);
  await expect(page.locator('nav a[href="/perp"]').first()).toBeVisible();
  await expectRange(page, gridLength() - 365, gridLength() - 1);
  for (const id of ["price", "funding", "open-interest", "rv10"]) await painted(plot(page, id));
  await expect(page.getByTestId("perp-date-axis")).toHaveCount(1);
  await expect(page.getByTestId("perp-range-1y")).toHaveAttribute("aria-pressed", "true");
  await page.getByTestId("perp-overlay").selectOption(key(getFacts().gap));
  const response = await request.get(`${API_BASE_URL}/api/perp/series?symbol=BTC&start=${getFacts().grid_start}&end=${getFacts().grid_end}`);
  const payload = await response.json() as PerpSeriesResponse;
  for (const sample of getFacts().readout_samples) {
    const cell = page.locator(`[data-testid="perp-readout"][data-series-key="${key(sample)}"]`).first();
    await expect(cell).toHaveAttribute("data-date", sample.date);
    await expect(cell).toHaveAttribute("data-value", String(sample.value));
    const source = payload.series.find(series => series.venue === sample.venue && series.id === sample.series_id)!;
    if (source.as_of_utc) await expect(cell).toContainText(source.as_of_utc);
    if (source.backfill_from) await expect(cell).toContainText(source.backfill_from);
    if (source.forward_from) await expect(cell).toContainText(source.forward_from);
  }
  await expect(page.locator(`[data-testid="perp-readout"][data-series-key="${key(getFacts().stale)}"]`)).toContainText("stale");
});

test("presets, shared cursor, wheel and drag keep all panes on the same bounded window", async ({ page }) => {
  test.setTimeout(90_000);
  await openWorkbench(page);
  await page.getByTestId("perp-range-all").click();
  await expectRange(page, 0, gridLength() - 1);
  await page.getByTestId("perp-range-3m").click();
  await expectRange(page, gridLength() - 90, gridLength() - 1);
  const price = plot(page, "price");
  await price.scrollIntoViewIfNeeded();
  let box = (await price.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await expect.poll(() => page.getByTestId("perp-readout").evaluateAll(nodes => [...new Set(nodes.map(node => node.getAttribute("data-date")))])).toEqual([dateBefore(44)]);
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -150);
  await page.keyboard.up("Control");
  await expect.poll(async () => { const view = (await ranges(page))[0]; return view && view.to - view.from; }).toBeLessThan(89);
  let windows = await ranges(page);
  expect(windows.every(view => JSON.stringify(view) === JSON.stringify(windows[0]))).toBe(true);
  const beforeScroll = await page.evaluate(() => window.scrollY);
  const beforeWheel = windows[0];
  await page.mouse.wheel(0, 180);
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(beforeScroll);
  expect((await ranges(page))[0]).toEqual(beforeWheel);
  await price.scrollIntoViewIfNeeded();
  box = (await price.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 24, box.y + box.height / 2, { steps: 5 });
  await page.mouse.up();
  await expect.poll(async () => (await ranges(page))[0]?.from).toBeLessThan(beforeWheel!.from);
  windows = await ranges(page);
  expect(windows.every(view => JSON.stringify(view) === JSON.stringify(windows[0]))).toBe(true);
  expect(windows[0]!.to - windows[0]!.from).toBeCloseTo(beforeWheel!.to - beforeWheel!.from, 6);
  await price.dblclick();
  await expectRange(page, 0, gridLength() - 1);
});

test("overlay and marker dates match the real API; six-pane limit and unavailable sources stay honest", async ({ page }) => {
  test.setTimeout(90_000);
  await openWorkbench(page);
  const gapKey = key(getFacts().gap);
  const missingKey = key(getFacts().unavailable);
  const picker = page.getByRole("combobox", { name: /Add a series pane/ });
  await picker.selectOption(gapKey);
  const own = page.getByTestId(`perp-pane-${gapKey}`);
  await expect(plot(page, gapKey)).toHaveAttribute("data-gap-dates", JSON.stringify(getFacts().gap.dates));
  await page.getByTestId("perp-overlay").selectOption(gapKey);
  await expect(plot(page, "price")).toHaveAttribute("data-overlay-key", gapKey);
  await page.getByTestId("perp-marker-series").selectOption(key(getFacts().marker));
  await page.getByTestId("perp-marker-rule").selectOption(getFacts().marker.rule);
  await expect(plot(page, "price")).toHaveAttribute("data-marker-dates", JSON.stringify(getFacts().marker.dates));
  await picker.selectOption(missingKey);
  await expect(page.locator(".perp-pane-plot")).toHaveCount(6);
  await expect(picker).toBeDisabled();
  const missing = page.getByTestId(`perp-pane-${missingKey}`);
  await expect(missing.getByTestId("perp-readout")).not.toHaveAttribute("data-value");
  await expect(missing.getByTestId("perp-readout")).toContainText("unavailable");
  await expect(page.getByTestId("perp-date-axis")).toHaveCount(1);
  await painted(plot(page, "price"));
  await page.getByTestId("perp-overlay").selectOption("");
  await expect(plot(page, "price")).not.toHaveAttribute("data-overlay-key");
  await missing.getByRole("button", { name: /Remove/ }).click();
  await expect(picker).toBeEnabled();
  await own.getByRole("button", { name: /Remove/ }).click();
  await expect(page.locator(".perp-pane-plot")).toHaveCount(4);
  await expect(page.getByTestId("perp-marker-series")).toHaveValue("");
  await expect(plot(page, "price")).toHaveAttribute("data-marker-dates", "[]");
});

test("replacing the initial year with full history resets the shared hover date", async ({ page }) => {
  test.setTimeout(90_000);
  const { promise: held, resolve: release } = Promise.withResolvers<void>();
  const { promise: fullRequested, resolve: requested } = Promise.withResolvers<void>();
  await page.route("**/api/perp/series**", async route => {
    if (!new URL(route.request().url()).searchParams.has("start")) return route.continue();
    requested();
    const response = await route.fetch();
    await held;
    await route.fulfill({ response });
  });
  try {
    await page.goto("/perp");
    await fullRequested;
    await expectRange(page, 0, 364);
    const price = plot(page, "price");
    await price.scrollIntoViewIfNeeded();
    const box = (await price.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await expect.poll(() => page.getByTestId("perp-readout").evaluateAll(nodes => [...new Set(nodes.map(node => node.getAttribute("data-date")))])).toEqual([dateBefore(182)]);
    release();
    await expectRange(page, gridLength() - 365, gridLength() - 1);
    await expect.poll(() => page.getByTestId("perp-readout").evaluateAll(nodes => [...new Set(nodes.map(node => node.getAttribute("data-date")))])).toEqual([getFacts().closed_through]);
    await expect(page.locator(".perp-pane-cursor")).toHaveCount(0);
  } finally { release(); }
});

test("mobile widths keep controls reachable; ETH remains display-only", async ({ page }, info) => {
  test.setTimeout(90_000);
  for (const width of [375, 768, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    await openWorkbench(page);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    await expect(page.getByTestId("perp-overlay")).toBeEnabled();
    await page.screenshot({ path: info.outputPath(`perp-${width}.png`), fullPage: true });
    // Wait for both the initial ETH response and the follow-up full-history ETH scan (`start=`)
    // to finish before the next iteration's `page.goto("/perp")` starts a new BTC + models pair.
    const ethFullLoaded = page.waitForResponse((r) =>
      r.url().includes("/api/perp/series") && r.url().includes("symbol=ETH") && r.url().includes("start="),
    );
    await page.getByTestId("perp-symbol-ETH").click();
    await ethFullLoaded;
    await expect(page.getByText("ETH: display only, never a model input")).toBeVisible();
    await expect(page.locator('[data-testid^="perp-model-card-"]')).toHaveCount(0);
    await expect(page.getByTestId("perp-model-confirm")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  }
});

test("two real touch points pinch the shared window in mobile emulation", async ({ browser, baseURL }) => {
  test.setTimeout(90_000);
  const context = await browser.newContext({ baseURL, viewport: { width: 375, height: 900 }, hasTouch: true, isMobile: true, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const session = await context.newCDPSession(page);
  try {
    await openWorkbench(page);
    await page.getByTestId("perp-range-3m").click();
    await expectRange(page, gridLength() - 90, gridLength() - 1);
    await plot(page, "price").scrollIntoViewIfNeeded();
    const box = (await plot(page, "price").boundingBox())!;
    const x = box.x + box.width / 2;
    const y = box.y + box.height / 2;
    await session.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: x - 18, y, id: 1 }, { x: x + 18, y, id: 2 }] });
    await session.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: x - 36, y, id: 1 }, { x: x + 36, y, id: 2 }] });
    await session.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await expect.poll(async () => { const value = (await ranges(page))[0]; return value && value.to - value.from; }).toBeLessThan(89);
    const windows = await ranges(page);
    expect(windows.every(value => JSON.stringify(value) === JSON.stringify(windows[0]))).toBe(true);
    expect(windows[0]!.from).toBeGreaterThanOrEqual(0);
    expect(windows[0]!.to).toBeLessThanOrEqual(gridLength() - 1);
  } finally { await session.detach(); await context.close(); }
});

test.describe("intentional API failure state", () => {
  test.use({
    allowExpectedErrors: {
      console: [/Failed to load resource: net::ERR_FAILED/],
      reason: "Intentional route.abort() to verify readable API failure state",
    },
  });

  test("API failure is readable and never fabricates observations", async ({ page }) => {
  await page.route("**/api/perp/**", route => route.abort("failed"));
  await page.goto("/perp");
  await expect(page.getByRole("alert").filter({ hasText: /failed|unavailable/i }).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Perp workbench" })).toBeVisible();
  await expect(page.getByTestId("perp-readout")).toHaveCount(0);
});
});

test.describe.serial("explicit local decisions", () => {
  test("only approval enables confirmed hand-over, withdrawal removes it, and rejection stays quiet", async ({ page, request }) => {
    test.setTimeout(90_000);
    await openWorkbench(page);
    const first = page.getByTestId(`perp-model-card-${getFacts().models[0].id}`);
    const second = page.getByTestId(`perp-model-card-${getFacts().models[1].id}`);
    await expect(first).toHaveAttribute("data-state", "pending");
    await expect(second).toHaveAttribute("data-state", "pending");
    expect(await handover(request)).toEqual({ status: "no confirmed perp reading", entries: [] });
    await first.getByTestId("perp-model-confirm").click();
    await expect(first).toHaveAttribute("data-state", "confirmed");
    expect(await handover(request)).toEqual({ status: "no confirmed perp reading", entries: [] });
    await first.getByTestId("perp-model-approve").click();
    await expect(first.getByTestId("perp-model-withdraw")).toBeEnabled();
    const confirmed = await handover(request);
    expect(confirmed.status).toBe("confirmed");
    expect(confirmed.entries).toHaveLength(1);
    expect(Object.keys(confirmed.entries[0]).sort()).toEqual(["reading", "data_day", "confirmed_at_utc", "model_id", "model_name", "model_version"].sort());
    expect(confirmed.entries[0]).toMatchObject({ reading: getFacts().models[0].reading, data_day: getFacts().models[0].data_day, model_id: getFacts().models[0].id, model_name: getFacts().models[0].name, model_version: getFacts().models[0].version });
    await first.getByTestId("perp-model-withdraw").click();
    await expect(first.getByTestId("perp-model-approve")).toBeEnabled();
    expect(await handover(request)).toEqual({ status: "no confirmed perp reading", entries: [] });
    await second.getByTestId("perp-model-reject").click();
    await expect(second).toHaveAttribute("data-state", "rejected-quiet");
    await page.reload();
    await expect(second).toHaveAttribute("data-state", "rejected-quiet");
    await expect(second.getByTestId("perp-model-confirm")).toHaveCount(0);
  });
});
