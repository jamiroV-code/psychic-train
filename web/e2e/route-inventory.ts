import fs from "node:fs";
import path from "node:path";

export interface AuditRoute {
  name: string;
  path: string;
  ready: string | null;
  resolvePath?: () => string;
}


function isFixtureManifest(value: unknown): value is { pairs: { significant_pair: [string, string] } } {
  return typeof value === "object" && value !== null && "pairs" in value &&
    typeof value.pairs === "object" && value.pairs !== null &&
    "significant_pair" in value.pairs && isSignificantPair(value.pairs.significant_pair);
}

function isSignificantPair(value: unknown): value is [string, string] {
  return Array.isArray(value) && value.length === 2 &&
    value.every((symbol: unknown) => typeof symbol === "string" && symbol.length > 0);
}

function resolveSignificantPairPath(): string {
  const manifestPath = process.env.E2E_FIXTURE_MANIFEST || path.join(__dirname, ".fixture-manifest.json");
  const manifest: unknown = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
  if (!isFixtureManifest(manifest)) {
    throw new Error("Fixture manifest must contain pairs.significant_pair: [nonempty string, nonempty string]");
  }
  const [pairA, pairB] = manifest.pairs.significant_pair;
  return `/pairs/${pairA}/${pairB}`;
}

/** Lazy manifest resolution so importing route inventory never fails before seed runs. */
export function createRouteInventory(): AuditRoute[] {
  return [
    { name: "home", path: "/", ready: '[data-testid="home-link-screener"]' },
    { name: "screener", path: "/screener", ready: '[data-testid="spaghetti-legend"]' },
    { name: "equities", path: "/equities", ready: '[data-testid="spaghetti-legend"]' },
    { name: "regime", path: "/regime", ready: '[data-testid="regime-chart-net_liquidity"] canvas' },
    { name: "bitcoin context", path: "/bitcoin-context", ready: '[data-testid="bitcoin-context"]' },
    { name: "narrative", path: "/narrative", ready: '[data-testid="attention-chart"]' },
    { name: "pairs table", path: "/pairs", ready: '[data-testid="pairs-table"]' },
    {
      name: "pair detail",
      path: "/pairs/BTC/ETH",
      resolvePath: resolveSignificantPairPath,
      ready: '[data-testid="pairs-spread-chart"] .spread-chart__line[d^="M"]',
    },
    { name: "pair trading", path: "/pair-trading", ready: '[data-testid="pt-chart"]' },
    { name: "pair trading pair (no legs)", path: "/pair-trading/pair", ready: '[data-testid="pt-pair-empty"]' },
    { name: "pair trading pair", path: "/pair-trading/pair?long=AVAX&short=HBAR", ready: '[data-testid="pt-ratio-chart"] path' },
    { name: "pair trading timeline", path: "/pair-trading/timeline", ready: '[data-testid="pt-tl-lanes"]' },
    { name: "onchain", path: "/onchain", ready: '[data-testid="onchain-chart-ethereum"] canvas' },
    { name: "perp", path: "/perp", ready: '[data-testid="perp-pane-price"] canvas' },
    { name: "research direction", path: "/research/direction", ready: '[data-testid="research-direction"]' },
    { name: "system", path: "/system", ready: '[data-testid="system-status-view"]' },
    { name: "workbench", path: "/workbench", ready: '[data-testid^="quant-pane-status-"]' },
    { name: "backtest", path: "/backtest", ready: '[data-testid="backtest-page"]' },
  ];
}

/** App pages that no path of the inventory opens. Route groups, slots and dynamic segments are understood. */
export function unvisitedAppPages(appRoot: string, browserPaths: readonly string[]): string[] {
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
