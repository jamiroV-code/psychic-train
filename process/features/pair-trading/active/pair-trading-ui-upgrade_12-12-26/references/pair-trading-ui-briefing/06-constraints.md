# 06 - Constraints (guard rules the new UI must keep green)

Everything here is quoted verbatim from repo `main` @ `bf6ac2f6` unless marked "Fact" (my observation) or "Summary".

## 1. Word lists (no verdicts)

### 1.1 Web: FORBIDDEN_WORDS (rendered text; `web/components/pair-trading/__tests__/fixtures.ts`)
Text inside elements carrying `data-source-text` (third-party text: headline titles, proposal titles, venue names) is excluded from the check. Every view test and every Pair Trading E2E spec runs this on the rendered page.
```ts
// Same lists as api/tests/pair_trading/no_verdict.py (VALUE_WORDS); case-insensitive substring.
export const FORBIDDEN_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];

/** Rendered text minus `data-source-text` elements, checked against the forbidden list. */
export function forbiddenIn(root: HTMLElement): string[] {
  const copy = root.cloneNode(true) as HTMLElement;
  copy.querySelectorAll("[data-source-text]").forEach((el) => el.remove());
  const text = (copy.textContent ?? "").toLowerCase();
  return FORBIDDEN_WORDS.filter((w) => text.includes(w));
}
```

### 1.2 Web: COMOVE_WORDS (co-movement tab and Pair context; `co-movement-view.test.tsx`, `pair-trading-screen.spec.ts`)
```ts
const COMOVE_WORDS = ["decoupl", "decorrelat", "alpha", "opportunit", "strong", "weak", "will move", "likely"];
```

### 1.3 API: `api/tests/pair_trading/no_verdict.py` (schema field names, enum values, payload strings)
```python
"""No-verdict gate lists and checks for the Pair Trading section (contracts REF section 13; AC-19, C-7, C-20).

The gate works on typed boundaries only: response schema field names, enum/Literal values and string values of
seeded responses. Rendered copy is checked by the web tests. Nothing here scans source code for words.

Matching is case-insensitive substring. Each phase adds its own response models, seeded requests and
`source_text` fields to the explicit lists below while it holds this file.
"""
...
FIELD_WORDS = ("sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish",
               "recommend", "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure",
               "overhang", "resilien")
VALUE_WORDS = FIELD_WORDS + ("aggressive", "passive", "buying", "selling", "dumping", "accumulation")
```

```python
COMOVE_WORDS = ("decoupl", "decorrelat", "alpha", "opportunit", "strong", "weak", "will move", "likely")
COMOVE_MODELS: tuple[type[BaseModel], ...] = (CoMoveResponse, CoMoveRow, CoMoveGridResponse,
                                               PairContextResponse)                # Phase 04
COMOVE_PATHS = ("/api/pair-trading/screen/co-movement", "/api/pair-trading/screen/co-movement/grid",
                "/api/pair-trading/pair/context")                                   # Phase 04
```

### 1.4 Site-wide lexical label guard: `api/tests/tooling_guards/test_perp_label_scope.py` (exists)
Fact: Pair Trading **is in scope**. `SOURCE_ROOTS` covers `web/app/`, `web/components/`, `web/lib/`, `web/islands/` and Pair Trading paths are not in `PERP_LABEL_ALLOWED`. It scans production source text (strings and comments too), so even a CSS class or comment containing `passive`/`aggressive`/`bullish`/`bearish`/`delta neutral` fails. Tests (`__tests__`, `.test.`/`.spec.`) are excluded. The browser twin is `web/e2e/perp-label-scope.spec.ts`, driven by `route-inventory.ts`.
```python
SOURCE_ROOTS = (
    "web/app/", "web/components/", "web/lib/", "web/islands/",
    "api/routers/", "api/models/", "api/analytics/", "api/data/",
)
SOURCE_EXTENSIONS = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".svelte"})
PERP_LABEL_ALLOWED = (
    "web/app/perp/", "web/components/perp/", "web/lib/api/perp.ts",
    "web/lib/types/perp.ts", "web/islands/perp-pane.svelte",
    "web/lib/perp-chart.ts", "web/lib/perp-view-model.ts",
    "api/routers/perp.py", "api/models/perp.py",
    "api/analytics/perp/", "api/data/perp/",
)
# Owner-authorized configurable direction area, not the whole homepage.
DIRECTION_LABEL_ALLOWED = (
    "web/components/direction/DirectionWorkbench.tsx",
    "web/components/direction/DirectionDial.tsx",
)
LABEL_PATTERN = re.compile(
    r"\b(?:aggressive|delta(?:[ \t\r\n]+|-)neutral|passive|bullish|bearish)\b",
    re.IGNORECASE,
)
```

Also `BANNED_COPY_RE` in `test_freshness_coverage_guards.py` (registry display names): same token set.

## 2. Freshness coverage guards

### 2.1 Web: `web/lib/__tests__/freshness-coverage-guard.test.ts` (full file)
```ts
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
  "components/pairs/SpreadChart.tsx",
  "components/onchain/ChainPanel.tsx",
  "components/onchain/ComparisonOverlay.tsx",
  "components/perp/PerpWorkbench.tsx",
  "components/pair-trading/screen/ScreenChart.tsx",
  "components/pair-trading/co-movement/CoMoveBlock.tsx",
  "components/pair-trading/pair/PairCharts.tsx",
  "components/pair-trading/conditions/ConditionsStrip.tsx",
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
```

### 2.2 API: `api/tests/tooling_guards/test_freshness_coverage_guards.py` - PAGE_ROUTER_CONTRACTS rule
Summary: every module in `api/routers/` must be listed (or be a utility router); Pair Trading routers are `observe_only` and their model module must contain `generated_at` and `sources`. A UI rewrite does not touch this, but must not add a router.
```python
"""Architectural 'nothing gets worse' CI fitness guards (AC12, AC13).

Enforces:
1. Every page router maps to registered `DatasetSpec`(s) (including `observe_only`
   `pair_trading`) and emits `chart_health` / `ChartHealth` (or `no_verdict`-safe
   `sources`/`generated_at` for `pair_trading`).
2. Every `DatasetSpec` and `WorkerSpec` declares non-empty plain-English
   `display_name`, `report_group`, `serves_sections`, valid non-cyclic
   dependencies, and zero banned stance/verdict tokens.
3. Zero direct `api.telegram.org` references outside `api/data/telegram_notifier.py`.
4. Zero raw `os.replace(` or `.to_parquet(` outside `api/data/cache.py`.
5. Zero bare `cache.CACHE_ROOT` in `pair_trading` or outside the frozen legacy
   allowlist; zero new `Path(__file__).resolve().parents[...]` storage-path
   hacks; zero unapproved `sqlite3.connect(` / `duckdb.connect(` callers (and
   `bar_store.py` never calls `cache._connect()`).
6. Negative-case tests prove every guard fails red on violation.
"""
from __future__ import annotations

import ast
```

```python
PAGE_ROUTER_CONTRACTS: dict[str, dict[str, object]] = {
    "direction.py": {"domains": ("direction",), "health_files": ("models/direction.py", "analytics/direction.py")},
    "screener.py": {"domains": ("screener",), "health_files": ("models/screener.py",)},
    "equities.py": {"domains": ("equities",), "health_files": ("models/screener.py",)},
    "regime.py": {"domains": ("regime",), "health_files": ("models/regime.py",)},
    "bitcoin_context.py": {"domains": ("bitcoin_context",), "health_files": ("models/htf.py",)},
    "narrative.py": {"domains": ("narrative",), "health_files": ("models/narrative.py", "routers/narrative.py")},
    "attention.py": {"domains": ("attention",), "health_files": ("models/attention.py",)},
    "discovery.py": {"domains": ("attention",), "health_files": ("models/discovery.py",)},
    "pairs.py": {"domains": ("pairs",), "health_files": ("models/pairs.py",)},
    "onchain_activity.py": {"domains": ("onchain",), "health_files": ("models/onchain_activity.py",)},
    "perp.py": {"domains": ("perp",), "health_files": ("models/perp.py",)},
    "pair_trading/screen.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/screen.py",)},
    "pair_trading/pair.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/pair.py",)},
    "pair_trading/supply.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/supply.py",)},
    "pair_trading/conditions.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/conditions.py",)},
    "pair_trading/headlines.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/headlines.py",)},
    "pair_trading/timeline.py": {"domains": ("pair_trading",), "observe_only_sources_files": ("models/pair_trading/timeline.py",)},
```

```python
def find_unregistered_page_routers(api_root: Path, registry: DatasetRegistry = REGISTRY) -> list[str]:
    routers_dir = api_root / "routers"
    violations: list[str] = []
    registered_domains = {spec.domain for spec in registry.all()}

    for py_path in sorted(walk_py(routers_dir)):
        rel = _rel_posix(py_path, routers_dir)
        if rel in UTILITY_ROUTERS:
            continue
        contract = PAGE_ROUTER_CONTRACTS.get(rel)
        if contract is None:
            violations.append(f"unregistered router: api/routers/{rel}")
            continue
        for dom in contract["domains"]:  # type: ignore[index]
            if dom not in registered_domains:
                violations.append(f"router {rel} references unregistered domain {dom}")
        health_files = contract.get("health_files")
        if health_files:
            combined = "\n".join((api_root / f).read_text(encoding="utf-8") for f in health_files)  # type: ignore[arg-type]
            if "ChartHealth" not in combined and "chart_health" not in combined:
                violations.append(f"router {rel} health files missing ChartHealth/chart_health")
        observe_files = contract.get("observe_only_sources_files")
        if observe_files:
            combined = "\n".join((api_root / f).read_text(encoding="utf-8") for f in observe_files)  # type: ignore[arg-type]
            if "generated_at" not in combined or "sources" not in combined:
                violations.append(f"observe_only router {rel} missing generated_at/sources contract")
    return violations


def find_registry_metadata_violations(
    specs: tuple[DatasetSpec, ...] = DEFAULT_SPECS,
```

### 2.3 Umbrella rule F-2 (what the UI must mount)
Every Pair Trading page inherits `<FreshnessStrip domain="pair_trading" />` from `web/app/pair-trading/layout.tsx`; every chart container mounts `<ChartStatus />` and subscribes to `dataVersion` (see 03-frontend-source/web/components/chart/ChartStatus.tsx and FreshnessStrip.tsx).

## 3. Colour tokens

### 3.1 `web/lib/pair-trading/__tests__/pair-trading-css.test.ts` (full)
```ts
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { inkVars } from "@/lib/pair-trading/chart-ink";
import { definedTokens, paletteTokens, usedTokens } from "./css-tokens";

const GLOBALS = readFileSync(path.resolve(__dirname, "../../../app/globals.css"), "utf-8");
const SECTION = readFileSync(path.resolve(__dirname, "../../../app/pair-trading/pair-trading.css"), "utf-8");

describe("pair-trading.css tokens", () => {
  it("every var(--…) is defined in globals.css or set by inkVars on the section", () => {
    const known = new Set([...definedTokens(GLOBALS), ...Object.keys(inkVars())]);
    const used = usedTokens(SECTION);
    expect(used.length).toBeGreaterThan(0);
    expect(used.filter((name) => !known.has(name))).toEqual([]);
  });

  it("the stylesheet sets no colour literal", () => {
    const body = SECTION.replace(/\/\*[\s\S]*?\*\//g, "");
    expect(body.match(/#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(/gi) ?? []).toEqual([]);
  });

  it("the palette blocks are found however they are formatted", () => {
    const css = ':root{--a:#111;--b: var(--a) ;}\n:root[data-theme="x"] {--c:#222;}\n'
      + ':root[ data-palette = "dusk" ]\r\n{\r\n  --a: #eee;\r\n}\r\n';
    expect(paletteTokens(css)).toEqual({ paper: { "--a": "#111", "--b": "var(--a)" }, dusk: { "--a": "#eee", "--b": "var(--a)" } });
  });

  it("an undefined token is reported", () => {
    const known = new Set(definedTokens(":root { --sh-1: #fff; }"));
    expect(usedTokens(".x { color: var(--sh-1); background: var( --nope, var(--sh-1)); }").filter((n) => !known.has(n)))
      .toEqual(["--nope"]);
  });
});
```

### 3.2 `web/lib/pair-trading/__tests__/css-tokens.ts` (full)
```ts
// CSS custom-property parsing for the Pair Trading token tests. Tolerant of formatting: comments, any whitespace or
// line endings around selectors, braces and declarations, and several blocks with the same selector.
const stripComments = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");

function declarations(body: string): Record<string, string> {
  return Object.fromEntries([...body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
}

function blocks(css: string, selector: RegExp): Record<string, string> {
  const re = new RegExp(`(?:^|[};])\\s*${selector.source}\\s*\\{([^}]*)\\}`, "g");
  return Object.assign({}, ...[...stripComments(css).matchAll(re)].map((m) => declarations(m[1])));
}

/** Tokens as the browser resolves them per palette: `:root`, then `:root[data-palette="dusk"]` over it. */
export function paletteTokens(css: string): { paper: Record<string, string>; dusk: Record<string, string> } {
  const paper = blocks(css, /:root/);
  const dusk = { ...paper, ...blocks(css, /:root\s*\[\s*data-palette\s*=\s*["']?dusk["']?\s*\]/) };
  if (Object.keys(paper).length === 0) throw new Error("no :root token block found");
  return { paper, dusk };
}

/** Every custom property declared anywhere in the stylesheet. */
export function definedTokens(css: string): string[] {
  return [...new Set([...stripComments(css).matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]))];
}

/** Every custom property read through `var(…)`, fallbacks included, sorted. */
export function usedTokens(css: string): string[] {
  return [...new Set([...stripComments(css).matchAll(/var\(\s*(--[\w-]+)/g)].map((m) => m[1]))].sort();
}
```

### 3.3 `web/lib/pair-trading/__tests__/chart-ink.test.ts` (full)
```ts
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { SERIES } from "@/lib/chart-palette";
import { PT_INK, PT_ON_INK, inkVars } from "@/lib/pair-trading/chart-ink";
import { paletteTokens } from "./css-tokens";

// The tokens as the browser resolves them in each palette: `:root` first, then the `[data-palette="dusk"]` overrides.
const PALETTES = paletteTokens(readFileSync(path.resolve(__dirname, "../../../app/globals.css"), "utf-8"));
const ROOT = PALETTES.paper;

function resolve(value: string, tokens: Record<string, string>): string {
  const m = /^var\((--[\w-]+)\)$/.exec(value);
  if (!m) return value;
  const next = tokens[m[1]];
  if (next === undefined) throw new Error(`${m[1]} is not defined in globals.css`);
  return resolve(next, tokens);
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("Pair Trading identity colours", () => {
  it("are palette tokens, never literals", () => {
    for (const v of [...Object.values(PT_INK), PT_ON_INK]) expect(v).toMatch(/^var\(--[\w-]+\)$/);
  });

  it("resolve to the same colour in Paper and Dusk (the analytical ground never inverts)", () => {
    for (const v of [...Object.values(PT_INK), PT_ON_INK, "var(--an-bg)"]) {
      expect(resolve(v, PALETTES.dusk)).toBe(resolve(v, PALETTES.paper));
    }
  });

  it("legs follow the canvas mirror in chart-palette.ts", () => {
    expect(resolve(PT_INK.long, ROOT)).toBe(SERIES.primary);
    expect(resolve(PT_INK.short, ROOT)).toBe(SERIES.amber);
  });

  it("legs and BTC read as text on the plot ground in both palettes; other coins stay visible", () => {
    for (const tokens of Object.values(PALETTES)) {
      const ground = resolve("var(--an-bg)", tokens);
      for (const kind of ["btc", "long", "short"] as const) {
        expect(contrast(resolve(PT_INK[kind], tokens), ground)).toBeGreaterThanOrEqual(4.5);
      }
      expect(contrast(resolve(PT_INK.other, tokens), ground)).toBeGreaterThanOrEqual(3);
    }
  });

  it("a filled leg button keeps its label readable", () => {
    for (const kind of ["long", "short"] as const) {
      expect(contrast(resolve(PT_INK[kind], ROOT), resolve(PT_ON_INK, ROOT))).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("colour carries identity only: distinct legs, no green or red slot, no status colour", () => {
    const used = Object.values(PT_INK);
    expect(new Set(used).size).toBe(used.length);
    for (const v of used) expect(v).not.toMatch(/--series-(3|6|8)\b|--sev-/);
  });

  it("are exposed as --pt-ink-* custom properties", () => {
    expect(inkVars()).toEqual({
      "--pt-ink-btc": "var(--an-ink-1)",
      "--pt-ink-long": "var(--series-1)",
      "--pt-ink-short": "var(--series-7)",
      "--pt-ink-other": "var(--an-ink-3)",
    });
  });
});
```


## 4. Route inventory (`web/e2e/route-inventory.ts`, perps-held shared file)
Pair Trading rows (verbatim):
```ts
    { name: "pair trading", path: "/pair-trading", ready: '[data-testid="pt-chart"]' },
    { name: "pair trading pair (no legs)", path: "/pair-trading/pair", ready: '[data-testid="pt-pair-empty"]' },
    { name: "pair trading pair", path: "/pair-trading/pair?long=AVAX&short=HBAR", ready: '[data-testid="pt-ratio-chart"] path' },
```

Fact: there is no row for `/pair-trading/timeline` on `main`. `contrast.spec.ts` (Paper and Dusk) and `perp-label-scope.spec.ts` read this list; the latter fails for any page under `web/app` without a row (per Phase 04 plan, "F17"). `/pairs` and `/pairs/[a]/[b]` rows belong to the older Pairs section.

## 5. Exactly one CoinGecko attribution
Mounted once in `web/app/pair-trading/layout.tsx` (applies to all three views). Unit test (full):
```tsx
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { CoinGeckoAttribution } from "@/components/pair-trading/CoinGeckoAttribution";

describe("CoinGeckoAttribution", () => {
  it("reads 'Powered by CoinGecko' linked to coingecko.com in a new tab, once", () => {
    render(<CoinGeckoAttribution />);
    const links = screen.getAllByRole("link", { name: "Powered by CoinGecko" });
    expect(links).toHaveLength(1);
    expect(links[0].getAttribute("href")).toBe("https://www.coingecko.com");
    expect(links[0].getAttribute("target")).toBe("_blank");
    expect(links[0].getAttribute("rel")).toBe("noopener noreferrer");
  });
});
```

E2E (verbatim excerpts):
```ts
// web/e2e/pair-trading-screen.spec.ts
  test("Powered by CoinGecko is shown once with its link", async ({ page }) => {
    await page.goto("/pair-trading");
    const link = page.getByRole("link", { name: "Powered by CoinGecko" });
    await expect(link).toHaveCount(1);
    await expect(link).toHaveAttribute("href", "https://www.coingecko.com");
  });
// web/e2e/pair-trading-timeline.spec.ts
    await expect(page.getByText(/Powered by CoinGecko/)).toHaveCount(1);
```


## 6. Umbrella rules F-1..F-8 (verbatim, `pair-trading-umbrella_PLAN_16-11-26.md`)
```md
Base: `main` (freshness PR #254 merged; RFC-000..005 live). Every Phase 05-09 plan supplement maps its work to these rules; PVL checks them; a phase plan may not weaken one.

- F-1 Registry: every new page, router, chart or panel maps to a registered `DatasetSpec` in `api/data/dataset_registry.py` with `display_name`, `report_group`, `serves_sections`; collector-driven data uses `recovery_mode="observe_only"`, `retryable_manually=False`.
- F-2 Health: new responses carry `chart_health: ChartHealth | None = None`, vetted against `no_verdict.py`. New pages inherit `<FreshnessStrip domain="pair_trading" />` from `web/app/pair-trading/layout.tsx`; new chart containers mount `<ChartStatus />` and subscribe to `dataVersion`. Guards: `test_freshness_coverage_guards.py`, `freshness-coverage-guard.test.ts`.
- F-3 Storage: `cache.cache_root()` only (never bare `cache.CACHE_ROOT`); atomic writes via `cache._atomic_to_parquet` / `_atomic_write_json` / `_atomic_write_bytes` / `_replace_atomic` (never raw `os.replace(` or `.to_parquet(`); `supply_archive` keeps `os.link` first-write-wins; `bar_store` keeps its own per-call DuckDB connection (never `cache._connect()`).
- F-4 Telemetry: keep schemas and paths of `_collector/heartbeat.json`, `_status/<source>.json`, `_budget/<host>.json`, `supply/archive/<source>/<date>/`; every reason maps to `PAIR_TRADING_CLOSED_CODES` (`sanitize_pair_trading_reason`). The supervisor only observes Pair Trading; manual retry returns 409. No direct `api.telegram.org` calls.
- F-5 Runtime: one collector per cache root; API, collector and archive under the same Windows user (DPAPI); restart the collector after `collector_jobs.py` changes (R-4 append form in `test_collector.py`); every CoinGecko call through `budget.acquire/report`; the Demo key is scrubbed from `start-api.ps1`/`start-web.ps1` and resolved only by the two Pair tasks.
- F-6 Data root: the live cache root is now `<DataRoot>\cache` = `C:\Users\jamir\AppData\Local\my_site\data\cache` (`SCREENER_DATA_ROOT`), with live Pair data under `<DataRoot>\cache\pair_trading`; no longer `api\data\cache` in the checkout. Launchers resolve `-CacheRoot`, else config `CacheRoot`, else config `<DataRoot>\cache`, else `SCREENER_CACHE_ROOT`/`SCREENER_DATA_ROOT\cache`. `mysite-pair-archive` stays out of `deploy/register-tasks.ps1` (`register-archive-task.ps1`).
- F-7 Web: Paper/Dusk tokens only (`chart-ink.ts`, `pair-trading.css`, guard tests); exactly one `<CoinGeckoAttribution />`; REF 13 word lists; LF line endings; perps-held shared files get only Pair Trading's own lines. Pair Trading E2E specs stay off the frozen `offline-fixture.ts` clock (P17).
- F-8 Owner rules: Opus only (never Fable; on 429 wait); free tiers only; data, not verdicts; low usage (one agent at a time, targeted tests per step, full gates once, combined EVL + review); decisions via short forms with a recommended option.
```

For a UI rewrite the binding ones are F-2 (FreshnessStrip/ChartStatus), F-7 (tokens, one attribution, word lists, LF line endings, perps-held shared files) and F-8 (owner rules).

## 7. North-star UI rules (`process/context/north-star.md`, verbatim excerpts)
> **my_site is a personal-use data-tracking tool for one trader. It shows data as clearly as possible so the user draws their own market conclusions. It shows data, not verdicts.**

> 1. **Numbers are never silently wrong.** Missing, partial, stale or insufficient data shows an explicit state. Never 0, NaN, zero-fill or a silently shortened lookback.
> 2. **Python computes everything.** Every indicator, statistic and series is computed in `api/` and sent as data. The web app formats and renders; it never re-implements a calculation.
> 6. **No verdict logic returns under another name.** Every requirement stays testable.

Non-goals include: "A computed \"outperforming\" label, rank text or \"rising/hottest\" verdict on any chart."

Section rules from the contracts (REF 13) as applied in Phase 07 PVL (verbatim): "one neutral colour, shape and outline carry kind and date basis, never red/green or a colour scale on size or state; gap bands neutral grey." `chart-ink.ts`: "Colour carries identity only (REF 13): the legs take categorical slots that are neither the green nor the red slot, BTC is the plot's darkest ink (drawn dashed), every other coin is faint plot ink."

Named missing states: values arrive as `Sourced<T>` `{value, state, reason, prov, unavailable_since}` (see 02-contracts/ts/common.ts); `web/lib/pair-trading/format-value-state.ts` maps each `state` to a fixed phrase. The UI must show the phrase, never 0 or blank.

### Time zone (Fact)
Pair Trading displays every timestamp in **UTC** with an explicit suffix, format `YYYY-MM-DD HH:MM UTC` (pinned by many vitest assertions, e.g. `"= 2026-11-01 00:00 UTC"`, `"2026-12-10 12:00 UTC"`). The north star does not pin a display zone. **But the shared `FreshnessStrip` (mounted at the top of every Pair Trading page) shows Brussels time** ("Brussels 14:40 CET", "Times are Brussels time, CET (+01:00)."; `web/lib/brussels-time.ts`), so the section currently shows two zones on one screen. Other site pages (e.g. the Screener BTC leg lines) use Brussels dates. Europe/Brussels is used elsewhere in the repo only for back-end schedules (Telegram digest quiet hours, equities fixing) and chart markers (`zone: Literal["Europe/Brussels","UTC"]`), not for Pair Trading display. Switching to Brussels time would be a contract/owner decision and would change many tests.

## 8. Accessibility already used in Phase 07 (WCAG 2.2 AA, verbatim from the Phase 07 PVL)
> WCAG 2.2 AA (research): 2.1.1 keyboard, 2.4.7/2.4.11 focus visible, 2.5.7 dragging alternative (buttons for zoom/pan), 2.5.8 target 24 px, 1.4.1 no colour only, 1.4.11 non-text contrast, 1.4.13 inspector dismissable by Escape, 2.3.3 reduced motion, 1.1.1 Agenda text twin. Checked by vitest + E2E keyboard/role assertions (no axe, Q10). PASS.

Also: roving tabindex across marks (Arrow/Home/End); every mark a `<button>` with accessible name (kind in words, date, coin); Escape returns focus to the mark; `prefers-reduced-motion`. `@axe-core/playwright` is NOT installed (owner chose keyboard/role assertions; adding it is a new dependency). Site-wide `contrast.spec.ts` checks Paper and Dusk over `route-inventory.ts`.

## 9. URL parameters to preserve
Shared selection (`web/lib/pair-trading/selection.ts`, frozen after Phase 01; full file in 03-frontend-source/web/lib/pair-trading/selection.ts):
- `long`, `short` (symbol `^[A-Z0-9_-]{1,24}$`, must be in the universe, must differ), `narr` (comma list), `anchor` (`day|week|month|bars:N` or ISO instant `...Z`), `tf` (`1m|5m|15m|1h|4h|1d`), `mode` (`usd|btc`, default usd), `wl` (long weight 0..1, default 0.5), `n` (notional, default 1000), `chart` (`returns|co-movement`), `cm` (`(1h|4h|1d)-(7d|30d|90d)`, default `1h-30d`; `1d-7d` refused with a note).
- Behaviour: parsing is pure and total; a bad value is dropped and named in `notes` (shown to the user), never guessed. Serialisation omits defaults in a fixed order; writes use `router.replace(..., {scroll:false})`. Every component calling `usePairSelection` renders inside `<Suspense>`. Switching views keeps the selection.
- Timeline-only: `tl_from`, `tl_to` (ISO dates), `tl_lanes` (comma list; omitted when all four lanes), kept with `history.replaceState` in `TimelineSection.tsx`; a window outside the data span is clamped or falls back to the default.

## 10. Dependencies
No new dependency (runtime or dev) without owner approval (umbrella Global Constraints; Phase 07 Q2/Q10). Installed and usable: `d3-scale`, `layerchart` (Svelte), Svelte 5 islands, Skeleton v5, Tailwind v4 (see 04-visual-language/package.json). Not installed: Visx, ECharts, `@gravity-ui/timeline`, `@axe-core/playwright`, any React chart lib.

## 11. Other rules
- LF line endings for every changed file.
- Pair Trading E2E runs with `COMPARISON_E2E=1` on a seeded store (`api/scripts/seed_e2e_pair_trading.py`); specs stay off the frozen `offline-fixture.ts` clock.
- Existing tests are updated only where behaviour is intentionally new; never narrowed without owner consent.
- No live provider calls from tests.
