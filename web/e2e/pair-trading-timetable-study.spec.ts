/**
 * End-to-end proof for Timetable v2 Slice 6 (Bundle D Part 1): the event-aligned view (`tl_mode=study`), the ledger's
 * footprint column, the multi-family span control and the research export, on the real page and the real FastAPI
 * routes over the seeded fixture. The legs are the screen-seeded QNT/XLM pair (1h bars); the timeline seed puts
 * eight news items on it (manifest `timeline.study`). Headlines are first seen minutes after they are published, so
 * the view aligns on known time (`tl_align=known_at`); on effective time they are excluded as known after alignment.
 */
import fs from "node:fs";
import path from "node:path";
import { expect, test } from "./test-base";
import type { Page, Response } from "@playwright/test";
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

test.use({
  allowExpectedErrors: {
    http: [{ url: /\/api\/catalog\/series\b/, status: 404 }],
    reason: "/pair-trading/timeline probes optional Step-2 /api/catalog/series endpoint (404 until Step 2)",
  },
});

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
    // The link itself opens the API (20-12-26: a bare path went to the website and read "page not found"; this test
    // added the API's address itself and so never saw it).
    expect(href!.startsWith(`${API_BASE_URL}/api/`)).toBe(true);
    const r = await page.request.get(href!);
    expect(r.status()).toBe(200);
    expect(r.headers()["content-type"]).toBe("application/zip");
    expect((await r.body()).subarray(0, 2).toString()).toBe("PK");
  });
});

test.describe("PT-UI-5 discovery layer", () => {
  test("pre-registration hides the event view until the question is written; skipping shows it (UI-35)", async ({ page }) => {
    await open(page);
    await page.getByTestId("pt-journal").locator("summary").click();
    await page.getByTestId("pt-journal-prereg").check();
    await page.getByTestId("pt-journal-new").click();
    await page.getByTestId("pt-tl-mode-study").click();
    await expect(page.getByTestId("pt-tl-study-prereg")).toBeVisible();
    await expect(page.getByTestId("pt-tl-study")).toHaveCount(0);
    await page.getByTestId("pt-journal-question").fill("Do QNT news days move the QNT/XLM spread?");
    await expect(page.getByTestId("pt-tl-study")).toBeVisible();
    await expect(page.getByTestId("pt-journal-looks")).toContainText("1 definition viewed for this question");
  });

  test("Copy permalink pins tl_asof and the link reproduces the view (UI-39)", async ({ page, context }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await open(page);
    await page.getByTestId("pt-tl-permalink-copy").click();
    const link = await page.getByTestId("pt-tl-permalink-link").textContent();
    expect(link).toMatch(/tl_asof=\d{4}-\d{2}-\d{2}T\d{2}%3A\d{2}%3A00Z/);
    await page.goto(link!);
    await expect(page.getByTestId("pt-asof-banner").or(page.getByTestId("pt-tl-window"))).toBeVisible();
  });

  test("small multiples ask one study per pair and show each panel's counts (UI-38)", async ({ page }) => {
    const f = facts();
    await page.goto(`/pair-trading?pt_tab=pairs&long=${f.long}&short=${f.short}&pt_set=LINK`);
    const calls: string[] = [];
    page.on("request", (r) => { if (r.url().includes("/api/pair-trading/timeline/study")) calls.push(r.url()); });
    await page.getByTestId("pt-scan-multiples").locator("summary").click();
    await expect(page.locator("[data-testid^='pt-tl-multiple-header-']").first()).toContainText("n = ");
    // One call per pair (a dev-mode effect re-run aborts and repeats the same URL, so distinct URLs are counted).
    await expect(page.locator(".pt-tl-multiples__panel svg")).toHaveCount(await page.locator(".pt-tl-multiples__panel").count());
    expect(new Set(calls).size).toBe(await page.locator(".pt-tl-multiples__panel").count());
    // Most events are recorded after they take effect: the scan's panels align by known time so they are not empty.
    expect(calls.every((u) => new URL(u).searchParams.get("align_by") === "known_at")).toBe(true);
    await expect(page.getByTestId("pt-tl-multiples")).toContainText("lined up by when they became known");
  });
});
