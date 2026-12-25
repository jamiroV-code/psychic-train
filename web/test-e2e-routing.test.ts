import { describe, expect, it } from "vitest";
import { buildB2Env, planE2ERuns } from "./test-e2e-routing.mjs";

describe("E2E wrapper routing", () => {
  it("forwards execution options to standard, D18, and B2 suites", () => {
    expect(planE2ERuns(["--workers=1"])).toEqual([
      { suite: "standard", args: ["--workers=1"] },
      { suite: "d18", args: ["e2e/daily-data-gap.spec.ts", "--workers=1"] },
      { suite: "b2", args: ["e2e/collector-status.spec.ts", "--workers=1"] },
    ]);
    expect(planE2ERuns(["--workers", "1", "--project", "chromium"])).toEqual([
      { suite: "standard", args: ["--workers", "1", "--project", "chromium"] },
      { suite: "d18", args: ["e2e/daily-data-gap.spec.ts", "--workers", "1", "--project", "chromium"] },
      { suite: "b2", args: ["e2e/collector-status.spec.ts", "--workers", "1", "--project", "chromium"] },
    ]);
  });

  it.each([
    "e2e/daily-data-gap.spec.ts:42",
    "e2e/daily-data-gap.spec.ts:42:7",
    "./e2e/daily-data-gap.spec.ts:42",
  ])("routes line-qualified daily-gap selector %s to D18", (selector) => {
    expect(planE2ERuns([selector, "--workers=1"])).toEqual([
      { suite: "d18", args: [selector, "--workers=1"] },
    ]);
  });

  it.each([
    "e2e/collector-status.spec.ts",
    "e2e/collector-status.spec.ts:70",
    "./e2e/collector-status.spec.ts",
  ])("routes collector-status selector %s to B2", (selector) => {
    expect(planE2ERuns([selector, "--workers=1"])).toEqual([
      { suite: "b2", args: [selector, "--workers=1"] },
    ]);
  });

  it("keeps explicit B2_E2E selection on B2 only", () => {
    expect(planE2ERuns(["--workers=1"], false, true)).toEqual([
      { suite: "b2", args: ["--workers=1"] },
    ]);
  });

  it("strips CYCLE_E2E_ROOT, D18_E2E, and COMPARISON_E2E in buildB2Env", () => {
    const env = buildB2Env(
      {
        PATH: "/usr/bin",
        COMPARISON_E2E: "1",
        D18_E2E: "1",
        CYCLE_E2E_ROOT: "/nonexistent/cycle",
      },
      "/tmp/b2-e2e-test",
    );
    expect(env.B2_E2E).toBe("1");
    expect(env.E2E_CACHE_ROOT).toBe("/tmp/b2-e2e-test");
    expect(env.CYCLE_E2E_ROOT).toBeUndefined();
    expect(env.D18_E2E).toBeUndefined();
    expect(env.COMPARISON_E2E).toBeUndefined();
  });

  it("keeps ordinary selectors and grep filters on the standard config", () => {
    expect(planE2ERuns(["e2e/board.spec.ts"])).toEqual([
      { suite: "standard", args: ["e2e/board.spec.ts"] },
    ]);
    expect(planE2ERuns(["--grep=board renders"])).toEqual([
      { suite: "standard", args: ["--grep=board renders"] },
    ]);
    expect(planE2ERuns(["--only-changed=main"])).toEqual([
      { suite: "standard", args: ["--only-changed=main"] },
    ]);
    expect(planE2ERuns(["--last-failed"])).toEqual([
      { suite: "standard", args: ["--last-failed"] },
    ]);
  });

  it("keeps daily-gap grep selection and an explicit D18 run on D18 only", () => {
    expect(planE2ERuns(["--grep", "stored daily gaps"])).toEqual([
      { suite: "d18", args: ["--grep", "stored daily gaps"] },
    ]);
    expect(planE2ERuns(["--workers=1"], true)).toEqual([
      { suite: "d18", args: ["--workers=1"] },
    ]);
  });
});
