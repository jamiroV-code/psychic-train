// Distribution strip (UI spec 7.7; UI-32): the pair's daily z over the trailing 365 days, as Python bins it (`z_hist`
// in `/timeline/context`). The counts are drawn as served, today's bin is outlined, n and the missing days are
// stated. No band, no threshold, no colour by value.
import type { ContextSeriesResponse, ZHist } from "@/lib/types/pair-trading/timeline-context";

export const STRIP_H = 64;

/** The served `z_hist`: from the tile that holds the newest close (the only one that carries it). */
export function servedZHist(tiles: readonly ContextSeriesResponse[]): ZHist | null {
  for (const t of tiles) {
    const z = t.channels.find((c) => c.key === "spread-standardized")?.extra.z_hist;
    if (z && typeof z === "object" && !Array.isArray(z)) return z;
  }
  return null;
}

/** A bin's label: its edges, with the open tails written as such. */
export function binLabel(h: Pick<ZHist, "edges">, i: number): string {
  if (i === 0) return `below ${h.edges[0]}`;
  if (i === h.edges.length) return `${h.edges.at(-1)} and above`;
  return `${h.edges[i - 1]} to ${h.edges[i]}`;
}

export function DistributionStrip({ h, width }: { h: ZHist | null; width: number }) {
  if (!h) {
    return <p className="pt-meta" data-testid="pt-dist-none">The z distribution comes with the newest tile; it is not loaded yet.</p>;
  }
  const bins = h.counts.length;
  const w = width / bins;
  const top = Math.max(1, ...h.counts);
  return (
    <figure className="pt-dist" data-testid="pt-dist">
      <figcaption className="pt-meta" data-testid="pt-dist-caption">
        z of this pair, daily, past {h.window_days} days: n = {h.n}, {h.missing} days without a value
        {h.today_bin === null ? "; today's z is missing" : `; today in ${binLabel(h, h.today_bin)}`}
      </figcaption>
      <svg width={width} height={STRIP_H} role="img" aria-label={`Histogram of ${h.n} daily z values in ${bins} bins`}>
        {h.counts.map((c, i) => {
          const bh = (c / top) * (STRIP_H - 4);
          return (
            <rect key={i} className={`pt-dist__bar${i === h.today_bin ? " pt-dist__bar--today" : ""}`}
                  data-testid={`pt-dist-bin-${i}`} data-count={c} x={i * w + 1} y={STRIP_H - 2 - bh}
                  width={Math.max(1, w - 2)} height={bh}>
              <title>{binLabel(h, i)}: {c}</title>
            </rect>
          );
        })}
      </svg>
    </figure>
  );
}
