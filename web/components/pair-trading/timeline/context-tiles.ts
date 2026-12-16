// Calendar tiles of the context layers (frozen 7.2, PLAN D2-3): 1h tiles are ISO weeks (Monday 00:00 UTC), 4h tiles
// calendar months, 1d tiles calendar quarters. Every tile reads its own lookback on the server, so tiles agree where
// they meet. Calendar arithmetic only; the tile's values come from `/timeline/context`.
import type { Tile } from "@/components/pair-trading/timeline/useTileLoader";
import type { Win } from "@/components/pair-trading/timeline/layout";
import type { ValueState } from "@/lib/types/pair-trading/common";
import type { TimelineTier } from "@/lib/types/pair-trading/timeline";
import type { ContextCode, ContextKey, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";

const DAY_MS = 86_400_000;
const pad = (n: number) => String(n).padStart(2, "0");

/** ISO week of an instant: [year, week] of the week holding its UTC day (the year of that week's Thursday). */
export function isoWeek(ms: number): [number, number] {
  const day = Math.floor(ms / DAY_MS);
  const dow = (new Date(day * DAY_MS).getUTCDay() + 6) % 7;          // Monday = 0
  const thursday = new Date((day - dow + 3) * DAY_MS);
  const year = thursday.getUTCFullYear();
  const jan4 = Date.UTC(year, 0, 4);
  const week1 = jan4 - ((new Date(jan4).getUTCDay() + 6) % 7) * DAY_MS;
  return [year, Math.floor((thursday.getTime() - week1) / (7 * DAY_MS)) + 1];
}

/** The tile holding `ms` at `tier`: its id and [from, to). */
export function tileAt(ms: number, tier: TimelineTier): { id: string; from: number; to: number } {
  const d = new Date(ms);
  if (tier === "1h") {
    const day = Math.floor(ms / DAY_MS);
    const from = (day - ((new Date(day * DAY_MS).getUTCDay() + 6) % 7)) * DAY_MS;
    const [y, w] = isoWeek(ms);
    return { id: `${y}-W${pad(w)}`, from, to: from + 7 * DAY_MS };
  }
  if (tier === "4h") {
    const y = d.getUTCFullYear(), m = d.getUTCMonth();
    return { id: `${y}-${pad(m + 1)}`, from: Date.UTC(y, m, 1), to: Date.UTC(y, m + 1, 1) };
  }
  const y = d.getUTCFullYear(), q = Math.floor(d.getUTCMonth() / 3);
  return { id: `${y}-Q${q + 1}`, from: Date.UTC(y, 3 * q, 1), to: Date.UTC(y, 3 * q + 3, 1) };
}

/** The calendar tiles covering [from, to] ∩ range at `tier`, in time order. */
export function contextTiles(from: number, to: number, range: Win, tier: TimelineTier): Tile[] {
  const a = Math.max(from, range.from);
  const b = Math.min(to, range.to);
  const out: Tile[] = [];
  if (b < a) return out;
  let t = tileAt(a, tier);
  for (let index = 0; t.from <= b; index++) {
    out.push({ tier: t.to - t.from, index, id: t.id, from: t.from, to: t.to });
    if (t.to > b) break;
    t = tileAt(t.to, tier);
  }
  return out;
}

// --- merging loaded tiles into one series per channel ------------------------------------------------------------

/** One line over the loaded tiles: times (bar closes, ms) with values (null in a gap) and the gap runs. */
export interface MergedLine {
  key: string;
  label: string;
  t: number[];
  v: (number | null)[];
  gaps: { from: number; to: number; code: ContextCode; phrase: string }[];
  state: ValueState;
  reason: string | null;
  note: string | null;
  prov: string | null;
}

/** One channel over the loaded tiles; `extra` holds the per-point columns (β, bar counts, coin counts) of line 0. */
export interface MergedChannel {
  key: ContextKey;
  unit: string;
  scale: "linear" | "log";
  reference: number | null;
  window: string | null;
  lines: MergedLine[];
  extra: Record<string, (number | string | null)[]>;
  scalars: Record<string, number | string | null>;
}

/** The loaded tiles' channels, each concatenated in time order (tiles never overlap at one tier). */
export function mergeTiles(tiles: readonly ContextSeriesResponse[]): Map<ContextKey, MergedChannel> {
  const out = new Map<ContextKey, MergedChannel>();
  const sorted = [...tiles].sort((a, b) => Date.parse(a.tile_start) - Date.parse(b.tile_start));
  for (const tile of sorted) {
    for (const ch of tile.channels) {
      let m = out.get(ch.key);
      if (!m) {
        m = { key: ch.key, unit: ch.unit, scale: ch.scale, reference: ch.reference, window: ch.window, extra: {}, scalars: {},
              lines: ch.lines.map((l) => ({ key: l.key, label: l.label, t: [], v: [], gaps: [], state: l.state,
                                           reason: l.reason, note: l.label_note, prov: l.prov })) };
        out.set(ch.key, m);
      }
      ch.lines.forEach((l, i) => {
        const ml = m!.lines[i];
        if (!ml) return;
        for (let k = 0; k < l.times.length; k++) {
          ml.t.push(Date.parse(l.times[k]));
          ml.v.push(l.values[k]);
        }
        for (const g of l.gaps) ml.gaps.push({ from: Date.parse(g.start), to: Date.parse(g.end), code: g.reason_code, phrase: g.phrase });
        if (l.state !== "ok") ml.state = l.state;
        ml.reason = ml.reason ?? l.reason;
        ml.prov = ml.prov ?? l.prov;
      });
      for (const [k, v] of Object.entries(ch.extra)) {
        if (Array.isArray(v)) (m.extra[k] ??= []).push(...(v as (number | string | null)[]));
        else if (v === null || typeof v !== "object") m.scalars[k] = v;   // `z_hist` is read from its tile (UI-32)
      }
    }
  }
  return out;
}

/** Index of the last time at or before `t` in an ascending list; -1 when there is none. */
export function lastAt(times: readonly number[], t: number): number {
  let lo = 0;
  let hi = times.length - 1;
  let k = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (times[mid] <= t) {
      k = mid;
      lo = mid + 1;
    } else hi = mid - 1;
  }
  return k;
}

/** A line at the last bar closed at or before `t` (frozen 4.1, 3.10): its value as printed, or its gap phrase. */
export function valueAt(l: MergedLine, t: number, unit: string): { close: number; text: string } | null {
  const k = lastAt(l.t, t);
  if (k < 0) return null;
  const v = l.v[k];
  if (v !== null) return { close: l.t[k], text: fmtValue(v, unit) };
  const g = l.gaps.find((x) => x.from < l.t[k] && l.t[k] <= x.to);
  return { close: l.t[k], text: g ? g.phrase : "no value" };
}

/** Numbers as the axis, readout and table print them: plain, no unit words, no sign colour. */
export function fmtValue(v: number, unit: string): string {
  const a = Math.abs(v);
  const digits = unit.startsWith("index") ? 2 : a >= 100 ? 1 : a >= 10 ? 2 : 3;
  return v.toFixed(digits);
}
