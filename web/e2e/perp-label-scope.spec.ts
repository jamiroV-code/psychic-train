import { expect, test, type Page } from "@playwright/test";
import { createRouteInventory, type AuditRoute } from "./route-inventory";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

function unvisitedAppPages(appRoot: string, browserPaths: readonly string[]): string[] {
  const missing: string[] = [];
  function visit(directory: string, segments: string[]): void {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
      if (entry.isDirectory() && !entry.name.startsWith("_")) {
        const urlSegment = entry.name.startsWith("@") || /^\(.+\)$/.test(entry.name)
          ? [] : [entry.name];
        visit(path.join(directory, entry.name), [...segments, ...urlSegment]);
      } else if (entry.isFile() && /^page\.(?:tsx|ts|jsx|js)$/.test(entry.name)) {
        const pattern = segments.map((segment) => {
          if (/^\[\[\.\.\.[^\]]+\]\]$/.test(segment)) return "(?:/.*)?";
          if (/^\[\.\.\.[^\]]+\]$/.test(segment)) return "/.+";
          if (/^\[[^\]]+\]$/.test(segment)) return "/[^/]+";
          return `/${segment.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`;
        }).join("");
        const route = new RegExp(`^${pattern || "/"}$`);
        if (!browserPaths.some((url) => route.test(url))) {
          missing.push(`/${segments.join("/")}`);
        }
      }
    }
  }
  visit(appRoot, []);
  return missing.sort();
}

// The owner-approved direction landmark is the only homepage exception.
// Its siblings, headers and other routes remain fully scanned.
const FUND_DATA_NAME = "Invesco DB US Dollar Index Bullish Fund";

async function visibleLabelOffenders(page: Page): Promise<string[]> {
  const text = await page.locator("body").evaluate((body) => {
    const direction = location.pathname === "/" ? body.querySelector('section[aria-labelledby="direction-title"][data-testid="direction-workbench"]') : null;
    if (!direction) return (body as HTMLElement).innerText;
    const display = (direction as HTMLElement).style.display;
    (direction as HTMLElement).style.display = "none";
    const outside = (body as HTMLElement).innerText;
    (direction as HTMLElement).style.display = display;
    return outside;
  });
  // Only the complete, case-sensitive proper data name is exempt. Any other
  // label in the same text (including another bullish) must still be caught.
  const withoutFundName = text.replace(/\bInvesco DB US Dollar Index Bullish Fund\b/g, "");
  return Array.from(withoutFundName.matchAll(/\b(?:aggressive|delta-neutral|delta\s+neutral|passive|bullish|bearish)\b/gi), (match) => match[0]);
}

async function visitReady(page: Page, route: AuditRoute): Promise<void> {
  await page.goto(route.path);
  if (route.ready) await page.waitForSelector(route.ready, { timeout: 30_000 });
  await expect(page.locator("body")).toBeVisible();
}

const allRoutes = createRouteInventory();
const nonPerpRoutes = allRoutes.filter((route) => route.path !== "/perp");

test("browser inventory covers app pages and detects a planted new route", () => {
  const paths = allRoutes.map((route) => route.path);
  expect(unvisitedAppPages(path.join(__dirname, "../app"), paths)).toEqual([]);
  const planted = fs.mkdtempSync(path.join(os.tmpdir(), "perp-route-scope-"));
  try {
    const page = path.join(planted, "(group)", "unvisited-scope-proof");
    fs.mkdirSync(page, { recursive: true });
    fs.writeFileSync(path.join(page, "page.tsx"), "");
    expect(unvisitedAppPages(planted, paths)).toEqual(["/unvisited-scope-proof"]);
  } finally {
    fs.rmSync(planted, { recursive: true, force: true });
  }
});

for (const route of nonPerpRoutes) {
  test(`${route.name}: rendered labels stay inside approved Perp/direction boundaries`, async ({ page }) => {
    await visitReady(page, route);
    expect(await visibleLabelOffenders(page), `${route.path} contains out-of-scope labels`).toEqual([]);
  });
}

test("label guard detects planted visible labels and returns clean after removal", async ({ page }) => {
  const home = nonPerpRoutes.find((route) => route.path === "/");
  if (!home) throw new Error("The shared route inventory must include home");
  await visitReady(page, home);
  expect(await visibleLabelOffenders(page)).toEqual([]);

  const labels = ["Aggressive", "DELTA-NEUTRAL", "Delta Neutral", "Delta\nNeutral", "Passive", "Bullish", "BEARISH"];
  const node = await page.evaluateHandle(() => {
    const element = document.createElement("div");
    element.style.whiteSpace = "pre-wrap";
    element.setAttribute("aria-label", "Planted label boundary proof");
    document.body.append(element);
    return element;
  });
  try {
    for (const label of labels) {
      await node.evaluate((element, text) => { element.textContent = text; }, label);
      expect(await visibleLabelOffenders(page), `must detect ${JSON.stringify(label)} in real DOM`).toEqual([label]);
    }
    await node.evaluate((element, text) => { element.textContent = text; },
      `nonaggressive passively bullishness bearishness delta-neutrality ${FUND_DATA_NAME}`);
    expect(await visibleLabelOffenders(page)).toEqual([]);
    await node.evaluate((element, text) => { element.textContent = text; }, `${FUND_DATA_NAME} bullish`);
    expect(await visibleLabelOffenders(page)).toEqual(["bullish"]);
    await node.evaluate((element) => {
      element.textContent = "Invesco DB US Dollar Index bullish Fund";
    });
    expect(await visibleLabelOffenders(page)).toEqual(["bullish"]);
    await node.evaluate((element, text) => { element.textContent = text; }, `${FUND_DATA_NAME}raiser`);
    expect(await visibleLabelOffenders(page)).toEqual(["Bullish"]);
    await node.evaluate((element) => {
      element.textContent = "bullish";
      element.hidden = true;
    });
    expect(await visibleLabelOffenders(page)).toEqual([]);
  } finally {
    await node.evaluate((element) => element.remove());
    await node.dispose();
  }
  expect(await visibleLabelOffenders(page)).toEqual([]);
});

test("direction labels are confined to the approved homepage landmark", async ({ page }) => {
  await page.goto("/");
  const direction = page.locator('section[aria-labelledby="direction-title"][data-testid="direction-workbench"]');
  await expect(direction).toBeVisible();
  const proof = await page.evaluateHandle(() => {
    const element = document.createElement("span");
    element.textContent = "Bullish";
    document.querySelector('[data-testid="direction-workbench"]')!.append(element);
    return element;
  });
  try {
    expect(await visibleLabelOffenders(page)).toEqual([]);
    await proof.evaluate(element => document.body.append(element));
    expect(await visibleLabelOffenders(page)).toEqual(["Bullish"]);
  } finally {
    await proof.evaluate(element => element.remove());
    await proof.dispose();
  }
});
