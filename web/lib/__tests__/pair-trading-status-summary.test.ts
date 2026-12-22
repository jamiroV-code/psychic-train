// The status dot's note for a block fed by many sources (19-12-26): names what is not ok, counts the rest.
import { describe, expect, it } from "vitest";
import { statusSummary } from "@/lib/pair-trading/status-summary";

const src = (id: string, state: string) => ({ source_id: id, label: id.toUpperCase(), state }) as never;

describe("statusSummary", () => {
  it("names up to three sources that are not ok and counts the rest", () => {
    const s = statusSummary([src("a", "ok"), src("b", "unavailable"), src("c", "stale"), src("d", "unavailable"), src("e", "stale")]);
    expect(s.source).toBe("B, C, D and 1 more (4 of 5 sources not ok)");
    expect(s.health.state).toBe("warning");
    expect(s.health.reasons).toHaveLength(3);
    expect(s.reason).toMatch(/^B /);
    expect(s.reason).not.toContain("unavailable_");
  });
  it("all ok: names a few, counts many", () => {
    expect(statusSummary([src("a", "ok"), src("b", "ok")]).source).toBe("A, B");
    expect(statusSummary(["a", "b", "c", "d"].map((i) => src(i, "ok"))).source).toBe("4 sources, all ok");
    expect(statusSummary([]).source).toBeNull();
  });
  it("an ignored state is no problem", () => {
    const s = statusSummary([src("a", "not-approved"), src("b", "ok")], ["not-approved"]);
    expect(s.health.state).toBe("current");
    expect(s.reason).toBeNull();
  });
});
