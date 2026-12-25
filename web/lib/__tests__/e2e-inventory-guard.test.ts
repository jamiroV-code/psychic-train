import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

const WEB_ROOT = path.resolve(__dirname, "../..");
const E2E_DIR = path.join(WEB_ROOT, "e2e");
const CONFIG_PATH = path.join(WEB_ROOT, "playwright.config.ts");
const ALLOWLIST_PATH = path.join(E2E_DIR, "skipped-tests-allowlist.json");

export interface SkipAllowlistEntry {
  file: string;
  match: string;
  reason: string;
}

const BANNED_SKIP_RE =
  /\b(?:test\.(?:skip|fixme|fail|only)|test\.describe\.(?:skip|fixme|only)|testInfo\.skip|test\.info\(\)\.(?:skip|fixme))\s*\(/g;

export function extractConfiguredSpecs(configSource: string): Set<string> {
  // Strip line and block comments so commented-out spec names never count as listed.
  const stripped = configSource
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/(^|[^:])\/\/.*$/gm, "$1");
  const matchIdx = stripped.search(/\btestMatch\s*:/);
  if (matchIdx < 0) return new Set();

  // Extract only the `testMatch` property expression (up to the next top-level config property).
  let depth = 0;
  let endIdx = stripped.length;
  for (let i = matchIdx; i < stripped.length; i += 1) {
    const ch = stripped[i];
    if (ch === "[" || ch === "{" || ch === "(") depth += 1;
    else if (ch === "]" || ch === "}" || ch === ")") depth = Math.max(0, depth - 1);
    else if (ch === "," && depth === 0) {
      endIdx = i;
      break;
    }
  }
  const testMatchExpr = stripped.slice(matchIdx, endIdx);
  const specs = new Set<string>();
  const re = /["']([A-Za-z0-9_.-]+\.spec\.ts)["']/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(testMatchExpr)) !== null) {
    specs.add(m[1]);
  }
  return specs;
}

export function findUnlistedSpecs(specFiles: string[], configSource: string): string[] {
  const configured = extractConfiguredSpecs(configSource);
  return specFiles.filter((file) => !configured.has(file)).sort();
}

export function findSkipViolations(
  filesContent: Record<string, string>,
  allowlist: SkipAllowlistEntry[],
): string[] {
  const violations: string[] = [];
  for (const [idx, entry] of allowlist.entries()) {
    if (!entry.reason || entry.reason.trim().length === 0) {
      violations.push(`allowlist[${idx}] (${entry.file}) has empty reason`);
    }
  }

  const remainingAllow = allowlist.map((entry, idx) => ({ entry, idx, used: false }));

  for (const [file, content] of Object.entries(filesContent)) {
    const lines = content.split(/\r?\n/);
    for (let i = 0; i < lines.length; i += 1) {
      const line = lines[i];
      const trimmed = line.trim();
      if (trimmed.startsWith("//") || trimmed.startsWith("*")) continue;
      BANNED_SKIP_RE.lastIndex = 0;
      let match: RegExpExecArray | null;
      while ((match = BANNED_SKIP_RE.exec(line)) !== null) {
        const allowIdx = remainingAllow.findIndex(
          (item) => !item.used && item.entry.file === file && line.includes(item.entry.match),
        );
        if (allowIdx >= 0) {
          remainingAllow[allowIdx].used = true;
        } else {
          violations.push(`${file}:${i + 1} has un-allowlisted ${match[0]}: ${trimmed}`);
        }
      }
    }
  }

  for (const item of remainingAllow) {
    if (!item.used) {
      violations.push(`stale allowlist[${item.idx}] (${item.entry.file}: ${item.entry.match}) matched no skip`);
    }
  }

  return violations;
}

export function checkRetriesZero(configSource: string): boolean {
  return /\bretries\s*:\s*0\b/.test(configSource);
}

export function findBadBaseImports(filesContent: Record<string, string>): string[] {
  const bad: string[] = [];
  for (const [file, content] of Object.entries(filesContent)) {
    if (/from\s+["']\.\/offline-fixture["']/.test(content)) {
      bad.push(`${file}: still imports deleted ./offline-fixture`);
    }
    if (!/from\s+["']\.\/test-base["']/.test(content)) {
      bad.push(`${file}: does not import from ./test-base`);
    }
    const pwImportRe = /import\s+\{([^}]+)\}\s+from\s+["']@playwright\/test["']/g;
    let m: RegExpExecArray | null;
    while ((m = pwImportRe.exec(content)) !== null) {
      const specifiers = m[1].split(",").map((s) => s.trim()).filter(Boolean);
      const nonTypeValueTest = specifiers.some((s) => !s.startsWith("type ") && /^test(?:\s+as\b|$)/.test(s));
      if (nonTypeValueTest) {
        bad.push(`${file}: imports value 'test' directly from @playwright/test`);
      }
    }
  }
  return bad;
}

function readAllSpecFiles(): Record<string, string> {
  const entries = fs.readdirSync(E2E_DIR).filter((f) => f.endsWith(".spec.ts")).sort();
  const map: Record<string, string> = {};
  for (const file of entries) {
    map[file] = fs.readFileSync(path.join(E2E_DIR, file), "utf8");
  }
  return map;
}

describe("E2E inventory, skip, retries, and test-base guard (E-1 #3 / D-51 #5)", () => {
  const configSource = fs.readFileSync(CONFIG_PATH, "utf8");
  const specMap = readAllSpecFiles();
  const specFiles = Object.keys(specMap);
  const allowlist = JSON.parse(fs.readFileSync(ALLOWLIST_PATH, "utf8")) as SkipAllowlistEntry[];

  it("lists every web/e2e/*.spec.ts file in at least one CI mode of playwright.config.ts", () => {
    expect(specFiles.length).toBeGreaterThanOrEqual(30);
    expect(findUnlistedSpecs(specFiles, configSource)).toEqual([]);
  });

  it("bans all skip/fixme/fail/only forms unless matched by an allowlist entry with a reason", () => {
    expect(findSkipViolations(specMap, allowlist)).toEqual([]);
  });

  it("pins retries: 0 in playwright.config.ts", () => {
    expect(checkRetriesZero(configSource)).toBe(true);
  });

  it("enforces ./test-base imports on every spec and confirms offline-fixture.ts is deleted", () => {
    expect(fs.existsSync(path.join(E2E_DIR, "offline-fixture.ts"))).toBe(false);
    expect(findBadBaseImports(specMap)).toEqual([]);
  });

  it("catches all planted mistakes (orphan spec, comment-only spec, un-allowlisted skip, empty reason, conditional skip, retries: 1)", () => {
    // (a) Unlisted orphan spec (even if listed in playwright.live.config.ts, which is ignored)
    expect(findUnlistedSpecs([...specFiles, "orphan-proof.spec.ts"], configSource)).toEqual([
      "orphan-proof.spec.ts",
    ]);

    // (a2) Spec named only in a comment or outside testMatch must still fail
    const commentedConfig = `// "orphan-proof.spec.ts"\n${configSource}`;
    expect(findUnlistedSpecs([...specFiles, "orphan-proof.spec.ts"], commentedConfig)).toEqual([
      "orphan-proof.spec.ts",
    ]);

    // (b) Un-allowlisted test.skip and test.info().skip()
    const plantedSkip = findSkipViolations(
      { "planted.spec.ts": 'test.skip("planted", async () => {});\ntest.info().skip();' },
      [],
    );
    expect(plantedSkip.length).toBe(2);

    // (c) Allowlist entry with empty reason
    const emptyReason = findSkipViolations(
      { "planted.spec.ts": 'test.skip(cond, "why");' },
      [{ file: "planted.spec.ts", match: "test.skip(cond", reason: "   " }],
    );
    expect(emptyReason.some((v) => v.includes("empty reason"))).toBe(true);

    // (d) Conditional test.skip(cond, ...) inside a test body
    const conditionalSkip = findSkipViolations(
      { "planted.spec.ts": 'test("x", async () => { test.skip(cond, "reason"); });' },
      [],
    );
    expect(conditionalSkip.length).toBe(1);

    // (e) retries: 1 in playwright.config.ts
    expect(checkRetriesZero(configSource.replace("retries: 0", "retries: 1"))).toBe(false);
  });
});
