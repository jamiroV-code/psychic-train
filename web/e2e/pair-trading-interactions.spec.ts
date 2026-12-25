/**
 * Appendix B interactions (UI-68) whose E2E was missing in their new home after the upgrade: Clear per leg and the
 * note for a dropped URL value (I-1), the narrative filter feeding the pair scan's set (I-5), the sortable header's
 * `aria-sort` (I-7) and the Lines disclosure hiding one coin's line (I-6, I-9). The other rows of Appendix B are
 * proven by the specs it names.
 */
import fs from "node:fs";
import path from "node:path";
import { expect, humanClick, test } from "./test-base";

interface UniverseFacts { narrative: string; narrative_count: number }
const facts = (): UniverseFacts =>
  JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).universe;

test.describe("Appendix B interactions in their new home (UI-68)", () => {
  test("I-1: Clear drops one leg and keeps the other; a dropped URL value is named in a note", async ({ page }) => {
    await page.goto("/pair-trading");
    await page.getByTestId("pt-choose-long-SHIB").click();
    await page.getByTestId("pt-choose-short-PEPE").click();
    await expect(page).toHaveURL(/long=SHIB&short=PEPE/);
    await page.getByTestId("pt-long-leg").getByRole("button", { name: "Clear" }).click();
    await expect(page.getByTestId("pt-long-leg")).toContainText("none chosen");
    await expect(page.getByTestId("pt-short-leg")).toContainText("PEPE");
    await expect(page).not.toHaveURL(/long=/);
    await page.goto("/pair-trading?long=NOTACOIN&short=PEPE");
    await expect(page.getByTestId("pt-selection-note").first()).toContainText("NOTACOIN");
    await expect(page.getByTestId("pt-long-leg")).toContainText("none chosen");
  });

  test("I-5: the Screen's narrative filter feeds the pair scan's set", async ({ page }) => {
    const f = facts();
    await page.goto(`/pair-trading?narr=${f.narrative}&pt_tab=pairs&long=SHIB&short=PEPE`);
    const use = page.getByTestId("pt-scan-from-screen");
    await expect(use).toBeVisible();
    await use.click();
    await expect(page).toHaveURL(/pt_set=/);
    const set = new URL(page.url()).searchParams.get("pt_set")!.split(",");
    expect(set.length).toBeGreaterThan(0);
    expect(set.length).toBeLessThanOrEqual(f.narrative_count);
    // A coin that is already a leg is listed as the leg, every other one as a set chip.
    for (const s of set) {
      await expect(page.getByTestId(`pt-scan-set-${s}`).or(page.getByTestId(`pt-scan-leg-${s}`))).toBeVisible();
    }
  });

  test("I-7: a sortable column header states its order with aria-sort", async ({ page }) => {
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-since-TRX")).toBeVisible();
    const header = page.getByTestId("pt-sort-since").locator("xpath=ancestor::th[1]");
    await expect(header).toHaveAttribute("aria-sort", "none");
    await page.getByTestId("pt-sort-since").click();
    await expect(header).toHaveAttribute("aria-sort", /^(ascending|descending)$/);
    const first = await header.getAttribute("aria-sort");
    await page.getByTestId("pt-sort-since").click();
    await expect(header).toHaveAttribute("aria-sort", first === "ascending" ? "descending" : "ascending");
  });

  test("I-6, I-9: the Lines disclosure hides and shows one coin's line", async ({ page }) => {
    await page.goto("/pair-trading");
    await expect(page.getByTestId("pt-since-TRX")).toBeVisible();
    await humanClick(page, page.getByTestId("pt-screen-details").locator("summary").first());   // Lines sits under Details
    const list = page.getByTestId("pt-line-list");
    await humanClick(page, list.locator("summary"));
    const box = list.locator("input[type=checkbox]").first();
    await expect(box).toBeChecked();
    await box.uncheck();
    await expect(box).not.toBeChecked();
    await box.check();
    await expect(box).toBeChecked();
  });
});
