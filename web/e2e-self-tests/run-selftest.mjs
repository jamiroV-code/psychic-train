import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const require = createRequire(import.meta.url);
const playwrightCli = require.resolve("@playwright/test/cli");
const dir = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.resolve(dir, "..");
const config = path.join(dir, "playwright.selftest.config.ts");

const scenarios = [
  { name: "clean + frozen browser clock", env: { SELFTEST_FAULT: "clean", E2E_FORCE_BROWSER_CLOCK: "1" }, expectPass: true },
  { name: "CYCLE_E2E_ROOT passthrough (clock not frozen)", env: { SELFTEST_FAULT: "cycle-passthrough", CYCLE_E2E_ROOT: "/tmp/cycle-proof" }, expectPass: true },
  { name: "allowExpectedErrors permits declared HTTP 500", env: { SELFTEST_FAULT: "allowlisted-500", E2E_FORCE_BROWSER_CLOCK: "1" }, expectPass: true },
  { name: "planted console.error must fail", env: { SELFTEST_FAULT: "console-error", E2E_FORCE_BROWSER_CLOCK: "1" }, expectPass: false, expectText: "unexpected console.error" },
  { name: "planted pageerror must fail", env: { SELFTEST_FAULT: "pageerror", E2E_FORCE_BROWSER_CLOCK: "1" }, expectPass: false, expectText: "uncaught pageerror" },
  { name: "planted hydration mismatch must fail", env: { SELFTEST_FAULT: "hydration", E2E_FORCE_BROWSER_CLOCK: "1" }, expectPass: false, expectText: "hydration mismatch" },
  { name: "planted HTTP 500 must fail", env: { SELFTEST_FAULT: "http-500", E2E_FORCE_BROWSER_CLOCK: "1" }, expectPass: false, expectText: "unexpected HTTP >= 400" },
  { name: "planted unfrozen Date.now() must fail", env: { SELFTEST_FAULT: "unfrozen-clock", CYCLE_E2E_ROOT: "/tmp/unfrozen-proof" }, expectPass: false, expectText: "browser Date.now() must be frozen near E2E_EPOCH" },
  { name: "planted non-loopback request must fail", env: { SELFTEST_FAULT: "non-loopback", E2E_FORCE_BROWSER_CLOCK: "1" }, expectPass: false, expectText: "browser attempted a non-loopback resource" },
];

let failed = 0;
for (const s of scenarios) {
  const env = { ...process.env, ...s.env };
  delete env.COMPARISON_E2E;
  delete env.D18_E2E;
  delete env.B2_E2E;
  if (!s.env.CYCLE_E2E_ROOT) delete env.CYCLE_E2E_ROOT;
  if (!s.env.E2E_FORCE_BROWSER_CLOCK) delete env.E2E_FORCE_BROWSER_CLOCK;

  const res = spawnSync(process.execPath, [playwrightCli, "test", "--config", config], {
    cwd: webRoot,
    env,
    encoding: "utf8",
  });
  const output = `${res.stdout ?? ""}\n${res.stderr ?? ""}`;
  const passed = res.status === 0;
  const textOk = !s.expectText || output.includes(s.expectText);

  if (passed !== s.expectPass || !textOk) {
    failed += 1;
    console.error(`FAIL [${s.name}]: exit=${res.status} expectedPass=${s.expectPass} textOk=${textOk}`);
    console.error(output);
  } else {
    console.log(`PASS [${s.name}]`);
  }
}

if (failed > 0) {
  console.error(`e2e-selftest: ${failed} scenario(s) failed`);
  process.exit(1);
}
console.log(`e2e-selftest: all ${scenarios.length} scenarios verified`);
