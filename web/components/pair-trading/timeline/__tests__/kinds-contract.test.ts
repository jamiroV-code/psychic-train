// TT-42 (Timetable v2 Slice 4): every kind has a lane, a shape, a phrase and a no-verdict entry. One table, one test:
// a kind added to the contract without a row here, or a row whose lane, shape or phrase drifts, turns this red.
import { describe, expect, it } from "vitest";
import { COUNTDOWN_PATTERN, FORBIDDEN_WORDS } from "@/components/pair-trading/__tests__/fixtures";
import { KIND_PHRASE, markShape, type MarkShape } from "@/components/pair-trading/timeline/types";
import { EVENT_KINDS, LANE_KINDS, type EventKind, type LaneId } from "@/lib/types/pair-trading/timeline";

const TABLE: Readonly<Record<EventKind, { lane: LaneId; shape: MarkShape; phrase: string }>> = {
  unlock: { lane: "supply", shape: "diamond", phrase: "unlock" },
  listing: { lane: "headlines", shape: "circle", phrase: "listing" },
  delisting: { lane: "headlines", shape: "square", phrase: "delisting" },
  "governance-vote": { lane: "governance", shape: "bar", phrase: "governance vote" },
  "market-wide": { lane: "headlines", shape: "tick", phrase: "market-wide notice" },
  "official-notice": { lane: "headlines", shape: "tick-round", phrase: "official notice" },
  news: { lane: "headlines", shape: "dot", phrase: "news" },
  "protocol-release": { lane: "headlines", shape: "hexagon", phrase: "protocol release" },
  "security-advisory": { lane: "headlines", shape: "ring", phrase: "security advisory" },
  "service-incident": { lane: "headlines", shape: "bar", phrase: "service incident" },
};

describe("kind contract (TT-42)", () => {
  it("every kind has exactly one lane, its shape, its phrase, and passes the no-verdict and countdown lists", () => {
    expect(Object.keys(TABLE).sort()).toEqual([...EVENT_KINDS].sort());
    for (const kind of EVENT_KINDS) {
      const row = TABLE[kind];
      const lanes = (Object.keys(LANE_KINDS) as LaneId[]).filter((l) => LANE_KINDS[l].includes(kind));
      expect([kind, lanes]).toEqual([kind, [row.lane]]);
      expect([kind, markShape({ kind, flags: 0, prec: "instant" })]).toEqual([kind, row.shape]);
      expect([kind, KIND_PHRASE[kind]]).toEqual([kind, row.phrase]);
      for (const text of [kind, row.phrase]) {
        expect([kind, FORBIDDEN_WORDS.filter((w) => text.toLowerCase().includes(w))]).toEqual([kind, []]);
        expect(COUNTDOWN_PATTERN.test(text)).toBe(false);
      }
    }
  });
});
