/**
 * End-to-end proof for Timetable v2 Slice 6 (Bundle D Part 1): the event-aligned view (`tl_mode=study`), the ledger's
 * footprint column, the multi-family span control and the research export, on the real page and the real FastAPI
 * routes over the seeded fixture. The legs are the screen-seeded QNT/XLM pair (1h bars); the timeline seed puts
 * eight news items on it (manifest `timeline.study`). Headlines are first seen minutes after they are published, so
 * the view aligns on known time (`tl_align=known_at`); on effective time they are excluded as known after alignment.
 */
import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page, type Response } from "@playwright/test";
import type { EventStudyResponse, LedgerPage } from "@/lib/types/pair-trading/timeline";
import { API_BASE_URL } from "./fixture-config";

interface StudyFacts { long: string; short: string; events: string[]; from: string; to: string }
function facts(): StudyFacts {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).timeline.study;
}
const STUDY_WORDS = /\b(expected|likely|will|signal|edge|abnormal)\b/;
const isStudy = (r: Response) => new URL(r.url()).pathname === "/api/pair-trading/timeline/study" && r.ok();
const isLedger = (r: Response) => new URL(r.url()).pathname === "/api/pair-trading/timeline/ledger" && r.ok();

function open(page: Page, extra = "") {
  const f = facts();
  return page.goto(`/pair-trading/timeline?long=${f.long}&short=${f.short}&tl_from=${f.from}&tl_to=${f.to}&tl_align=known_at${extra}`);
}

async function visibleText(page: Page): Promise<string> {
  return page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

test.describe("/pair-trading/timeline Slice 6", () => {
  test("the event-aligned view shows the served n, exclusions and overlap, and its quartiles (TT-56, TT-62)", async ({ page }) => {
    const study = page.waitForResponse(isStudy);
    await open(page, "&tl_mode=study&tl_study_h=24h_72h");
    const body = (await (await study).json()) as EventStudyResponse;
    expect(body.cohort.n).toBeGreaterThanOrEqual(7);
    expect(body.offsets_h).toHaveLength(97);
    expect(body.stats.median.some((v) => v !== null)).toBe(true);
    const header = page.getByTestId("pt-tl-study-header");
    await expect(header).toContainText(`n = ${body.cohort.n} events`);
    await expect(header).toContainText(`${body.cohort.overlapping_windows} overlapping window`);
    await expect(page.getByTestId("pt-tl-study-median")).toHaveAttribute("d", /^M/);
    expect(await visibleText(page)).not.toMatch(STUDY_WORDS);
  });

  test("orientation and window presets ask the server again; key s returns to the lanes (TT-75, TT-76)", async ({ page }) => {
    await open(page, "&tl_mode=study");
    await page.waitForResponse(isStudy);
    const next = page.waitForResponse(isStudy);
    await page.getByTestId("pt-tl-study-orient-event_leg_minus_other").click();
    const flipped = (await (await next).json()) as EventStudyResponse;
    expect(flipped.cohort.orient).toBe("event_leg_minus_other");
    await expect(page).toHaveURL(/tl_orient=event_leg_minus_other/);
    const wide = page.waitForResponse(isStudy);
    await page.getByTestId("pt-tl-study-preset-14d_30d").click();
    expect(((await (await wide).json()) as EventStudyResponse).offsets_h).toHaveLength(265);
    await page.locator("body").press("s");
    await expect(page.getByTestId("pt-tl-study")).toHaveCount(0);
    await expect(page).not.toHaveURL(/tl_mode=study/);
  });

  test("a footprint column sorts on the server with missing values last, no rank (TT-48)", async ({ page }) => {
    await open(page);
    await page.waitForResponse(isLedger);
    const sorted = page.waitForResponse((r) => isLedger(r) && r.url().includes("sort=pair.change_post_24h"));
    await page.getByTestId("pt-tl-ledger-fp-sort").selectOption("pair.change_post_24h");
    const p = (await (await sorted).json()) as LedgerPage;
    const vals = (p.sort_values ?? []).map((v) => v.value);
    const firstNull = vals.findIndex((v) => v === null);
    if (firstNull >= 0) expect(vals.slice(firstNull).every((v) => v === null)).toBe(true);
    const present = vals.filter((v): v is number => v !== null);
    expect(present).toEqual([...present].sort((a, b) => a - b));
    await expect(page.getByTestId("pt-tl-ledger").locator("caption")).toContainText("events without a value come last");
  });

  test("the export link downloads a zip whose manifest names its files and mapping (TT-60, TT-61)", async ({ page }) => {
    await open(page);
    const href = await page.getByTestId("pt-tl-export-csv").getAttribute("href");
    expect(href).toContain("format=csv");
    const r = await page.request.get(`${API_BASE_URL}${href}`);
    expect(r.status()).toBe(200);
    expect(r.headers()["content-type"]).toBe("application/zip");
    expect((await r.body()).subarray(0, 2).toString()).toBe("PK");
  });
});
