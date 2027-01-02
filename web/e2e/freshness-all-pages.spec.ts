import { expect, test } from "./test-base";
import type { BrowserContext, Page } from "@playwright/test";
import { E2E_EPOCH } from "./fixture-config";
import { createRouteInventory } from "./route-inventory";

const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

async function enforceLoopbackOnly(context: BrowserContext): Promise<string[]> {
  const external: string[] = [];
  await context.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)) return route.continue();
    external.push(url.href);
    return route.abort("blockedbyclient");
  });
  return external;
}

function trackErrors(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      errors.push(`console.error: ${msg.text()}`);
    }
  });
  return errors;
}

function makeSummaryPayload(overrides: Record<string, unknown> = {}) {
  return {
    status: "pass",
    server_time: E2E_EPOCH,
    supervisor_alive: true,
    supervisor_heartbeat_at: E2E_EPOCH,
    freshness_revision: 1,
    in_flight: false,
    in_flight_datasets: [],
    bootstrapping: false,
    supervisor: {
      running: true,
      state: "running",
      disabled_reason: null,
      last_heartbeat_utc: E2E_EPOCH,
      heartbeat_age_seconds: 5,
      heartbeat_threshold_seconds: 120,
      last_refresh_utc: E2E_EPOCH,
      next_refresh_utc: "2026-11-27T17:45:00Z",
      collector_running: true,
      collector_last_heartbeat_utc: E2E_EPOCH,
      route_feeder_last_heartbeat_utc: E2E_EPOCH,
    },
    global_banner: "ok",
    degraded_count: 0,
    unavailable_count: 0,
    domains: {
      screener: {
        status: "current",
        last_refresh_utc: E2E_EPOCH,
        next_refresh_utc: "2026-11-27T17:45:00Z",
        budget_unlock_utc: null,
        retry_allowed: true,
        retry_cooldown_seconds: 0,
        retry_blocked_reason: null,
        action_required: null,
        alerts: [] as string[],
        datasets: ["screener_ohlcv"],
      },
      pair_trading: {
        status: "current",
        last_refresh_utc: E2E_EPOCH,
        next_refresh_utc: null,
        budget_unlock_utc: null,
        retry_allowed: false,
        retry_cooldown_seconds: 0,
        retry_blocked_reason: "observe-only",
        action_required: null,
        alerts: [] as string[],
        datasets: ["pair_trading_collector", "pair_trading_supply_archive"],
      },
    },
    ...overrides,
  };
}

test.describe("RFC-004 unified freshness strip and ChartStatus across all pages", () => {
  test("every non-pair-trading page + /system mounts FreshnessStrip, Brussels clock, and ChartStatus with BtcLegChart unmounted on /screener", async ({
    context,
    page,
  }) => {
    test.setTimeout(180_000);
    const external = await enforceLoopbackOnly(context);
    const errors = trackErrors(page);

    const routes = createRouteInventory().filter((r) => !r.path.startsWith("/pair-trading"));
    const chartStatusSelectors: Record<string, string> = {
      "/screener": '[data-testid="spaghetti-chart-status"]',
      "/equities": '[data-testid="spaghetti-chart-status"]',
      "/regime": '[data-testid="regime-status-net_liquidity"]',
      "/bitcoin-context": '[data-testid="bitcoin-context-chart-status"]',
      "/narrative": '[data-testid="attention-chart-status"]',
      "/pairs": '[data-testid="pairs-chart-status"]',
      "/onchain": '[data-testid="onchain-comparison-chart-status"]',
      "/perp": '[data-testid="perp-chart-status-price"]',
      "/research/direction": '[data-testid="research-direction-status"]',
      "/workbench": '[data-testid^="quant-pane-status-"]',
      "/backtest": '[data-testid="backtest-status"]',
    };

    for (const route of routes) {
      const targetPath = route.resolvePath ? route.resolvePath() : route.path;
      await page.goto(targetPath);
      if (route.ready) {
        await expect(page.locator(route.ready).first(), `ready marker on ${targetPath}`).toBeVisible();
      }
      const strip = page.getByTestId("freshness-strip");
      await expect(strip, `FreshnessStrip missing on ${targetPath}`).toBeVisible();
      await expect(page.getByTestId("strip-clock")).toContainText(/CE(S?)T/);

      if (targetPath === "/screener") {
        await expect(page.getByTestId("btc-leg-chart")).toHaveCount(0);
      }

      const csSel = targetPath.startsWith("/pairs/")
        ? '[data-testid="pairs-spread-chart-status"]'
        : chartStatusSelectors[route.path];
      if (csSel) {
        const cs = page.locator(csSel).first();
        await expect(cs, `ChartStatus missing on ${targetPath}`).toBeVisible();
        await cs.locator("summary").click();
        const detail = cs.locator(".chart-status__detail");
        await expect(detail).toBeVisible();
        await expect(detail).toContainText("Source:");
        await expect(detail).toContainText("As of:");
        await expect(detail).toContainText("Reason:");
        const box = await detail.boundingBox();
        const vp = page.viewportSize()!;
        expect(box, `detail boundingBox on ${targetPath}`).not.toBeNull();
        expect(box!.x).toBeGreaterThanOrEqual(0);
        expect(box!.y).toBeGreaterThanOrEqual(0);
        expect(box!.x + box!.width).toBeLessThanOrEqual(vp.width);
        expect(box!.y + box!.height).toBeLessThanOrEqual(vp.height);
      }
    }

    expect(errors).toEqual([]);
    expect(external).toEqual([]);
  });

  test("pair-trading pages remain un-frozen (P17), show observe-only FreshnessStrip, singular CoinGeckoAttribution, ChartStatus, and zero forbidden words", async ({
    context,
    page,
  }) => {
    const external = await enforceLoopbackOnly(context);
    const errors = trackErrors(page);

    for (const url of ["/pair-trading", "/pair-trading/pair?long=AVAX&short=HBAR"]) {
      await page.goto(url);
      if (url === "/pair-trading") {
        await expect(page.getByTestId("pt-chart")).toBeVisible();
        await expect(page.getByTestId("pt-screen-chart-status")).toBeVisible();
      } else {
        await expect(page.locator('[data-testid="pt-ratio-chart"] path').first()).toBeVisible();
        await expect(page.getByTestId("pt-ratio-chart-status")).toBeVisible();
        await expect(page.getByTestId("pt-ratio-inset-status")).toBeVisible();
        await page.getByTestId("pt-canvas-legs").click();            // PT-UI-4: one canvas mode at a time
        await expect(page.getByTestId("pt-legs-chart-status")).toBeVisible();
      }

      const strip = page.getByTestId("freshness-strip");
      await expect(strip).toBeVisible();
      await expect(page.getByTestId("strip-retry")).toHaveCount(0);
      await expect(page.getByTestId("strip-retry-note")).toHaveCount(0);
      await expect(page.getByTestId("strip-overdue")).toHaveCount(0);
      await expect(page.getByTestId("pt-coingecko-attribution")).toHaveCount(1);

      const mainText = await page.locator("main").evaluate((el) => {
        const copy = el.cloneNode(true) as HTMLElement;
        copy.querySelectorAll("[data-source-text]").forEach((n) => n.remove());
        return (copy.textContent ?? "").toLowerCase();
      });
      const sentence = "the ratio change is a price relation, not the profit or loss of a position.";
      expect(mainText.split(sentence).join("")).not.toMatch(/\b(profit|loss)\b/);
      for (const word of FORBIDDEN_WORDS) {
        expect(mainText, `forbidden word ${word} on ${url}`).not.toContain(word);
      }
    }

    expect(errors).toEqual([]);
    expect(external).toEqual([]);
  });

  test.describe("FreshnessStrip error states", () => {
    test.use({
      allowExpectedErrors: {
        console: [/Failed to load resource: net::ERR_FAILED/],
        reason: "Intentional route.abort('failed') to verify FreshnessStrip unreachable state",
      },
    });

  test("FreshnessStrip renders unreachable, supervisor stopped, bootstrapping, degraded+quarantine, and refreshing auto-refresh states", async ({
    context,
    page,
  }) => {
    test.setTimeout(120_000);
    const external = await enforceLoopbackOnly(context);

    let mode: "ok" | "unreachable" | "stopped" | "bootstrapping" | "other_degraded" | "degraded" | "degraded_refreshing" | "refreshing" | "other_in_flight" = "ok";
    let rev = 1;
    let inFlight = false;
    let boardCalls = 0;
    let unreachableAttempts = 0;
    let summaryServed = 0;
    let summaryServedKey = "";
    const currentSummaryKey = () => `${mode}:${inFlight}:${rev}`;

    await page.route("**/api/screener/board*", async (route) => {
      boardCalls += 1;
      await route.continue();
    });

    await page.route("**/api/freshness/summary", async (route) => {
      if (mode === "unreachable") {
        unreachableAttempts += 1;
        return route.abort("failed");
      }
      const key = currentSummaryKey();
      let payload: ReturnType<typeof makeSummaryPayload>;
      if (mode === "stopped") {
        payload = makeSummaryPayload({
          global_banner: "supervisor_stopped",
          supervisor_alive: false,
          supervisor: {
            running: false,
            state: "stopped",
            disabled_reason: "worker_crashed",
            last_heartbeat_utc: E2E_EPOCH,
            heartbeat_age_seconds: 300,
            heartbeat_threshold_seconds: 120,
            last_refresh_utc: E2E_EPOCH,
            next_refresh_utc: null,
            collector_running: false,
            collector_last_heartbeat_utc: null,
            route_feeder_last_heartbeat_utc: null,
          },
        });
      } else if (mode === "bootstrapping") {
        payload = makeSummaryPayload({ global_banner: "bootstrapping", bootstrapping: true });
        payload.domains.screener.status = "bootstrapping";
      } else if (mode === "other_degraded") {
        payload = makeSummaryPayload({ global_banner: "upstream_degraded", degraded_count: 1 });
      } else if (mode === "degraded" || mode === "degraded_refreshing") {
        payload = makeSummaryPayload({
          global_banner: mode === "degraded_refreshing" ? "refreshing" : "upstream_degraded",
          degraded_count: 1,
          in_flight: mode === "degraded_refreshing",
          in_flight_datasets: mode === "degraded_refreshing" ? ["screener_ohlcv"] : [],
        });
        payload.domains.screener.status = "warning";
        payload.domains.screener.alerts = ["schema_drift"];
      } else if (mode === "other_in_flight") {
        payload = makeSummaryPayload({
          global_banner: "refreshing",
          in_flight: true,
          in_flight_datasets: ["onchain_growth"],
          freshness_revision: rev,
        });
      } else if (mode === "refreshing") {
        payload = makeSummaryPayload({
          global_banner: inFlight ? "refreshing" : "ok",
          in_flight: inFlight,
          in_flight_datasets: inFlight ? ["screener_ohlcv"] : [],
          freshness_revision: rev,
        });
      } else {
        payload = makeSummaryPayload();
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(payload),
      });
      summaryServed += 1;
      summaryServedKey = key;
    });

    await page.goto("/screener");
    await expect(page.getByTestId("spaghetti-legend")).toBeVisible();
    await expect(page.getByTestId("strip-retry")).toHaveCount(0);
    const initialBoardCalls = boardCalls;
    // Step the fake clock in 2 s increments (< 10 s CHECK_TIMEOUT_MS) until a new
    // response for the current mode is served; a single 65 s jump fires the poller's
    // 10 s AbortController timeout while a 2 s fast poll is still in flight.
    const pollSummary = async () => {
      const before = summaryServed;
      const targetKey = currentSummaryKey();
      for (let i = 0; i < 40; i += 1) {
        if (summaryServed > before && summaryServedKey === targetKey) return;
        await page.clock.runFor(2_000);
      }
      throw new Error(`Timed out waiting for /api/freshness/summary response (${targetKey})`);
    };

    // 1. Unrelated background dataset in-flight does NOT show Refreshing… on /screener
    mode = "other_in_flight";
    await pollSummary();
    await expect(page.getByTestId("strip-banner-refreshing")).toHaveCount(0);

    // 2. Domain dataset in-flight shows Refreshing… -> revision advances -> board refreshes in place
    mode = "refreshing";
    inFlight = true;
    await pollSummary();
    await expect(page.getByTestId("strip-banner-refreshing")).toHaveText("Refreshing…");

    inFlight = false;
    rev = 2;
    await pollSummary();
    await expect.poll(() => boardCalls).toBeGreaterThan(initialBoardCalls);

    // 3a. Unrelated global upstream_degraded does NOT show Upstream provider degraded on healthy /screener
    mode = "other_degraded";
    await pollSummary();
    await expect(page.getByTestId("strip-banner-degraded")).toHaveCount(0);

    // 3b. Domain-scoped upstream degraded + schema-drift alert
    mode = "degraded";
    await pollSummary();
    await expect(page.getByTestId("strip-banner-degraded")).toHaveText("Upstream provider degraded");
    await expect(page.getByTestId("strip-schema-drift")).toContainText("Schema drift quarantined");

    // 3c. QD-10: Refreshing never hides an active degraded warning
    mode = "degraded_refreshing";
    await pollSummary();
    await expect(page.getByTestId("strip-banner-degraded")).toHaveText("Upstream provider degraded");
    await expect(page.getByTestId("strip-refreshing-note")).toHaveText("Refreshing…");
    await expect(page.getByTestId("strip-schema-drift")).toContainText("Schema drift quarantined");

    // 4. Bootstrapping
    mode = "bootstrapping";
    await pollSummary();
    await expect(page.getByTestId("strip-banner-bootstrapping")).toHaveText("Bootstrapping…");

    // 5. Supervisor stopped
    mode = "stopped";
    await pollSummary();
    await expect(page.getByTestId("strip-banner-supervisor_stopped")).toHaveText("Supervisor stopped");

    // 6. QD-6: 1 failed poll does NOT show unreachable and retries after 5 s; 2nd consecutive failure shows unreachable
    mode = "unreachable";
    for (let i = 0; i < 35 && unreachableAttempts < 1; i += 1) {
      await page.clock.runFor(2_000);
    }
    expect(unreachableAttempts).toBe(1);
    await expect(page.getByTestId("strip-banner-unreachable")).toHaveCount(0);
    await expect(page.getByTestId("strip-banner-supervisor_stopped")).toHaveText("Supervisor stopped");
    await page.clock.runFor(5_500);
    await expect.poll(() => unreachableAttempts).toBe(2);
    await expect(page.getByTestId("strip-banner-unreachable")).toHaveText("API server unreachable (retrying…)");
    await expect(page.getByTestId("spaghetti-legend")).toBeVisible();

    expect(external).toEqual([]);
  });
  });
});
