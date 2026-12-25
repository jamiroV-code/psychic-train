import { defineConfig, devices } from "@playwright/test";
import { API_BASE_URL, API_PORT, B2, D18, E2E_CACHE_ROOT, REPO_ROOT, WEB_PORT, fixtureEnv } from "./e2e/fixture-config";

const CHROMIUM_PATH = process.env.PLAYWRIGHT_CHROMIUM_PATH || undefined;
const apiEnv = {
  ...fixtureEnv,
  SCREENER_REFRESH_WORKER: "0",
  SCREENER_ATTENTION_PC_WORKER: "0",
  SCREENER_ATTENTION_REDDIT_STREAM: "0",
  SPOT_VOLUME_REFRESH: "0",
  D18_API_PORT: String(API_PORT),
  SCREENER_CORS_ORIGINS: `http://localhost:${WEB_PORT}`,
  PAIR_TRADING_GOVERNANCE_SPACES_PATH: `${E2E_CACHE_ROOT}/pair_trading_governance_spaces.json`,   // Phase 07 seed map
};

const apiModule = D18
  ? "api.tests.daily_gap_e2e"
  : B2
    ? "api.tests.collector_status_e2e"
    : "api.tests.comparison_e2e";

export default defineConfig({
  testDir: "./e2e",
  // Dedicated offline fixture modes (`D18_E2E=1` for daily-data-gap and `B2_E2E=1` for collector-status)
  // run against their own seeded servers; standard `COMPARISON_E2E=1` runs all remaining 28 specs.
  testMatch: D18
    ? "daily-data-gap.spec.ts"
    : B2
      ? "collector-status.spec.ts"
      : [
          "contrast.spec.ts", "chart-comparison.spec.ts", "screener.spec.ts", "equities.spec.ts",
          "layout.spec.ts", "live-refresh.spec.ts", "equities-live.spec.ts", "brussels-time.spec.ts",
          "narrative.spec.ts", "perp.spec.ts", "regime.spec.ts", "pairs.spec.ts",
          "pair-trading-screen.spec.ts", "pair-trading-pair.spec.ts",
          "pair-trading-supply.spec.ts", "pair-trading-headlines.spec.ts",
          "pair-trading-timeline.spec.ts", "pair-trading-timetable-gestures.spec.ts", "pair-trading-section.spec.ts",
          "pair-trading-timetable-context.spec.ts", "pair-trading-timetable-study.spec.ts", "pair-trading-a11y.spec.ts",
          "pair-trading-layout.spec.ts", "pair-trading-interactions.spec.ts",
          "freshness-all-pages.spec.ts", "system-status.spec.ts", "onchain.spec.ts", "perp-label-scope.spec.ts",
        ],
  // These specs drive two real servers; a flaky-retry would hide a genuine
  // ordering bug rather than surface it.
  retries: 0,
  fullyParallel: false,
  workers: 1,
  // 15 s, not the 5 s default: the screener board takes 2-5 s on a cold local
  // backend and flaked at 5 s both here and at the pre-feature commit 35e646f
  // (pair-screener RFC-005 report). Assertion logic is unchanged.
  expect: { timeout: 15_000 },
  reporter: [["list"], ["html", { open: "never" }]],

  use: {
    // localhost, NOT 127.0.0.1. The browser's page origin is what CORS checks,
    // and the two spellings are different origins. Using 127.0.0.1 here makes
    // every request fail CORS and every spec fail for a reason unrelated to
    // what it is testing.
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },

  // PLAYWRIGHT_CHROMIUM_PATH (optional): launch an already-installed Chromium
  // when the build @playwright/test expects is not downloaded (e.g. a sandbox
  // with a different pre-installed build). Unset = Playwright's own browser.
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        launchOptions: {
          ...(CHROMIUM_PATH ? { executablePath: CHROMIUM_PATH } : {}),
          ...(D18 ? { args: ["--renderer-process-limit=1", "--disable-gpu"] } : {}),
        },
      },
    },
  ],

  // Ports deliberately differ from the dev defaults (3000/8000). A dev server
  // already running would otherwise be silently reused, and the E2E would run
  // against the developer's REAL cache — the failure mode this whole setup
  // exists to prevent. `reuseExistingServer: false` makes a port clash a loud
  // startup error instead.
  webServer: [
    {
      // Seed, then serve. Chained rather than run from `globalSetup` because
      // Playwright's ordering of globalSetup vs. webServer has changed between
      // versions; chaining makes the dependency explicit and version-proof.
      command: `uv run --project api python -m ${apiModule} seed && uv run --project api python -m ${apiModule} serve`,
      cwd: REPO_ROOT,
      url: `${API_BASE_URL}/api/health`,
      env: apiEnv,
      reuseExistingServer: false,
      timeout: 420_000,
      stdout: "pipe",
      stderr: "pipe",
    },
    {
      // The Svelte/LayerChart island is built by Vite, not by Next, and
      // `next dev` does not build it. Without this the pair detail view
      // would 404 on /islands/spread-chart.js in a clean checkout.
      command: `pnpm build:islands && pnpm dev --hostname 127.0.0.1 --port ${WEB_PORT}`,
      cwd: __dirname,
      url: `http://localhost:${WEB_PORT}/${B2 ? "system" : "screener"}`,
      env: { ...fixtureEnv, NEXT_PUBLIC_API_BASE_URL: API_BASE_URL },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});

export { API_BASE_URL, E2E_CACHE_ROOT, WEB_PORT };
