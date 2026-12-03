import { test as base, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";
import { E2E_CACHE_ROOT, E2E_EPOCH } from "./fixture-config";

export const test = base.extend<{ offlineBoundary: void }>({
  offlineBoundary: [async ({ context, page }, use) => {
    const external: string[] = [];
    await context.route("**/*", route => {
      const url = new URL(route.request().url());
      if (["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)) return route.continue();
      external.push(url.href);
      return route.abort("blockedbyclient");
    });
    await page.clock.install({ time: new Date(E2E_EPOCH) });
    try { await use(); }
    finally {
      await context.unrouteAll({ behavior: "wait" });
      expect(external, "browser attempted a non-loopback resource").toEqual([]);
      expect(readFileSync(path.join(E2E_CACHE_ROOT, "attempts.jsonl"), "utf8").trim(), "forbidden provider attempts (not synthetic SDK accounting)").toBe("");
    }
  }, { auto: true }],
});
export { expect };
