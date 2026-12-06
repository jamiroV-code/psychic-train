import { describe, expect, it } from "vitest";
import { planE2ERuns } from "./test-e2e-routing.mjs";

describe("E2E wrapper routing", () => {
  it("forwards execution options to both standard and D18 suites", () => {
    expect(planE2ERuns(["--workers=1"])).toEqual([
      { suite: "standard", args: ["--workers=1"] },
      { suite: "d18", args: ["e2e/daily-data-gap.spec.ts", "--workers=1"] },
    ]);
    expect(planE2ERuns(["--workers", "1", "--project", "chromium"])).toEqual([
      { suite: "standard", args: ["--workers", "1", "--project", "chromium"] },
      { suite: "d18", args: ["e2e/daily-data-gap.spec.ts", "--workers", "1", "--project", "chromium"] },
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
