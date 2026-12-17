// Stubs on the client (Slice 1b step 2; T1b-5, TT-15 second half, DF-3, DF-6).
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  assembleLanes, buildEvents, decodeStubs, eventFromV1, naming,
} from "@/components/pair-trading/timeline/stubs";
import { basisStyle, dateText, isSpan, markLabel, sizeText } from "@/components/pair-trading/timeline/types";
import { timeline, UNLOCK_MONTH, UNLOCK_QUARTER, VOTES } from "./fixtures";
import { bigTimeline, eventsOf, toV2 } from "./fixtures-v2";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import { LANES, type TimelineEvent, type TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";

/** The Phase 07 accessible name, verbatim from the v1 lanes (`types.ts` before Slice 1b): the T1b-5 oracle. */
function phase07Name(ev: TimelineEvent, who: string): string {
  const r = ev.record;
  const quarter = (iso: string) => `${iso.slice(0, 4)}-Q${Math.floor((Number(iso.slice(5, 7)) - 1) / 3) + 1}`;
  const date = r.date_precision === "month" ? `${r.start.slice(0, 7)} (date: month)`
    : r.date_precision === "quarter" ? `${quarter(r.start)} (date: quarter)`
      : r.date_precision === "day" ? r.start.slice(0, 10)
        : r.end ? `${formatWhen(r.start)} to ${formatWhen(r.end)}` : formatWhen(r.start);
  const basis = ev.date_basis.includes("observed") ? "observed" : ev.date_basis.includes("scheduled") ? "scheduled" : "announced";
  const size = r.kind !== "unlock" ? null : !r.size || r.size.value === null ? "size unavailable"
    : `${r.size.value.toFixed(2)}% of circulating supply`;
  const kind = ({ unlock: "unlock", listing: "listing", delisting: "delisting", "governance-vote": "governance vote",
                  "market-wide": "market-wide notice" } as Record<string, string>)[r.kind];
  return `${kind}, ${date}, ${who}, ${basis}${size ? `, ${size}` : ""}${r.revision ? `, revised: ${r.revision}` : ""}`;
}

const label = (r: TimelineResponseV2) => (id: string) => r.sources.find((s) => s.source_id === id)?.label ?? id;
const build = (r: TimelineResponseV2) => buildEvents(r, decodeStubs(r), label(r));

afterEach(() => vi.restoreAllMocks());

describe("decoding", () => {
  it("decodes every column once into typed arrays; a missing end, scale or size is NaN", () => {
    const r = toV2(timeline());
    const d = decodeStubs(r);
    expect(d.n).toBe(r.stubs.id.length);
    expect(d.start).toBeInstanceOf(Float64Array);
    expect(d.kind).toBeInstanceOf(Uint8Array);
    const i = d.ids.indexOf("l-pepe");
    expect(Number.isNaN(d.end[i]) && Number.isNaN(d.scale[i]) && Number.isNaN(d.size[i])).toBe(true);
    expect(d.kinds[d.kind[i]]).toBe("listing");
  });

  it("keeps the server's date order", () => {
    const r = toV2(timeline());
    expect(build(r).order.map((e) => e.id)).toEqual(r.stubs.id);
  });
});

describe("names and wording (T1b-5)", () => {
  it("every name equals the Phase 07 name, with 'revised: <change>' read as 'revised'", () => {
    const v1 = timeline();
    const built = build(toV2(v1));
    const v1Events = eventsOf(v1);
    const who = new Map([...v1.rows, ...v1.market_wide_rows].flatMap((r) => r.events.map((e) => [
      e.record.id, r.coin_id === null ? "market-wide · Bybit announcements" : r.symbol ?? r.coin_id] as const)));
    expect(built.byId.size).toBe(v1Events.size);
    for (const [id, e] of v1Events) {
      const want = phase07Name(e, who.get(id)!).replace(/, revised: \w+$/, ", revised");
      expect(built.byId.get(id)!.name).toBe(want);
    }
    expect(built.byId.get("aave:q4")!.name).toMatch(/, revised$/);
  });

  it("reads spans, coarse dates, sizes and the basis from the stub", () => {
    const b = build(toV2(timeline())).byId;
    expect(isSpan(b.get(VOTES[0].record.id)!)).toBe(true);
    expect(isSpan(b.get("l-pepe")!)).toBe(false);
    expect(dateText(b.get(UNLOCK_MONTH.record.id)!)).toBe("2027-01 (date: month)");
    expect(dateText(b.get(UNLOCK_QUARTER.record.id)!)).toBe("2026-Q4 (date: quarter)");
    expect(dateText(b.get(VOTES[0].record.id)!)).toBe("2026-12-02 00:00 UTC to 2026-12-10 00:00 UTC");
    expect(sizeText(b.get(UNLOCK_MONTH.record.id)!)).toBe("size unavailable");
    expect(sizeText(b.get("sui:e1")!)).toBe("0.50% of circulating supply");
    expect(sizeText(b.get("l-pepe")!)).toBeNull();
    expect(basisStyle(b.get("l-pepe")!)).toBe("filled");
    expect(basisStyle(b.get("d-aave")!)).toBe("solid");
    expect(basisStyle(b.get("m-1")!)).toBe("dashed");
    expect(markLabel(b.get("aave:q4")!)).toBe("date: quarter · 50.00% of circulating supply · revised");
  });

  it("a day-dated end is drawn to the last second of its day", () => {
    const e = build(toV2(timeline())).byId.get(UNLOCK_MONTH.record.id)!;
    expect(new Date(e.endMs!).toISOString()).toBe("2027-01-31T23:59:59.000Z");
  });

  it("a Phase 07 event maps to the same drawn event as its stub", () => {
    const v1 = timeline();
    const b = build(toV2(v1)).byId;
    for (const [id, e] of eventsOf(v1)) {
      const { name: _n, ...fromStub } = b.get(id)!;
      const { name: _m, ...fromV1 } = eventFromV1(e, b.get(id)!.who);
      expect(fromV1).toEqual(fromStub);
    }
  });
});

describe("lanes", () => {
  it("legs pinned first, market-wide rows in headlines, a pinned leg keeps its sub-row", () => {
    const r = toV2(timeline());
    const lanes = assembleLanes(r, build(r), LANES, label(r));
    expect(lanes.map((l) => l.id)).toEqual(["conditions", "headlines", "governance", "supply"]);
    const head = lanes[1].rows;
    expect(head.map((x) => x.label)).toEqual(["PEPE", "SHIB", "AAVE", "market-wide · Bybit announcements"]);
    expect(head.slice(0, 2).map((x) => x.pinned)).toEqual(["long", "short"]);
    expect(lanes[3].rows.map((x) => x.label)).toEqual(["PEPE", "SHIB", "AAVE", "SUI"]);
    expect(lanes[2].rows.find((x) => x.label === "SHIB")!.events).toEqual([]);
    expect(lanes[0].rows).toEqual([]);
  });

  it("a layer toggle only filters: no name is built again (DF-6)", () => {
    const r = toV2(timeline());
    const built = build(r);
    const spy = vi.spyOn(naming, "markName");
    const lanes = assembleLanes(r, built, ["headlines", "supply"], label(r));
    expect(lanes.map((l) => l.id)).toEqual(["headlines", "supply"]);
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("linear time (TT-15, DF-3)", () => {
  it("a 20,000-event build calls the name builder exactly once per event", () => {
    const r = bigTimeline(20_000, 300);
    const spy = vi.spyOn(naming, "markName");
    const built = build(r);
    expect(built.order).toHaveLength(20_000);
    expect(spy).toHaveBeenCalledTimes(20_000);
    assembleLanes(r, built, LANES, label(r));
    expect(spy).toHaveBeenCalledTimes(20_000);
  });
});
