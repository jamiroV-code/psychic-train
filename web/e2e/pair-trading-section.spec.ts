/**
 * Whole-section proof (Phase 09 Step E; AC-1, AC-19, AC-20). Real browser, real Next.js pages, real FastAPI on the
 * seeded stack. Failures are injected with `api.scripts.pair_trading_seed.section` (`--fail`, `--drop`, `--age`,
 * `--restore`, guarded to the fixture root) and every test restores the seeded state. Serial, and run in its own
 * Playwright invocation, so no other spec sees an injected state. The exhaustive every-source proof is the API
 * tests (`test_section_source_failure.py`, `test_section_staleness.py`); this walk proves the wording reaches the
 * screen on all three views.
 */
import { expect, test } from "./test-base";
import type { Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { expectContextBarFits } from "./context-bar-fit";
import { REPO_ROOT, fixtureEnv } from "./fixture-config";

interface SourceFacts {
  family: string;
  approval: string;
  kind: "served" | "status-only" | "never-collected";
  stale_after_seconds: number | null;
}

function sections(): Record<string, SourceFacts> {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).section.sources;
}

const VIEWS = [
  { label: "Screen", href: "/pair-trading" },
  { label: "Pair", href: "/pair-trading/pair" },
  { label: "Timeline", href: "/pair-trading/timeline" },
] as const;
const LEGS = "long=SHIB&short=PEPE";

// Same list as api/tests/pair_trading/no_verdict.py (VALUE_WORDS); case-insensitive substring.
const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

function inject(...args: string[]): string {
  return execFileSync("uv", ["run", "--project", "api", "python", "-m", "api.scripts.pair_trading_seed.section", ...args], {
    cwd: REPO_ROOT, env: { ...process.env, ...fixtureEnv }, encoding: "utf8", stdio: "pipe",
  });
}

async function visibleText(page: Page): Promise<string> {
  return page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

async function openView(page: Page, href: string) {
  await page.goto(`${href}${href.includes("?") ? "&" : "?"}${LEGS}`);
  await expect(page.getByTestId("pt-section")).toBeVisible();
  await expect(page.getByTestId("pt-section-status")).toBeVisible();
}

async function noForbiddenWords(page: Page, where: string) {
  const text = await visibleText(page);
  expect(FORBIDDEN_WORDS.filter((w) => text.includes(w)), where).toEqual([]);
}

/** One served source per family, read from the manifest (bars, conversion, activity, publisher, announcements,
 *  unlocks, supply families, governance, market conditions, aggregate price). */
function representatives(): string[] {
  const out = new Map<string, string>();
  for (const [sid, s] of Object.entries(sections())) {
    if (s.kind === "served" && s.approval === "approved" && !out.has(s.family)) out.set(s.family, sid);
  }
  return [...out.values()];
}

// Each injection is one `uv run` and every state is read on all three views: minutes, not the 30 s default.
test.describe.configure({ mode: "serial", timeout: 900_000 });

test.describe("Pair Trading shell (PT-UI-1)", () => {
  test.use({ viewport: { width: 1440, height: 900 }, timezoneId: "Europe/Brussels" });

  test("view tabs: three named tabs, at least 24 px high and 8 px apart, the current one underlined, query kept (UI-61)",
    async ({ page }) => {
      await page.goto(`/pair-trading/pair?${LEGS}&tl_asof=2026-12-01T00:00:00Z`);
      const links = page.getByTestId("pt-section-nav").getByRole("link");
      await expect(links).toHaveText(["Screen", "Pair", "Timeline"]);
      const boxes = await links.evaluateAll((els) => els.map((e) => e.getBoundingClientRect().toJSON()));
      for (const b of boxes) expect(b.height).toBeGreaterThanOrEqual(24);
      for (let i = 1; i < boxes.length; i++) expect(boxes[i].x - (boxes[i - 1].x + boxes[i - 1].width)).toBeGreaterThanOrEqual(8);
      await expect(links.nth(1)).toHaveAttribute("aria-current", "page");
      expect(await links.nth(1).evaluate((e) => [getComputedStyle(e).borderBottomWidth, getComputedStyle(e).fontWeight]))
        .toEqual(["2px", "700"]);
      await expect(links.nth(0)).not.toHaveAttribute("aria-current", "page");
      await expect(links.nth(2)).toHaveAttribute("href", /long=SHIB&short=PEPE&tl_asof=2026-12-01T00:00:00Z/);
    });

  test("Quant Mode: guards stay mounted, the rail leaves the focus walk, 1,408 px wide, persisted, gone after leaving (UI-45)",
    async ({ page }) => {
      const hydration: string[] = [];
      page.on("console", (m) => { if (m.type() === "error" && /hydrat/i.test(m.text())) hydration.push(m.text()); });
      await openView(page, "/pair-trading");
      const census = () => page.evaluate(() => ({
        nav: document.querySelectorAll(".app-rail nav[aria-label='Main']").length,
        strip: document.querySelectorAll("[data-testid='freshness-strip']").length,
        status: document.querySelectorAll(".chart-status").length,
        attribution: document.querySelectorAll("[data-testid='pt-coingecko-attribution']").length,
        alerts: document.querySelectorAll("[data-testid='freshness-strip'] [role='alert']").length,
      }));
      const width = () => page.getByTestId("pt-section").evaluate((e) => Math.round(e.getBoundingClientRect().width));
      await expect(page.locator(".chart-status").first()).toBeAttached();
      const before = await census();
      expect(before).toMatchObject({ nav: 1, strip: 1, attribution: 1 });
      expect(before.status).toBeGreaterThan(0);
      expect(await width()).toBe(1194);   // R2: 1440 - 214 rail - 2 x 16 padding

      await page.getByTestId("pt-quant-mode").click();
      await expect(page.locator("html")).toHaveAttribute("data-quant-mode", "true");
      await expect(page.getByTestId("pt-quant-mode")).toHaveAttribute("aria-pressed", "true");
      expect(await census()).toEqual(before);
      expect(await width()).toBe(1408);
      await expect(page.locator(".app-rail")).toHaveCSS("visibility", "hidden");
      await page.locator("body").evaluate((b) => (b as HTMLElement).focus());
      for (let i = 0; i < 30; i++) {
        await page.keyboard.press("Tab");
        expect(await page.evaluate(() => document.activeElement?.closest(".app-rail") !== null), `tab ${i}`).toBe(false);
      }

      await page.reload();
      await expect(page.locator("html")).toHaveAttribute("data-quant-mode", "true");
      await expect(page.getByTestId("pt-quant-mode")).toHaveAttribute("aria-pressed", "true");
      expect(hydration).toEqual([]);
      await page.locator("body").evaluate((b) => (b as HTMLElement).focus());
      await page.keyboard.press("q");
      await expect(page.locator("html")).toHaveAttribute("data-quant-mode", "false");
      await page.keyboard.press("q");
      await expect(page.locator("html")).toHaveAttribute("data-quant-mode", "true");

      // Leaving the section by a client navigation unmounts the section and removes the attribute.
      await page.evaluate(() => {
        // Next.js exposes its app router on window.next; a test-only handle for a client navigation.
        const next = (window as unknown as { next: { router: { push: (href: string) => void } } }).next;
        next.router.push("/screener");
      });
      await expect(page).toHaveURL(/\/screener/);
      await expect(page.locator("html")).not.toHaveAttribute("data-quant-mode", /.*/);
      await expect(page.locator(".app-rail")).toHaveCSS("visibility", "visible");
    });

  test("a request that does not answer: skeleton, 'Still loading, N s' after 3 s, then one plain note with UTC time and Retry (UI-55)",
    async ({ page }) => {
      await page.route(/\/api\/pair-trading\/screen(\?|$)/, () => { /* never answers */ });
      await page.goto(`/pair-trading?${LEGS}`);
      await expect(page.getByTestId("pt-screen-loading")).toBeVisible();
      await expect(page.getByTestId("pt-screen-loading-slow")).toHaveText(/^Still loading, \d+ s$/, { timeout: 8_000 });
      const note = page.getByTestId("pt-screen-error");
      await expect(note).toContainText("The chart did not load: the server did not answer within 30 s.", { timeout: 40_000 });
      const shown = await shownText(page, "pt-screen-error");
      expect(shown).toMatch(/\(\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\)/);
      for (const bad of ["API request", "ms:", "/api/"]) expect(shown).not.toContain(bad);
      await expect(note.locator("details")).not.toHaveAttribute("open", /.*/);
      await expect(note.locator("summary")).toHaveText("Technical details");
      await expect(note.getByRole("button", { name: "Retry" })).toBeVisible();
      await expect(page.getByTestId("pt-since-SHIB")).toHaveText("not loaded");
    });

  test("every time the section prints ends in UTC, with the browser in Brussels (UI-60)", async ({ page }) => {
    for (const href of ["/pair-trading", "/pair-trading/pair", "/pair-trading?pt_tab=headlines"]) {
      await openView(page, href);
      await expect(page.getByTestId("pt-headline-count")).toContainText("Headlines:");
      if (href.includes("headlines")) await expect(page.getByTestId("pt-headlines-updated")).not.toHaveText(/not yet/);
      // The site-wide ChartStatus keeps its Brussels clock with its zone label, as the FreshnessStrip does (UI spec 5.4;
      // both are site components outside this slice). Chart axis ticks (SVG text of the islands, on a UTC scale; their
      // tick rules are PT-UI-2's, UI-66) are left out too. Everything else the section prints must end in UTC.
      const text = await page.getByTestId("pt-section").evaluate((el) => {
        const copy = el.cloneNode(true) as HTMLElement;
        copy.querySelectorAll("[data-testid='freshness-strip'], .chart-status, [data-source-text], script, svg text")
          .forEach((n) => n.remove());
        return copy.textContent ?? "";
      });
      // A time is followed by " UTC", or is a served ISO-8601 instant ending in Z (server reason text, api/** is
      // outside this slice); a local time ("02:00 CET", "17:00") fails.
      const times = [...text.matchAll(/\b\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(.{0,4})/g)];
      expect(times.length, href).toBeGreaterThan(0);
      expect(times.filter((m) => !m[1].startsWith(" UTC") && !m[1].startsWith("Z")).map((m) => m[0]), href).toEqual([]);
    }
  });

  test("keys: g p goes to Pair, ? lists the keys, Ctrl+K jumps to a view, single keys idle in a text field (UI-8)",
    async ({ page }) => {
      await openView(page, "/pair-trading");
      await page.locator("body").evaluate((b) => (b as HTMLElement).focus());
      await page.keyboard.press("g");
      await page.keyboard.press("p");
      await expect(page).toHaveURL(/\/pair-trading\/pair\?.*long=SHIB.*short=PEPE/);
      await expect(page.getByTestId("pt-section-status")).toBeVisible();
      await page.locator("body").evaluate((b) => (b as HTMLElement).focus());
      await page.keyboard.press("Shift+?");
      const list = page.getByTestId("pt-key-list");
      await expect(list).toBeVisible();
      await expect(list.getByRole("switch", { name: "Single-key shortcuts" })).toBeChecked();
      await page.keyboard.press("Escape");
      await expect(list).toBeHidden();
      await page.keyboard.press("Control+k");
      const box = page.getByRole("combobox", { name: "Coin or view" });
      await expect(box).toBeFocused();
      await page.keyboard.type("q");
      await expect(page.locator("html")).toHaveAttribute("data-quant-mode", "false");
      await box.fill("Timeline");
      await page.keyboard.press("Enter");
      await expect(page).toHaveURL(/\/pair-trading\/timeline\?.*long=SHIB/);
      await noForbiddenWords(page, "keys and palette");
    });
});

// --- PT-UI-2a: tabs, the context bar, "As known on", the headline count, layout budgets ---------------------------

const ASOF = "2026-11-20T00:00:00Z";
const BANNER = "As known on 2026-11-20 00:00 UTC. Events and values first seen later are hidden.";
const NA = "live values; 'as known on' does not apply here";
const DUSK_PLOT_GROUND = "rgb(29, 27, 24)";      // Dusk --an-bg (globals.css)

test.describe("PT-UI-2a tabs", () => {
  test("Screen, Conditions, Headlines: links that keep every key, one /conditions request, only the open tab mounted",
    async ({ page }) => {
      const asked: string[] = [];
      page.on("request", (r) => { if (/\/api\/pair-trading\/headlines(\?|$)/.test(r.url())) asked.push(r.url()); });
      // Answers, not requests: in dev, StrictMode mounts twice and the first mount's request is aborted, which the
      // browser sometimes still announces although it never reaches the API.
      const answered: string[] = [];
      page.on("response", (r) => { if (/\/api\/pair-trading\/conditions(\?|$)/.test(r.url())) answered.push(r.url()); });
      await openView(page, "/pair-trading?pt_tab=conditions");
      const tabs = page.getByTestId("pt-screen-tabs").locator("a");
      await expect(tabs).toHaveText(["Screen", "Pairs", "Co-movement", "Conditions", "Headlines", "Coverage"]);   // PT-UI-3
      await expect(page.getByTestId("pt-screen-tabs").locator('a[aria-current="page"]')).toHaveText("Conditions");
      await expect(page.getByTestId("pt-context-bar")).toBeVisible();
      await expect(page.getByTestId("pt-conditions")).toBeVisible();
      await expect(page.getByTestId("pt-market-series")).toBeVisible();
      await expect(page.getByTestId("pt-coin-table")).toHaveCount(0);
      await expect.poll(() => answered.length).toBe(1);        // UI-47: bar and tab share it
      expect(asked).toEqual([]);         // P2a-6: no lanes outside their tab
      const bar = await page.getByTestId("pt-context-bar").boundingBox();
      expect(bar?.height ?? 99).toBeLessThanOrEqual(60);       // at most two lines at 1280 px
      await expectContextBarFits(page);
      await page.getByTestId("pt-tab-headlines").click();
      await expect(page).toHaveURL(/pt_tab=headlines/);
      await expect(page).toHaveURL(/long=SHIB.*short=PEPE|short=PEPE.*long=SHIB/);
      await expect(page.getByTestId("pt-headlines")).toBeVisible();
      await expect(page.getByTestId("pt-conditions")).toHaveCount(0);
      await page.getByTestId("pt-tab-screen").click();
      await expect(page).not.toHaveURL(/pt_tab=/);
      await expect(page.getByTestId("pt-coin-table")).toBeVisible();
      await noForbiddenWords(page, "tabs");
    });

  test("the context bar's button opens the Conditions tab with every key kept", async ({ page }) => {
    await openView(page, "/pair-trading");
    await page.getByTestId("pt-context-open").click();
    await expect(page).toHaveURL(/pt_tab=conditions/);
    await expect(page).toHaveURL(/long=SHIB/);
    await expect(page.getByTestId("pt-conditions")).toBeVisible();
  });

  test("a failed /conditions request: one note per block, no cell repeats it (UI-56)", async ({ page }) => {
    await page.route("**/api/pair-trading/conditions?**", (r) => r.fulfill({ status: 500, body: "{}" }));
    await openView(page, "/pair-trading?pt_tab=conditions");
    await expect(page.getByTestId("pt-context-bar-error")).toHaveCount(1);
    await expect(page.getByTestId("pt-conditions-error")).toHaveCount(1);
    await expect(page.locator("main td, main [role='cell']").filter({ hasText: /failed at|did not load/ })).toHaveCount(0);
  });
});

test.describe("PT-UI-2c1 Coverage tab", () => {
  test("per-interval coverage against retention, no collector control, /collection only when opened (UI-18, UI-56)",
    async ({ page }) => {
      const asked: string[] = [];                                            // every request sent
      const answered: string[] = [];                                         // the ones not aborted
      const ours = (u: string) => /\/api\/pair-trading\/(collection|coverage)(\?|$)/.test(u);
      page.on("request", (r) => { if (ours(r.url())) asked.push(r.url()); });
      page.on("requestfinished", (r) => { if (ours(r.url())) answered.push(r.url()); });
      await openView(page, "/pair-trading");
      await expect(page.getByTestId("pt-coin-table")).toBeVisible();
      expect(asked).toEqual([]);                                             // neither on the Screen tab
      await page.getByTestId("pt-tab-coverage").click();
      await expect(page).toHaveURL(/pt_tab=coverage/);
      const tab = page.getByTestId("pt-coverage");
      await expect(tab.getByTestId("pt-coverage-table")).toBeVisible();
      // one answered /coverage; the dev server's React Strict Mode mounts twice and the first mount's request is
      // aborted on its unmount (the unit test proves the abort)
      await expect.poll(() => answered.filter((u) => u.includes("/coverage")).length).toBe(1);
      expect(asked.filter((u) => u.includes("/collection"))).toEqual([]);    // only when its disclosure opens
      const cells = tab.locator('td[data-testid^="pt-cov-"][data-state]').filter({ has: page.locator(".pt-cov-kept") });
      expect(await cells.count()).toBeGreaterThan(0);
      for (const t of await cells.allTextContents()) {
        expect(t).toMatch(/^([\d,]+ of [\d,]+|not collected yet)kept (31 days|90 days|730 days|without limit)$/);
      }
      const ok = tab.locator('td[data-testid^="pt-cov-"][data-state="ok"]').first();
      await expect(ok).toHaveAttribute("aria-label", /bars stored, kept .*, first bar \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC/);
      await expect(tab.getByTestId("pt-cov-families")).toContainText("Stored headlines");
      // no retry or refresh for the collector; the coin names open the coin drawer (Bundle B D-B-1)
      expect(await tab.locator("button:not([data-pt-coin-opener])").allTextContents()).toEqual([]);
      await expect(tab.getByTestId("pt-cov-system-link")).toHaveAttribute("href", "/system");
      await tab.getByTestId("pt-collection").locator("summary").click();
      await expect.poll(() => asked.filter((u) => u.includes("/collection")).length).toBe(1);
      await noForbiddenWords(page, "coverage");
    });
});

test.describe("PT-UI-2a as known on", () => {
  test("one control on every page writes tl_asof; the banner, the live-only notes, kept by every view link, Live clears it",
    async ({ page }) => {
      await openView(page, "/pair-trading");
      await page.getByTestId("pt-asof-input").fill("2026-11-20T00:00");
      await page.getByTestId("pt-asof-set").click();
      await expect(page).toHaveURL(/tl_asof=2026-11-20T00(:|%3A)00(:|%3A)00Z/);
      await expect(page.getByTestId("pt-asof-banner")).toHaveText(BANNER);
      const notes = page.getByTestId("pt-asof-na");
      await expect(notes.first()).toHaveText(NA);
      expect(await notes.count()).toBeGreaterThanOrEqual(3);           // context bar, Screen chart, count line
      for (const v of VIEWS) {
        await page.getByTestId("pt-section-nav").getByRole("link", { name: v.label, exact: true }).click();
        await expect(page).toHaveURL(new RegExp(`${v.href}\\?.*tl_asof=2026-11-20T00`));
        await expect(page.getByTestId("pt-asof-banner")).toContainText(BANNER);
        await expect(page.getByTestId("pt-asof")).toHaveCount(1);
        await expect(page.getByTestId("pt-tl-ctx-asof")).toHaveCount(0);   // P2a-3: the shell's control is the only one
      }
      // P2a-3: the Timeline asks again with the shell's new value, without a reload of the page.
      let reloaded = false;
      page.on("load", () => { reloaded = true; });                    // a client URL change fires no load event
      const stubs = page.waitForRequest((r) => new URL(r.url()).pathname === "/api/pair-trading/timeline"
        && new URL(r.url()).searchParams.get("asof") === "2026-11-25T12:00:00Z");
      await page.getByTestId("pt-asof-input").fill("2026-11-25T12:00");
      await page.getByTestId("pt-asof-set").click();
      await stubs;
      expect(reloaded).toBe(false);
      await page.getByTestId("pt-asof-live").click();
      await expect(page).not.toHaveURL(/tl_asof=/);
      await expect(page.getByTestId("pt-asof-banner")).toHaveCount(0);
      await expect(page.getByTestId("pt-asof-na")).toHaveCount(0);
    });

  test("the Conditions series carry asof and the banner adds the share sentence", async ({ page }) => {
    const asked: string[] = [];
    page.on("request", (r) => { if (r.url().includes("/api/pair-trading/timeline/context")) asked.push(r.url()); });
    await openView(page, `/pair-trading?pt_tab=conditions&tl_asof=${ASOF}`);
    await expect(page.getByTestId("pt-market-series-share-above-average")).toBeVisible();
    await expect(page.getByTestId("pt-asof-banner")).toHaveText(`${BANNER} The share uses today's coin list.`);
    expect(asked.length).toBeGreaterThan(0);
    for (const u of asked) {
      const q = new URL(u).searchParams;
      expect(q.get("asof")).toBe(ASOF);
      expect(q.get("tf")).toBe("1d");
      expect(q.get("long")).toBeNull();
    }
  });
});

test.describe("PT-UI-2a headlines", () => {
  test("the count line on every page links to the Headlines tab, on the Pair page to the leg evidence", async ({ page }) => {
    for (const v of VIEWS) {
      await openView(page, v.href);
      const link = page.getByTestId("pt-headline-count-link");
      await expect(link).toContainText(/^Headlines:/);
      await expect(link).toHaveAttribute("href", v.href === "/pair-trading/pair"
        ? /^\/pair-trading\/pair\?.*#pt-leg-evidence-long-headlines$/ : /^\/pair-trading\?.*pt_tab=headlines/);
    }
    await openView(page, "/pair-trading");
    await page.getByTestId("pt-headline-count-link").click();
    await expect(page.getByTestId("pt-headlines")).toBeVisible();
  });
});

test.describe("Bundle B tick rules (UI-66)", () => {
  type Box = { x: number; y: number; w: number; h: number };
  const overlap = (a: Box, b: Box) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  async function boxes(page: Page, host: string, selector: string) {
    return page.getByTestId(host).evaluate((el, sel) => {
      const r = el.getBoundingClientRect();
      const items = [...el.querySelectorAll(sel)].map((n) => n.getBoundingClientRect())
        .filter((b) => b.width > 0).map((b) => ({ x: b.x, y: b.y, w: b.width, h: b.height }));
      return { host: { x: r.x, y: r.y, w: r.width, h: r.height }, items };
    }, selector);
  }
  function noOverlap(items: Box[], where: string) {
    for (let i = 0; i < items.length; i += 1) {
      for (let j = i + 1; j < items.length; j += 1) expect(overlap(items[i], items[j]), `${where}: labels ${i} and ${j}`).toBe(false);
    }
  }
  function inside(items: Box[], host: Box, where: string) {
    for (const b of items) {
      expect(b.x, `${where}: a label clips the left edge`).toBeGreaterThanOrEqual(host.x - 0.5);
      expect(b.x + b.w, `${where}: a label clips the right edge`).toBeLessThanOrEqual(host.x + host.w + 0.5);
    }
  }

  for (const width of [375, 390, 768, 1440]) {
    test(`no x tick labels overlap or clip; the leg end labels never overlap (${width} px)`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await openView(page, "/pair-trading");
      await page.getByTestId("pt-chart-host").scrollIntoViewIfNeeded();
      // a cold seeded API can take its first answers beyond the default wait (the page shows "Still loading, N s")
      await expect(page.getByTestId("pt-chart-host").locator(".pt-screen__tick--x").first()).toBeVisible({ timeout: 90_000 });
      const s = await boxes(page, "pt-chart-host", ".pt-screen__tick--x");
      expect(s.items.length, "screen x ticks").toBeGreaterThanOrEqual(2);
      noOverlap(s.items, `screen ${width}`);
      inside(s.items, s.host, `screen ${width}`);
      const ends = await boxes(page, "pt-chart-host", '[data-testid^="pt-line-label-"]');
      noOverlap(ends.items, `screen end labels ${width}`);
      await openView(page, "/pair-trading/pair");
      const hosts = page.locator('[data-testid$="-host"] .pt-ratio');
      await expect(hosts.first()).toBeVisible();
      for (const host of await page.locator('[data-board-surface="comparison"][data-testid$="-host"]').all()) {
        const id = (await host.getAttribute("data-testid"))!;
        const r = await boxes(page, id, ".pt-ratio__tick--x");
        if (!r.items.length) continue;
        noOverlap(r.items, `${id} ${width}`);
        inside(r.items, r.host, `${id} ${width}`);
      }
    });
  }
});

test.describe("PT-UI-2a layout budgets", () => {
  test.use({ viewport: { width: 1440, height: 900 } });

  test("no view or tab is taller than 6,000 px (UI-58)", async ({ page }) => {
    for (const href of ["/pair-trading", "/pair-trading?pt_tab=conditions", "/pair-trading?pt_tab=headlines",
                        "/pair-trading?pt_tab=coverage", "/pair-trading/pair", "/pair-trading/timeline"]) {
      await openView(page, href);
      await page.waitForLoadState("networkidle");
      const h = await page.evaluate(() => document.documentElement.scrollHeight);
      expect(h, href).toBeLessThanOrEqual(6000);
    }
  });

  // The shell holds the 4.1 rows, measured on the E2E seed: it ends by 260 px (165 in Quant Mode) on every view, and
  // the /pair-trading tab content starts by 370 px (275). UI-59's Screen-tab half (PT-UI-2b2 D-P2b2-5): the Screen
  // chart host starts by 430 px (370 in Quant Mode), in both themes. Each was 30 px lower before the two-line bar.
  for (const palette of ["paper", "dusk"] as const) {
    test(`the shell rows fit the PT-UI-2a budget; plot stages on the plot ground (${palette}; UI-62)`,
      async ({ page }) => {
        await page.addInitScript((mode) => localStorage.setItem("justowling.palette", mode), palette);
        for (const quant of [false, true]) {
          await page.addInitScript((q) => localStorage.setItem("pt.quantMode", String(q)), quant);
          for (const href of ["/pair-trading", "/pair-trading/pair", "/pair-trading/timeline"]) {
            await openView(page, href);
            await expect(page.getByTestId("pt-headline-count")).toBeVisible();
            const end = await page.locator(".pt-shell-meta").evaluate((el) => el.getBoundingClientRect().bottom + window.scrollY);
            expect(end, `${href}, ${palette}, quant ${quant}`).toBeLessThanOrEqual(quant ? 165 : 260);
          }
          await openView(page, "/pair-trading");
          const panel = page.getByTestId("pt-tabpanel-screen");
          await expect(page.getByTestId("pt-chart-host")).toBeVisible();
          const top = await panel.evaluate((el) => el.getBoundingClientRect().top + window.scrollY);
          // +30 px since 19-12-26: at 1280 px the market context bar's five figures take two lines (owner: every figure
          // whole, none scrolled under the Conditions button); they need about 1,340 px for one line.
          expect(top, `${palette}, quant ${quant}`).toBeLessThanOrEqual(quant ? 275 : 370);
          const chart = await page.getByTestId("pt-chart-host").evaluate((el) => el.getBoundingClientRect().top + window.scrollY);
          expect(chart, `UI-59 chart host, ${palette}, quant ${quant}`).toBeLessThanOrEqual(quant ? 370 : 430);
        }
        await page.getByTestId("pt-scatter-toggle").click();                       // PT-UI-2b2: the scatter's stage
        await expect(page.getByTestId("pt-scatter-host")).toBeVisible();
        const hosts = page.locator('[data-testid="pt-chart-host"], [data-testid="pt-cm-scatter-host"], [data-testid="pt-scatter-host"]');
        expect(await hosts.count()).toBeGreaterThanOrEqual(2);
        for (const el of await hosts.all()) {
          await expect(el).toHaveAttribute("data-board-surface", "comparison");
          if (palette === "dusk") await expect(el).toHaveCSS("background-color", DUSK_PLOT_GROUND);
        }
      });
  }
});

// Last in this serial file: its scenarios fail and age seeded sources, and one of them is a date-dependent R1 baseline
// failure; in serial mode a failure skips every later test, so the shell and PT-UI-2a tests run first.
test.describe("Pair Trading section (Phase 09)", () => {
  test.afterEach(() => {
    inject("--restore");
  });

  test("three views, status panel and headlines beside each, selection kept across views and reload", async ({ page }) => {
    for (const v of VIEWS) {
      await openView(page, v.href);
      const nav = page.getByTestId("pt-section-nav");
      await expect(nav.locator("a")).toHaveText(VIEWS.map((x) => x.label));
      // PT-UI-2a: no lanes at the bottom of a view; the shell's one-line count (UI-46).
      await expect(page.getByTestId("pt-headlines")).toHaveCount(0);
      await expect(page.getByTestId("pt-headline-count")).toContainText("Headlines");
      await noForbiddenWords(page, `baseline ${v.label}`);
    }
    await page.goto(`/pair-trading?${LEGS}`);
    for (const v of VIEWS.slice(1)) {
      await page.getByTestId("pt-section-nav").getByRole("link", { name: v.label, exact: true }).click();
      await expect(page).toHaveURL(new RegExp(`${v.href}\\?.*long=SHIB.*short=PEPE`));
      await page.reload();
      await expect(page).toHaveURL(new RegExp(`${v.href}\\?.*long=SHIB.*short=PEPE`));
    }
  });

  test("each family's source failed: every view opens and the status panel names it unavailable since", async ({ page }) => {
    const reps = representatives();
    expect(reps.length).toBeGreaterThanOrEqual(8);
    await openView(page, "/pair-trading");
    const navBaseline = await page.getByTestId("pt-section-nav").textContent();
    for (const sid of reps) {
      inject("--fail", sid);
      for (const v of VIEWS) {
        await openView(page, v.href);
        const row = page.getByTestId(`pt-status-row-${sid}`);
        await expect(row, `${sid} on ${v.label}`).toHaveAttribute("data-state", "unavailable");
        await expect(row.locator("td").nth(4), `${sid} since on ${v.label}`).not.toHaveText("");
        await expect(page.getByTestId("pt-section-nav")).toHaveText(navBaseline ?? "");
        await noForbiddenWords(page, `${sid} failed, ${v.label}`);
      }
      inject("--restore");
    }
  });

  test("a failed area reads 'source unavailable since' with its last value", async ({ page }) => {
    const seeded = JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).conditions
      ?.coingecko_seeded;
    test.skip(seeded === false, "the CoinGecko market figures (the last value) are seeded only where DPAPI exists (Windows)");
    inject("--fail", "coingecko-global");
    await openView(page, "/pair-trading?pt_tab=conditions");          // PT-UI-2a: the strip is on the Conditions tab
    await expect(page.getByTestId("pt-conditions")).toContainText(/source unavailable since \d{4}-\d{2}-\d{2}/);
    await noForbiddenWords(page, "coingecko-global failed");
  });

  test("conversion store dropped: converted figures read conversion unavailable; nothing at a factor of 1", async ({ page }) => {
    inject("--drop", "kraken-spot");
    for (const v of VIEWS) {
      await openView(page, v.href);
      await noForbiddenWords(page, `kraken-spot dropped, ${v.label}`);
    }
    await openView(page, "/pair-trading");
    await expect(page.getByTestId("pt-status-row-kraken-spot")).toBeAttached();
    expect(await visibleText(page)).toContain("conversion unavailable");
  });

  test("a source aged past its threshold reads stale in the status panel on every view", async ({ page }) => {
    const s = sections()["binance-spot"];
    expect(s.stale_after_seconds).toBeGreaterThan(0);
    inject("--age", "binance-spot", "--by", String((s.stale_after_seconds ?? 0) + 3600));
    for (const v of VIEWS) {
      await openView(page, v.href);
      await expect(page.getByTestId("pt-status-row-binance-spot"), v.label).toHaveAttribute("data-state", "stale");
      await noForbiddenWords(page, `binance-spot stale, ${v.label}`);
    }
  });

  test("/pairs is unchanged", async ({ page }) => {
    await page.goto("/pairs");
    await expect(page).toHaveURL(/\/pairs$/);
    await expect(page.getByTestId("pairs-table")).toBeVisible();
  });
});

/** Text a reader sees in `el`: closed disclosures keep only their summary, source-text elements are left out. */
async function shownText(page: Page, testId: string): Promise<string> {
  return page.getByTestId(testId).evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("details:not([open])").forEach((d) =>
      d.querySelectorAll(":scope > :not(summary)").forEach((n) => n.remove()));
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return copy.textContent ?? "";
  });
}

// PT-UI-1 (PLAN step 11; D-P1-6): the shell, Quant Mode, the loading and failed states, UTC times and the keys, on
// the seeded stack at 1440 x 900 with the browser in Brussels time. Nothing is injected, so no restore is needed.

// PT-UI-3 (Bundle B Part 3): the Pairs and Co-movement tabs on the seeded stack.
test.describe("PT-UI-3 Pairs and Co-movement tabs", () => {
  test("Pairs: the scan of the legs and the set, sort and links; no verdict word (UI-23)", async ({ page }) => {
    const asked: string[] = [];
    page.on("request", (r) => { if (r.url().includes("/api/pair-trading/screen/pairs?")) asked.push(r.url()); });
    await openView(page, "/pair-trading?pt_tab=pairs&pt_set=MNT");
    await expect(page.getByTestId("pt-scan-table")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByTestId("pt-scan-meta")).toContainText("3 pairs of 3 coins");
    await expect(page.getByTestId(/^pt-scan-row-/)).toHaveCount(3);
    expect(new URL(asked[0]).searchParams.get("set")).toBe("SHIB,PEPE,MNT");
    await page.getByTestId("pt-scan-sort-corr_90d").click();
    await expect.poll(() => new URL(asked.at(-1)!).searchParams.get("sort")).toBe("corr_90d");
    const open = page.getByTestId("pt-scan-open-SHIB-PEPE");
    await expect(open).toHaveAttribute("href", /\/pair-trading\/pair\?long=SHIB&short=PEPE/);
    await expect(page.getByTestId("pt-scan-swap-SHIB-PEPE")).toHaveAttribute("href", /long=PEPE&short=SHIB/);
    await noForbiddenWords(page, "pairs");
  });

  test("Co-movement: the matrix with its readout, inspector links and twin table (UI-28)", async ({ page }) => {
    await openView(page, "/pair-trading?pt_tab=co-movement&pt_set=MNT");
    const stage = page.getByTestId("pt-matrix-stage");
    await expect(stage).toBeVisible({ timeout: 60_000 });
    await stage.focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByTestId("pt-matrix-cell-readout")).toContainText(" × ");
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("pt-matrix-inspector")).toBeVisible();
    await expect(page.getByTestId("pt-matrix-open-pair")).toHaveAttribute("href", /\/pair-trading\/pair\?long=/);
    await page.keyboard.press("Escape");
    await page.getByTestId("pt-matrix").getByText("Table of values").click();
    await expect(page.getByTestId("pt-matrix-table").locator("tbody tr")).toHaveCount(3);
    await page.getByTestId("pt-matrix-mode-diff").click();
    await expect(page).toHaveURL(/pt_cmd=1/);
    await expect(page.getByTestId("pt-matrix-legend")).toContainText("|Δr|");
    await noForbiddenWords(page, "co-movement");
  });
});
