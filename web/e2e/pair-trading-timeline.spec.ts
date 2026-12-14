/**
 * End-to-end proof for /pair-trading/timeline (Phase 07, CR-P07-6). Real browser, real Next.js page, real FastAPI
 * `/api/pair-trading/timeline` on the fixture `seed_e2e_pair_trading.py` writes (timeline seed:
 * `api/scripts/pair_trading_seed/timeline.py`, no DPAPI). Expected ids and counts come from its manifest.
 */
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

interface TimelineFacts {
  long: string;
  short: string;
  agenda: string[];
  counts: Record<string, number>;
  cluster: string[];
  overlapping_votes: string[];
  month_events: string[];
  vote_periods: string[];
}

function facts(): TimelineFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).timeline;
}

const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

async function visibleText(page: Page): Promise<string> {
  return page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

const open = (page: Page, extra = "") => page.goto(`/pair-trading/timeline?long=${facts().long}&short=${facts().short}${extra}`);

test.describe("/pair-trading/timeline (Phase 07)", () => {
  test("third nav link opens the view with four lanes, pinned legs and the counts", async ({ page }) => {
    const f = facts();
    await page.goto(`/pair-trading/pair?long=${f.long}&short=${f.short}`);
    const nav = page.getByTestId("pt-section-nav");
    await expect(nav.locator("a")).toHaveText(["Screen", "Pair", "Timeline"]);
    await nav.getByRole("link", { name: "Timeline" }).click();
    await expect(page).toHaveURL(/\/pair-trading\/timeline\?/);
    await expect(page.getByTestId("pt-tl-lanes")).toBeVisible();
    for (const l of ["headlines", "governance", "supply"]) {
      await expect(page.getByTestId(`pt-tl-lane-${l}`)).toBeAttached();
    }
    await expect(page.getByTestId("pt-tl-l1")).toBeAttached();                 // Slice 2: L1 replaces the conditions lane
    await expect(page.getByTestId("pt-tl-l1b")).toBeAttached();
    const rows = page.getByTestId("pt-tl-lane-supply").getByTestId(/^pt-tl-row-supply:/);
    await expect(rows.nth(0)).toHaveAttribute("data-pinned", "long");
    await expect(rows.nth(1)).toHaveAttribute("data-pinned", "short");
    await expect(page.getByTestId("pt-tl-counts")).toContainText(`${f.counts.coins_shown} coins shown`);
    await expect(page.getByTestId("pt-timeline-status")).toBeAttached();
    await expect(page.getByText(/Powered by CoinGecko/)).toHaveCount(1);
  });

  test("ledger lists exactly the manifest's ids in date order and syncs with the marks", async ({ page }) => {
    const f = facts();
    await open(page);
    await page.getByRole("button", { name: "All", exact: true }).click();
    const ids = await page.getByTestId(/^pt-tl-ledger-row-/).evaluateAll((els) => els.map((e) => (e as HTMLElement).dataset.id));
    expect(ids).toEqual(f.agenda);
    const vote = f.vote_periods[0];
    await page.getByTestId(`pt-tl-ledger-row-${vote}`).click();
    await expect(page.getByTestId(`pt-tl-mark-${vote}`)).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId(`pt-tl-mark-${f.month_events[0]}`)).toContainText(/date: (month|quarter)/);
    const tracks = await Promise.all(f.overlapping_votes.slice(0, 2).map((id) => page.getByTestId(`pt-tl-mark-${id}`).getAttribute("data-track")));
    expect(tracks[0]).not.toBe(tracks[1]);
  });

  test("cluster inspection, inspector with source link, Escape returns focus", async ({ page }) => {
    await open(page, "&tl_from=" + isoAdd(-20) + "&tl_to=" + isoAdd(20));
    const badge = page.getByTestId(`pt-tl-cluster-${facts().cluster[0]}`);
    await expect(badge).toHaveText("3");
    await badge.click();
    const drawer = page.getByTestId("pt-tl-inspector");
    await drawer.getByRole("button").filter({ hasText: "listing" }).first().click();
    await expect(drawer.getByTestId("pt-tl-inspector-link")).toHaveAttribute("href", /announcements\.bybit\.com/);
    await expect(drawer.getByTestId("pt-tl-inspector-prov")).toContainText("bybit-announcements");
    await page.keyboard.press("Escape");
    await expect(drawer).toHaveCount(0);
    await expect(badge).toBeFocused();
  });

  test("presets, pan, zoom, Reset and brush click move the window; window and lanes survive reload", async ({ page }) => {
    await open(page);
    const win = page.getByTestId("pt-tl-window");
    const start = await win.textContent();
    await page.getByRole("button", { name: "30D" }).click();
    const w30 = await win.textContent();
    expect(w30).not.toBe(start);
    await page.getByRole("button", { name: "Later" }).click();
    await expect(win).not.toHaveText(w30 ?? "");
    await page.getByRole("button", { name: "Zoom in" }).click();
    await page.getByRole("button", { name: "Zoom out" }).click();
    await page.getByRole("button", { name: "Reset" }).click();
    await expect(win).toHaveText(start ?? "");
    const mini = page.getByTestId("pt-tl-minimap");
    const box = (await mini.boundingBox())!;
    await mini.click({ position: { x: 3, y: box.height / 2 } });
    await expect(win).not.toHaveText(start ?? "");
    await page.getByRole("button", { name: "governance", exact: true }).click();
    await expect(page.getByTestId("pt-tl-lane-governance")).toHaveCount(0);
    const moved = await win.textContent();
    await expect(page).toHaveURL(/tl_lanes=/);
    await page.reload();
    await expect(page.getByTestId("pt-tl-window")).toHaveText(moved ?? "");
    await expect(page.getByTestId("pt-tl-lane-governance")).toHaveCount(0);
  });

  test("keyboard: Tab reaches a mark, arrows move, Enter opens, Escape closes", async ({ page }) => {
    await open(page);
    const first = page.locator('.pt-tl-marks [tabindex="0"]');
    await first.focus();
    await page.keyboard.press("ArrowRight");
    const focused = page.locator(":focus");
    await expect(focused).toHaveAttribute("tabindex", "0");
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("pt-tl-inspector")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("pt-tl-inspector")).toHaveCount(0);
    await expect(page.getByRole("button", { name: /governance vote|listing|unlock|delisting|market-wide/ }).first()).toBeVisible();
  });

  test("gaps are named, no verdict word; screenshots in Paper and Dusk", async ({ page }) => {
    await open(page);
    await expect(page.getByTestId("pt-tl-gap").first()).toBeVisible();
    const gaps = await page.getByTestId("pt-tl-gap").allTextContents();
    expect(gaps.every((g) => g.trim() !== "" && g.trim() !== "0")).toBe(true);
    const text = await visibleText(page);
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
    for (const palette of ["paper", "dusk"]) {
      await page.evaluate((p) => document.documentElement.setAttribute("data-palette", p), palette);
      await page.getByTestId("pt-timeline").screenshot({ path: path.join(__dirname, "artifacts", `p07-timeline-${palette}-v2.png`) });
    }
  });
});

function isoAdd(days: number): string {
  return new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10);
}
