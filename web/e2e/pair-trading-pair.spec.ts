/**
 * End-to-end proof for /pair-trading/pair (Phase 04: ratio with real-width gaps, three figures, per-venue activity,
 * leg context). Real browser, real Next.js pages, real FastAPI `/api/pair-trading/pair*` routes on the fixture that
 * `seed_e2e_pair_trading.py` writes (Phase 04 seed: `api/scripts/pair_trading_seed/pair.py`). Expected figures come
 * from its manifest, worked by hand from the stored closes (never from the API).
 */
import { expect, humanClick, test } from "./test-base";
import type { Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { expectContextBarFits } from "./context-bar-fit";

interface PairFacts {
  anchor: string;
  pairs: Record<"two_quote" | "gap" | "not_covered" | "short_history", { long: string; short: string }>;
  two_quote: Record<string, number | string>;
  gap: { start: string; end: string; bars: number };
  context: { beta_long: number; beta_short: number; spread: { value: number; bars_used: number } };
  coingecko_seeded: boolean;
}

interface TimelineFacts {
  long: string;
  short: string;
  evidence_uncovered_reasons: Record<string, string>;
}

function timelineFacts(): TimelineFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).timeline;
}

const SHORT_REASON: Record<string, (code: string) => string> = {
  unlocks: (c) => ({ "no-unlock-schedule-in-source": "no unlock schedule in the source",
                     "schedule-has-no-upcoming-unlock": "the schedule has no upcoming unlock" } as Record<string, string>)[c] ?? c,
  headlines: (c) => ({ "no-headlines-in-period": "no headlines in this period",
                       "cannot-be-collected": "headlines cannot be collected" } as Record<string, string>)[c] ?? c,
  narrative: (c) => (c === "unassigned" ? "no narrative assigned" : "narrative list unavailable"),
};

/** Paper and Dusk screenshots for the owner's check, under e2e/artifacts (not committed). */
async function snap(page: Page, name: string) {
  for (const palette of ["paper", "dusk"]) {
    await page.evaluate((p) => document.documentElement.setAttribute("data-palette", p), palette);
    await page.getByTestId("pt-leg-evidence").screenshot({ path: path.join(__dirname, "artifacts", `p07-${name}-${palette}-v2.png`) });
  }
  await page.evaluate(() => document.documentElement.setAttribute("data-palette", "paper"));
}

function facts(): PairFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).pair;
}

const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

// Same formatting as web/components/pair-trading/pair/pair-format.ts.
function signedPct(f: number, d: number): string {
  const s = Math.abs(f * 100).toFixed(d);
  return Number(s) === 0 ? `${(0).toFixed(d)}%` : `${f > 0 ? "+" : "−"}${s}%`;
}
function signedUsd(v: number): string {
  const s = `$${Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  return Number(Math.abs(v).toFixed(2)) === 0 ? s : `${v > 0 ? "+" : "−"}${s}`;
}

function url(p: { long: string; short: string }, extra = ""): string {
  return `/pair-trading/pair?long=${p.long}&short=${p.short}&anchor=${facts().anchor}&tf=1h${extra}`;
}

async function visibleText(page: Page): Promise<string> {
  return page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

test.describe("/pair-trading/pair (Phase 04)", () => {
  test("Screen with both legs: sub-navigation and Open in Pair view keep the selection", async ({ page }) => {
    const p = facts().pairs.two_quote;
    await page.goto(`/pair-trading?long=${p.long}&short=${p.short}`);
    const open = page.getByTestId("pt-open-pair");
    await expect(open).toHaveText("Open in Pair view");
    const nav = page.getByTestId("pt-section-nav");
    await expect(nav.locator("a")).toHaveText(["Screen", "Pair", "Timeline"]);           // Phase 07: third view
    await expect(nav.getByRole("link", { name: "Pair" })).toHaveAttribute("href", `/pair-trading/pair?long=${p.long}&short=${p.short}`);
    await open.click();
    await expect(page).toHaveURL(new RegExp(`/pair-trading/pair\\?long=${p.long}&short=${p.short}$`));
    await expect(page.getByTestId("pt-since-box")).toBeVisible();
    await expect(page.getByTestId("pt-section-nav").locator('a[aria-current="page"]')).toHaveText("Pair");
    await expect(page.getByTestId("pt-open-pair")).toHaveCount(0);
  });

  test("Since anchor box: manifest figures at 50/50 and 70/30; the amount moves dollars, not percent", async ({ page }) => {
    const f = facts();
    const t = f.two_quote;
    await page.goto(url(f.pairs.two_quote));
    await expect(page.getByTestId("pt-long-change")).toHaveText(signedPct(t.long_change as number, 2));
    await expect(page.getByTestId("pt-short-change")).toHaveText(signedPct(t.short_change as number, 2));
    await expect(page.getByTestId("pt-ratio-change")).toHaveText(signedPct(t.ratio_change as number, 2));
    await expect(page.getByTestId("pt-fixed-usd")).toHaveText(signedUsd(t["usd_0.5_1000"] as number));
    await expect(page.getByTestId("pt-fixed-fraction")).toHaveText(signedPct(t["fraction_0.5"] as number, 3));
    await expect(page.getByTestId("pt-costs")).toContainText("before fees, funding, borrowing and slippage.");
    await expect(page.getByTestId("pt-ratio-sentence"))
      .toHaveText("The ratio change is a price relation, not the profit or loss of a position.");
    await page.getByTestId("pt-split").fill("70");
    await expect(page.getByTestId("pt-split-text")).toHaveText(" Long 70% / Short 30%");
    await expect(page.getByTestId("pt-fixed-fraction")).toHaveText(signedPct(t["fraction_0.7"] as number, 3));
    await expect(page.getByTestId("pt-fixed-usd")).toHaveText(signedUsd(t["usd_0.7_1000"] as number));
    await page.getByTestId("pt-amount").fill("2500");
    await expect(page.getByTestId("pt-fixed-usd")).toHaveText(signedUsd(t["usd_0.7_2500"] as number));
    await expect(page.getByTestId("pt-fixed-fraction")).toHaveText(signedPct(t["fraction_0.7"] as number, 3));
    await page.reload();
    await expect(page.getByTestId("pt-split-text")).toHaveText(" Long 70% / Short 30%");
    await expect(page.getByTestId("pt-amount")).toHaveValue("2500");
    await expect(page.getByTestId("pt-tf-1h")).toHaveAttribute("aria-pressed", "true");
    expect(page.url()).toContain(`long=${f.pairs.two_quote.long}`);
    expect(page.url()).toContain(`anchor=${f.anchor}`);
  });

  test("the designed gap band has its real width and the neighbours keep their time positions", async ({ page }) => {
    const f = facts();
    await page.goto(url(f.pairs.gap));
    const chart = page.getByTestId("pt-ratio-chart");
    await expect(chart.locator("path").first()).toBeVisible();
    await expect(chart.locator(`[data-testid="pt-ratio-chart-gap"][data-start="${f.gap.start}"]`)).toHaveCount(1);
    const g = JSON.parse((await chart.getAttribute("data-geometry")) ?? "{}") as {
      points: { t: string; x: number }[]; bands: { start: string; end: string; x0: number; x1: number }[]; step: number;
    };
    const band = g.bands.find((b) => b.start === f.gap.start)!;
    expect(band.x1 - band.x0).toBeCloseTo(f.gap.bars * g.step, 9);
    const before = g.points.find((p) => p.t === f.gap.start)!;       // close of the bar just before the gap
    expect(before.x).toBeCloseTo(band.x0, 9);
    const afterT = new Date(Date.parse(f.gap.end) + 3600_000).toISOString().replace(".000Z", "Z");
    const after = g.points.find((p) => p.t === afterT)!;              // close of the first bar after the gap
    expect(after.x - before.x).toBeCloseTo((f.gap.bars + 1) * g.step, 9);
    await expect(page.getByTestId("pt-ratio-inset").locator("path").first()).toBeVisible();
  });

  test("activity table: venue rows apart, via CoinGecko directly under its venue row, named states, no totals", async ({ page }) => {
    test.skip(!facts().coingecko_seeded, "CoinGecko copies are seeded only where DPAPI exists (Windows)");
    await page.goto(`${url(facts().pairs.two_quote)}&pt_ev=activity`);
    await page.getByTestId("pt-activity-show-table").click();          // UI-65: the full table lives in the drawer
    const long = page.getByTestId("pt-activity-table").getByTestId("pt-activity-long");
    const rows = long.locator("table").first().locator("tbody > tr");
    await expect(rows.nth(0).locator("th")).toHaveText("Binance spot");
    await expect(rows.nth(1).locator("th")).toHaveText("Binance via CoinGecko");
    const v0 = await page.getByTestId("pt-activity-long-0-volume").textContent();
    const v2 = await page.getByTestId("pt-activity-long-2-volume").textContent();
    expect(v0).not.toEqual(v2);
    await expect(long.locator('[data-state="missing"]').first()).toBeVisible();
    await expect(long.locator('[data-state="identity-unverified"]').first()).toBeVisible();
    await expect(page.getByTestId("pt-activity-short").locator('[data-state="stale"]').first()).toBeVisible();
    expect((await page.getByTestId("pt-activity").textContent())!.toLowerCase()).not.toMatch(/total|aggregate|combined/);
  });

  test("anchor-not-covered pair shows its reason and no figure", async ({ page }) => {
    await page.goto(url(facts().pairs.not_covered));
    const r = page.getByTestId("pt-ratio-change");
    await expect(r).toHaveText("anchor not covered");
    await expect(r).toHaveAttribute("title", /no bar at the anchor/);
    await expect(page.getByTestId("pt-fixed-usd")).toHaveText("anchor not covered");
  });

  test("context block shows the manifest values and not enough history", async ({ page }) => {
    const f = facts();
    await page.goto(url(f.pairs.two_quote));
    await expect(page.getByTestId("pt-context-spread-value")).toHaveText(`${(f.context.spread.value * 100).toFixed(2)}% per day`);
    await expect(page.getByTestId("pt-context-exposure")).toContainText(
      `0.50 × ${f.context.beta_long.toFixed(3)} (beta ${f.pairs.two_quote.long}) − 0.50 × ${f.context.beta_short.toFixed(3)}`);
    await expect(page.getByTestId("pt-context")).toContainText("Past data only; not a forecast.");
    await page.goto(url(f.pairs.short_history));
    await expect(page.getByTestId("pt-context-long-corr")).toHaveText("not enough history");
  });

  test("events in the Events tab, no placeholder, attribution, nothing unbuilt, no mockup text, no verdict word (UI-57)", async ({ page }) => {
    await page.goto(url(facts().pairs.two_quote));
    await expect(page.getByText("Placeholder")).toHaveCount(0);
    await page.getByTestId("pt-ev-tab-events").click();
    await expect(page).toHaveURL(/pt_ev=events/);
    const events = page.getByTestId("pt-events");
    await expect(events).toContainText("dated event");
    await expect(events).not.toContainText("nothing is collected");
    await expect(page.getByTestId("pt-events-timetable-link")).toHaveAttribute("href", /\/pair-trading\/timeline\?.*tl_scope=legs/);
    await expect(page.getByText(/Powered by CoinGecko/)).toBeVisible();
    await expect(page.getByTestId("pt-section-nav").getByText("Timeline")).toHaveCount(1);   // Phase 07: built
    await expect(page.getByTestId("pt-leg-evidence")).toHaveCount(1);                       // Phase 07: built
    await expect(page.getByTestId("pt-pair-timetable").getByTestId("pt-tl-lanes")).toHaveCount(1);      // TT-49
    // The Phase 06 supply block appears on Pair only in its one home, the evidence column (Supply tab, closed here).
    await expect(page.locator('main [data-testid^="pt-evidence-"]:not([data-testid="pt-evidence-column"]):not([data-testid="pt-evidence-column"] *)'))
      .toHaveCount(0);
    // PT-UI-2a: no lanes at the bottom; the shell's count line links to the leg evidence's Tagged headlines.
    await expect(page.getByTestId("pt-headlines")).toHaveCount(0);
    await expect(page.getByTestId("pt-headline-count-link")).toHaveAttribute("href", /\/pair-trading\/pair\?.*#pt-leg-evidence-long-headlines$/);
    await expect(page.locator("#pt-leg-evidence-long-headlines")).toBeVisible();
    await expect(page.locator("main").getByText(/mockup|real data:|example marker|what is real on this image/i)).toHaveCount(0);
    const text = await visibleText(page);
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
    const outside = text.split("the ratio change is a price relation, not the profit or loss of a position.").join("");
    expect(outside).not.toMatch(/profit|loss/);
  });

  test("no legs: the empty state", async ({ page }) => {
    await page.goto("/pair-trading/pair");
    await expect(page.getByTestId("pt-pair-empty")).toHaveText("Choose a long and a short leg on Screen to see the pair.");
  });
});

test.describe("/pair-trading/pair market measures (Phase 08)", () => {
  for (const width of [1440, 768, 375]) {
    test(`the context bar shows every figure whole at ${width} px (owner 19-12-26)`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(url(facts().pairs.two_quote));
      await expect(page.getByTestId("pt-context-bar")).toBeVisible();
      await expectContextBarFits(page);
    });
  }

  test("the Pair page carries the one-line context bar, not the strip; its numbers equal the Screen's bar (UI spec 7.7)", async ({ page }) => {
    const ids = ["pt-context-btc", "pt-context-share", "pt-context-dispersion", "pt-context-co-movement", "pt-context-volatility"];
    await page.goto("/pair-trading?tf=1h&long=FIL&short=POL");
    await expect(page.getByTestId("pt-context-bar")).toBeVisible();
    const onScreen = await Promise.all(ids.map((id) => page.getByTestId(id).textContent()));
    await page.goto(url(facts().pairs.two_quote));
    const bar = page.getByTestId("pt-context-bar");
    await expect(bar).toBeVisible();
    expect((await bar.boundingBox())?.height ?? 99).toBeLessThanOrEqual(60);         // at most two lines at 1280 px
    await expectContextBarFits(page);
    expect(await Promise.all(ids.map((id) => page.getByTestId(id).textContent()))).toEqual(onScreen);
    await expect(page.getByTestId("pt-conditions")).toHaveCount(0);                  // ConditionsStrip is gone here
    await expect(page.getByTestId("pt-cg-market")).toHaveCount(0);
    await expect(page.getByTestId("pt-section-nav").locator("a")).toHaveText(["Screen", "Pair", "Timeline"]);
    await page.getByTestId("pt-context-open").click();
    await expect(page).toHaveURL(/\/pair-trading\?.*pt_tab=conditions/);
    await expect(page.getByTestId("pt-conditions")).toBeVisible();
    const text = (await page.getByTestId("pt-conditions").textContent() ?? "").toLowerCase();
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
  });

  // Phase 07 G4: per-leg evidence with source and date, stated reasons for the uncovered leg, no empty box.
  test("leg evidence: covered leg in all five blocks, uncovered leg names each reason", async ({ page }) => {
    const t = timelineFacts();
    await page.goto(`/pair-trading/pair?long=${t.long}&short=${t.short}`);
    const long = page.getByTestId("pt-leg-evidence-long");
    await expect(long).toBeVisible();
    for (const b of ["unlocks", "headlines", "supply", "narrative", "dated"]) {
      await expect(long.getByTestId(`pt-leg-evidence-long-${b}`)).toContainText("Source:");
      await expect(long.getByTestId(`pt-leg-evidence-long-${b}-reason`)).toHaveCount(0);
    }
    await expect(long.getByTestId("pt-leg-evidence-long-headlines-count")).toContainText("in the Headlines tab");
    await expect(page.getByTestId("pt-evidence-borrow-bybit-margin")).toHaveCount(0);           // one home per list
    await long.getByTestId("pt-leg-evidence-long-supply-link").click();
    await expect(page).toHaveURL(/pt_ev=supply/);
    await expect(page.getByTestId("pt-ev-supply").getByTestId("pt-evidence-borrow-bybit-margin").first()).toContainText("2026");
    const short = page.getByTestId("pt-leg-evidence-short");
    for (const [b, phrase] of Object.entries(SHORT_REASON)) {
      if (t.evidence_uncovered_reasons[b]) {
        await expect(short.getByTestId(`pt-leg-evidence-short-${b}-reason`)).toContainText(phrase(t.evidence_uncovered_reasons[b]));
      }
    }
    await expect(short.getByTestId("pt-leg-evidence-short-dated-reason")).toContainText("no dated event in the window");
    const compact = page.getByTestId("pt-pair-timetable");                     // the Q4 slot's compact timetable
    await compact.getByTestId("pt-tl-lanes").scrollIntoViewIfNeeded();
    await expect(compact.getByTestId(/^pt-tl-row-/).first()).toBeVisible();
    await expect(page.getByText("Open on the Timeline")).toHaveCount(1);                       // one link, not two
    await expect(compact.getByTestId("pt-pair-timetable-link")).toHaveAttribute(                 // the page's keys kept
      "href", new RegExp(`^/pair-trading/timeline\\?.*long=${t.long}&short=${t.short}(&|$)`));
    const text = await visibleText(page);
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
    await snap(page, "pair-evidence");
  });
});

test.describe("/pair-trading/pair workbench canvas (PT-UI-4)", () => {
  test.use({
    allowExpectedErrors: {
      http: [{ url: /\/api\/catalog\/series\b/, status: 404 }],
      reason: "/pair-trading/timeline probes optional Step-2 /api/catalog/series endpoint (404 until Step 2)",
    },
  });
  test("anchor default month; Anchor here writes tl_anchor and the timetable reads it (UI-30)", async ({ page }) => {
    const { long, short } = facts().pairs.two_quote;
    await page.goto(`/pair-trading/pair?long=${long}&short=${short}&tf=1h`);                // no anchor key: the default
    await expect(page.getByTestId("pt-canvas-anchor")).toContainText("month (default)");
    await expect(page.getByTestId("pt-pair-header")).toContainText("This month");
    const host = page.getByTestId("pt-ratio-chart-host");
    await expect(host.locator("path").first()).toBeVisible();
    const box = (await host.boundingBox())!;
    await page.mouse.move(box.x + box.width * 0.5, box.y + box.height / 2);
    await page.mouse.move(box.x + box.width * 0.55, box.y + box.height / 2);
    const anchorBtn = page.getByTestId("pt-anchor-here");
    await expect(anchorBtn).toContainText(/\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC/);
    await humanClick(page, anchorBtn);
    await expect(page).toHaveURL(/tl_anchor=\d{4}-\d{2}-\d{2}T\d{2}(%3A|:)\d{2}Z/);
    const anchor = decodeURIComponent(new URL(page.url()).searchParams.get("tl_anchor") ?? "");
    await expect(page.getByTestId("pt-canvas-anchor")).toContainText(anchor);
    await page.goto(`/pair-trading/timeline?${new URL(page.url()).searchParams.toString()}`);
    await expect(page.getByTestId("pt-tl-ctx-anchor-shown")).toContainText(anchor.slice(0, 10));
  });

  test("canvas modes: Ratio, Legs and Spread z; the spread reads /timeline/context (UI-29)", async ({ page }) => {
    await page.goto(url(facts().pairs.two_quote));
    await page.getByTestId("pt-canvas-legs").click();
    await expect(page).toHaveURL(/pt_canvas=legs/);
    await expect(page.getByTestId("pt-legs-chart-status")).toBeVisible();
    const asked = page.waitForRequest((r) => r.url().includes("/api/pair-trading/timeline/context?")
      && r.url().includes("spread-standardized"));
    await page.getByTestId("pt-canvas-spread-z").click();
    await asked;
    await expect(page.getByTestId("pt-spread-readout-z")).toBeVisible();
    await expect(page.getByTestId("pt-spread-stage")).toHaveAttribute("data-board-surface", "comparison");
  });
});

test.describe("/pair-trading/pair plot stages in Dusk (UI-62)", () => {
  const DUSK = "rgb(29, 27, 24)";            // --an-bg on a Dusk comparison surface (globals.css)

  for (const mode of ["ratio", "legs", "spread-z"]) {
    test(`every plot stage of the ${mode} canvas computes to the Dusk plot ground`, async ({ page }) => {
      await page.goto(`${url(facts().pairs.two_quote)}&pt_canvas=${mode}`);
      await page.evaluate(() => document.documentElement.setAttribute("data-palette", "dusk"));
      const stages = page.locator('main .pt-plot-stage');
      await expect(stages.first()).toBeVisible();
      for (const el of await stages.all()) {
        await expect(el).toHaveAttribute("data-board-surface", "comparison");
        await expect(el).toHaveCSS("background-color", DUSK);
      }
    });
  }
});

test.describe("Pair Trading's own islands entry (UI-69)", () => {
  // Every chunk an entry can reach, static and dynamic imports alike, read from the built files.
  const ISLANDS = path.join(__dirname, "..", "public", "islands");
  function reach(entry: string): Set<string> {
    const seen = new Set<string>();
    const walk = (rel: string) => {
      if (seen.has(rel)) return;
      seen.add(rel);
      const src = fs.readFileSync(path.join(ISLANDS, rel), "utf8");
      for (const m of src.matchAll(/["'](\.{1,2}\/[^"']+\.m?js)["']/g)) {
        walk(path.posix.normalize(path.posix.join(path.posix.dirname(rel), m[1])));
      }
    };
    walk(entry);
    return seen;
  }
  const islandRequests = (page: Page) => {
    const seen: string[] = [];
    page.on("request", (r) => {
      const p = new URL(r.url()).pathname;
      if (p.startsWith("/islands/") && /\.m?js$/.test(p)) seen.push(p.slice("/islands/".length));
    });
    return seen;
  };

  test("another island page loads no Pair Trading chunk; the Pair page loads no spread-chart entry", async ({ page }) => {
    const other = reach("spread-chart.js");
    const ptOnly = [...reach("pair-trading.js")].filter((f) => !other.has(f));
    expect(ptOnly).toContain("pair-trading.js");
    const screener = islandRequests(page);
    await page.goto("/screener");
    await expect(page.getByTestId("coin-panel-BTC")).toBeVisible();
    await expect.poll(() => screener.includes("spread-chart.js")).toBe(true);
    expect(screener.filter((f) => ptOnly.includes(f))).toEqual([]);

    const pair = islandRequests(page);
    await page.goto(url(facts().pairs.two_quote));
    await expect(page.getByTestId("pt-ratio-chart-host").locator(".pt-ratio").first()).toBeVisible();
    expect(pair).toContain("pair-trading.js");
    expect(pair).not.toContain("spread-chart.js");
  });
});

test.describe("/pair-trading/pair load order and budgets (UI-56, UI-59)", () => {
  test.use({
    allowExpectedErrors: {
      http: [{ url: /\/api\/pair-trading\//, status: 503 }],
      reason: "UI-56 intentionally injects a 503 block failure to verify single-note rendering",
    },
  });
  test("/pair starts before /section; a failed block shows one note and no cell repeats it (UI-56)", async ({ page }) => {
    const order: string[] = [];
    page.on("request", (r) => {
      const p = new URL(r.url()).pathname;
      if (/\/api\/pair-trading\/(pair|section)$/.test(p)) order.push(p.split("/").pop()!);
    });
    await page.route("**/api/pair-trading/pair/activity*", (r) => r.fulfill({ status: 503, body: "{}" }));
    await page.goto(`${url(facts().pairs.two_quote)}&pt_ev=activity`);
    await expect(page.getByTestId("pt-activity-error")).toHaveCount(1);
    await expect(page.getByTestId("pt-activity-error")).toContainText("Trading activity did not load");
    await expect.poll(() => order.includes("section")).toBe(true);
    expect(order.indexOf("pair")).toBeGreaterThanOrEqual(0);
    expect(order.indexOf("pair")).toBeLessThan(order.indexOf("section"));
    const cells = await page.locator("main td, main dd").allInnerTexts();
    expect(cells.filter((c) => /failed at|did not load/i.test(c))).toEqual([]);
  });

  for (const palette of ["paper", "dusk"] as const) {
    test(`the first chart starts by 400 px, 340 in Quant Mode, at 1440 x 900 (${palette}; UI-59)`, async ({ page }) => {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.addInitScript((mode) => localStorage.setItem("justowling.palette", mode), palette);
      for (const quant of [false, true]) {
        await page.addInitScript((q) => localStorage.setItem("pt.quantMode", String(q)), quant);
        await page.goto(url(facts().pairs.two_quote));
        await expect(page.getByTestId("pt-ratio-chart-host")).toBeVisible();
        // The first chart's box (its card with the title) is where the chart starts.
        const top = await page.getByTestId("pt-canvas").evaluate((el) => el.getBoundingClientRect().top + window.scrollY);
        expect(top, `${palette}, quant ${quant}`).toBeLessThanOrEqual(quant ? 340 : 400);
      }
    });
  }
});

test.describe("/pair-trading/pair compact timetable (Timetable v2 Slice 5)", () => {
  test.use({
    allowExpectedErrors: {
      http: [{ url: /\/api\/catalog\/series\b/, status: 404 }],
      reason: "TT-51 navigates to /pair-trading/timeline which probes optional Step-2 /api/catalog/series (404 until Step 2)",
    },
  });
  test("the Q4 slot shows the legs' five layers; filling it moves nothing above it (TT-49, UI-33)", async ({ page }) => {
    await page.goto(url(facts().pairs.two_quote));
    const slot = page.getByTestId("pt-q4-slot");
    await expect(slot).toBeAttached();
    const before = await slot.evaluate((el) => ({ top: el.getBoundingClientRect().top + window.scrollY, h: el.getBoundingClientRect().height }));
    expect(before.h).toBeGreaterThanOrEqual(260);
    const box = page.getByTestId("pt-pair-timetable");
    await box.scrollIntoViewIfNeeded();
    await expect(box.getByTestId("pt-tl-lanes")).toHaveClass(/pt-tl-lanes--compact/);
    await expect(box.getByTestId("pt-tl-l1")).toBeAttached();
    await expect(box.getByTestId("pt-tl-l1b")).toBeAttached();
    for (const l of ["headlines", "governance", "supply"]) await expect(box.getByTestId(`pt-tl-lane-${l}`)).toBeAttached();
    const after = await slot.evaluate((el) => ({ top: el.getBoundingClientRect().top + window.scrollY, h: el.getBoundingClientRect().height }));
    expect(after.top).toBe(before.top);
    expect(after.h).toBeGreaterThanOrEqual(260);
    // The compact label column (UI-33): 112 px at this width.
    const cols = await box.getByTestId("pt-tl-lanes").evaluate((el) => (el as HTMLElement).style.gridTemplateColumns);
    expect(cols.split(" ")[0]).toBe("112px");
  });

  test("links keep legs, window and anchor both ways; one CoinGecko attribution per page (TT-51)", async ({ page }) => {
    const { long, short } = facts().pairs.two_quote;
    const keys = "tl_from=2026-10-01&tl_to=2026-11-15&tl_anchor=2026-10-05T00:00Z";
    await page.goto(`/pair-trading/timeline?long=${long}&short=${short}&${keys}`);
    await expect(page.getByTestId("pt-tl-window")).toHaveText("2026-10-01 to 2026-11-15");
    await expect(page.getByText(/Powered by CoinGecko/)).toHaveCount(1);
    await page.getByTestId("pt-section-nav").getByRole("link", { name: "Pair" }).click();
    await expect(page).toHaveURL(/\/pair-trading\/pair\?/);
    const q = new URL(page.url()).searchParams;
    expect([q.get("long"), q.get("short"), q.get("tl_from"), q.get("tl_to"), q.get("tl_anchor")])
      .toEqual([long, short, "2026-10-01", "2026-11-15", "2026-10-05T00:00Z"]);
    await expect(page.getByTestId("pt-canvas-anchor")).toContainText("2026-10-05T00:00Z");
    const box = page.getByTestId("pt-pair-timetable");
    await expect(box).toContainText("2026-10-01 to 2026-11-15");
    await expect(page.getByText(/Powered by CoinGecko/)).toHaveCount(1);
    await box.getByTestId("pt-pair-timetable-link").click();
    await expect(page).toHaveURL(/\/pair-trading\/timeline\?/);
    const back = new URL(page.url()).searchParams;
    expect([back.get("long"), back.get("short"), back.get("tl_from"), back.get("tl_to"), back.get("tl_anchor")])
      .toEqual([long, short, "2026-10-01", "2026-11-15", "2026-10-05T00:00Z"]);
    await expect(page.getByTestId("pt-tl-window")).toHaveText("2026-10-01 to 2026-11-15");
  });
});
