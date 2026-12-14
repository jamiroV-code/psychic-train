// Range track (UI spec 6.4, 8.2; P1-5): where a value sits in its cross-section, as positions, not thresholds. A dot
// on a min-to-max line with a q25-to-q75 box and a median tick. Python sends `{min, q25, median, q75, max, n}` and the
// value; the web only places them (D-2). No band colour, no named zone. A missing value or distribution shows its
// closed-code phrase, never 0 and never a dot.

export interface Distribution {
  min: number;
  q25: number;
  median: number;
  q75: number;
  max: number;
  n: number;
}

export interface RangeTrackProps {
  /** The served distribution, or null with `missing` naming why. */
  dist: Distribution | null;
  /** The served value, or null with `missing` naming why. */
  value: number | null;
  /** The closed-code phrase shown where the value or the distribution is missing ("not enough history"). */
  missing: string;
  /** Formats a served number for the text and the label. */
  format: (x: number) => string;
  /** What the value is, for the accessible name ("z of ARB/OP"). */
  label: string;
  /** Served sentence, shown as given ("62 % of this pair's z values in the past 365 days were lower"). */
  shareBelow?: string | null;
  width?: number;
  testId?: string;
}

const H = 14;
const PAD = 4;

export function RangeTrack({ dist, value, missing, format, label, shareBelow = null, width = 120, testId }: RangeTrackProps) {
  if (!dist) {
    return <span className="pt-range-track pt-range-track--missing" data-testid={testId} data-missing="dist">{missing}</span>;
  }
  const span = dist.max - dist.min;
  const x = (v: number) => PAD + (span > 0 ? ((v - dist.min) / span) * (width - 2 * PAD) : (width - 2 * PAD) / 2);
  const mid = H / 2;
  const name = `${label}: ${value === null ? missing : format(value)}; across ${dist.n}: lowest ${format(dist.min)}, `
    + `quarter ${format(dist.q25)}, median ${format(dist.median)}, three quarters ${format(dist.q75)}, highest ${format(dist.max)}`;
  return (
    <span className="pt-range-track" data-testid={testId}>
      <svg width={width} height={H} role="img" aria-label={name} className="pt-range-track__plot">
        <line x1={x(dist.min)} x2={x(dist.max)} y1={mid} y2={mid} className="pt-range-track__line" />
        <rect x={x(dist.q25)} width={Math.max(1, x(dist.q75) - x(dist.q25))} y={mid - 4} height={8}
              className="pt-range-track__box" data-testid={testId ? `${testId}-box` : undefined} />
        <line x1={x(dist.median)} x2={x(dist.median)} y1={mid - 5} y2={mid + 5} className="pt-range-track__median" />
        {value !== null && (
          <circle cx={x(Math.min(dist.max, Math.max(dist.min, value)))} cy={mid} r={3.5} className="pt-range-track__dot"
                  data-testid={testId ? `${testId}-dot` : undefined} />
        )}
      </svg>
      <span className="pt-range-track__value" data-testid={testId ? `${testId}-value` : undefined}>
        {value === null ? missing : format(value)}
      </span>
      {shareBelow && <span className="pt-meta pt-range-track__share">{shareBelow}</span>}
    </span>
  );
}
