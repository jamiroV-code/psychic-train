// Pure mapping from the `/screen` response to what the Screen draws (Phase 03 Step D2). The server computes every
// value; this file only copies them, multiplies a fraction by 100 for display and compares values with the axis
// bounds (display geometry, C-10).
import { SOURCE_STATE_PHRASE, VALUE_STATE_PHRASE } from "@/lib/pair-trading/format-value-state";
import type { ValueState } from "@/lib/types/pair-trading/common";
import type { ScreenLine, ScreenResponse } from "@/lib/types/pair-trading/screen";

/** States whose lines are drawn: dated last good values included (AC-20). */
const DRAWN: ReadonlySet<ValueState> = new Set<ValueState>(["ok", "stale", "source-unavailable"]);
/** Below this many drawn lines the axis spans every line: the 90th percentile excludes the top line only from 11. */
export const MIN_LINES_FOR_CLIPPING = 11;

export interface Legs {
  long: string | null;
  short: string | null;
}

export type LineKind = "btc" | "long" | "short" | "other";

export interface ChartSeries {
  key: string;
  symbol: string;
  kind: LineKind;
  /** Late start: dotted, with a marker at its own first point. */
  late: boolean;
  /** Index of the first point (0, or the late line's own start). */
  start: number;
  /** One value per `times[]`, null = break. */
  values: (number | null)[];
}

export interface Clipped {
  symbol: string;
  coinId: string | null;
  /** Peak (top edge) or trough (bottom edge), as sent by the server. */
  extreme: number;
  /** Latest value, as sent by the server. */
  end: number;
}

export interface AxisGeometry {
  lo: number;
  hi: number;
  top: Clipped[];
  bottom: Clipped[];
}

export const lineKey = (l: ScreenLine): string => l.coin_id ?? l.symbol;

export function isDrawn(l: ScreenLine): boolean {
  return DRAWN.has(l.state) && l.values.some((v) => v !== null);
}

/** The p-th percentile, linear interpolation between order statistics (numpy `percentile`, method "linear"). */
export function percentile(values: number[], p: number): number {
  const s = [...values].sort((a, b) => a - b);
  if (s.length === 0) return NaN;
  const pos = (p / 100) * (s.length - 1);
  const i = Math.floor(pos);
  const f = pos - i;
  return i + 1 < s.length ? s[i] + f * (s[i + 1] - s[i]) : s[i];
}

function present(values: (number | null)[]): number[] {
  return values.filter((v): v is number => v !== null);
}

function kindOf(l: ScreenLine, legs: Legs): LineKind {
  if (l.is_btc_reference) return "btc";
  if (legs.long === l.symbol) return "long";
  if (legs.short === l.symbol) return "short";
  return "other";
}

/** Drawn lines in universe order, minus the coins hidden by the user. */
export function visibleLines(r: ScreenResponse, hidden: ReadonlySet<string>): ScreenLine[] {
  return r.lines.filter((l) => isDrawn(l) && !hidden.has(lineKey(l)));
}

export function toSeries(r: ScreenResponse, legs: Legs, hidden: ReadonlySet<string>): ChartSeries[] {
  return visibleLines(r, hidden).map((l) => {
    const start = l.own_start ? Math.max(0, r.times.indexOf(l.own_start.first_bar)) : 0;
    return { key: lineKey(l), symbol: l.symbol, kind: kindOf(l, legs), late: l.own_start !== null, start,
      values: l.values };
  });
}

const ceil5 = (v: number) => Math.ceil(v * 20 - 1e-9) / 20;
const floor5 = (v: number) => Math.floor(v * 20 + 1e-9) / 20;

/**
 * Owner 2026-11-21: y range from the 10th percentile of line minima to the 90th percentile of line maxima, widened
 * to 0, the whole BTC line and the whole of each chosen leg, rounded out to 5%. Lines leaving it are listed per edge
 * in universe order with their extreme and latest value (a complete list, not a selection).
 */
export function axisGeometry(lines: ScreenLine[], legs: Legs, hidden: ReadonlySet<string>): AxisGeometry {
  const drawn = lines.filter((l) => isDrawn(l) && !hidden.has(lineKey(l)));
  if (drawn.length === 0) return { lo: -0.05, hi: 0.05, top: [], bottom: [] };
  const mins = drawn.map((l) => Math.min(...present(l.values)));
  const maxs = drawn.map((l) => Math.max(...present(l.values)));
  let lo = drawn.length >= MIN_LINES_FOR_CLIPPING ? percentile(mins, 10) : Math.min(...mins);
  let hi = drawn.length >= MIN_LINES_FOR_CLIPPING ? percentile(maxs, 90) : Math.max(...maxs);
  lo = Math.min(lo, 0);
  hi = Math.max(hi, 0);
  drawn.forEach((l, i) => {
    if (kindOf(l, legs) !== "other") {
      lo = Math.min(lo, mins[i]);
      hi = Math.max(hi, maxs[i]);
    }
  });
  lo = floor5(lo);
  hi = ceil5(hi);
  if (hi === lo) hi = lo + 0.05;
  const top: Clipped[] = [];
  const bottom: Clipped[] = [];
  drawn.forEach((l, i) => {
    const vals = present(l.values);
    const end = vals[vals.length - 1];
    if (maxs[i] > hi) top.push({ symbol: l.symbol, coinId: l.coin_id, extreme: maxs[i], end });
    if (mins[i] < lo) bottom.push({ symbol: l.symbol, coinId: l.coin_id, extreme: mins[i], end });
  });
  return { lo, hi, top, bottom };
}

/** "+19.88%"; 0 reads "0.00%". */
export function fmtPct(v: number): string {
  const p = v * 100;
  const s = Math.abs(p).toFixed(2);
  if (s === "0.00") return "0.00%";
  return `${p > 0 ? "+" : "-"}${s}%`;
}

/** Axis label: whole percent with a sign ("+15%"). */
export function fmtAxisPct(v: number): string {
  const p = Math.round(v * 100);
  return p === 0 ? "0%" : `${p > 0 ? "+" : ""}${p}%`;
}

export function captionFor(mode: string, tf: string): string {
  const gap = "A gap breaks the line; it is never filled.";
  if (mode === "btc") {
    return `Each point: (1 + coin return) ÷ (1 + BTC return) − 1, both in US dollars from the open of the anchor bar to the close of each ${tf} bar. ${gap}`;
  }
  return `Each point: close of a ${tf} bar in US dollars ÷ open of the anchor bar − 1. ${gap}`;
}

/** "Drawn N · hidden by you N · hidden by narrative filter N · unavailable N (reasons) = total". */
export function countsLine(r: ScreenResponse, hidden: ReadonlySet<string>): string {
  const byYou = r.lines.filter((l) => isDrawn(l) && hidden.has(lineKey(l))).length;
  const reasons = Object.entries(r.unavailable_by_state)
    .filter(([, n]) => (n ?? 0) > 0)
    .map(([s, n]) => `${VALUE_STATE_PHRASE[s as ValueState]} ${n}`)
    .join(", ");
  const c = r.coverage;
  return (
    `Drawn ${c.shown - byYou} · hidden by you ${byYou} · hidden by narrative filter ${c.hidden} · ` +
    `unavailable ${c.unavailable}${reasons ? ` (${reasons})` : ""} = ${c.total}`
  );
}

/** "2026-11-01T00:00:00Z" -> "2026-11-01 00:00 UTC". */
export function fmtUtc(iso: string): string {
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)} UTC`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** UTC tick label as in the mockup: "Nov 01"; with the time ("Nov 01 06:00") for spans up to two days. */
export function utcTick(ms: number, spanMs: number): string {
  const d = new Date(ms);
  const day = `${MONTHS[d.getUTCMonth()]} ${String(d.getUTCDate()).padStart(2, "0")}`;
  return spanMs <= 2 * 86_400_000 ? `${day} ${d.toISOString().slice(11, 16)}` : day;
}

/** Plain column sort on server numbers; rows without a value stay last in both directions. Copies the input. */
export function sortByValue<T>(rows: readonly T[], value: (r: T) => number | null | undefined,
  dir: "asc" | "desc"): T[] {
  const has = rows.filter((r) => typeof value(r) === "number");
  const none = rows.filter((r) => typeof value(r) !== "number");
  const sign = dir === "asc" ? 1 : -1;
  return [...has.sort((a, b) => sign * ((value(a) as number) - (value(b) as number))), ...none];
}

/** The line state that a source's announced state implies (stale source -> stale line, unavailable -> source-unavailable). */
const ANNOUNCED: Partial<Record<string, ValueState>> = { ok: "ok", stale: "stale", unavailable: "source-unavailable" };

/**
 * The state note a cell or label shows (Phase 02 rule, accepted by the owner for the collection block): a state is
 * announced once with its source in the Screen header, and a line repeats it only when it differs from that.
 * Returns the phrase to show, or null.
 */
export function stateNote(l: ScreenLine, r: ScreenResponse): string | null {
  if (l.state === "ok") return null;
  const src = r.sources.find((x) => x.source_id === l.source_id);
  if (src && ANNOUNCED[src.state] === l.state) return null;
  return VALUE_STATE_PHRASE[l.state];
}

/**
 * Per source of the drawn lines, in the response's source order: its state, "since <time>" when it is unavailable,
 * and its own newest bar ("Binance spot: unavailable since 2026-11-01 02:30 UTC · newest bar ...; Bybit spot: ok").
 */
export function sourceStates(r: ScreenResponse): string {
  const drawn = r.lines.filter(isDrawn);
  return r.sources.filter((x) => drawn.some((l) => l.source_id === x.source_id)).map((x) => {
    const newest = drawn.filter((l) => l.source_id === x.source_id).map((l) => l.observed_at)
      .filter((t): t is string => !!t).sort().at(-1);
    const since = x.state === "unavailable" && x.unavailable_since ? ` since ${fmtUtc(x.unavailable_since)}` : "";
    return `${x.label}: ${SOURCE_STATE_PHRASE[x.state]}${since}${newest ? ` · newest bar ${fmtUtc(newest)}` : ""}`;
  }).join("; ");
}

/** A line's own "since <time>" when it differs from the time its source announces (AC-20: last good data dated). */
export function sinceNote(l: ScreenLine, r: ScreenResponse): string | null {
  if (!l.unavailable_since) return null;
  const src = r.sources.find((x) => x.source_id === l.source_id);
  return src?.unavailable_since === l.unavailable_since ? null : `since ${fmtUtc(l.unavailable_since)}`;
}
