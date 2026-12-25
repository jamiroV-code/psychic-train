import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { mkdtempSync, readFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";

export const REPO_ROOT = path.resolve(__dirname, "../..");
export const D18 = process.env.D18_E2E === "1";
export const COMPARISON = process.env.COMPARISON_E2E === "1";
export const B2 = process.env.B2_E2E === "1";
const selectedModes = [COMPARISON, D18, B2].filter(Boolean).length;
if (selectedModes !== 1) {
  throw new Error("Select exactly one offline fixture mode: COMPARISON_E2E, D18_E2E, or B2_E2E");
}
export const E2E_EPOCH = "2026-11-27T17:30:00.000Z";
export const API_PORT = Number(process.env.E2E_API_PORT ?? (D18 ? 8004 : B2 ? 8005 : 8003));
export const WEB_PORT = Number(process.env.E2E_WEB_PORT ?? (D18 ? 3103 : B2 ? 3104 : 3102));
for (const port of [API_PORT, WEB_PORT]) {
  if (!Number.isInteger(port) || port < 1024 || port > 65535) {
    throw new Error("Invalid isolated E2E port");
  }
}
if (API_PORT === WEB_PORT) throw new Error("API and web ports must differ");

const rootPrefix = D18 ? "d18-e2e-" : B2 ? "b2-e2e-" : "comparison-e2e-";
// Playwright workers inherit this exact allocation; importing a spec never allocates a second root.
export const E2E_CACHE_ROOT =
  process.env.E2E_CACHE_ROOT ?? mkdtempSync(path.join(os.tmpdir(), `${rootPrefix}${randomUUID()}-`));
process.env.E2E_CACHE_ROOT = E2E_CACHE_ROOT;

const initialEnv: NodeJS.ProcessEnv = {
  ...process.env,
  SCREENER_CACHE_ROOT: E2E_CACHE_ROOT,
  COMPARISON_E2E: COMPARISON ? "1" : "0",
  D18_E2E: D18 ? "1" : "0",
  B2_E2E: B2 ? "1" : "0",
  E2E_API_PORT: String(API_PORT),
  E2E_WEB_PORT: String(WEB_PORT),
  E2E_EPOCH,
};

const configured: Record<string, string> = B2
  ? {
      SCREENER_CACHE_ROOT: E2E_CACHE_ROOT,
      SCREENER_DATA_ROOT: E2E_CACHE_ROOT,
      SCREENER_REFRESH_WORKER: "0",
      SCREENER_FALLBACK_PROVIDERS: "",
      LSE_API_KEY: "",
    }
  : JSON.parse(
      execFileSync(
        "uv",
        ["run", "--project", "api", "python", "-m", "api.tests.comparison_e2e", "config"],
        { cwd: REPO_ROOT, env: initialEnv, encoding: "utf8" },
      ),
    );

export const fixtureEnv: Record<string, string> = {
  ...configured,
  SCREENER_PERP_ROOT: path.join(E2E_CACHE_ROOT, "perp"),
  SCREENER_PERP_LOG_PATH: path.join(E2E_CACHE_ROOT, "perp-local", "confirmations.jsonl"),
  SCREENER_PERP_MODEL_MODULES: "api.tests.perp.fixture_models",
  PAIR_TRADING_COLLECTOR: "0",
  E2E_CACHE_ROOT,
  SCREENER_CACHE_ROOT: E2E_CACHE_ROOT,
  COMPARISON_E2E: COMPARISON ? "1" : "0",
  D18_E2E: D18 ? "1" : "0",
  B2_E2E: B2 ? "1" : "0",
  E2E_API_PORT: String(API_PORT),
  E2E_WEB_PORT: String(WEB_PORT),
  E2E_EPOCH,
  UV_FROZEN: "1",
  OPENBLAS_NUM_THREADS: "1",
  OMP_NUM_THREADS: "1",
  MKL_NUM_THREADS: "1",
  NUMEXPR_NUM_THREADS: "1",
  ...(process.env.CYCLE_E2E_ROOT ? { CYCLE_E2E_ROOT: process.env.CYCLE_E2E_ROOT } : {}),
};
Object.assign(process.env, initialEnv, fixtureEnv);

export const API_BASE_URL = `http://127.0.0.1:${API_PORT}`;
export const E2E_FIXTURE_MANIFEST = fixtureEnv.E2E_FIXTURE_MANIFEST ?? "";
if (!B2) {
  if (!E2E_FIXTURE_MANIFEST || path.resolve(E2E_FIXTURE_MANIFEST) !== path.join(E2E_CACHE_ROOT, "manifest.json")) {
    throw new Error("Fixture manifest escaped allocated root");
  }
}

export function readFixtureManifest<T>(): T {
  return JSON.parse(readFileSync(E2E_FIXTURE_MANIFEST, "utf8")) as T;
}

export function fixtureAction(action: string): string {
  const mod = D18 ? "api.tests.daily_gap_e2e" : B2 ? "api.tests.collector_status_e2e" : "api.tests.comparison_e2e";
  return execFileSync("uv", ["run", "--project", "api", "python", "-m", mod, ...action.split(" ")], {
    cwd: REPO_ROOT,
    env: { ...process.env, ...fixtureEnv },
    encoding: "utf8",
    stdio: "pipe",
  });
}
