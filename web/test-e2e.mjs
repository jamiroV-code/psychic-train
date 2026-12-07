import { randomUUID } from "node:crypto";
import { createRequire } from "node:module";
import { rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { planE2ERuns } from "./test-e2e-routing.mjs";

const require = createRequire(import.meta.url);
const playwrightCli = require.resolve("@playwright/test/cli");
const webRoot = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
if (args[0] === "--") args.shift();

function runPlaywright(testArgs, env) {
  const result = spawnSync(process.execPath, [playwrightCli, "test", ...testArgs], {
    cwd: webRoot,
    env,
    stdio: "inherit",
  });
  if (result.error) {
    console.error(`Could not start Playwright: ${result.error.message}`);
    return 1;
  }
  return result.status ?? 1;
}

function runDailyGap(testArgs) {
  const cacheRoot = path.join(os.tmpdir(), `d18-e2e-${randomUUID()}`);
  const d18Env = {
    ...process.env,
    D18_E2E: "1",
    E2E_CACHE_ROOT: cacheRoot,
  };
  delete d18Env.COMPARISON_E2E;
  const status = runPlaywright(testArgs, d18Env);
  try {
    rmSync(cacheRoot, { recursive: true, force: true });
  } catch (error) {
    console.error(`Could not remove temporary D18 fixture ${cacheRoot}: ${error.message}`);
    return status || 1;
  }
  return status;
}

const standardEnv = { ...process.env };
delete standardEnv.D18_E2E;
let exitCode = 0;
for (const run of planE2ERuns(args, process.env.D18_E2E === "1")) {
  const status = run.suite === "d18"
    ? runDailyGap(run.args)
    : runPlaywright(run.args, standardEnv);
  if (exitCode === 0 && status !== 0) exitCode = status;
}
process.exitCode = exitCode;
