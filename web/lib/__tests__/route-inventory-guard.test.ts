import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { createRouteInventory, unvisitedAppPages } from "../../e2e/route-inventory";

// The browser half of D-33 (signal words stay on /perp) opens the pages of `e2e/route-inventory.ts`. It stood in no
// run list and missed /pair-trading/timeline from 10-12-26 to 23-12-26. CI does not run the browser tests, so the two
// things that went wrong are checked here.
const WEB_ROOT = path.resolve(__dirname, "../..");
const PATHS = createRouteInventory().map((route) => route.path);

describe("page list of the browser checks", () => {
  it("names every app page", () => {
    expect(unvisitedAppPages(path.join(WEB_ROOT, "app"), PATHS)).toEqual([]);
  });

  it("detects a planted new page", () => {
    const planted = fs.mkdtempSync(path.join(os.tmpdir(), "perp-route-scope-"));
    try {
      const page = path.join(planted, "(group)", "unvisited-scope-proof");
      fs.mkdirSync(page, { recursive: true });
      fs.writeFileSync(path.join(page, "page.tsx"), "");
      expect(unvisitedAppPages(planted, PATHS)).toEqual(["/unvisited-scope-proof"]);
    } finally {
      fs.rmSync(planted, { recursive: true, force: true });
    }
  });

  it("keeps the signal-word check in the normal browser run", () => {
    const config = fs.readFileSync(path.join(WEB_ROOT, "playwright.config.ts"), "utf8");
    expect(config).toContain('"perp-label-scope.spec.ts"');
  });
});
