import { expect, test } from "./offline-fixture";

const BANNED_STANCE = /\b(?:aggressive|delta-neutral|delta\s+neutral|passive|bullish|bearish)\b/i;

test.describe("/system live operations view", () => {
  test("navigates from AppNav, renders heartbeats/datasets/budgets/retention, disables observe-only retry, and emits zero banned stance words", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(`console.error: ${msg.text()}`);
    });

    await page.goto("/screener");
    const nav = page.getByRole("navigation", { name: "Main" });
    await nav.getByTestId("nav-link-system").click();
    await expect(page).toHaveURL(/\/system$/);

    const view = page.getByTestId("system-status-view");
    await expect(view).toBeVisible();
    await expect(page.getByTestId("freshness-strip")).toBeVisible();

    await expect(page.getByTestId("system-summary")).toBeVisible();
    await expect(page.getByTestId("system-auto-healed")).toHaveText("2");
    await expect(page.getByTestId("system-heartbeat-freshness-supervisor")).toBeVisible();
    await expect(page.getByTestId("system-dataset-screener_ohlcv")).toBeVisible();
    await expect(page.getByTestId("system-dataset-pair_trading_collector")).toBeVisible();
    await expect(page.getByTestId("system-budget-bg-etf")).toBeVisible();
    await expect(page.getByTestId("system-retention")).toBeVisible();

    // Pair Trading datasets remain observe-only and blocked from manual retry.
    await expect(page.getByTestId("system-retry-pair_trading_collector")).toBeDisabled();

    // Filter by domain and verify non-matching rows disappear cleanly.
    await page.getByTestId("system-domain-filter").selectOption("pair_trading");
    await expect(page.getByTestId("system-dataset-pair_trading_collector")).toBeVisible();
    await expect(page.getByTestId("system-dataset-screener_ohlcv")).toHaveCount(0);

    // Zero banned stance/verdict tokens anywhere on /system.
    const text = (await view.textContent()) ?? "";
    expect(text).not.toMatch(BANNED_STANCE);
    expect(errors).toEqual([]);
  });
});
