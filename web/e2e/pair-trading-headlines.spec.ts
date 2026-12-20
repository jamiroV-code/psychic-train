/**
 * End-to-end proof for the Pair Trading headline lanes (Phase 05b, AC-10). Real browser, real Next.js pages, real
 * FastAPI `/api/pair-trading/headlines` on the fixture `seed_e2e_pair_trading.py` writes (headline seed:
 * `api/scripts/pair_trading_seed/headlines.py`). No browser-side API mock: the refresh scenario appends one item to
 * the E2E cache root through `append_new_item()` (guarded by COMPARISON_E2E=1 and the E2E root) and `page.clock`
 * drives the poll interval. The headline seed needs no DPAPI or other Windows-only input.
 */
import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { REPO_ROOT, fixtureEnv } from "./fixture-config";

const LANES = ["exchange-announcement", "official", "publisher", "protocol", "service-status"];
const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

function seedHeadlines(command: "append" | "restore"): string {
  return execFileSync("uv", ["run", "--project", "api", "python", "-m", "api.scripts.pair_trading_seed.headlines",
                             command],
                      { cwd: REPO_ROOT, env: { ...process.env, ...fixtureEnv }, encoding: "utf8" }).trim();
}

function appendNewItem(): string {
  return seedHeadlines("append");
}

async function laneText(page: Page): Promise<string> {
  return page.getByTestId("pt-headlines").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

test.describe("Pair Trading headline lanes (Phase 05b)", () => {
  // PT-UI-2a (QU-3, UI spec 7.9): the lanes live on the Headlines tab; on the Pair page the leg evidence's "Tagged
  // headlines" blocks are the headlines until PT-UI-4's evidence tab. Same assertions as before the move.
  test("lanes are named separately on the Headlines tab, each with its status, with no verdict words", async ({ page }) => {
    await page.goto("/pair-trading?pt_tab=headlines");
    const lane = page.getByTestId("pt-headlines");
    await expect(lane).toBeVisible();
    for (const id of LANES) {
      await expect(page.getByTestId(`pt-headlines-list-${id}`)).toBeVisible();
      await expect(page.getByTestId(`pt-headlines-status-${id}`)).toBeAttached();
    }
    await expect(page.getByTestId("pt-headlines-list-official").getByTestId("pt-headline-item").first())
      .toBeVisible();
    const text = await laneText(page);
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
  });

  test("the Pair page's headlines are the leg evidence's Tagged headlines, one block per leg", async ({ page }) => {
    await page.goto("/pair-trading/pair?long=PEPE&short=SHIB");
    await expect(page.getByTestId("pt-headlines")).toHaveCount(0);
    for (const side of ["long", "short"]) {
      await expect(page.locator(`#pt-leg-evidence-${side}-headlines`)).toBeVisible();
    }
    const text = (await page.getByTestId("pt-leg-evidence").evaluate((el) => {
      const copy = el.cloneNode(true) as HTMLElement;
      copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
      return copy.textContent ?? "";
    })).toLowerCase();
    expect(FORBIDDEN_WORDS.filter((w) => text.includes(w))).toEqual([]);
  });

  test("a new item appears after one interval without reload; the interval and update time hold", async ({ page }) => {
    await page.clock.install();
    await page.goto("/pair-trading?pt_tab=headlines");
    const official = page.getByTestId("pt-headlines-list-official");
    await expect(official.getByTestId("pt-headline-item").first()).toBeVisible();
    await page.getByTestId("pt-headlines-interval").selectOption("60");
    const updated = page.getByTestId("pt-headlines-updated");
    const before = await updated.textContent();
    const title = appendNewItem();
    try {
      await expect(official.getByText(title)).toHaveCount(0);
      await page.clock.runFor(61_000);
      await expect(official.getByText(title)).toBeVisible();
      await expect(updated).not.toHaveText(before ?? "");
      await expect(page.getByTestId("pt-headlines-collected")).toContainText("UTC");
      await page.reload();
      await expect(page.getByTestId("pt-headlines-interval")).toHaveValue("60");
    } finally {
      // The appended item is market-wide: left in the store it would join the timeline's ledger in later specs.
      seedHeadlines("restore");
    }
  });

  test("my two legs: the three named coin states", async ({ page }) => {
    await page.goto("/pair-trading?long=PEPE&short=SHIB&pt_tab=headlines");
    await page.getByTestId("pt-headlines-scope-legs").check();
    const protocol = page.getByTestId("pt-headlines-list-protocol");
    await expect(protocol.locator("[data-testid=pt-headlines-coin-state][data-coin=SHIB]"))
      .toHaveAttribute("data-state", "source-unavailable");
    await expect(page.getByTestId("pt-headlines-list-publisher")
      .locator("[data-testid=pt-headlines-coin-state][data-coin=PEPE]"))
      .toHaveAttribute("data-state", "no-headlines-in-period");
    await page.goto("/pair-trading?long=QZX&short=PEPE&pt_tab=headlines");
    await page.getByTestId("pt-headlines-scope-legs").check();
    await expect(page.getByTestId("pt-headlines-list-official")
      .locator("[data-testid=pt-headlines-coin-state][data-coin=QZX]"))
      .toHaveAttribute("data-state", "cannot-be-collected");
  });

  test("one publisher story with its count, and round-ups hidden on request", async ({ page }) => {
    await page.goto("/pair-trading?pt_tab=headlines");
    const publisher = page.getByTestId("pt-headlines-list-publisher");
    await expect(publisher.getByTestId("pt-headline-item")).toHaveCount(2);
    await expect(publisher.getByText("also reported by 1 other source")).toHaveCount(2);
    const exchange = page.getByTestId("pt-headlines-list-exchange-announcement");
    const roundup = exchange.getByText("Delisting batch:", { exact: false });
    await expect(roundup).toBeVisible();
    await page.getByTestId("pt-headlines-hide-roundups").check();
    await expect(roundup).toHaveCount(0);
    await expect(page.getByTestId("pt-headlines-hidden")).toContainText("round-up");
  });
});
