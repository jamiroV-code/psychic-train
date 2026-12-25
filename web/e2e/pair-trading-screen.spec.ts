/**
 * End-to-end proof for /pair-trading (Phase 01: coin list, identity cells, narrative filter, legs, status panel).
 *
 * Real browser, real Next.js pages, real FastAPI `/api/pair-trading/*` routes. `seed_e2e_pair_trading.py` writes
 * the universe snapshot and fixture identity and source registries through the real writers, runs the real
 * analytics and refuses to start the server if a designed state did not come out. Counts and dates are read from
 * its manifest (web/e2e/.pair-trading-manifest.json, generated, never committed).
 */
import { expect, humanHover, test } from "./test-base";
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

async function visibleText(page: import("@playwright/test").Page): Promise<string> {
  return page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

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
    await page.goto("/pair-trading?pt_cols=3");                      // PT-UI-2b2: venue and price cells are group 3
    await expect(page.getByTestId("pt-count")).toHaveText(String(f.count));
    await expect(page.getByTestId("pt-list-date")).toHaveText(f.as_of);
    await expect(page.getByTestId("pt-total")).toHaveText(String(f.count));
    await expect(page.getByTestId("pt-price-source-QZX")).toHaveText("no market data source");
    await expect(page.getByTestId("pt-cell-QZX-binance-usdm")).toHaveText("no market data source");
  });

  test("unverified cell shows no market name or figure; rename marker; unit factor", async ({ page }) => {
    await page.goto("/pair-trading?pt_cols=3");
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
    await expect(page.getByTestId("pt-shown")).toHaveText(String(f.count));   // the URL settles before the next chip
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
    await page.getByTestId("pt-coin-drawer-identity").locator("summary").click();  // Bundle B: a drawer disclosure
    await expect(page.getByTestId("pt-coin-detail-markets")).toContainText("POLUSDT");
    await expect(page.getByTestId("pt-coin-detail-markets")).toContainText("venue announcement");
    await expect(page.getByTestId("pt-coin-detail-lineage")).toContainText("Renamed from MATIC");
  });

  test("the coin drawer opens and closes without losing scroll or sort; focus returns (UI-19)", async ({ page }) => {
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-since-TRX")).toBeVisible();   // the screen has loaded: the sort has values
    await page.getByTestId("pt-sort-since").click();
    await expect(page.getByTestId("pt-list-order")).toContainText("sorted by Since anchor");
    const order = () => page.getByTestId("pt-coin-table").locator("tbody tr")
      .evaluateAll((rows) => rows.map((r) => (r as HTMLElement).dataset.ptSymbol));
    const before = await order();
    const opener = page.getByTestId("pt-detail-POL");
    await opener.scrollIntoViewIfNeeded();
    const y = await page.evaluate(() => window.scrollY);
    await opener.click();
    await expect(page.getByTestId("pt-coin-drawer")).toBeVisible();
    await expect(page).toHaveURL(/pt_coin=POL/);
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("pt-coin-drawer")).toHaveCount(0);
    await expect(page).not.toHaveURL(/pt_coin=/);
    await expect(opener).toBeFocused();
    expect(await order()).toEqual(before);
    expect(Math.abs((await page.evaluate(() => window.scrollY)) - y)).toBeLessThanOrEqual(2);
  });

  test("under 768 px the drawer is a bottom sheet with no sideways page scroll; at 1440 x 900 its closed content fits 1.5 viewports (UI-19, UI-64)",
    async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 812 });
      // The page itself is wider than 375 px today (the site rail, the "As known on" form and the status table; the
      // responsive slice, Timetable Slice 7 and PT-UI-5). The drawer must add no width of its own.
      await page.goto("/pair-trading");
      await expect(page.getByTestId("pt-coin-table")).toBeVisible();
      const pageWidth = await page.evaluate(() => document.documentElement.scrollWidth);
      await page.goto("/pair-trading?pt_coin=POL");
      const sheet = page.getByTestId("pt-coin-drawer");
      await expect(sheet).toBeVisible();
      await page.getByTestId("pt-coin-drawer-identity").locator("summary").click();
      await expect(page.getByTestId("pt-coin-detail-markets")).toBeVisible();
      const box = (await sheet.boundingBox())!;
      expect(box.y + box.height).toBeGreaterThanOrEqual(811);                     // anchored to the bottom
      expect(box.height).toBeLessThanOrEqual(812 * 0.85 + 1);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(pageWidth);
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(375);
      const wide = await sheet.evaluate((el) => [...el.querySelectorAll("*")]
        .filter((n) => n.getBoundingClientRect().right > el.getBoundingClientRect().right + 1).length);
      expect(wide).toBe(0);
      const links = page.getByTestId("pt-coin-detail-markets").getByRole("link");
      for (const t of await links.allTextContents()) expect(t).not.toMatch(/https?:\/\//);   // named, never raw
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto("/pair-trading?pt_coin=POL");
      const body = page.getByTestId("pt-coin-drawer-body");
      await expect(body).toBeVisible();
      expect((await body.boundingBox())!.height).toBeLessThanOrEqual(900 * 1.5);
      expect((await sheet.boundingBox())!.width).toBeLessThanOrEqual(420);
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
    // Narrowed by Phase 03 (F8) and Phase 04: the sub-navigation lists Screen and Pair. Still unbuilt here: ratio,
    // headline, supply and conditions elements; "Open in Pair view" needs both legs, and none is chosen.
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-coin-table")).toBeVisible();
    await page.getByText(/^Sources \(/).click();
    await expect(page.getByTestId("pt-section-nav").locator("a")).toHaveText(["Screen", "Pair", "Timeline"]);
    await expect(page.getByTestId("pt-section-nav").locator('a[aria-current="page"]')).toHaveText("Screen");
    await expect(page.locator('main [data-testid^="pt-ratio"]')).toHaveCount(0);
    await expect(page.getByTestId("pt-headlines")).toHaveCount(0);   // PT-UI-2a: the lanes moved to the Headlines tab
    await expect(page.getByTestId("pt-headline-count")).toBeVisible();   // the shell's one-line count instead
    await expect(page.locator('main [data-testid^="pt-supply"]')).toHaveCount(0);   // Phase 08 builds the conditions strip
    await expect(page.locator("main").getByText(/open in pair view/i)).toHaveCount(0);
    await expect(page.locator("main").getByText(/coming soon/i)).toHaveCount(0);
    await expect(page.locator("main").getByText(/mockup|what is real on this image/i)).toHaveCount(0);
    const text = await visibleText(page);
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
  });
});

// --- Phase 03: Screen view and co-movement with BTC ---------------------------------------------------------------

interface ScreenFacts {
  anchor: string;
  anchor_resolved: string;
  manifest_coin: string;
  hand: Record<string, { usd: number; btc: number; peak: number; end: number }>;
  screen: { coverage: { total: number }; usd: number; btc: number; own_start: Record<string, string> };
  co_movement: {
    rows: Record<string, { r: number | null; low: number | null; high: number | null; beta: number | null }>;
    btc_vol: Record<string, number | null>;
  };
}

function screenFacts(): ScreenFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).screen;
}

// Same formatting as web/lib/pair-trading/screen-lines.ts and co-movement.ts.
function pct(v: number): string {
  const s = Math.abs(v * 100).toFixed(2);
  return s === "0.00" ? "0.00%" : `${v > 0 ? "+" : "-"}${s}%`;
}
const vol = (v: number) => `${(v * 100).toFixed(2)}%`;

// REF 13 co-movement list; "Past data only; not a forecast." is the one allowed "forecast".
const COMOVE_WORDS = ["decoupl", "decorrelat", "alpha", "opportunit", "strong", "weak", "will move", "likely"];

test.describe("/pair-trading Screen (Phase 03)", () => {
  test("defaults: This month, 1h, US dollars, Returns since anchor, no leg; the URL stays clean", async ({ page }) => {
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-counts")).toBeVisible();
    for (const id of ["pt-anchor-month", "pt-tf-1h", "pt-mode-usd"]) {
      await expect(page.getByTestId(id)).toHaveAttribute("aria-pressed", "true");
    }
    await expect(page.getByTestId("pt-chart-tab-returns")).toHaveAttribute("aria-selected", "true");
    await expect(page.locator('[data-testid^="pt-choose-"][aria-pressed="true"]')).toHaveCount(0);   // no leg
    expect(new URL(page.url()).search).toBe("");
    await expect(page.getByTestId("pt-anchor-resolved")).toHaveText(/^= \d{4}-\d{2}-01 00:00 UTC$/);
  });

  test("each anchor choice updates the URL and the printed anchor time", async ({ page }) => {
    await page.goto("/pair-trading");
    await page.getByTestId("pt-anchor-week").click();
    await expect(page).toHaveURL(/anchor=week/);
    const monday = new Date();
    monday.setUTCDate(monday.getUTCDate() - ((monday.getUTCDay() + 6) % 7));
    await expect(page.getByTestId("pt-anchor-resolved")).toHaveText(`= ${monday.toISOString().slice(0, 10)} 00:00 UTC`);
    await page.getByTestId("pt-anchor-day").click();
    await expect(page).toHaveURL(/anchor=day/);
    await expect(page.getByTestId("pt-anchor-resolved")).toHaveText(`= ${new Date().toISOString().slice(0, 10)} 00:00 UTC`);
    await page.getByTestId("pt-anchor-more").locator("summary").click();    // PT-UI-2b2: "Last n bars" is behind More
    await page.getByTestId("pt-anchor-bars-n").fill("6");
    await page.getByTestId("pt-anchor-bars").click();
    await expect(page).toHaveURL(/anchor=bars:6/);
  });

  test("the manifest coin's listed percent equals the hand-computed value in both modes", async ({ page }) => {
    const f = screenFacts();
    await page.goto(`/pair-trading?anchor=${f.anchor}`);
    await expect(page.getByTestId(`pt-since-${f.manifest_coin}`)).toContainText(pct(f.hand[f.manifest_coin].usd));
    await page.getByTestId("pt-mode-btc").click();
    await expect(page).toHaveURL(/mode=btc/);
    await expect(page.getByTestId(`pt-since-${f.manifest_coin}`)).toContainText(pct(f.hand[f.manifest_coin].btc));
    await expect(page.getByTestId("pt-caption")).toContainText("(1 + coin return) ÷ (1 + BTC return) − 1");
  });

  test("late start, anchor not covered, break and outlier", async ({ page }) => {
    const f = screenFacts();
    await page.goto(`/pair-trading?anchor=${f.anchor}`);
    await expect(page.getByTestId("pt-own-start-LTC")).toContainText(
      `own start date ${f.screen.own_start.LTC}, not the same period as the other coins`);
    await expect(page.getByTestId("pt-unavailable-list")).not.toContainText("LTC");
    const zec = page.getByTestId("pt-unavailable-ZEC");
    await expect(zec).toHaveAttribute("data-state", "anchor-not-covered");
    await expect(page.getByTestId("pt-unavailable-list")).toContainText(/anchor not covered \d+: /);
    await expect(zec).not.toContainText(/late|listing|started/i);
    await expect(page.getByTestId("pt-own-start-list")).not.toContainText("ZEC");
    const series = JSON.parse((await page.getByTestId("pt-chart").getAttribute("data-series")) ?? "[]") as
      { symbol: string; values: (number | null)[] }[];
    const bch = series.find((s) => s.symbol === "BCH")!.values;
    // breaks inside the line; trailing nulls are hours after the seed's newest bar (the API reads the wall clock)
    const lastValue = bch.map((v, i) => (v === null ? -1 : i)).reduce((m, i) => Math.max(m, i), -1);
    const nulls = bch.map((v, i) => (v === null ? i : -1)).filter((i) => i > 0 && i < lastValue);
    expect(nulls.length).toBe(2);
    expect(bch[nulls[0] - 1]).not.toBeNull();
    expect(bch[nulls[1] + 1]).not.toBeNull();
    expect(series.every((s) => s.values.every((v) => v === null || Math.abs(v) < 10))).toBe(true);   // fractions
    await expect(page.getByTestId("pt-clipped-ZRO")).toHaveText(
      `ZRO peak ${pct(f.hand.ZRO.peak)} / end ${pct(f.hand.ZRO.end)}`);
    await expect(page.getByTestId("pt-chart")).not.toContainText("$");
  });

  test("legs from the row buttons label and colour their lines; counts add up and follow the filter",
    async ({ page }) => {
      const f = screenFacts();
      await page.goto(`/pair-trading?anchor=${f.anchor}`);
      await page.getByTestId("pt-choose-long-TRX").click();
      await expect(page).toHaveURL(/long=TRX/);                        // the second leg reads the URL the first wrote
      await page.getByTestId("pt-choose-short-ADA").click();
      await expect(page.getByTestId("pt-line-label-TRX")).toContainText("TRX long");
      await expect(page.getByTestId("pt-line-label-TRX")).toHaveAttribute("data-kind", "long");
      await expect(page.getByTestId("pt-line-label-ADA")).toContainText("ADA short");
      await expect(page.getByTestId("pt-counts")).toContainText(`= ${f.screen.coverage.total}`);
      const sum = (t: string) => [...t.matchAll(/(?:Drawn|by you|filter|unavailable) (\d+)/g)]
        .reduce((a, m) => a + Number(m[1]), 0);
      expect(sum((await page.getByTestId("pt-counts").textContent()) ?? "")).toBe(f.screen.coverage.total);
      await page.getByTestId("pt-narr-layer-1").click();
      await expect(page.getByTestId("pt-counts")).not.toContainText("hidden by narrative filter 0 ");
      expect(sum((await page.getByTestId("pt-counts").textContent()) ?? "")).toBe(f.screen.coverage.total);
    });

  test("hiding one coin removes its line and the counts name it as hidden by you", async ({ page }) => {
    const f = screenFacts();
    await page.goto(`/pair-trading?anchor=${f.anchor}`);
    await expect(page.getByTestId("pt-counts")).toContainText("hidden by you 0");
    await page.getByTestId("pt-toggle-SUI").click();
    await expect(page.getByTestId("pt-counts")).toContainText("hidden by you 1");
    const series = JSON.parse((await page.getByTestId("pt-chart").getAttribute("data-series")) ?? "[]") as
      { symbol: string }[];
    expect(series.map((s) => s.symbol)).not.toContain("SUI");
  });

  test("reload keeps anchor, interval and mode", async ({ page }) => {
    await page.goto("/pair-trading");
    await page.getByTestId("pt-anchor-week").click();
    await expect(page).toHaveURL(/anchor=week/);
    await page.getByTestId("pt-tf-4h").click();
    await expect(page).toHaveURL(/tf=4h/);
    await page.getByTestId("pt-mode-btc").click();
    await expect(page).toHaveURL(/anchor=week&tf=4h&mode=btc/);
    await page.reload();
    for (const id of ["pt-anchor-week", "pt-tf-4h", "pt-mode-btc"]) {
      await expect(page.getByTestId(id)).toHaveAttribute("aria-pressed", "true");
    }
  });

  test("Powered by CoinGecko is shown once with its link", async ({ page }) => {
    await page.goto("/pair-trading");
    const link = page.getByRole("link", { name: "Powered by CoinGecko" });
    await expect(link).toHaveCount(1);
    await expect(link).toHaveAttribute("href", "https://www.coingecko.com");
  });

  test("K1: the status panel shows the collection block with a source, gaps, conversion and the budget wording",
    async ({ page }) => {
      await page.goto("/pair-trading");
      await page.getByTestId("pt-collection").locator("summary").first().click();
      await expect(page.getByTestId("pt-coll-source-binance-spot")).toContainText("Binance");
      await expect(page.getByTestId("pt-coll-source-binance-spot")).toContainText(/gap/i);
      await expect(page.getByTestId("pt-coll-fx-USDT")).toBeVisible();
      await expect(page.getByTestId("pt-coll-host-api.binance.com")).toContainText(
        "no monthly limit (per-minute limit only)");
    });

  test("co-movement tab: URL, cm control, manifest values, BTC vol, not-enough-history, legs, drawer",
    async ({ page }) => {
      const f = screenFacts();
      const trx = f.co_movement.rows.TRX;
      await page.goto("/pair-trading?pt_cols=2");                    // PT-UI-2b2: the co-movement columns are group 2
      await page.getByTestId("pt-chart-tab-co-movement").click();
      await expect(page).toHaveURL(/chart=co-movement/);
      await page.reload();
      await expect(page.getByTestId("pt-chart-tab-co-movement")).toHaveAttribute("aria-selected", "true");
      await expect(page.getByTestId("pt-cm-scatter")).toBeVisible();
      await expect(page.getByTestId("pt-cm-corr-TRX")).toContainText(  // the track's "· of n coins" follows (D-P2b2-3)
        `${trx.r!.toFixed(2)} (${trx.low!.toFixed(2)}–${trx.high!.toFixed(2)})`);
      await expect(page.getByTestId("pt-track-corr-TRX-value")).toHaveText(trx.r!.toFixed(2));
      await expect(page.getByTestId("pt-cm-corr-TRX")).toContainText(/· of \d+ coins$/);
      await expect(page.getByTestId("pt-cm-beta-TRX")).toContainText(trx.beta!.toFixed(2));
      await expect(page.getByTestId("pt-btc-vol")).toHaveText(
        `BTC vol 7d ${vol(f.co_movement.btc_vol["7d"]!)}/day · 90d ${vol(f.co_movement.btc_vol["90d"]!)}/day`);
      await expect(page.getByTestId("pt-cm-not-drawn-ADA")).toContainText("not enough history");
      await page.getByTestId("pt-sort-corr").click();
      const order = await page.getByTestId(/^pt-coin-row-/).evaluateAll((rows) => rows.map((r) =>
        (r as HTMLElement).dataset.testid!.replace("pt-coin-row-", "")));
      const withValue = Object.entries(f.co_movement.rows).filter(([, r]) => r.r !== null).map(([s]) => s);
      expect(order.indexOf("ADA")).toBeGreaterThan(Math.max(...withValue.map((s) => order.indexOf(s))));
      await page.getByTestId("pt-cm-select").selectOption("4h-90d");
      await expect(page).toHaveURL(/cm=4h-90d/);
      await expect(page.getByTestId("pt-sort-corr")).toHaveText("Corr. of returns with BTC, 90d (95% range)");
      await page.getByTestId("pt-choose-long-TRX").click();
      await expect(page).toHaveURL(/long=TRX/);
      await expect(page.getByTestId("pt-sort-leg")).toHaveText("Co-movement with TRX");
      await expect.poll(async () => JSON.parse((await page.getByTestId("pt-cm-scatter")
        .getAttribute("data-dots")) ?? "[]").find((d: { symbol: string }) => d.symbol === "TRX")?.kind).toBe("long");
      await page.getByTestId("pt-detail-TRX").click();
      await page.getByTestId("pt-coin-drawer-comove").locator("summary").click();   // Bundle B: a drawer disclosure
      await expect(page.getByTestId("pt-cm-grid")).toBeVisible();
      await expect(page.getByTestId("pt-cm-sparkline")).toBeVisible();
      await expect(page.getByTestId("pt-cm-change")).toContainText("Change vs 90d");
      const text = (await visibleText(page)).replace("past data only; not a forecast.", "");
      expect([...FORBIDDEN_WORDS, ...COMOVE_WORDS].filter((w) => text.includes(w))).toEqual([]);
    });

  test("returns tab visible text has no forbidden or co-movement word", async ({ page }) => {
    const f = screenFacts();
    await page.goto(`/pair-trading?anchor=${f.anchor}`);
    await expect(page.getByTestId("pt-counts")).toBeVisible();
    const text = await visibleText(page);
    expect([...FORBIDDEN_WORDS, ...COMOVE_WORDS].filter((w) => text.includes(w))).toEqual([]);
  });
});

// --- Phase 08: market measures strip and CoinGecko figures ----------------------------------------------------------

interface ConditionsFacts {
  tf: string;
  coingecko_seeded: boolean;
  btc_1h: { distance_pct: number; bar_time: string };
  short_interval: string;
  no_market: string;
  market_coin: string;
}

function conditionsFacts(): ConditionsFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).conditions;
}

// Same formatting as web/components/pair-trading/conditions/ConditionsStrip.tsx (`pct`).
const condPct = (v: number) => `${v >= 0 ? "+" : ""}${v.toFixed(2)}%`;
// Step 0.4 list (Phase 08): no state name, no good or bad wording, no timeframe suggestion.
const STATE_WORDS = ["regime", "risk-on", "risk-off", "trending", "choppy", "favourable", "good", "bad", "strong",
  "weak", "fast", "slow", "recommended", "best timeframe"];

test.describe("/pair-trading market measures (Phase 08)", () => {
  test("the strip shows the manifest BTC figure, a dated value per number and not enough history at 1d", async ({ page }) => {
    const f = conditionsFacts();
    await page.goto("/pair-trading?pt_tab=conditions");                  // PT-UI-2a: the strip is on the Conditions tab
    const strip = page.getByTestId("pt-conditions");
    await expect(page.getByTestId("pt-cond-btc-1h-value")).toHaveText(condPct(f.btc_1h.distance_pct));
    await expect(page.getByTestId("pt-cond-btc-1h-date")).toHaveText(f.btc_1h.bar_time.slice(0, 16).replace("T", " ") + " UTC");
    await expect(page.getByTestId(`pt-cond-btc-${f.short_interval}-value`)).toHaveText("not enough history");
    for (const id of ["share", "dispersion", "co-movement", "volume", "trades", "volatility"]) {
      await expect(page.getByTestId(`pt-cond-${id}-date`)).toHaveText(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC$/);
    }
    await expect(page.getByTestId("pt-cond-share-counts")).toContainText("left out");
    await expect(page.getByTestId("pt-cond-trades-counts")).toContainText("without trade count at the source:");
    await expect(page.getByTestId("pt-section-nav").locator("a")).toHaveText(["Screen", "Pair", "Timeline"]);
    const text = (await strip.textContent() ?? "").toLowerCase();
    expect([...FORBIDDEN_WORDS, ...STATE_WORDS].filter((w) => text.includes(w))).toEqual([]);
  });

  test("the page's tf drives the strip and nothing in the strip changes tf", async ({ page }) => {
    await page.goto("/pair-trading?tf=4h&pt_tab=conditions");
    await expect(page.getByTestId("pt-conditions-tf")).toHaveText("Market measures, 4h bars");
    const strip = page.getByTestId("pt-conditions");
    await expect(strip.getByRole("button")).toHaveCount(0);
    await expect(strip.getByRole("combobox")).toHaveCount(0);
    await expect(strip.locator("a")).toHaveCount(0);
    await page.goto("/pair-trading?tf=1h&pt_tab=conditions");
    await expect(page.getByTestId("pt-conditions-tf")).toHaveText("Market measures, 1h bars");
  });

  test("CoinGecko figures are dated and the aggregate price is shown for the no-market coin only", async ({ page }) => {
    const f = conditionsFacts();
    test.skip(!f.coingecko_seeded, "CoinGecko copies are seeded only where DPAPI exists (Windows)");
    await page.goto("/pair-trading?pt_tab=conditions");
    await expect(page.getByTestId("pt-cg-global")).toContainText("via CoinGecko");
    await page.getByTestId("pt-tab-screen").click();                     // the aggregate price is a coin-table cell
    await page.getByTestId("pt-cols-3").click();                         // PT-UI-2b2: in group 3
    await expect(page.getByTestId(`pt-cg-aggregate-${f.no_market}`)).toContainText("CoinGecko aggregate:");
    await expect(page.getByTestId(`pt-cg-aggregate-${f.no_market}`)).toContainText(/\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC/);
    await expect(page.getByTestId(`pt-cg-aggregate-${f.market_coin}`)).toHaveCount(0);
    const text = await visibleText(page);
    expect([...FORBIDDEN_WORDS, ...COMOVE_WORDS, ...STATE_WORDS].filter((w) => text.includes(w))).toEqual([]);
  });
});

// --- PT-UI-2b2: the Screen table (UI-11, UI-16, UI-63; D-P2b2-4) -----------------------------------------------------

const shownRows = (page: import("@playwright/test").Page) =>
  page.getByTestId("pt-coin-table").locator("tbody tr").evaluateAll((rows) => rows.map((r) =>
    (r as HTMLElement).dataset.ptSymbol));

test.describe("/pair-trading Screen table (PT-UI-2b2)", () => {
  test("column groups by chip and key write pt_cols; the pinned columns and the sort stay (UI-11)", async ({ page }) => {
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-since-TRX")).toBeVisible();
    await page.getByTestId("pt-sort-since").click();
    await expect(page.getByTestId("pt-list-order")).toContainText("sorted by Since anchor");
    const sorted = await shownRows(page);
    await page.locator("body").press("2");
    await expect(page).toHaveURL(/pt_cols=2/);
    await expect(page.getByTestId("pt-cm-corr-TRX")).toBeVisible();
    await expect(page.getByTestId("pt-since-TRX")).toHaveCount(0);
    for (const id of ["pt-detail-TRX", "pt-spark-TRX", "pt-choose-long-TRX"]) await expect(page.getByTestId(id)).toBeVisible();
    expect(await shownRows(page)).toEqual(sorted);
    await expect(page.getByTestId("pt-list-order")).toContainText("sorted by Since anchor");
    await page.getByTestId("pt-cols-3").click();
    await expect(page).toHaveURL(/pt_cols=3/);
    await expect(page.getByTestId("pt-cm-ratio-TRX")).toBeVisible();
    await page.getByTestId("pt-cols-1").click();
    await expect(page).not.toHaveURL(/pt_cols/);
    await expect(page.getByTestId("pt-since-TRX")).toBeVisible();
  });

  test("Long and Short words name the coin; the registry summary is one line per venue (UI-63)", async ({ page }) => {
    await page.goto("/pair-trading");
    const long = page.getByTestId("pt-choose-long-TRX");
    await expect(long).toHaveText("Long");
    await expect(long).toHaveAccessibleName("Set TRX as the long leg");
    await expect(page.getByTestId("pt-choose-short-TRX")).toHaveAccessibleName("Set TRX as the short leg");
    const lines = page.getByTestId("pt-coverage").getByRole("listitem");
    expect(await lines.count()).toBeGreaterThan(1);
    for (const t of await lines.allTextContents()) {
      expect(t).toMatch(/^[^:]+: \d+ verified · \d+ unverified · \d+ without a row$/);
    }
  });

  test("group 4 asks /screen/events with the anchor and the newest close; counts read as served or a phrase", async ({ page }) => {
    const asked: string[] = [];
    page.on("request", (r) => { if (r.url().includes("/api/pair-trading/screen/events")) asked.push(r.url()); });
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-since-TRX")).toBeVisible();
    expect(asked).toEqual([]);                                       // only while group 4 is open
    await page.getByTestId("pt-cols-4").click();
    await expect(page.getByTestId("pt-ev-unlock-TRX")).not.toHaveText("loading");
    expect(asked).toHaveLength(1);
    const q = new URL(asked[0]).searchParams;
    expect(q.get("start")).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/);
    expect(q.get("end")! > q.get("start")!).toBe(true);
    for (const f of ["exchange", "official", "news", "protocol", "service-status"]) {
      await expect(page.getByTestId(`pt-ev-${f}-TRX`)).toHaveText(/^(\d+|source unavailable|not retained)$/);
    }
    const text = await visibleText(page);
    expect([...FORBIDDEN_WORDS, "soon", "days left", "countdown"].filter((w) => text.includes(w))).toEqual([]);
  });

  test("the scatter places served values; a point and a row link both ways; Clear restores the rows (UI-16)", async ({ page }) => {
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-since-TRX")).toBeVisible();
    await page.getByTestId("pt-scatter-toggle").click();
    const host = page.getByTestId("pt-scatter-host");
    await expect(host).toHaveAttribute("data-board-surface", "comparison");
    await expect(page.getByTestId("pt-scatter-plot").locator("path, polyline")).toHaveCount(0);   // no fitted line
    const point = page.locator('[data-testid^="pt-scatter-point-"]').first();
    await expect(point).toBeVisible();
    const symbol = (await point.getAttribute("data-symbol"))!;
    const all = (await shownRows(page)).length;
    await point.click();
    expect(await shownRows(page)).toEqual([symbol]);
    await expect(page.getByTestId("pt-brush-note")).toContainText("Showing the 1 coins");
    await humanHover(page, page.getByTestId(`pt-coin-row-${symbol}`));
    await expect(page.getByTestId(`pt-scatter-point-${symbol}`)).toHaveAttribute("data-hover", "true");
    await expect(page.getByTestId("pt-scatter-readout-coin")).toHaveText(symbol);
    await expect(page.getByTestId("pt-scatter-readout-x")).not.toHaveText("");
    await page.getByTestId("pt-brush-clear").click();
    expect((await shownRows(page)).length).toBe(all);
  });
});
