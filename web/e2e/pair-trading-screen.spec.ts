/**
 * End-to-end proof for /pair-trading (Phase 01: coin list, identity cells, narrative filter, legs, status panel).
 *
 * Real browser, real Next.js pages, real FastAPI `/api/pair-trading/*` routes. `seed_e2e_pair_trading.py` writes
 * the universe snapshot and fixture identity and source registries through the real writers, runs the real
 * analytics and refuses to start the server if a designed state did not come out. Counts and dates are read from
 * its manifest (web/e2e/.pair-trading-manifest.json, generated, never committed).
 */
import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

interface UniverseFacts {
  as_of: string;
  count: number;
  narrative: string;
  narrative_count: number;
  unassigned_count: number;
  sources: string[];
}

// Read lazily: the webServer seeder writes the manifest after the spec files are collected.
function facts(): UniverseFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).universe;
}

// Same list as api/tests/pair_trading/no_verdict.py (VALUE_WORDS); case-insensitive substring.
const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

test.describe("/pair-trading", () => {
  test("should open /pair-trading from the nav and leave /pairs unchanged", async ({ page }) => {
    await page.goto("/pairs");
    const nav = page.getByRole("navigation", { name: "Main" });
    await expect(nav.getByRole("link", { name: "Pairs", exact: true })).toHaveAttribute("aria-current", "page");
    await nav.getByRole("link", { name: "Pair Trading" }).click();
    await expect(page).toHaveURL(/\/pair-trading$/);
    await expect(page.getByRole("heading", { level: 1, name: "Pair Trading" })).toBeVisible();
    await expect(nav.getByRole("link", { name: "Pair Trading" })).toHaveAttribute("aria-current", "page");
    await expect(nav.getByRole("link", { name: "Pairs", exact: true })).not.toHaveAttribute("aria-current", "page");
  });

  test("shows count and list date; the no-market coin is listed with its phrase", async ({ page }) => {
    const f = facts();
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-count")).toHaveText(String(f.count));
    await expect(page.getByTestId("pt-list-date")).toHaveText(f.as_of);
    await expect(page.getByTestId("pt-total")).toHaveText(String(f.count));
    await expect(page.getByTestId("pt-price-source-QZX")).toHaveText("no market data source");
    await expect(page.getByTestId("pt-cell-QZX-binance-usdm")).toHaveText("no market data source");
  });

  test("unverified cell shows no market name or figure; rename marker; unit factor", async ({ page }) => {
    await page.goto("/pair-trading");
    const unverified = page.getByTestId("pt-cell-PUMP-binance-usdm");
    await expect(unverified).toHaveText("identity unverified");
    await expect(unverified).not.toContainText("PUMPUSDT");
    await expect(unverified).not.toContainText(/\d/);
    await expect(page.getByTestId("pt-cell-PUMP-bybit-linear")).toContainText("PUMPFUNUSDT");
    await expect(page.getByTestId(/^pt-coin-row-POL$/)).toHaveCount(1);
    await expect(page.getByTestId("pt-rename-POL")).toHaveText("renamed from MATIC");
    await expect(page.getByTestId("pt-cell-POL-binance-usdm")).toHaveText("legacy market, identity unverified");
    await expect(page.getByTestId("pt-unit-factor-SHIB-binance-usdm")).toContainText("unit factor 1000");
    await expect(page.getByTestId("pt-cell-MNT-bybit-linear")).toContainText("USD");
    await expect(page.getByTestId("pt-cell-PEPE-hyperliquid-perp")).toContainText("USDC");
  });

  test("should filter by narrative and list Unassigned coins", async ({ page }) => {
    const f = facts();
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-shown")).toHaveText(String(f.count));
    await page.getByTestId(`pt-narr-${f.narrative}`).click();
    await expect(page.getByTestId("pt-shown")).toHaveText(String(f.narrative_count));
    await expect(page.getByTestId("pt-hidden")).toHaveText(String(f.count - f.narrative_count));
    await page.getByTestId(`pt-narr-${f.narrative}`).click();
    await page.getByTestId("pt-narr-unassigned").click();
    await expect(page.getByTestId("pt-shown")).toHaveText(String(f.unassigned_count));
    await expect(page.getByTestId("pt-coin-row-QZX")).toBeVisible();
    await expect(page).toHaveURL(/narr=unassigned/);
  });

  test("leg selection persists across reload", async ({ page }) => {
    await page.goto("/pair-trading");
    await page.getByTestId("pt-choose-long-SHIB").click();
    await expect(page).toHaveURL(/long=SHIB/);
    await page.getByTestId("pt-choose-short-PEPE").click();
    await expect(page).toHaveURL(/long=SHIB&short=PEPE/);
    await page.reload();
    await expect(page.getByTestId("pt-long-leg")).toContainText("Long leg: SHIB");
    await expect(page.getByTestId("pt-short-leg")).toContainText("Short leg: PEPE");
  });

  test("the identity drawer shows evidence and lineage", async ({ page }) => {
    await page.goto("/pair-trading");
    await page.getByTestId("pt-detail-POL").click();
    await expect(page.getByTestId("pt-coin-detail-markets")).toContainText("POLUSDT");
    await expect(page.getByTestId("pt-coin-detail-markets")).toContainText("venue-announcement");
    await expect(page.getByTestId("pt-coin-detail-lineage")).toContainText("Renamed from MATIC");
  });

  test("the status panel lists each source with a state", async ({ page }) => {
    const f = facts();
    await page.goto("/pair-trading");
    await page.getByText(/^Sources \(/).click();
    for (const id of f.sources) {
      await expect(page.getByTestId(`pt-status-row-${id}`)).toBeVisible();
    }
    await expect(page.getByTestId("pt-status-row-binance-usdm")).toContainText("not collected yet");
    await expect(page.getByTestId("pt-status-row-defillama-emissions")).toContainText("not approved");
    await expect(page.getByTestId("pt-status-row-attention-universe")).toContainText("ok");
  });

  test("nothing unbuilt is shown and the visible text carries no verdict word", async ({ page }) => {
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-coin-table")).toBeVisible();
    await page.getByText(/^Sources \(/).click();
    await expect(page.getByTestId("pt-section-nav")).toHaveCount(0);
    // Phase 01 has no panel: no sub-heading, chart, headline, supply or conditions element.
    await expect(page.locator("main h2, main h3")).toHaveCount(0);
    await expect(page.locator("main canvas, main svg")).toHaveCount(0);
    await expect(page.locator('main [data-testid^="pt-chart"], main [data-testid^="pt-headline"]')).toHaveCount(0);
    await expect(page.locator('main [data-testid^="pt-supply"], main [data-testid^="pt-conditions"]')).toHaveCount(0);
    await expect(page.locator("main").getByText(/coming soon/i)).toHaveCount(0);
    const text = await page.locator("main").evaluate((el) => {
      const copy = el.cloneNode(true) as HTMLElement;
      copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
      return (copy.textContent ?? "").toLowerCase();
    });
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
  });
});
