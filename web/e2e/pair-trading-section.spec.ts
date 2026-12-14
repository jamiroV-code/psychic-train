/**
 * Whole-section proof (Phase 09 Step E; AC-1, AC-19, AC-20). Real browser, real Next.js pages, real FastAPI on the
 * seeded stack. Failures are injected with `api.scripts.pair_trading_seed.section` (`--fail`, `--drop`, `--age`,
 * `--restore`, guarded to the fixture root) and every test restores the seeded state. Serial, and run in its own
 * Playwright invocation, so no other spec sees an injected state. The exhaustive every-source proof is the API
 * tests (`test_section_source_failure.py`, `test_section_staleness.py`); this walk proves the wording reaches the
 * screen on all three views.
 */
import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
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
  await page.goto(`${href}?${LEGS}`);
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

test.describe("Pair Trading section (Phase 09)", () => {
  test.afterEach(() => {
    inject("--restore");
  });

  test("three views, status panel and headlines beside each, selection kept across views and reload", async ({ page }) => {
    for (const v of VIEWS) {
      await openView(page, v.href);
      const nav = page.getByTestId("pt-section-nav");
      await expect(nav.locator("a")).toHaveText(VIEWS.map((x) => x.label));
      await expect(page.getByTestId("pt-headlines")).toBeAttached();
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
    inject("--fail", "coingecko-global");
    await openView(page, "/pair-trading");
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
      await expect(note).toContainText("The chart did not load: the server did not answer within 10 s.", { timeout: 15_000 });
      const shown = await shownText(page, "pt-screen-error");
      expect(shown).toMatch(/\(\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\)/);
      for (const bad of ["API request", "ms:", "/api/"]) expect(shown).not.toContain(bad);
      await expect(note.locator("details")).not.toHaveAttribute("open", /.*/);
      await expect(note.locator("summary")).toHaveText("Technical details");
      await expect(note.getByRole("button", { name: "Retry" })).toBeVisible();
      await expect(page.getByTestId("pt-since-SHIB")).toHaveText("not loaded");
    });

  test("every time the section prints ends in UTC, with the browser in Brussels (UI-60)", async ({ page }) => {
    for (const href of ["/pair-trading", "/pair-trading/pair"]) {
      await openView(page, href);
      await expect(page.getByTestId("pt-headlines-updated")).not.toHaveText(/not yet/);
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
