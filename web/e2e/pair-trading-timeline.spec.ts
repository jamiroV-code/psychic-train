/**
 * End-to-end proof for /pair-trading/timeline (Phase 07, CR-P07-6). Real browser, real Next.js page, real FastAPI
 * `/api/pair-trading/timeline` on the fixture `seed_e2e_pair_trading.py` writes (timeline seed:
 * `api/scripts/pair_trading_seed/timeline.py`, no DPAPI). Expected ids and counts come from its manifest.
 */
import { expect, humanClick, test } from "./test-base";
import type { Page } from "@playwright/test";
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
  emission_segments: string[];
  planned: string[];
}

function facts(): TimelineFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).timeline;
}

const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
  "days until", "days left", "day left", "countdown", "t-minus",                        // TT-46
];
const COUNTDOWN = /\bin \d+ days?\b/i;

async function visibleText(page: Page): Promise<string> {
  return page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

const open = (page: Page, extra = "") => page.goto(`/pair-trading/timeline?long=${facts().long}&short=${facts().short}${extra}`);

test.use({
  allowExpectedErrors: {
    http: [{ url: /\/api\/catalog\/series\b/, status: 404 }],
    reason: "/pair-trading/timeline probes optional Step-2 /api/catalog/series endpoint (404 until Step 2)",
  },
});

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
    await page.getByTestId("pt-tl-lane-supply").scrollIntoViewIfNeeded();     // rows mount in view (frozen 10.4)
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
    // The ledger follows the window (TT-47): it re-asks after the window's days change, so wait for that page.
    await expect.poll(() => page.getByTestId(/^pt-tl-ledger-row-/).evaluateAll((els) => els.map((e) => (e as HTMLElement).dataset.id)))
      .toEqual(f.agenda);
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
    await humanClick(page, badge);
    const drawer = page.getByTestId("pt-tl-inspector");
    await humanClick(page, drawer.getByRole("button").filter({ hasText: "listing" }).first());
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
    expect(text).not.toMatch(COUNTDOWN);
    for (const palette of ["paper", "dusk"]) {
      await page.evaluate((p) => document.documentElement.setAttribute("data-palette", p), palette);
      await page.getByTestId("pt-timeline").screenshot({ path: path.join(__dirname, "artifacts", `p07-timeline-${palette}-v2.png`) });
    }
  });
});

function isoAdd(days: number): string {
  return new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10);
}

test.describe("Timetable v2 Slice 3: look and interaction (Bundle B)", () => {
  const presets = (page: Page) => page.getByRole("group", { name: "Window presets" });

  test("key map: ] moves in time, Shift+A anchors, Escape closes the inspector then leaves to the deck (TT-35)", async ({ page }) => {
    test.setTimeout(90_000);                                   // a cold dev server can take over 30 s to draw the marks
    await open(page);
    const first = page.locator('.pt-tl-marks [tabindex="0"]');
    await expect(first).toBeVisible({ timeout: 60_000 });
    await first.focus();
    const startKey = await page.locator(":focus").getAttribute("data-testid");
    await page.keyboard.press("]");
    await expect(page.locator(":focus")).not.toHaveAttribute("data-testid", startKey ?? "");
    await page.keyboard.press("Shift+A");
    await expect(page).toHaveURL(/tl_anchor=/);
    const mark = await page.locator(":focus").getAttribute("data-testid");
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("pt-tl-inspector")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("pt-tl-inspector")).toHaveCount(0);
    await expect(page.locator(":focus")).toHaveAttribute("data-testid", mark ?? "");
    await page.keyboard.press("Escape");
    expect(await page.evaluate(() => Boolean(document.activeElement?.closest('[role="toolbar"][aria-label="Timeline window"]'))))
      .toBe(true);
  });

  test("a vertical wheel scrolls the page; Ctrl+wheel zooms the window (TT-34)", async ({ page }) => {
    await open(page);
    const win = page.getByTestId("pt-tl-window");
    const before = await win.textContent();
    const plot = page.getByTestId("pt-tl-plot");
    const box = (await plot.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + Math.min(120, box.height / 2));
    await page.mouse.wheel(0, 300);
    await page.waitForTimeout(400);
    await expect(win).toHaveText(before ?? "");
    const after = (await plot.boundingBox())!;                // the page scrolled under the pointer: hover again
    await page.mouse.move(after.x + after.width / 2, after.y + Math.min(120, after.height / 2));
    await page.keyboard.down("Control");
    await page.mouse.wheel(0, -300);
    await page.keyboard.up("Control");
    await expect(win).not.toHaveText(before ?? "");
  });

  test("scope goes to the server and survives reload; the filters-on marker resets it (TT-37, TT-39)", async ({ page }) => {
    await open(page);
    await expect(page.getByTestId("pt-tl-filters-reset")).toHaveCount(0);
    const asked = page.waitForRequest((r) => r.url().includes("/api/pair-trading/timeline?") && r.url().includes("scope=legs"));
    await page.getByRole("button", { name: "Scope: Legs" }).click();
    await asked;
    await expect(page).toHaveURL(/tl_scope=legs/);
    await page.getByTestId("pt-tl-lane-supply").scrollIntoViewIfNeeded();     // rows mount in view (frozen 10.4)
    const rows = page.getByTestId("pt-tl-lane-supply").getByTestId(/^pt-tl-row-supply:/);
    await expect(rows).toHaveCount(2);
    await page.reload();
    await expect(page.getByRole("button", { name: "Scope: Legs" })).toHaveAttribute("aria-pressed", "true");
    await page.getByTestId("pt-tl-lane-supply").scrollIntoViewIfNeeded();
    await expect(page.getByTestId("pt-tl-lane-supply").getByTestId(/^pt-tl-row-supply:/)).toHaveCount(2);
    await page.getByTestId("pt-tl-filters-reset").click();
    await expect(page.getByTestId("pt-tl-filters-reset")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Scope: All" })).toHaveAttribute("aria-pressed", "true");
    await expect(page).not.toHaveURL(/tl_scope=/);
  });

  test("1Y asks for the 731-day range; headlines and governance hatch what is not kept; the counts state the cutoff (TT-72)", async ({ page }) => {
    await open(page);
    await expect(page.getByTestId("pt-tl-retention-note")).toContainText("headlines first seen more than 90 days ago are not kept");
    const asked = page.waitForRequest((r) => r.url().includes("/api/pair-trading/timeline?") && r.url().includes("start="));
    await presets(page).getByRole("button", { name: "1Y" }).click();
    const url = new URL((await asked).url());
    const days = (Date.parse(url.searchParams.get("end")!) - Date.parse(url.searchParams.get("start")!)) / 86_400_000;
    expect(days).toBe(731);
    await expect(presets(page).getByRole("button", { name: "1Y" })).toHaveAttribute("aria-pressed", "true");
    const [from, to] = (await page.getByTestId("pt-tl-window").textContent())!.split(" to ");
    expect(Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000)).toBe(365);
    await expect(page.getByTestId("pt-tl-retention-headlines")).toBeAttached();
    await expect(page.getByTestId("pt-tl-retention-governance")).toBeAttached();
    await expect(page.getByTestId("pt-tl-retention-supply")).toHaveCount(0);
    await expect(page.getByTestId("pt-tl-range")).not.toContainText("(default range)");
  });
});

test.describe("Timetable v2 Slice 4: layers 2 to 4 depth (Bundle C)", () => {
  const wide = () => `&tl_from=${isoAdd(-30)}&tl_to=${isoAdd(60)}`;
  // The seeded Slice 4 items sit on separate days (timeline seed `_headline_kinds`): a 10-day window keeps each apart.
  const near = () => `&tl_from=${isoAdd(-9)}&tl_to=${isoAdd(1)}`;

  test("the headline kinds draw their shapes: official in the market-wide band, incidents as periods (TT-40, TT-44)", async ({ page }) => {
    await open(page, near());
    const shape = (id: string) => page.getByTestId(`pt-tl-mark-${id}`);
    await expect(shape("sec-off1")).toHaveAttribute("data-shape", "tick-round");
    await expect(shape("fil-news1")).toHaveAttribute("data-shape", "dot");
    await expect(shape("fil-rel1")).toHaveAttribute("data-shape", "hexagon");
    await expect(shape("pol-adv1")).toHaveAttribute("data-shape", "ring");
    // Rows mount in view (frozen 10.4); the strip's label lines (20-12-26) push the incident row lower.
    await page.getByTestId("pt-tl-lanes").evaluate((el) => el.scrollIntoView({ block: "end" }));
    await expect(shape("kraken-inc1")).toHaveAttribute("data-shape", "bar");
    await expect(shape("kraken-inc1")).toHaveAttribute("data-open-end", "true");
    await open(page, `&tl_from=${isoAdd(15)}&tl_to=${isoAdd(25)}`);           // the seeded one-off cliff at day 20
    await page.getByTestId("pt-tl-lane-supply").scrollIntoViewIfNeeded();
    await expect(shape("filecoin:team-cliff")).toHaveAttribute("data-shape", "diamond-stem");
    await open(page, near());
    await expect(shape("sec-off1")).toHaveAttribute("aria-label", /^official notice, .*market-wide/);
    await expect(page.getByTestId("pt-tl-mark-defs")).toBeAttached();
  });

  test("news for all coins is opt-in and kept in the URL (TT-41)", async ({ page }) => {
    await open(page, wide());
    const asked = page.waitForRequest((r) => r.url().includes("/api/pair-trading/timeline?") && r.url().includes("news=all"));
    await page.getByTestId("pt-tl-news-all").click();
    await asked;
    await expect(page).toHaveURL(/tl_news=all/);
    await page.goto(`/pair-trading/timeline${wide().replace(/&/g, "?")}`);
    await expect(page.getByTestId("pt-tl-news-note")).toContainText("News is drawn for the chosen legs only");
  });

  test("a step-change rate is a stated band; future items of the legs are dated scheduled lines, never a countdown (TT-43, TT-45, TT-46)", async ({ page }) => {
    const f = facts();
    await open(page, wide());
    await page.getByTestId("pt-tl-lane-supply").scrollIntoViewIfNeeded();
    const band = page.getByTestId(`pt-tl-emission-${f.emission_segments[0]}`);
    await expect(band).toContainText(/tokens a year \(stated\)/);
    const lines = page.locator(".pt-tl-scheduled");
    await expect(lines.first()).toBeAttached();
    expect(await lines.count()).toBeLessThanOrEqual(8);
    await expect(page.locator(".pt-tl-scheduled-label").first()).toHaveText(/^scheduled · (unlock|vote ends) · (FIL|POL) · \d{4}-\d{2}(-\d{2})?$/);
    const text = await visibleText(page);
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
    expect(text).not.toMatch(COUNTDOWN);
  });
});

test.describe("/pair-trading/timeline ledger (Timetable v2 Slice 5)", () => {
  test("the ledger follows the window with N of M; Whole range lists the range; sorting is asked of the server (TT-47, TT-73)", async ({ page }) => {
    const asked: URL[] = [];
    page.on("request", (r) => { if (r.url().includes("/api/pair-trading/timeline/ledger")) asked.push(new URL(r.url())); });
    await open(page);
    const count = page.getByTestId("pt-tl-ledger-count");
    await expect(count).toContainText(/^\d+ of \d+ in this window$/);
    const [from, to] = ((await page.getByTestId("pt-tl-window").textContent()) ?? "").split(" to ");
    const windowed = asked.at(-1)!;
    expect(windowed.searchParams.get("start")).toBe(from);
    expect(windowed.searchParams.get("end")! <= to).toBe(true);
    const [n, m] = ((await count.textContent()) ?? "").match(/\d+/g)!.map(Number);
    expect(n).toBeLessThanOrEqual(m);
    await page.getByTestId("pt-tl-ledger-whole").check();
    await expect(count).toHaveText(new RegExp(`^${m} of ${m} in the whole range$`));
    expect(asked.at(-1)!.searchParams.has("start")).toBe(false);
    const before = await page.getByTestId(/^pt-tl-ledger-row-/).evaluateAll((els) => els.map((e) => (e as HTMLElement).dataset.id));
    await page.getByTestId("pt-tl-ledger-sort-kind").click();
    await expect.poll(() => asked.at(-1)!.searchParams.get("sort")).toBe("kind");
    await expect(page.getByTestId("pt-tl-ledger-sort-kind").locator("xpath=..")).toHaveAttribute("aria-sort", "ascending");
    await expect.poll(async () => (await page.getByTestId(/^pt-tl-ledger-row-/).evaluateAll(
      (els) => els.map((e) => (e as HTMLElement).dataset.id))).sort().join()).toBe([...before].sort().join());
  });
});
