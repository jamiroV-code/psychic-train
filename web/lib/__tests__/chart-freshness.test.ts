import { describe, expect, it } from "vitest";
import { formatAge } from "@/lib/chart-freshness";

describe("formatAge", () => {
  it("uses <1 min, N min under 120, N h under 48, else N d", () => {
    expect(formatAge(0)).toBe("<1 min");
    expect(formatAge(59)).toBe("<1 min");
    expect(formatAge(-30)).toBe("<1 min"); // a clock a little ahead never reads negative
    expect(formatAge(60)).toBe("1 min");
    expect(formatAge(119 * 60 + 59)).toBe("119 min");
    expect(formatAge(120 * 60)).toBe("2 h");
    expect(formatAge(47 * 3600 + 3599)).toBe("47 h");
    expect(formatAge(48 * 3600)).toBe("2 d");
    expect(formatAge(10 * 86400)).toBe("10 d");
    expect(formatAge(Number.NaN)).toBe("<1 min");
  });
});

