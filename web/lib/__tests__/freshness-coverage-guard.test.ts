import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";

const WEB_ROOT = path.resolve(__dirname, "../..");
const APP_DIR = path.join(WEB_ROOT, "app");
const COMPONENTS_DIR = path.join(WEB_ROOT, "components");

const CHART_COMPONENT_FILES = [
  "components/screener/RsiChart.tsx",
  "components/screener/SpaghettiChart.tsx",
  "components/screener/BtcLegChart.tsx",
  "components/regime/ComponentPanel.tsx",
  "components/narrative/BasketAttentionChart.tsx",
  "components/narrative/DiscoveryHistoryChart.tsx",
  "components/narrative/MindshareTab.tsx",
  "components/pairs/SpreadChart.tsx",
  "components/onchain/ChainPanel.tsx",
  "components/onchain/ComparisonOverlay.tsx",
  "components/perp/PerpWorkbench.tsx",
  "components/pair-trading/screen/ScreenChart.tsx",
  "components/pair-trading/co-movement/CoMoveBlock.tsx",
  "components/pair-trading/pair/PairCharts.tsx",
  "components/pair-trading/conditions/ConditionsStrip.tsx",
  "components/pair-trading/timeline/TimelineContextLayer.tsx",     // Timetable v2 Slice 2: L1 (frozen 3.2 rule 5)
  "components/pair-trading/timeline/TimelineCoMovementStrip.tsx",  // Timetable v2 Slice 2: L1b
  "components/pair-trading/conditions/MarketSeriesPanel.tsx",      // PT-UI-2a: Conditions tab market series
];

function walkFiles(dir: string, suffix: string): string[] {
  if (!fs.existsSync(dir)) return [];
  const out: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...walkFiles(full, suffix));
    } else if (entry.isFile() && entry.name.endsWith(suffix)) {
      out.push(full);
    }
  }
  return out.sort();
}

function hasFreshnessStripInPageOrTree(pagePath: string, webRoot: string): boolean {
  const src = fs.readFileSync(pagePath, "utf8");
  if (src.includes("<FreshnessStrip")) return true;

  // Check ancestor layouts under web/app up to appRoot
  const appRoot = path.join(webRoot, "app");
  let cur = path.dirname(pagePath);
  while (cur.startsWith(appRoot)) {
    const layoutPath = path.join(cur, "layout.tsx");
    if (fs.existsSync(layoutPath) && fs.readFileSync(layoutPath, "utf8").includes("<FreshnessStrip")) {
      return true;
    }
    if (cur === appRoot) break;
    cur = path.dirname(cur);
  }

  // Check imported local components (`@/components/...`)
  const importRe = /from\s+["']@\/([^"']+)["']/g;
  for (const match of src.matchAll(importRe)) {
    const rel = match[1];
    for (const ext of [".tsx", ".ts", "/index.tsx"]) {
      const candidate = path.join(webRoot, `${rel}${ext}`);
      if (fs.existsSync(candidate) && fs.readFileSync(candidate, "utf8").includes("<FreshnessStrip")) {
        return true;
      }
    }
  }
  return false;
}

export function findPagesMissingFreshnessStrip(webRoot: string): string[] {
  const appDir = path.join(webRoot, "app");
  const pages = walkFiles(appDir, "page.tsx");
  const missing: string[] = [];
  for (const page of pages) {
    if (!hasFreshnessStripInPageOrTree(page, webRoot)) {
      missing.push(path.relative(webRoot, page).replaceAll("\\", "/"));
    }
  }
  return missing;
}

export function findChartComponentsMissingStatus(webRoot: string, relFiles: readonly string[]): string[] {
  const missing: string[] = [];
  for (const rel of relFiles) {
    const full = path.join(webRoot, rel);
    if (!fs.existsSync(full) || !fs.readFileSync(full, "utf8").includes("<ChartStatus")) {
      missing.push(rel);
    }
  }
  return missing;
}

describe("Freshness & ChartStatus UI coverage guards (AC13)", () => {
  it("every web/app/**/page.tsx mounts <FreshnessStrip /> directly, via layout, or via its root view component", () => {
    const pages = walkFiles(APP_DIR, "page.tsx");
    expect(pages.length).toBeGreaterThanOrEqual(12); // 11 app pages + /system + /pairs/[a]/[b]
    expect(findPagesMissingFreshnessStrip(WEB_ROOT)).toEqual([]);
  });

  it("every chart component across all pages (including Pair Trading & dormant BtcLegChart) mounts <ChartStatus />", () => {
    expect(findChartComponentsMissingStatus(WEB_ROOT, CHART_COMPONENT_FILES)).toEqual([]);
    // Also verify all *Chart.tsx files under web/components/ outside tests (excluding low-level sparkline primitive MiniChart wrapped by CoinPanel)
    const discoveredCharts = walkFiles(COMPONENTS_DIR, "Chart.tsx")
      .filter((p) => !p.includes("__tests__"))
      .map((p) => path.relative(WEB_ROOT, p).replaceAll("\\", "/"))
      .filter((rel) => rel !== "components/chart/MiniChart.tsx");
    expect(findChartComponentsMissingStatus(WEB_ROOT, discoveredCharts)).toEqual([]);
  });

  it("negative-case: fails red when a mock page omits <FreshnessStrip />", () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "guard-page-"));
    try {
      const pageDir = path.join(tmp, "app", "rogue-page");
      fs.mkdirSync(pageDir, { recursive: true });
      fs.writeFileSync(
        path.join(pageDir, "page.tsx"),
        "export default function RoguePage() { return <main>No strip</main>; }\n",
        "utf8",
      );
      expect(findPagesMissingFreshnessStrip(tmp)).toEqual(["app/rogue-page/page.tsx"]);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });

  it("negative-case: fails red when a mock chart component omits <ChartStatus />", () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "guard-chart-"));
    try {
      const compDir = path.join(tmp, "components", "pair-trading", "screen");
      fs.mkdirSync(compDir, { recursive: true });
      fs.writeFileSync(
        path.join(compDir, "ScreenChart.tsx"),
        "export function ScreenChart() { return <div data-testid='pt-chart-host' />; }\n",
        "utf8",
      );
      expect(
        findChartComponentsMissingStatus(tmp, ["components/pair-trading/screen/ScreenChart.tsx"]),
      ).toEqual(["components/pair-trading/screen/ScreenChart.tsx"]);
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });
});
