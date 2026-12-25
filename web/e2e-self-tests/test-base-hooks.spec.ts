import http from "node:http";
import { expect, test, DEFAULT_E2E_EPOCH } from "../e2e/test-base";

const MODE = process.env.SELFTEST_FAULT ?? "clean";
let server: http.Server;
let baseUrl = "";

test.beforeAll(async () => {
  server = http.createServer((req, res) => {
    if (req.url === "/api/fail-500") {
      res.writeHead(500, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ detail: "planted 500" }));
      return;
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(`<!doctype html><html><body><h1>selftest</h1><script>
      window.__mode = ${JSON.stringify(MODE)};
      if (window.__mode === "console-error") console.error("planted console error");
      if (window.__mode === "pageerror") setTimeout(() => { throw new Error("planted pageerror"); }, 10);
      if (window.__mode === "hydration") console.warn("Hydration failed because the server rendered HTML didn't match");
      if (window.__mode === "http-500") fetch("/api/fail-500");
      if (window.__mode === "non-loopback") fetch("https://example.invalid/planted-external").catch(() => {});
    </script></body></html>`);
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", () => resolve()));
  const addr = server.address();
  if (!addr || typeof addr === "string") throw new Error("Failed to bind selftest server");
  baseUrl = `http://127.0.0.1:${addr.port}`;
});

test.afterAll(async () => {
  await new Promise<void>((resolve) => server.close(() => resolve()));
});

test.describe("test-base hook verification", () => {
  if (MODE === "allowlisted-500") {
    test.use({
      allowExpectedErrors: {
        http: [{ url: /\/api\/fail-500$/, status: 500 }],
        reason: "self-test verifies allowExpectedErrors permits declared HTTP 500",
      },
    });
  }
  if (MODE === "non-loopback") {
    test.use({
      allowExpectedErrors: {
        console: [/Failed to load resource: net::ERR_BLOCKED_BY_CLIENT/],
        reason: "isolate the loopback guard failure message from Chromium's blocked-by-client console log",
      },
    });
  }

  test("runs target fault scenario", async ({ page }) => {
    await page.goto(baseUrl);
    if (MODE === "allowlisted-500") {
      await page.evaluate(() => fetch("/api/fail-500").then((r) => r.status));
    }
    await page.waitForTimeout(50);

    const now = await page.evaluate(() => Date.now());
    const epochMs = Date.parse(DEFAULT_E2E_EPOCH);
    if (MODE === "cycle-passthrough") {
      // In CYCLE_E2E_ROOT mode, browser clock must NOT be frozen at E2E_EPOCH.
      expect(Math.abs(now - epochMs)).toBeGreaterThan(86_400_000);
    } else if (MODE === "clean" || MODE === "unfrozen-clock") {
      // With page.clock.install, virtual time ticks forward slightly as timers fire.
      // When clock installation is skipped ("unfrozen-clock"), this assertion must fail.
      expect(Math.abs(now - epochMs), "browser Date.now() must be frozen near E2E_EPOCH").toBeLessThanOrEqual(5_000);
      const palette = await page.evaluate(() => window.localStorage.getItem("justowling.palette"));
      expect(palette).toBe("paper");
    }
  });
});
