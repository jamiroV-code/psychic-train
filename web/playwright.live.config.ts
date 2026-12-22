import { defineConfig, devices } from "@playwright/test";

/**
 * The Pair Trading layout checks on a running site with its real data (20-12-26): no servers are started and no
 * fixture is seeded. Read-only: the checks only open pages. Run on the owner's PC, e.g.
 *   PT_LIVE_BASE_URL=http://127.0.0.1:3000 PT_LIVE_LEGS="long=SOL&short=ETH" PT_PALETTE=paper \
 *     pnpm exec playwright test -c playwright.live.config.ts --reporter=line
 * and again with PT_PALETTE=dusk. The report lists only what fails.
 */
export default defineConfig({
  testDir: "./e2e",
  testMatch: ["pair-trading-layout.spec.ts"],
  retries: 0,
  workers: 2,
  timeout: 120_000,
  reporter: [["line"]],
  use: {
    baseURL: process.env.PT_LIVE_BASE_URL ?? "http://127.0.0.1:3000",
    trace: "off",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
