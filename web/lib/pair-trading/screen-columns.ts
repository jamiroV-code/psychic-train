// Pure helpers of the Screen table (UI spec 7.1; PT-UI-2b2 D-P2b2-2 to D-P2b2-6). Served values are placed, never
// computed: the only arithmetic here is ordering and the extent (min and max) of served numbers for a shared axis.
import type { Distribution as TrackDistribution } from "@/components/pair-trading/shared/RangeTrack";
import { VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type {
  Distribution,
  FamilySourceState,
  HeadlineFamily,
  NextUnlock,
  ScreenEventFamily,
  ScreenEventsResponse,
  ScreenEventsRow,
} from "@/lib/types/pair-trading/screen";

/** The phrase of a served cross-section with no value in it (`n = 0`). */
export const NO_COIN = "no coin with this number";

/**
 * A served block as `RangeTrack` takes it: `null` when the block holds no value (`n = 0`, every point null), else the
 * block as served. `undefined` (an older answer without the block) stays `undefined`, so the caller can tell the two
 * apart: the header then reads "not loaded" once.
 */
export function trackDist(d: Distribution | null | undefined): TrackDistribution | null | undefined {
  if (d === undefined) return undefined;
  if (d === null || d.n === 0 || d.min === null || d.q25 === null || d.median === null || d.q75 === null
      || d.max === null) return null;
  return { min: d.min, q25: d.q25, median: d.median, q75: d.q75, max: d.max, n: d.n };
}

/** "of 13 coins" beside a track, or the empty block's phrase. */
export function trackCount(d: Distribution | null | undefined): string {
  if (d === undefined) return "";
  return d === null || d.n === 0 ? NO_COIN : `of ${d.n} coin${d.n === 1 ? "" : "s"}`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** An unlock date in its own precision: "2026-12-20"; "Dec 2026"; "Q4 2026". Never a countdown. */
export function unlockDate(start: string, prec: NextUnlock["prec"]): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(start);
  if (!m) return start;
  const [, y, mo, d] = m;
  if (prec === "month") return `${MONTHS[Number(mo) - 1]} ${y}`;
  if (prec === "quarter") return `Q${Math.floor((Number(mo) - 1) / 3) + 1} ${y}`;
  return `${y}-${mo}-${d}`;
}

/** "0.25 % of circulating, supply of 2026-11-27", or the size's state phrase (never 0). */
export function unlockSize(size: Sourced<number>): string {
  if (size.value === null) return VALUE_STATE_PHRASE[size.state];
  const at = size.prov?.observed_at ? `, supply of ${formatWhen(size.prov.observed_at).slice(0, 10)}` : "";
  const note = size.state === "ok" ? "" : ` (${VALUE_STATE_PHRASE[size.state]})`;
  return `${size.value.toFixed(2)} % of circulating${at}${note}`;
}

/** Why a coin has no next unlock (the Pair evidence's phrases). */
export const UNLOCK_NOTE: Readonly<Record<NonNullable<ScreenEventsRow["unlock_note"]>, string>> = {
  "no-unlock-schedule-in-source": "no unlock schedule in the source",
  "schedule-has-no-upcoming-unlock": "the schedule has no upcoming unlock",
  "source-unavailable": "source unavailable",
  "source-not-approved": "source not approved",
};

export const EVENT_FAMILIES: readonly ScreenEventFamily[] = ["exchange", "official", "news", "protocol", "service-status"];
export const FAMILY_LABEL: Readonly<Record<ScreenEventFamily, string>> = {
  exchange: "Exchange",
  official: "Official",
  news: "News",
  protocol: "Protocol",
  "service-status": "Service status",
};
const SOURCE_STATE_WORDS: Readonly<Record<FamilySourceState, string>> = {
  ok: "ok",
  stale: "stale",
  "source-unavailable": "source unavailable",
  "source-not-approved": "source not approved",
  "not-collected-yet": "not collected yet",
};

/** The family's sources with their states, for the header's help text ("bybit-announcements: ok · …"). */
export function familySources(f: HeadlineFamily): string {
  return f.sources.map((s, i) => `${s}: ${SOURCE_STATE_WORDS[f.states[i]] ?? f.states[i]}`).join(" · ");
}

/** One family count as served, or why there is none: "not retained" (window outside retention), "source
 *  unavailable" (no usable source of the family). Never 0 for a missing count. */
export function familyCount(resp: ScreenEventsResponse, row: ScreenEventsRow, family: ScreenEventFamily): string {
  if (row.headlines === null) return "not retained";
  const n = row.headlines[family];
  if (typeof n === "number") return String(n);
  const f = resp.families.find((x) => x.family === family);
  return f && !f.counted ? "source unavailable" : "not retained";
}

/** The count header's period: "since 2026-09-16" when the window starts before the retention cutoff. */
export function countsSince(resp: ScreenEventsResponse): string | null {
  return resp.counted_from ? `since ${formatWhen(resp.counted_from).slice(0, 10)}` : null;
}

/** [min, max] of the finite served numbers, or null when there is none (an axis over served values only). */
export function extent(values: Iterable<number | null | undefined>): [number, number] | null {
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of values) {
    if (typeof v !== "number" || !Number.isFinite(v)) continue;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  return lo === Infinity ? null : [lo, hi];
}
