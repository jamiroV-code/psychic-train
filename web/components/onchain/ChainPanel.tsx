"use client";

import { memo, useEffect, useMemo, useRef, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { loadIslands, type OnchainPanelHandle, type OnchainPanelProps, type PanelSyncStore } from "@/lib/island-loader";
import { MARKER } from "@/lib/chart-palette";
import { RedistributionBadge } from "@/components/narrative/RedistributionBadge";
import { CrossCheckNote } from "@/components/onchain/CrossCheckNote";
import { FloorRampStateLabel } from "@/components/onchain/FloorRampStateLabel";
import { LimitedHistoryFlag } from "@/components/onchain/LimitedHistoryFlag";
import { lineBreakIndices } from "@/lib/regime-line-segments";
import { INK, formatCount, staleDays, type PanelModel } from "@/lib/onchain-view-model";
import type { ChainGrowth } from "@/lib/types/onchain";
import styles from "@/components/onchain/OnchainDashboard.module.css";

export interface ChainPanelProps {
  chain: ChainGrowth;
  model: PanelModel;
  gridDates: string[];
  gridTimes: number[];
  generatedUtc: string;
  sync: PanelSyncStore | null;
  /** Shared hover index from the sync group; null = show the latest point. */
  hoverIndex: number | null;
  height?: number;
  showRaw?: boolean;
  logScale?: boolean;
  onToggleRaw?: () => void;
  onChangeScale?: (scale: "linear" | "log") => void;
}

function lastIndexWithValue(model: PanelModel): number | null {
  for (let i = model.value.length - 1; i >= 0; i--) {
    if (model.value[i] !== null || model.preLaunchValue[i] !== null) return i;
  }
  return null;
}

/**
 * One chain's Quant Workbench card: trend-first EMA7 + EMA28, optional Raw,
 * Linear | Log scale toggle, server-computed spike-aware bounds & ceiling
 * markers, synced crosshair, and strictly 4 permanent CSS subgrid row wrappers.
 */
function ChainPanelImpl({
  chain,
  model,
  gridDates,
  generatedUtc,
  sync,
  hoverIndex,
  height = 220,
  showRaw: controlledShowRaw,
  logScale: controlledLogScale,
  onToggleRaw,
  onChangeScale,
}: ChainPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const handleRef = useRef<OnchainPanelHandle | null>(null);
  const [localShowRaw, setLocalShowRaw] = useState(false);
  const [localLogScale, setLocalLogScale] = useState(false);

  const showRaw = controlledShowRaw ?? localShowRaw;
  const logScale = controlledLogScale ?? localLogScale;

  const series = chain.series;
  const gapDates = useMemo(
    () => lineBreakIndices(model.value, model.gapBefore).map((i) => gridDates[i]),
    [model, gridDates],
  );

  const panelProps = useMemo<OnchainPanelProps | null>(
    () =>
      sync
        ? {
            store: sync,
            chainId: chain.id,
            gridDates,
            value: model.value,
            preLaunchValue: model.hasPreLaunch ? model.preLaunchValue : model.preLaunchValue.map(() => null),
            ema7: model.ema7,
            ema28: model.ema28,
            gapBefore: model.gapBefore,
            markers: model.markers.map((m) => ({ date: m.date, kind: m.kind })),
            showRaw,
            logScale,
            yCap: model.yCap,
            spikeDates: model.spikeDates,
            color: model.color,
            rawColor: model.color,
            preLaunchColor: INK.preLaunch,
            preLaunchFill: INK.preLaunchFill,
            floorColor: MARKER.floor,
            rampColor: MARKER.ramp,
            height,
            label: `${chain.label} — EMA7, EMA28 and daily values`,
          }
        : null,
    [sync, chain.id, chain.label, gridDates, model, showRaw, logScale, height],
  );

  const latestPropsRef = useRef<OnchainPanelProps | null>(panelProps);
  latestPropsRef.current = panelProps;

  useEffect(() => {
    const container = containerRef.current;
    if (!container || !sync) return;

    let disposed = false;
    let dispose: (() => void) | undefined;

    loadIslands()
      .then((api) => {
        if (disposed) return;
        const propsNow = latestPropsRef.current;
        if (!propsNow) return;
        const unregister = sync.registerElement(chain.id, container);
        const unmountPanel = api.mountOnchainPanel(container, propsNow);
        handleRef.current = unmountPanel;
        dispose = () => {
          handleRef.current = null;
          unmountPanel();
          unregister();
        };
      })
      .catch(() => {
        // The readout, badges and cross-check note carry every number.
      });

    return () => {
      disposed = true;
      dispose?.();
    };
  }, [chain.id, gridDates, sync]);

  useEffect(() => {
    if (panelProps) {
      handleRef.current?.update?.(panelProps);
    }
  }, [panelProps]);

  const readoutIndex = hoverIndex ?? lastIndexWithValue(model);
  const readoutRaw = readoutIndex === null ? null : model.value[readoutIndex] ?? model.preLaunchValue[readoutIndex];
  const isPreLaunch = readoutIndex !== null && model.preLaunchValue[readoutIndex] !== null;
  const days = chain.status === "stale" ? staleDays(series?.last_as_of_utc ?? null, generatedUtc) : null;

  return (
    <section
      data-testid={`onchain-panel-${chain.id}`}
      className={styles.chainCard}
      data-show-raw={showRaw ? "true" : "false"}
      data-scale={logScale ? "log" : "linear"}
      style={{ borderTopColor: model.color }}
    >
      {/* 1. Header row */}
      <div className={styles.cardHeader}>
        <div className={styles.cardTitleGroup}>
          <h3 className={styles.cardTitle}>{chain.label}</h3>
          <ChartStatus
            health={
              chain.chart_health ?? {
                state: chain.status === "ok" ? "current" : chain.status === "stale" ? "warning" : "unavailable",
                reasons: chain.unavailable_reason ? [chain.unavailable_reason] : [],
              }
            }
            source={series?.source ?? null}
            asOf={series?.last_as_of_utc ?? null}
            reason={chain.unavailable_reason}
            serverTime={generatedUtc}
            testId={`onchain-panel-${chain.id}-chart-status`}
          />
          {chain.floor_ramp && <FloorRampStateLabel chainId={chain.id} state={chain.floor_ramp.state} />}
        </div>

        <div className={styles.cardControls}>
          <div role="group" aria-label={`${chain.label} scale`}>
            <button
              type="button"
              data-testid={`onchain-panel-${chain.id}-scale-linear`}
              aria-pressed={!logScale}
              onClick={() => (onChangeScale ? onChangeScale("linear") : setLocalLogScale(false))}
            >
              Linear
            </button>
            <button
              type="button"
              data-testid={`onchain-panel-${chain.id}-scale-log`}
              aria-pressed={logScale}
              onClick={() => (onChangeScale ? onChangeScale("log") : setLocalLogScale(true))}
            >
              Log
            </button>
          </div>
          <button
            type="button"
            data-testid={`onchain-panel-${chain.id}-raw-toggle`}
            aria-pressed={showRaw}
            className={styles.compactToggle}
            onClick={() => (onToggleRaw ? onToggleRaw() : setLocalShowRaw((v) => !v))}
          >
            Raw
          </button>
        </div>
      </div>

      {/* 2. Notices & compact layer legend row (always present for CSS subgrid) */}
      <div className={styles.cardNotices}>
        {(chain.status === "stale" || (series && !series.redistributable)) && (
          <div className={styles.noticeRow}>
            {chain.status === "stale" && (
              <span data-testid={`onchain-panel-${chain.id}-stale`} className={styles.staleBadge}>
                ⚠ Stale — last updated {days === null ? "an unknown number of" : days} day{days === 1 ? "" : "s"} ago
              </span>
            )}
            {series && (
              <RedistributionBadge
                redistributable={series.redistributable}
                testId={`onchain-panel-${chain.id}-redistribution`}
              />
            )}
          </div>
        )}
        <LimitedHistoryFlag chain={chain} />
        <div className="plot-legend">
          <span>
            <span className="legend-glyph" style={{ color: model.color }}>
              ―
            </span>{" "}
            EMA28
          </span>
          <span>
            <span className="legend-glyph" style={{ color: model.color, opacity: 0.65 }}>
              ―
            </span>{" "}
            EMA7
          </span>
          {showRaw && (
            <span>
              <span className="legend-glyph" style={{ color: model.color, opacity: 0.4 }}>
                ―
              </span>{" "}
              daily raw
            </span>
          )}
          {model.hasPreLaunch && chain.launch_date && (
            <span data-testid={`onchain-panel-${chain.id}-prelaunch`}>
              <span className="legend-glyph" style={{ color: INK.preLaunch }}>
                ▇
              </span>{" "}
              before launch ({chain.launch_date}), not used in analytics
            </span>
          )}
          {model.markers.length > 0 && (
            <span>
              <span className="legend-glyph" style={{ color: MARKER.floor }}>
                ●
              </span>{" "}
              floor{" "}
              <span className="legend-glyph" style={{ color: MARKER.ramp }}>
                ○
              </span>{" "}
              ramp
            </span>
          )}
        </div>
      </div>

      {/* 3. Plot row */}
      <div className={styles.cardPlot}>
        <div
          ref={containerRef}
          data-testid={`onchain-chart-${chain.id}`}
          data-show-raw={showRaw ? "true" : "false"}
          data-scale={logScale ? "log" : "linear"}
          data-gap-count={gapDates.length}
          data-gap-dates={gapDates.join(",")}
          data-marker-count={model.markers.length}
        />
      </div>

      {/* 4. Footer row */}
      <div className={styles.cardFooter}>
        <div className={styles.readoutRow}>
          <div data-testid={`onchain-panel-${chain.id}-readout`}>
            {readoutIndex === null ? (
              "No data"
            ) : (
              <>
                <strong style={{ color: INK.primary }}>{formatCount(readoutRaw ?? null)}</strong> on{" "}
                {gridDates[readoutIndex]}
                {isPreLaunch
                  ? " (before launch)"
                  : ` · EMA7 ${formatCount(model.ema7[readoutIndex])} · EMA28 ${formatCount(model.ema28[readoutIndex])}`}
              </>
            )}
          </div>
          {model.peakValue !== null && model.peakDate !== null && (
            <span data-testid={`onchain-panel-${chain.id}-peak`} className={styles.peakChip}>
              Peak {formatCount(model.peakValue)} on {model.peakDate}
              {model.yCap !== null ? ` · Capped at ${formatCount(model.yCap)}` : ""}
            </span>
          )}
        </div>
        <CrossCheckNote chainId={chain.id} check={chain.cross_check} />
      </div>
    </section>
  );
}

export const ChainPanel = memo(ChainPanelImpl);
