"use client";

import { chainColor, comparisonValues, formatComparison, type ComparisonMode } from "@/lib/onchain-view-model";
import type { ComparisonSeries } from "@/lib/types/onchain";
import styles from "@/components/onchain/OnchainDashboard.module.css";

export interface ComparisonReadoutProps {
  series: readonly ComparisonSeries[];
  labels: Record<string, string>;
  gridDates: string[];
  mode: ComparisonMode;
  /** Hovered grid index from the plot; null shows the prompt instead. */
  hoverIndex: number | null;
}

/**
 * Every active chain's value on the hovered date as a structured `<dl>` grid.
 */
export function ComparisonReadout({ series, labels, gridDates, mode, hoverIndex }: ComparisonReadoutProps) {
  return (
    <div
      data-testid="onchain-comparison-readout"
      data-hovering={hoverIndex === null ? "false" : "true"}
      className={styles.readoutWrap}
    >
      {hoverIndex === null ? (
        <div className={styles.readoutPrompt}>Hover any chart to align values across networks on a single date.</div>
      ) : (
        <>
          <div className={styles.readoutDate}>{gridDates[hoverIndex]}</div>
          <dl className={styles.readoutGrid}>
            {series.map((s) => (
              <div key={s.chain_id} className={styles.readoutCell}>
                <dt>
                  <span aria-hidden="true" className="plot-legend legend-glyph" style={{ color: chainColor(s.chain_id) }}>
                    ―
                  </span>
                  <span>{labels[s.chain_id] ?? s.chain_id}</span>
                </dt>
                <dd>{formatComparison(comparisonValues(s, mode)[hoverIndex] ?? null, mode)}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </div>
  );
}
