import type { Provenance, Sourced } from "@/lib/types/pair-trading/common";
import type {
  EventKind, KindCoverage, TimelineEvent, TimelineResponse, TimelineRow,
} from "@/lib/types/pair-trading/timeline";

export const PROV: Provenance = {
  source_id: "bybit-announcements", source_label: "Bybit announcements", venue: "Bybit",
  observed_at: "2026-12-05T10:00:00Z", fetched_at: "2026-12-05T11:00:00Z", unit: null, quote: null, fx_source_id: null,
  fx_observed_at: null,
};

const ok = (value: number): Sourced<number> => ({ value, state: "ok", reason: "", prov: PROV, unavailable_since: null });
const missing: Sourced<number> = { value: null, state: "unavailable-input", reason: "no circulating supply", prov: null,
                                   unavailable_since: null };

export function ev(id: string, kind: EventKind, coin: string | null, start: string, over: {
  end?: string; precision?: "instant" | "day" | "month" | "quarter"; basis?: ("announced" | "scheduled" | "observed")[];
  size?: number | "missing"; scale?: number | null; title?: string; url?: string; revision?: "moved"; state?: string;
  source?: string;
} = {}): TimelineEvent {
  const basis = over.basis ?? ["announced"];
  return {
    record: {
      id, kind, coin_id: coin, date_precision: over.precision ?? "instant", start, end: over.end ?? null,
      announced_at: basis.includes("announced") ? start : null, scheduled_for: basis.includes("scheduled") ? start : null,
      observed_at: basis.includes("observed") ? start : null,
      size: over.size === undefined ? null : over.size === "missing" ? missing : ok(over.size),
      size_measure: over.size === undefined ? null : "pct_circulating", revision: over.revision ?? null,
      prov: { ...PROV, source_id: over.source ?? PROV.source_id },
    },
    date_basis: basis, draw_scale: over.scale ?? null, title: over.title ?? null, url: over.url ?? null,
    detail: over.state ? { source_state: over.state, recipient_label: null } : null,
  };
}

export function cov(kind: EventKind, over: Partial<KindCoverage> = {}): KindCoverage {
  return { kind, state: "ok", note: "events-in-range", reason: null, covered_from: "2026-01-01",
           covered_to: "2027-12-31", unavailable_since: null, gaps: [], ...over };
}

const ALL_COV = (over: Partial<Record<EventKind, Partial<KindCoverage>>> = {}) =>
  (["unlock", "listing", "delisting", "governance-vote"] as const).map((k) => cov(k, over[k]));

export function row(id: string, symbol: string, events: TimelineEvent[], pinned: "long" | "short" | null = null,
                    coverage = ALL_COV()): TimelineRow {
  return { row_id: id, coin_id: id, symbol, source_id: null, pinned, events, coverage };
}

export const LISTING = ev("l-pepe", "listing", "pepe", "2026-12-05T10:00:00Z", {
  basis: ["announced", "observed"], title: "New Listing: PEPEUSDT perpetual", url: "https://b.example/l-pepe" });
export const CLUSTER = ["c1", "c2", "c3"].map((id, i) =>
  ev(id, "listing", "aave", `2026-12-07T0${i + 1}:00:00Z`, { title: `Notice ${id}`, url: `https://b.example/${id}` }));
export const DELIST = ev("d-aave", "delisting", "aave", "2026-12-12T09:00:00Z", { basis: ["announced", "scheduled"] });
export const VOTES = [
  ev("v1", "governance-vote", "aave", "2026-12-02T00:00:00Z", { end: "2026-12-10T00:00:00Z",
    basis: ["announced", "scheduled", "observed"], title: "Raise the bearish buffer", state: "closed",
    source: "snapshot-governance", url: "https://snapshot.box/v1" }),
  ev("v2", "governance-vote", "aave", "2026-12-04T00:00:00Z", { end: "2026-12-14T00:00:00Z",
    basis: ["announced", "scheduled"], title: "Second proposal", state: "active", source: "snapshot-governance" }),
];
export const UNLOCK_DAY = ev("sui:e1", "unlock", "sui", "2026-12-15", { precision: "day", basis: ["scheduled"],
  size: 0.5, scale: 1 / 3, source: "curated-unlock-schedules", url: "https://docs.example/sui" });
export const UNLOCK_MONTH = ev("sui:e2", "unlock", "sui", "2027-01-01", { precision: "month", end: "2027-01-31",
  basis: ["scheduled"], size: "missing", source: "curated-unlock-schedules" });
export const UNLOCK_QUARTER = ev("aave:q4", "unlock", "aave", "2026-10-01", { precision: "quarter", end: "2026-12-31",
  basis: ["announced", "scheduled"], size: 50, scale: 1, revision: "moved", source: "curated-unlock-schedules" });
export const WIDE = ev("m-1", "market-wide", null, "2026-12-08T08:00:00Z", { title: "Scheduled system maintenance" });

export function timeline(over: Partial<TimelineResponse> = {}): TimelineResponse {
  const rows = [
    row("pepe", "PEPE", [LISTING], "long", ALL_COV({ unlock: { state: "not-covered", note: "no-unlock-schedule-in-source",
                                                               covered_from: null, covered_to: null } })),
    row("shiba-inu", "SHIB", [], "short", ALL_COV({
      unlock: { note: "schedule-has-no-events" },
      listing: { note: "partly-covered", covered_from: "2026-11-01T00:00:00Z", covered_to: "2026-12-09T11:00:00Z" },
      "governance-vote": { state: "not-covered", note: "no-governance-source", covered_from: null, covered_to: null },
    })),
    row("aave", "AAVE", [UNLOCK_QUARTER, ...VOTES, ...CLUSTER, DELIST]),
    row("sui", "SUI", [UNLOCK_DAY, UNLOCK_MONTH]),
  ];
  const wide: TimelineRow = { row_id: "market-wide:bybit-announcements", coin_id: null, symbol: null,
                              source_id: "bybit-announcements", pinned: null, events: [WIDE],
                              coverage: [cov("market-wide")] };
  const agenda = [UNLOCK_QUARTER, VOTES[0], VOTES[1], LISTING, ...CLUSTER, WIDE, DELIST, UNLOCK_DAY, UNLOCK_MONTH]
    .map((e) => e.record.id);
  return {
    range: { start: "2026-09-10", end: "2027-03-09", default: true, max_days: 731 },
    kinds: ["unlock", "listing", "delisting", "governance-vote", "market-wide"],
    rows, market_wide_rows: [wide], agenda,
    counts: { coins_shown: 4, coins_with_schedule_nothing_in_range: 3, coins_without_schedule_source: 2,
              coins_schedule_source_unavailable: 0, hidden_by_filter: 1, total: 10 },
    lanes: [
      { lane: "conditions", kinds: [], state: "ok", reason: null, as_of: "2026-12-09T12:00:00Z" },
      { lane: "headlines", kinds: ["listing", "delisting", "market-wide"], state: "ok", reason: null, as_of: null },
      { lane: "governance", kinds: ["governance-vote"], state: "ok", reason: null, as_of: null },
      { lane: "supply", kinds: ["unlock"], state: "ok", reason: null, as_of: null },
    ],
    draw_scale_limits: { measure: "pct_circulating", lower_pct: 0.05, upper_pct: 50 },
    conditions_context: null,
    generated_at: "2026-12-09T12:00:00Z",
    sources: [{ source_id: "bybit-announcements", label: "Bybit announcements", family: "announcements", state: "ok",
                last_success_at: "2026-12-09T11:00:00Z", unavailable_since: null, covered: 10, total: 10 }],
    chart_health: { state: "current", reasons: [] },
    ...over,
  };
}
