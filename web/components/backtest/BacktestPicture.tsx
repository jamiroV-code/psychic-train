"use client";

import { useMemo } from "react";
import { EpochSyncProvider } from "@/components/quant/EpochSyncProvider";
import { SyncedStack } from "@/components/quant/SyncedStack";
import { buildBacktestStackModel, isMadeUpPrices } from "@/lib/backtest-chart";
import { formatUsd, SEALED_MESSAGE } from "@/lib/backtest-text";
import type { TrialDetailResponse } from "@/lib/types/backtest";
import type { ChartHealth } from "@/lib/types/screener";
import styles from "./Backtest.module.css";

export interface BacktestPictureProps {
  trial: TrialDetailResponse;
  fallbackHealth?: ChartHealth;
  /** Optional test seam passed through to Step 3 `SyncedStack`. */
  loadCharts?: () => Promise<typeof import("lightweight-charts")>;
}

function LockIcon() {
  return (
    <svg
      className={styles.lockIcon}
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <rect x="4" y="11" width="16" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 8 0v4" />
    </svg>
  );
}

/**
 * Step 3 synchronized two-pane picture for one unsealed backtest trial:
 * cumulative daily net dollars (candidate and slow mix) on top, fall from the top below.
 * When `trial.sealed` is true, renders only the lock and sealed sentence with zero numbers.
 */
export function BacktestPicture({ trial, fallbackHealth, loadCharts }: BacktestPictureProps) {
  const model = useMemo(
    () => (trial.sealed ? null : buildBacktestStackModel(trial, fallbackHealth)),
    [trial, fallbackHealth],
  );

  if (trial.sealed) {
    return (
      <div className={styles.sealedBox} data-testid="backtest-picture-sealed">
        <LockIcon />
        <p className={styles.note}>{SEALED_MESSAGE}</p>
      </div>
    );
  }

  const madeUp = isMadeUpPrices(trial);

  if (!model) {
    return (
      <p className={styles.note} data-testid="backtest-picture-unavailable">
        No daily dollar series is stored for this try yet.
      </p>
    );
  }

  const { candidate, slowMix } = model;
  const periodLabel = `${candidate.firstDay} to ${candidate.lastDay} (${candidate.daily.length} days)`;

  return (
    <div data-testid="backtest-picture">
      {madeUp && (
        <div className={styles.madeUpBanner} role="alert" data-testid="backtest-made-up-banner">
          Made-up prices — these results come from synthetic test data, not real market prices.
        </div>
      )}

      <div className={styles.pictureHead}>
        <p className={styles.note}>
          Cumulative daily net result (USD) and fall from top (USD), {periodLabel}, starting account{" "}
          {formatUsd(candidate.start)}.
        </p>
        <span className={styles.hypotheticalBadge} data-testid="backtest-hypothetical-label">
          hypothetical — past replay net of costs, not live trading
        </span>
      </div>

      <div className={styles.summaryStrip} data-testid="backtest-picture-summary">
        <span>
          <strong>{trial.name} net of costs:</strong> {formatUsd(candidate.totalNetUsd, true)} ({periodLabel})
        </span>
        {slowMix && (
          <span>
            <strong>Slow mix (holding the same coins):</strong> {formatUsd(slowMix.totalNetUsd, true)} (
            {periodLabel})
          </span>
        )}
        <span>
          <strong>Deepest fall from top:</strong> {formatUsd(candidate.deepestFallUsd)}
          {candidate.deepestFallPct !== null ? ` (${candidate.deepestFallPct.toFixed(1)}% of peak)` : ""} (
          {periodLabel})
        </span>
      </div>

      <div className={styles.chartWrap} data-testid="backtest-chart-wrap">
        <EpochSyncProvider>
          <SyncedStack
            panes={model.panes}
            fromMs={model.fromMs}
            toMs={model.toMs}
            scope="research"
            height={420}
            queryFetcher={model.queryFetcher}
            loadCharts={loadCharts}
          />
        </EpochSyncProvider>
      </div>

      <div className={styles.attribution}>
        <span>
          Charts powered by{" "}
          <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer">
            TradingView Lightweight Charts
          </a>
        </span>
        <a href="/licenses/lightweight-charts-LICENSE.txt" target="_blank" rel="noreferrer">
          Apache-2.0 License
        </a>
        <a href="/licenses/lightweight-charts-NOTICE.txt" target="_blank" rel="noreferrer">
          NOTICE
        </a>
      </div>
    </div>
  );
}
