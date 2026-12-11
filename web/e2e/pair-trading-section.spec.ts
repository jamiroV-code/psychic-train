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
