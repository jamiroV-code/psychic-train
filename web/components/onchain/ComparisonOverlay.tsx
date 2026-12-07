"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import {
  loadIslands,
  type HoverSyncStore,
  type IslandApi,
  type OnchainOverlayHandle,
  type OnchainOverlayProps,
  type PanelSyncStore,
} from "@/lib/island-loader";
import { ComparisonReadout } from "@/components/onchain/ComparisonReadout";
import { filterCohortAndSelection } from "@/lib/onchain-chart-math";
import { overlayLines } from "@/lib/onchain-overlay-lines";
import {
  chainColor,
  comparisonValues,
  filterSeriesByCohort,
  formatComparison,
  latestValue,
  visibleRangeFrom,
  type CohortFilter,
  type ComparisonMode,
} from "@/lib/onchain-view-model";
import { visibleRangeAttribute } from "@/lib/regime-chart-sync";
import type { ChainGrowth, ComparisonSeries } from "@/lib/types/onchain";
import type { ChartHealth } from "@/lib/types/screener";
import styles from "@/components/onchain/OnchainDashboard.module.css";

/**
 * AC-13, frontend half: the overlay only accepts normalised series. Any raw
 * value field is typed `never`, so passing raw points fails `tsc`.
 */
export type NormalisedOnly = ComparisonSeries & {
  points?: never;
  value?: never;
  values?: never;
  raw?: never;
};

export interface ComparisonOverlayProps {
  series: readonly NormalisedOnly[];
  chains?: readonly ChainGrowth[];
  labels: Record<string, string>;
  /** Per-chain `gap_before` on the shared grid, so real holes are not bridged. */
  gapBefore: Record<string, boolean[]>;
  gridDates: string[];
  gridTimes: number[];
  startDate: string;
  logScaleDefault: boolean;
  normalizationMethod: string;
  alternativeMethod: string;
  statisticalMethod?: string;
  windowDays: number;
  height?: number;
  chartHealth?: ChartHealth | null;
  generatedUtc?: string | null;
  hoverSync?: HoverSyncStore | null;
  hoverIndex?: number | null;
}

const METHOD_COPY: Record<string, string> = {
  "index-100-at-start-ema28": "28-day EMA of each chain, indexed to 100 at the range start",
  "pct-above-180d-low-ema28": "28-day EMA of each chain, % above its own trailing 180-day low",
  "rolling-180d-z-ema28": "28-day EMA of each chain, rolling 180-day standard-deviation distance (requires 180+ days)",
};

const COHORT_OPTIONS: { key: CohortFilter; label: string }[] = [
  { key: "all", label: "All" },
  { key: "core", label: "Core" },
  { key: "late", label: "Late-start" },
];

/**
 * One normalised overlay, one y-axis (no dual axis). Supports Index = 100,
 * % above 180d low, and 180d Std-Dev (σ), cohort filtering, chain toggles/Solo,
 * hover spotlight, and right-rail labels.
 */
export function ComparisonOverlay({
  series,
  chains = [],
  labels,
  gapBefore,
  gridDates,
  gridTimes,
  startDate,
  logScaleDefault,
  normalizationMethod,
  alternativeMethod,
  statisticalMethod = "rolling-180d-z-ema28",
  windowDays,
  height = 320,
  chartHealth,
  generatedUtc,
  hoverSync = null,
  hoverIndex,
}: ComparisonOverlayProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<OnchainOverlayHandle | null>(null);
  const [mode, setMode] = useState<ComparisonMode>("index");
  const [logScale, setLogScale] = useState<boolean>(logScaleDefault);
  const [cohort, setCohort] = useState<CohortFilter>("all");
  const [hiddenIds, setHiddenIds] = useState<Set<string>>(() => new Set());
  const [soloId, setSoloId] = useState<string | null>(null);
  const [hoveredChainId, setHoveredChainId] = useState<string | null>(null);
  const [localHoverIndex, setLocalHoverIndex] = useState<number | null>(null);

  const effectiveLog = mode === "index" && logScale;
  const effectiveHoverIndex = hoverSync ? (hoverIndex ?? null) : localHoverIndex;
  const range = useMemo(() => visibleRangeFrom(gridDates, startDate), [gridDates, startDate]);

  const cohortSeries = useMemo(
    () => filterSeriesByCohort(series, chains, cohort),
    [series, chains, cohort],
  );

  const activeSeries = useMemo(
    () =>
      filterCohortAndSelection({
        series,
        chains,
        cohort,
        hiddenIds,
        soloId,
      }),
    [series, chains, cohort, hiddenIds, soloId],
  );

  const activeIds = useMemo(() => new Set(activeSeries.map((s) => s.chain_id)), [activeSeries]);
  const lines = useMemo(
    () => overlayLines(series, mode, gapBefore, labels, activeIds),
    [series, mode, gapBefore, labels, activeIds],
  );

  const [island, setIsland] = useState<IslandApi | null>(null);
  useEffect(() => {
    let cancelled = false;
    loadIslands()
      .then((api) => {
        if (!cancelled) setIsland(api);
      })
      .catch(() => {
        // The legend, readout and table view still carry every number.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const store: PanelSyncStore | null = useMemo(
    () =>
      island
        ? island.createPanelSync({
            gridDates,
            gridTimes,
            initialRange: range,
            hoverSync,
            onHover: hoverSync ? undefined : setLocalHoverIndex,
          })
        : null,
    [island, gridDates, gridTimes, range, hoverSync],
  );

  const method =
    mode === "index" ? normalizationMethod : mode === "pct" ? alternativeMethod : statisticalMethod;

  const formatFn = useCallback((v: number) => formatComparison(v, mode), [mode]);

  const overlayProps = useMemo<OnchainOverlayProps | null>(
    () =>
      store
        ? {
            store,
            gridDates,
            lines,
            logScale: effectiveLog,
            format: formatFn,
            height,
            label: `Normalised comparison — ${METHOD_COPY[method] ?? "every chain on one axis"}`,
            hoveredChainId,
            onHoverChain: setHoveredChainId,
          }
        : null,
    [store, gridDates, lines, effectiveLog, formatFn, height, method, hoveredChainId],
  );

  const latestPropsRef = useRef<OnchainOverlayProps | null>(overlayProps);
  latestPropsRef.current = overlayProps;

  useEffect(() => {
    const container = containerRef.current;
    const propsNow = latestPropsRef.current;
    if (!container || !island || !store || !propsNow) return;

    const unregister = store.registerElement("comparison", container);
    const handle = island.mountOnchainOverlay(container, propsNow);
    handleRef.current = handle;

    return () => {
      handleRef.current = null;
      handle();
      unregister();
    };
  }, [island, store, gridDates]);

  useEffect(() => {
    if (overlayProps) {
      handleRef.current?.update?.(overlayProps);
    }
  }, [overlayProps]);

  function onSelectCohort(next: CohortFilter) {
    setCohort(next);
    setSoloId(null);
  }

  function toggleChain(id: string) {
    setSoloId(null);
    setHiddenIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function toggleSolo(id: string) {
    setSoloId((prev) => (prev === id ? null : id));
  }

  return (
    <section
      data-testid="onchain-comparison"
      data-mode={mode}
      data-log-scale={effectiveLog ? "true" : "false"}
      className={styles.heroCard}
    >
      <div className={styles.heroHead}>
        <div className="chart-head__title-group">
          <h2>Normalised comparison</h2>
          <ChartStatus
            health={
              chartHealth ?? {
                state: series.length > 0 ? "current" : "unavailable",
                reasons: [],
              }
            }
            source="onchain-comparison"
            asOf={gridDates.at(-1) ?? null}
            serverTime={generatedUtc}
            testId="onchain-comparison-chart-status"
          />
        </div>
        <div className={styles.heroControls}>
          <div role="radiogroup" aria-label="Comparison mode">
            <button
              type="button"
              role="radio"
              aria-checked={mode === "index"}
              data-testid="onchain-comparison-mode-index"
              onClick={() => setMode("index")}
            >
              Index = 100 at range start
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={mode === "pct"}
              data-testid="onchain-comparison-mode-pct"
              onClick={() => setMode("pct")}
            >
              % above {windowDays}-day low
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={mode === "z"}
              data-testid="onchain-comparison-mode-z"
              onClick={() => setMode("z")}
            >
              180d Std-Dev (σ)
            </button>
          </div>
          <div role="radiogroup" aria-label="Chain cohort">
            {COHORT_OPTIONS.map((opt) => (
              <button
                key={opt.key}
                type="button"
                role="radio"
                aria-checked={cohort === opt.key}
                data-testid={`onchain-cohort-${opt.key}`}
                onClick={() => onSelectCohort(opt.key)}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <label className={styles.logToggleLabel}>
            <input
              type="checkbox"
              data-testid="onchain-comparison-log-toggle"
              checked={effectiveLog}
              disabled={mode !== "index"}
              onChange={(e) => setLogScale(e.target.checked)}
            />
            Log scale{mode !== "index" ? " (index view only)" : ""}
          </label>
        </div>
      </div>

      <p data-testid="onchain-comparison-method" className={styles.methodSubline}>
        {METHOD_COPY[method] ?? method}. Range start: {startDate}. Raw counts are never plotted on this chart.
      </p>

      <ul data-testid="onchain-comparison-legend" className={styles.legendBar}>
        {cohortSeries.map((s) => {
          const latest = latestValue(comparisonValues(s, mode));
          const isActive = activeIds.has(s.chain_id);
          return (
            <li key={s.chain_id} data-testid={`onchain-legend-${s.chain_id}`} className={styles.legendItem}>
              <button
                type="button"
                data-testid={`onchain-toggle-${s.chain_id}`}
                aria-pressed={isActive}
                className={styles.legendPill}
                onMouseEnter={() => setHoveredChainId(s.chain_id)}
                onMouseLeave={() => setHoveredChainId(null)}
                onFocus={() => setHoveredChainId(s.chain_id)}
                onBlur={() => setHoveredChainId(null)}
                onKeyDown={(e) => {
                  if (e.key === "Escape") setHoveredChainId(null);
                }}
                onClick={() => toggleChain(s.chain_id)}
              >
                <span aria-hidden="true" className="legend-glyph" style={{ color: chainColor(s.chain_id) }}>
                  ―
                </span>{" "}
                <span className="plot-legend__label">{labels[s.chain_id] ?? s.chain_id}</span>{" "}
                <span>{latest ? formatComparison(latest.value, mode) : "no data in range"}</span>
              </button>{" "}
              <button
                type="button"
                data-testid={`onchain-solo-${s.chain_id}`}
                aria-pressed={soloId === s.chain_id}
                className={styles.soloBtn}
                onClick={() => toggleSolo(s.chain_id)}
              >
                Solo
              </button>
              {s.rebased_late && (
                <span data-testid={`onchain-rebased-late-${s.chain_id}`} className={styles.lateTag}>
                  late start{s.rebase_date ? ` (${s.rebase_date})` : ""}
                </span>
              )}
            </li>
          );
        })}
      </ul>

      {/* Written here rather than only by the store, so the range is on the
          DOM from first paint instead of appearing once the island loads. The
          store rewrites it on zoom. */}
      <div
        ref={containerRef}
        data-testid="onchain-comparison-chart"
        data-visible-range={range ? visibleRangeAttribute(gridTimes, range) : undefined}
      />

      <ComparisonReadout
        series={activeSeries}
        labels={labels}
        gridDates={gridDates}
        mode={mode}
        hoverIndex={effectiveHoverIndex}
      />

      <details className={styles.compTableDetails}>
        <summary>Table view</summary>
        <div className={styles.compTableWrap}>
          <table data-testid="onchain-comparison-table" className={styles.compTable}>
            <thead>
              <tr>
                <th>Chain</th>
                <th>Rebased on</th>
                <th data-align="right">Latest index</th>
                <th data-align="right">Latest % above low</th>
                <th data-align="right">Latest 180d Std-Dev (σ)</th>
              </tr>
            </thead>
            <tbody>
              {series.map((s) => (
                <tr key={s.chain_id}>
                  <td>{labels[s.chain_id] ?? s.chain_id}</td>
                  <td>
                    {s.rebase_date ?? "—"}
                    {s.rebased_late ? " (late start)" : ""}
                  </td>
                  <td data-align="right">{formatComparison(latestValue(s.index_values)?.value ?? null, "index")}</td>
                  <td data-align="right">
                    {formatComparison(latestValue(s.pct_above_low_values)?.value ?? null, "pct")}
                  </td>
                  <td data-align="right">{formatComparison(latestValue(s.rolling_z_values)?.value ?? null, "z")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
