"use client";

// A cross-section dot strip (UI spec 7.4, 8.2, 11; PT-UI-2b2 D-P2b2-8): one dot per coin with a served value, placed
// on the `RangeTrack` scale of the served distribution (min to max line, q25 to q75 box, median tick behind), the
// legs' dots in their inks and edges, `n` printed and the coins without a value counted. No threshold line, no colour
// by value. Keyboard and screen readers get one focusable image with a text alternative and a "Values" list.
import { legStroke } from "@/components/pair-trading/shared/LegEdge";
import { PT_INK } from "@/lib/pair-trading/chart-ink";
import { NO_COIN, trackDist } from "@/lib/pair-trading/screen-columns";
import type { Distribution } from "@/lib/types/pair-trading/screen";

const W = 220;
const H = 22;
const PAD = 5;

export interface DotStripProps {
  /** Served per-coin values, in the order of `coinIds` (null: no value for that coin). */
  values: readonly (number | null)[];
  coinIds: readonly string[];
  dist: Distribution | undefined;
  /** coin id -> symbol, for the text alternative and the values list. */
  symbols: ReadonlyMap<string, string>;
  legs: { long: string | null; short: string | null };
  format: (x: number) => string;
  label: string;
  testId: string;
}

export function DotStrip({ values, coinIds, dist, symbols, legs, format, label, testId }: DotStripProps) {
  const track = trackDist(dist);
  const missing = values.filter((v) => v === null).length;
  const name = (id: string) => symbols.get(id) ?? id;
  if (!track) {
    return (
      <span className="pt-dot-strip pt-dot-strip--missing pt-muted" data-testid={testId}>
        {dist === undefined ? "not loaded" : NO_COIN} · {missing} without a value
      </span>
    );
  }
  const span = track.max - track.min;
  const x = (v: number) => PAD + (span > 0 ? ((v - track.min) / span) * (W - 2 * PAD) : (W - 2 * PAD) / 2);
  const mid = H / 2;
  const legOf = (id: string) => (id === legs.long ? "long" : id === legs.short ? "short" : null);
  const dots = coinIds.map((id, i) => ({ id, v: values[i], leg: legOf(id) }))
    .filter((d): d is { id: string; v: number; leg: "long" | "short" | null } => d.v !== null);
  const legText = dots.filter((d) => d.leg).map((d) => `${d.leg} ${name(d.id)} ${format(d.v)}`).join("; ");
  const alt = `${label}: ${track.n} coins, lowest ${format(track.min)}, median ${format(track.median)}, `
    + `highest ${format(track.max)}${legText ? `; ${legText}` : ""}; ${missing} without a value`;
  return (
    <span className="pt-dot-strip" data-testid={testId}>
      <svg width={W} height={H} role="img" tabIndex={0} aria-label={alt} className="pt-dot-strip__plot">
        <line x1={x(track.min)} x2={x(track.max)} y1={mid} y2={mid} className="pt-range-track__line" />
        <rect x={x(track.q25)} width={Math.max(1, x(track.q75) - x(track.q25))} y={mid - 4} height={8}
              className="pt-range-track__box" />
        <line x1={x(track.median)} x2={x(track.median)} y1={mid - 6} y2={mid + 6} className="pt-range-track__median" />
        {dots.filter((d) => !d.leg).map((d) => (
          <circle key={d.id} cx={x(d.v)} cy={mid} r={2.5} className="pt-dot-strip__dot" data-testid={`${testId}-dot-${d.id}`} />
        ))}
        {dots.filter((d) => d.leg).map((d) => (
          <circle key={d.id} cx={x(d.v)} cy={mid} r={4} data-leg={d.leg!} data-testid={`${testId}-dot-${d.id}`}
                  style={{ fill: PT_INK[d.leg!], ...legStroke(d.leg!) }} />
        ))}
      </svg>
      <span className="pt-range-n" data-testid={`${testId}-n`}>of {track.n} coins · {missing} without a value</span>
      <details className="pt-dot-strip__values">
        <summary>Values</summary>
        <ul>
          {coinIds.map((id, i) => (
            <li key={id}>{name(id)}: {values[i] === null ? "no value" : format(values[i]!)}</li>
          ))}
        </ul>
      </details>
    </span>
  );
}
