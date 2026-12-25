/**
 * End-to-end proof for the coin drawer's "Unlocks and supply" block (Phase 06 Stage 2a).
 *
 * Real browser, real Next.js page, real FastAPI `/api/pair-trading/supply/*` routes over the archive days the
 * seeder wrote through the real archive writer (`api/scripts/pair_trading_seed/supply.py`). Expected figures are
 * the manifest's hand-worked FIL values (web/e2e/.pair-trading-manifest.json, generated, never committed).
 */
import { expect, test } from "./test-base";
import type { Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

interface SupplyFacts {
  fil: {
    symbol: string; event: string; pct_circulating: number; pct_max_supply: number; usd_value: number;
    usd_vs_average_daily_volume: number; price_date: string; supply_date: string;
  };
  ids: { circ_missing: string; missing_day: string };
  gap: { start: string; end: string; days: number };
  treasury_seeded: boolean;                                            // Phase 06 Stage 2b
  supply_seeded: boolean;                                              // the encrypted supply day (DPAPI, Windows)
  evidence: { borrow: Record<string, [string, boolean | null, string | null]> };
}

function facts(): SupplyFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).supply;
}

// Same list as api/tests/pair_trading/no_verdict.py (VALUE_WORDS); case-insensitive substring.
const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

async function openDrawer(page: Page, symbol: string) {
  await page.goto("/pair-trading");
  await page.getByTestId(`pt-detail-${symbol}`).click();
  await page.getByTestId("pt-coin-drawer-supply").locator("summary").click();   // Bundle B: a drawer disclosure
  await expect(page.getByTestId("pt-supply-block")).toBeVisible();
  await expect(page.getByTestId("pt-supply-curation")).toBeVisible();
}

const USD = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

test.describe("/pair-trading coin drawer: unlocks and supply", () => {
  test("the four measures show the manifest's values under their names", async ({ page }) => {
    test.skip(!facts().supply_seeded, "the supply day is seeded only where DPAPI exists (Windows)");
    const f = facts().fil;
    await openDrawer(page, f.symbol);
    const cell = (k: string) => page.getByTestId(`pt-supply-m-${f.event}-${k}`);
    await expect(cell("pct_circulating")).toContainText(`${f.pct_circulating.toFixed(3)}%`);
    await expect(cell("pct_circulating")).toContainText(`via CoinGecko ${f.supply_date}`);
    await expect(cell("pct_max_supply")).toContainText(`${f.pct_max_supply.toFixed(3)}%`);
    await expect(cell("usd_value")).toContainText(`US$${USD.format(f.usd_value)}`);
    await expect(cell("usd_value")).toContainText(`close ${f.price_date}`);
    await expect(cell("usd_vs_average_daily_volume"))
      .toContainText(`${f.usd_vs_average_daily_volume.toFixed(3)} × 30-day average daily volume`);
    const head = page.getByTestId("pt-supply-events").locator("thead");
    for (const name of ["% of circulating supply", "% of maximum supply", "US-dollar value", "vs average daily volume"]) {
      await expect(head).toContainText(name);
    }
  });

  test("kinds, flags, reconstructed label, revisions and the archive gap", async ({ page }) => {
    const { fil, gap } = facts();
    await openDrawer(page, fil.symbol);
    const id = (e: string) => fil.event.replace("team-cliff", e);
    await expect(page.getByTestId(`pt-supply-kind-${id("team-cliff")}`)).toHaveText("one-off release");
    await expect(page.getByTestId(`pt-supply-kind-${id("step")}`)).toHaveText("step change");
    await expect(page.getByTestId(`pt-supply-kind-${id("pub")}`)).toHaveText("as published");
    await expect(page.getByTestId("pt-supply-unclassified")).toContainText("1 event shown as published");
    await expect(page.getByTestId(`pt-supply-flags-${id("pub")}`)).toContainText("treasury transfer: yes");
    await expect(page.getByTestId(`pt-supply-flags-${id("relock")}`)).toContainText("re-locked: yes");
    await expect(page.getByTestId(`pt-supply-reconstructed-${id("past")}`))
      .toContainText("reconstructed from the schedule as published on");
    await expect(page.getByTestId(`pt-supply-rev-${id("grows")}-resized`)).toContainText("1,000,000 → 2,500,000");
    await expect(page.getByTestId(`pt-supply-rev-${id("moves")}-moved`)).toContainText("first seen");
    await expect(page.getByTestId(`pt-supply-rev-${id("comes")}-added`)).toBeVisible();
    await expect(page.getByTestId(`pt-supply-rev-${id("goes")}-removed`)).toBeVisible();
    const g = page.getByTestId(`pt-supply-gap-${gap.start}`);
    await expect(g).toHaveAttribute("data-kind", "archive_gap");
    await expect(g).toHaveText(`archive gap: ${gap.start} to ${gap.end} (${gap.days} days, not filled)`);
  });

  test("a missing input reads unavailable while its neighbours show numbers", async ({ page }) => {
    test.skip(!facts().supply_seeded, "the supply day is seeded only where DPAPI exists (Windows)");
    const { ids } = facts();
    await openDrawer(page, "SUI");
    await expect(page.getByTestId(`pt-supply-m-${ids.circ_missing}-pct_circulating`))
      .toHaveText("input unavailable: circulating supply missing");
    await expect(page.getByTestId(`pt-supply-m-${ids.circ_missing}-pct_max_supply`)).toContainText("%");
    await expect(page.getByTestId(`pt-supply-m-${ids.circ_missing}-usd_value`)).toContainText("US$");
    await openDrawer(page, "QNT");
    await expect(page.getByTestId(`pt-supply-m-${ids.missing_day}-usd_vs_average_daily_volume`))
      .toHaveText("input unavailable: 1 day missing");
  });

  for (const [symbol, phrase] of [
    ["XLM", "no unlock schedule published by the project (checked"],
    ["ZRO", "not yet researched"],
    ["LTC", "awaiting review"],
    ["BCH", "no schedule file for this coin"],
  ]) {
    test(`no unlock schedule in the source with its reason (${symbol})`, async ({ page }) => {
      await openDrawer(page, symbol);
      await expect(page.getByTestId("pt-supply-curation")).toContainText(`no unlock schedule in the source: ${phrase}`);
      await expect(page.getByTestId("pt-supply-events")).toHaveCount(0);
    });
  }

  test("continuous emission shows its yearly row and no dated event", async ({ page }) => {
    await openDrawer(page, "LINK");
    await expect(page.getByTestId("pt-supply-curation")).toContainText("no dated unlock event");
    await expect(page.locator("[data-testid^='pt-supply-rate-']")).toContainText("1,000,000 per year");
  });

  test("no navigation link added and no listed word outside source text", async ({ page }) => {
    await openDrawer(page, facts().fil.symbol);
    const nav = page.getByRole("navigation", { name: "Main" });
    await expect(nav.getByRole("link", { name: /unlock|supply/i })).toHaveCount(0);
    const text = await page.getByTestId("pt-supply-block").evaluate((el) => {
      const copy = el.cloneNode(true) as HTMLElement;
      copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
      return (copy.textContent ?? "").toLowerCase();
    });
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
  });

  // --- Phase 06 Stage 2b: borrow and holdings ---------------------------------------------------------------------
  test("the Bybit borrow sample is dated with its labels; borrowable=false shown as stated", async ({ page }) => {
    const { fil, evidence } = facts();
    await openDrawer(page, fil.symbol);
    const row = page.locator("[data-testid='pt-evidence-borrow-bybit-margin']");
    await expect(row).toContainText("Bybit hourly borrow rate (No VIP)");
    await expect(row).toContainText("per hour");
    await expect(row).toContainText("per-account borrow cap: 20,000");
    await expect(row).toContainText("borrowable: yes");
    await expect(row).toContainText(`sample of ${evidence.borrow.FIL[2]}`);
    await openDrawer(page, "SUI");
    await expect(page.getByTestId("pt-evidence-borrow-bybit-margin")).toContainText("borrowable: no");
  });

  test("an unlisted coin reads not covered; treasury names its state; not-built families are named", async ({ page }) => {
    await openDrawer(page, "QNT");
    await expect(page.getByTestId("pt-evidence-borrow-bybit-margin")).toContainText("not covered");
    for (const entity of ["companies", "governments"]) {
      // no seed coin is a docs-listed treasury coin, seeded on Windows or not (bitcoin rows are checked by the seeder)
      await expect(page.getByTestId(`pt-evidence-treasury-${entity}`)).toContainText("via CoinGecko: not covered");
    }
    await expect(page.getByTestId("pt-evidence-not-built"))
      .toHaveText("staking, exchange balances, labelled wallet transfers, buyback and burn: not built: no approved source");
    await expect(page.getByTestId("pt-evidence-block").getByTestId("pt-coingecko-attribution")).toHaveCount(0);
    const text = (await page.getByTestId("pt-evidence-block").textContent() ?? "").toLowerCase();
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
    expect(text).not.toMatch(/short interest|supply shock|available supply/);
  });
});
