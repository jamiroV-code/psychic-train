import { describe, expect, it } from "vitest";
import { FORBIDDEN_WORDS } from "@/components/pair-trading/__tests__/fixtures";
import {
  MARKET_STATUS_PHRASE,
  SOURCE_STATE_PHRASE,
  VALUE_STATE_PHRASE,
  formatWhen,
  reasonPhrase,
} from "@/lib/pair-trading/format-value-state";
import { VALUE_STATES } from "@/lib/types/pair-trading/common";
import { VIEWS } from "@/lib/pair-trading/views";

describe("state wording", () => {
  it.each([
    ["identity-unverified", "identity unverified"],
    ["no-market-data-source", "no market data source"],
    ["conversion-unavailable", "conversion unavailable"],
    ["source-not-approved", "source not approved"],
    ["not-collected-yet", "not collected yet"],
    ["anchor-not-covered", "anchor not covered"],
    ["source-unavailable", "source unavailable"],
    ["not-enough-history", "not enough history"],
    ["unavailable-input", "input unavailable"],
    ["not-covered", "not covered"],
    ["missing", "missing"],
    ["stale", "stale"],
    ["ok", "available"],
  ] as const)("%s reads %s", (state, phrase) => {
    expect(VALUE_STATE_PHRASE[state]).toBe(phrase);
  });

  it("has one distinct phrase for every state and no forbidden word", () => {
    const phrases = VALUE_STATES.map((s) => VALUE_STATE_PHRASE[s]);
    expect(new Set(phrases).size).toBe(VALUE_STATES.length);
    const all = [...phrases, ...Object.values(SOURCE_STATE_PHRASE), ...Object.values(MARKET_STATUS_PHRASE),
                 ...VIEWS.map((v) => v.label)].join(" ").toLowerCase();
    expect(FORBIDDEN_WORDS.filter((w) => all.includes(w))).toEqual([]);
  });

  it("formats instants and dates", () => {
    expect(formatWhen("2026-11-17T06:05:00Z")).toBe("2026-11-17 06:05 UTC");
    expect(formatWhen("2026-11-16")).toBe("2026-11-16");
    expect(formatWhen(null)).toBe("never");
  });

  it("lists the three built views, Screen, Pair and Timeline", () => {
    expect(VIEWS.map((v) => v.label)).toEqual(["Screen", "Pair", "Timeline"]);
  });
});

describe("closed reason phrases", () => {
  it("names a rejected response body instead of falling back to unclassified (S9)", () => {
    expect(reasonPhrase("unexpected_format")).toBe("unexpected response format");
  });
});
