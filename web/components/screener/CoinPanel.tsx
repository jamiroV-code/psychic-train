import { memo } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { MiniChart } from "@/components/chart/MiniChart";
import { DailyDataGapNotice } from "@/components/screener/DailyDataGapNotice";
import { DeadDataNotice } from "@/components/screener/DeadDataNotice";
import { useVariant } from "@/components/screener/VariantProvider";
import { formatDateTimeZone } from "@/lib/brussels-time";
import { dateOnlyChipTitle } from "@/lib/equities-freshness";
import type { ChartRange } from "@/lib/island-loader";
import { formatUnavailableReason } from "@/lib/format-unavailable-reason";
import { formatRsi, rsiTitle } from "@/lib/rsi-format";
import { type CoinPanel as CoinPanelData, type GainChip, type Timeframe } from "@/lib/types/screener";

export interface CoinPanelProps {
  panel: CoinPanelData;
  onOpenDrillDown?: (symbol: string) => void;
  // T34 / S2: the board's timeframe, so the chart's time axis is Brussels time for it.
  timeframe?: Timeframe;
  // T44: the board's shared zoom; every small chart shows the same range.
  range?: ChartRange | null;
  onRangeChange?: (range: ChartRange | null) => void;
  initialRange?: ChartRange | null;
  sharedDataExtent?: ChartRange | null;
  navigationExtent?: ChartRange | null;
  resetSignal?: number;
  onLocalZoomChange?: (zoomed: boolean) => void;
  onSelectTimeframe?: (timeframe: Timeframe) => void;
}

function formatPercent(value: number | null): string {
  if (value === null) return "N/A"; // never a 0% standing in for missing data (AC-20)
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(1)}%`;
}

function chipTitle(tf: Timeframe, chip: GainChip | undefined, dateOnly: boolean): string | undefined {
  if (!chip) return "Interval data has not been established";
  if (chip.pct === null) return chip.reason ? formatUnavailableReason(chip.reason, "timeframe") : "Interval data is unavailable; support is not yet established";
  // Only established cash/reference date bars omit clock time.
  if (dateOnly) return dateOnlyChipTitle(tf, chip);
  // Current candle, open to latest (T34 / S2); the open in Brussels time (T42 / S11a).
  const open = chip.open_ts ? formatDateTimeZone(new Date(chip.open_ts)) : "?";
  return `${tf} candle from ${open}${chip.is_partial ? " (forming)" : ""}`;
}

// T43 / S11b: memoised, so a refresh that leaves this coin's data the same
// object (structural sharing in the board) re-renders nothing here.
export const CoinPanel = memo(function CoinPanel({
  panel,
  onOpenDrillDown,
  timeframe,
  range,
  onRangeChange,
  initialRange,
  sharedDataExtent,
  navigationExtent,
  resetSignal,
  onLocalZoomChange,
  onSelectTimeframe,
}: CoinPanelProps) {
  const variant = useVariant();
  const rsi = panel.rsi;
  return (
    <div data-testid={`coin-panel-${panel.symbol}`} className="coin-panel">
      <div className="coin-panel__header">
        <span className="coin-panel__symbol">{panel.symbol}</span>
        <ChartStatus chart={panel.chart} timeframe={timeframe} />
        {onOpenDrillDown && (
          // AC-7: on-demand only — never its own tile in the overview grid,
          // just an entry point from an already-rendered panel.
          <button
            type="button"
            className="coin-panel__drilldown"
            data-testid={`open-drilldown-${panel.symbol}`}
            aria-label={`Drill down ${panel.symbol}`}
            title={`Drill down ${panel.symbol}`}
            onClick={() => onOpenDrillDown(panel.symbol)}
          >
            <svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M9.5 2.5h4v4" />
              <path d="M13.5 2.5L8.75 7.25" />
              <path d="M6.5 13.5h-4v-4" />
              <path d="M2.5 13.5l4.75-4.75" />
            </svg>
          </button>
        )}
      </div>

      <DailyDataGapNotice gap={panel.daily_data_gap} />

      {panel.chart.available ? (
        <>
          <MiniChart
            price={panel.chart.price}
            sma={panel.chart.sma}
            timeframe={timeframe}
            range={range}
            onRangeChange={onRangeChange}
            initialRange={initialRange}
            sharedDataExtent={sharedDataExtent}
            navigationExtent={navigationExtent}
            resetSignal={resetSignal}
            onLocalZoomChange={onLocalZoomChange}
          />
        </>
      ) : (
        <DeadDataNotice
          testId="chart-unavailable"
          reason={panel.chart.reason}
          context="timeframe"
          className="coin-panel__unavailable"
        />
      )}
      {panel.chart.reason === "unsupported-timeframe" && onSelectTimeframe && (
        <div className="coin-panel__capabilities" aria-label="Available board intervals">
          {(panel.chart.source_info?.supported_timeframes ?? []).filter((tf) => tf === "1d" || tf === "1w").map((tf) => (
            <button type="button" key={tf} className="board-button" onClick={() => onSelectTimeframe(tf)}>
              Switch board to {tf}
            </button>
          ))}
        </div>
      )}

      {/* T41 / S5b: RSI 14 of the board timeframe. Always rendered, the same
          height for a number and for N/A, which carries its reason. */}
      <div data-testid={`rsi-readout-${panel.symbol}`} className="coin-panel__rsi-row">
        <span className="coin-panel__rsi-label">{timeframe ? `RSI 14 (${timeframe})` : "RSI 14"}</span>
        <span
          data-testid={`rsi-value-${panel.symbol}`}
          className="coin-panel__rsi-value"
          data-reason={rsi?.reason ?? undefined}
          title={rsi ? rsiTitle(rsi) : undefined}
        >
          {formatRsi(rsi?.value ?? null)}
        </span>
      </div>

      {/* Amendment 2 (AC-20): a compact 5-chip row under the chart. */}
      {/* T34 / S2: each chip is the timeframe's current candle, open to
          latest price, read from `gain_by_timeframe`; N/A carries its reason. */}
      <div data-testid="gain-readout-row" className="coin-panel__gain-row">
        {variant.timeframes.filter((tf) => panel.chart.source_info?.supported_timeframes == null || panel.chart.source_info.supported_timeframes.includes(tf)).map((tf) => {
          const chip = panel.gain_by_timeframe?.[tf];
          return (
            <span
              key={tf}
              data-testid={`gain-chip-${tf}`}
              className="coin-panel__gain-chip"
              aria-current={tf === timeframe ? "true" : undefined}
              data-reason={chip?.reason ?? undefined}
              title={chipTitle(tf, chip, ["cash-session", "reference-daily"].includes(panel.chart.source_info?.clock ?? "") && (tf === "1d" || tf === "1w"))}
            >
              <span className="coin-panel__gain-chip-label">{tf}</span>
              <span className="coin-panel__gain-chip-value">{formatPercent(chip?.pct ?? null)}</span>
            </span>
          );
        })}
      </div>
    </div>
  );
});
