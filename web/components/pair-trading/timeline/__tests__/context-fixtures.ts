// A fake `/timeline/context` for the Slice 2 vitest: one tile per request with a value at every bar close of the tile
// (a smooth, deterministic function of the close), a two-bar gap where a tile holds 2026-12-02, the share's coin list
// note, and the spread's β and bar counts. Shapes follow ContextSeriesResponse exactly; no figure is checked against
// these values except as served.
import { BAR_MS } from "@/components/pair-trading/timeline/tiers";
import type { ContextChannel, ContextKey, ContextQuery, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";

export const GAP_CLOSES = [Date.UTC(2026, 11, 2, 0), Date.UTC(2026, 11, 2, 4)];
export const ANCHOR_ISO = "2026-12-01T00:00:00Z";

export function tileBounds(id: string): [number, number] {
  let m = /^(\d{4})-W(\d{2})$/.exec(id);
  if (m) {
    const y = Number(m[1]);
    const jan4 = Date.UTC(y, 0, 4);
    const week1 = jan4 - ((new Date(jan4).getUTCDay() + 6) % 7) * 86_400_000;
    const from = week1 + (Number(m[2]) - 1) * 7 * 86_400_000;
    return [from, from + 7 * 86_400_000];
  }
  m = /^(\d{4})-(\d{2})$/.exec(id);
  if (m) return [Date.UTC(Number(m[1]), Number(m[2]) - 1, 1), Date.UTC(Number(m[1]), Number(m[2]), 1)];
  m = /^(\d{4})-Q([1-4])$/.exec(id)!;
  const q = Number(m[2]) - 1;
  return [Date.UTC(Number(m[1]), 3 * q, 1), Date.UTC(Number(m[1]), 3 * q + 3, 1)];
}

const iso = (t: number) => new Date(t).toISOString().replace(".000Z", "Z");
export const valueOf = (t: number, k = 0) => 100 + 5 * Math.sin(t / 3e8 + k);

export function contextAnswer(q: ContextQuery, tile: string, newest = Date.UTC(2026, 11, 9, 12)): ContextSeriesResponse {
  const [from, to] = tileBounds(tile);
  const step = BAR_MS[q.tf];
  const cap = q.asof ? Math.floor(Date.parse(q.asof) / step) * step : newest;
  const times: number[] = [];
  for (let t = from + step; t <= to && t <= cap; t += step) times.push(t);
  const legs = Boolean(q.long && q.short);
  const channel = (key: ContextKey): ContextChannel => {
    const needsLegs = !["btc-vs-average", "share-above-average"].includes(key);
    const lineKeys = key === "leg-changes" || key === "volume-relative" ? ["long", "short"] : [key];
    const lines = lineKeys.map((lk, k) => {
      const values = times.map((t) => (!legs && needsLegs) || GAP_CLOSES.includes(t) ? null : valueOf(t, k));
      const gaps = !legs && needsLegs && times.length
        ? [{ start: iso(from), end: iso(times.at(-1)!), reason_code: "legs_not_chosen" as const, phrase: "choose both legs to see the pair numbers" }]
        : times.some((t) => GAP_CLOSES.includes(t))
          ? [{ start: iso(GAP_CLOSES[0] - step), end: iso(GAP_CLOSES.at(-1)!), reason_code: "context_not_collected" as const,
               phrase: "not collected 2026-12-01 20:00 UTC to 2026-12-02 04:00 UTC" }]
          : [];
      return { key: lk, label: lineKeys.length > 1 ? (k ? q.short ?? "short" : q.long ?? "long") : `${key} · ${q.c_l} d · ${q.tf} bars · simple returns`,
               times: times.map(iso), values, gaps, state: "ok" as const, reason: null, prov: "Binance PEPEUSDT",
               label_note: key === "share-above-average" ? "today's coin list" : null, sources: ["binance-spot"] };
    });
    const extra: ContextChannel["extra"] = key === "spread-standardized"
      ? { beta: times.map(() => 1), bars_used: times.map(() => 1440), bars_expected: 1440, window_days: 60, hedge: q.hedge, z_fit: q.z_fit }
      : key === "share-above-average" ? { above: times.map(() => 6), computable: times.map(() => 11), left_out: times.map(() => 1), label_note: "today's coin list" }
        : {};
    return { key, family: ["corr", "vol-ratio", "volume-relative", "hedge-ratio"].includes(key) ? "co-movement" : "context",
             unit: key === "pair-ratio" ? "index, anchor = 100" : "percent", axis: "primary", scale: "linear", reference: 100,
             window: key === "corr" ? `${q.c_l} d · ${q.tf} bars · simple returns` : null, lines, extra };
  };
  return {
    tf: q.tf, tile, tile_start: iso(from), tile_end: iso(to), asof: q.asof, newest_close: iso(cap),
    anchor_resolved: { instant: ANCHOR_ISO, kind: "month", requested: q.anchor ?? "month", rounded: false, tf: "1h", retained: true },
    channels: q.channels.map(channel), generated_at: "2026-12-09T12:00:00Z", sources: [],
    chart_health: { state: "current", reasons: [], source: "pair_trading_timeline_context", as_of: "2026-12-09T12:00:00Z" } as never,
  };
}
