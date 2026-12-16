/**
 * End-to-end proof for Timetable v2 Slice 2 (PLAN step 12): L1 context and the L1b co-movement strip on
 * /pair-trading/timeline, real browser, real Next.js page, real FastAPI `/api/pair-trading/timeline/context` on the
 * seeded fixture. R2 deviation (owner choice "other-legs"): the legs are a screen-seeded USD pair with 1h bars,
 * passed in the URL, not the timeline seed's FIL/POL.
 */
import { expect, test, type Page, type Response } from "@playwright/test";
import type { TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import type { ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";
import type { PairResponse } from "@/lib/types/pair-trading/pair";
import { API_BASE_URL } from "./fixture-config";

const LONG = "LINK";
const SHORT = "SUI";
const VERDICT_WORDS = [
  "score", "signal", "strong", "weak", "decoupl\\w*", "abnormal", "edge", "alpha", "verdict", "rating", "bullish", "bearish",
  "recommend\\w*", "outperform\\w*", "underperform\\w*", "cheap", "expensive", "mean revert\\w*",
];

const isContext = (r: Response) => r.url().includes("/api/pair-trading/timeline/context") && r.ok();
const isStubs = (r: Response) => new URL(r.url()).pathname === "/api/pair-trading/timeline" && r.ok();
const open = (page: Page, extra = "") => page.goto(`/pair-trading/timeline?long=${LONG}&short=${SHORT}${extra}`);

async function visibleText(page: Page): Promise<string> {
  return page.locator("main").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
    return (copy.textContent ?? "").toLowerCase();
  });
}

test.describe("/pair-trading/timeline context (Timetable v2 Slice 2)", () => {
  test("the default anchor is the Pair view's anchor (TT-18)", async ({ page }) => {
    const ctx = page.waitForResponse(isContext);
    await open(page);
    const body = (await (await ctx).json()) as ContextSeriesResponse;
    const pair = (await (await page.request.get(`${API_BASE_URL}/api/pair-trading/pair?long=${LONG}&short=${SHORT}`)).json()) as PairResponse;
    expect(Date.parse(body.anchor_resolved.instant)).toBe(Date.parse(pair.anchor_resolved.instant));
    await expect(page.getByTestId("pt-tl-ctx-anchor-shown"))
      .toContainText(`t0 = 100 at ${body.anchor_resolved.instant.slice(0, 16).replace("T", " ")} UTC`);
    await expect(page.getByTestId("pt-tl-l1")).toBeVisible();
    await expect(page.getByTestId("pt-tl-l1b")).toBeVisible();
  });

  test("Anchor L1 here writes tl_anchor and the anchor point reads 100 in the twin table (TT-18, TT-29)", async ({ page }) => {
    await open(page, "&tl_from=2026-11-15&tl_to=2026-12-12");
    const mark = page.locator(".pt-tl-mark[data-mark]").first();          // one event (a cluster opens a list)
    await expect(mark).toBeVisible();
    await mark.click();
    await page.getByTestId("pt-tl-inspector-anchor").click();
    await expect(page).toHaveURL(/tl_anchor=\d{4}-\d{2}-\d{2}T\d{2}(%3A|:)00/);
    const anchor = decodeURIComponent(new URL(page.url()).searchParams.get("tl_anchor") ?? "");
    const anchorMs = Date.parse(anchor.endsWith("Z") ? anchor : `${anchor}Z`);
    await expect(page.getByTestId("pt-tl-ctx-anchor-shown")).toContainText("t0 = 100 at");
    // The event may sit outside the window: open a week around the anchor (1h bars), keeping tl_anchor.
    const day = (ms: number) => new Date(ms).toISOString().slice(0, 10);
    await open(page, `&tl_anchor=${encodeURIComponent(anchor)}&tl_from=${day(anchorMs - 5 * 86_400_000)}&tl_to=${day(anchorMs + 86_400_000)}`);
    await page.getByTestId("pt-tl-ctx-table").locator("summary").click();
    const row = page.getByTestId("pt-tl-ctx-table-row").filter({ hasText: "anchor: opens of the bar starting here" });
    await expect(row).toHaveCount(1);
    await expect(row.locator("td").first()).toHaveText("100.00");
    expect(Number(await row.getAttribute("data-t"))).toBe(anchorMs);
  });

  test("pan and zoom keep every value: a bar close reads the same after moving away and back (TT-17)", async ({ page }) => {
    await open(page, "&tl_from=2026-11-20&tl_to=2026-12-04");
    await page.getByTestId("pt-tl-ctx-table").locator("summary").click();
    const rows = page.getByTestId("pt-tl-ctx-table-row");
    await expect(rows.first()).toBeVisible();
    const pick = rows.nth(10);
    const t = await pick.getAttribute("data-t");
    const before = await pick.textContent();
    await page.getByRole("button", { name: "Later" }).click();
    await page.getByRole("button", { name: "Zoom out" }).click();
    await page.getByRole("button", { name: "Zoom in" }).click();
    await page.getByRole("button", { name: "Earlier" }).click();
    await expect(page.getByTestId("pt-tl-window")).toHaveText("2026-11-20 to 2026-12-04");
    await expect(page.locator(`[data-testid="pt-tl-ctx-table-row"][data-t="${t}"]`)).toHaveText(before ?? "");
  });

  test("tl_asof hides an event known later and shows the banner; Live clears it (T2-6)", async ({ page }) => {
    const live = page.waitForResponse(isStubs);
    await open(page);
    const stubs = ((await (await live).json()) as TimelineResponseV2).stubs;
    // An event never revised (stub flag bit 1 clear): its known time is its first sighting, so an earlier asof hides it.
    const firstSeen = stubs.id.map((id, i) => ({ id, known: stubs.known_ms[i] })).filter((_, i) => (stubs.flags[i] & 1) === 0)
      .sort((a, b) => a.known - b.known);
    const { id, known: later } = firstSeen[Math.floor(firstSeen.length / 2)];
    const asof = new Date(later - 3_600_000).toISOString().slice(0, 19) + "Z";
    const past = page.waitForResponse((r) => isStubs(r) && new URL(r.url()).searchParams.get("asof") !== null);
    await open(page, `&tl_asof=${encodeURIComponent(asof)}`);
    const shown = ((await (await past).json()) as TimelineResponseV2).stubs;
    expect(shown.id).not.toContain(id);
    expect(shown.known_ms.every((k) => k <= Date.parse(asof))).toBe(true);
    // PT-UI-2a D-P2-4: the banner and Live are the section shell's; same assertions as Slice 2.
    await expect(page.getByTestId("pt-asof-banner")).toContainText("As known on");
    await expect(page.getByTestId(`pt-tl-mark-${id}`)).toHaveCount(0);
    await page.getByTestId("pt-asof-live").click();
    await expect(page).not.toHaveURL(/tl_asof=/);
    await expect(page.getByTestId("pt-asof-banner")).toHaveCount(0);
  });

  test("the 60-day correlation window asks its own tiles and writes tl_c_l; the stubs are not asked again (D2-8)", async ({ page }) => {
    const ctx = page.waitForResponse(isContext);
    await open(page, "&tl_l1b=corr,vol-ratio");
    await ctx;
    await page.waitForLoadState("networkidle");
    let stubs = 0;
    page.on("response", (r) => { if (isStubs(r)) stubs += 1; });
    const wide = page.waitForResponse((r) => isContext(r) && new URL(r.url()).searchParams.get("c_l") === "60");
    await page.getByTestId("pt-tl-ctx-cl").selectOption("60");
    const body = (await (await wide).json()) as ContextSeriesResponse;
    const corr = body.channels.find((c) => c.key === "corr");
    expect(corr?.window).toMatch(/^60 d · (1h|4h|1d) bars · simple returns$/);
    expect(body.channels.find((c) => c.key === "vol-ratio")?.window).toBe(corr?.window);
    await expect(page).toHaveURL(/tl_c_l=60/);
    expect(stubs).toBe(0);
  });

  test("the L1 and L1b chips toggle with no request; no verdict word on the page (T2-7, T2-1)", async ({ page }) => {
    const ctx = page.waitForResponse(isContext);
    await open(page);
    await ctx;
    await expect(page.getByTestId("pt-tl-l1")).toBeVisible();
    await page.waitForLoadState("networkidle");
    const asked: string[] = [];
    page.on("request", (r) => { if (r.url().includes("/api/pair-trading/timeline")) asked.push(r.url()); });
    for (const l of ["l1", "l1b"]) {
      await page.getByTestId(`pt-tl-layer-${l}`).click();
      await expect(page.getByTestId(`pt-tl-${l}`)).toHaveCount(0);
      await page.getByTestId(`pt-tl-layer-${l}`).click();
      await expect(page.getByTestId(`pt-tl-${l}`)).toBeVisible();
    }
    expect(asked).toEqual([]);
    const text = await visibleText(page);
    for (const w of VERDICT_WORDS) expect(text, w).not.toMatch(new RegExp(`\\b${w}\\b`));
    expect(text).not.toContain("passiv" + "e");
  });
});
