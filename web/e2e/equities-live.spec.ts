/** Worker disabling and source-aware refresh policy on the guarded offline stack. */
import { expect, test } from "./offline-fixture";
import type { APIRequestContext } from "@playwright/test";

import { API_BASE_URL } from "./fixture-config";


async function equitiesStatus(request: APIRequestContext) {
  const res = await request.get(`${API_BASE_URL}/api/equities/status`);
  expect(res.ok()).toBe(true);
  return (await res.json()) as { running: boolean; disabled_reason: string | null; last_bar_date: string | null };
}

test("disabled automatic refresh remains distinct from browser checks and native cadence", async ({ page, request }) => {
  const status = await equitiesStatus(request);
  expect(status.running).toBe(false);
  expect(status.disabled_reason).toBe("SCREENER_REFRESH_WORKER=0");
  await page.goto("/equities");
  const strip = page.getByTestId("freshness-strip");
  await expect(strip.getByTestId("strip-checked")).toBeVisible();
  await expect(strip).toContainText("SCREENER_REFRESH_WORKER=0");
  await expect(strip.getByTestId("strip-help")).toContainText(/15 min/i);
});

test("with the worker off nothing reads overdue", async ({ page }) => {
  await page.goto("/equities");
  const strip = page.getByTestId("freshness-strip");
  await expect(strip.getByTestId("strip-checked")).toBeVisible();
  await expect(strip.getByTestId("strip-overdue")).toHaveCount(0);
  await expect(strip).not.toContainText("overdue: expected");
});
