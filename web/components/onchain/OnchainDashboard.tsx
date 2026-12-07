"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChainPanel } from "@/components/onchain/ChainPanel";
import { ComparisonOverlay } from "@/components/onchain/ComparisonOverlay";
import { MetricSelector } from "@/components/onchain/MetricSelector";
import { RangePicker } from "@/components/onchain/RangePicker";
import { SourceAttributionFooter } from "@/components/onchain/SourceAttributionFooter";
import { UnavailableChainCard } from "@/components/onchain/UnavailableChainCard";
import { useLiveData } from "@/components/screener/LiveProvider";
import { fetchOnchainGrowth } from "@/lib/api/onchain";
import { isoDateToUtcSeconds } from "@/lib/regime-chart-sync";
import { loadIslands, type HoverSyncStore, type IslandApi, type PanelSyncStore } from "@/lib/island-loader";
import {
  DEFAULT_RANGE,
  buildPanelModel,
  isLive,
  methodNote,
  rangeStart,
  staleDays,
  usesGrowthepie,
  visibleRangeFrom,
  type RangeKey,
} from "@/lib/onchain-view-model";
import type { OnchainGrowthResponse, OnchainMetric } from "@/lib/types/onchain";
import styles from "@/components/onchain/OnchainDashboard.module.css";

export interface OnchainDashboardProps {
  /** Injected for tests; defaults to the real API client. */
  fetchData?: (metric: OnchainMetric, start?: string) => Promise<OnchainGrowthResponse>;
}

/**
 * /onchain Quant Workbench body. One unified toolbar scopes metric, range, and
 * global panel layer defaults; shared hoverSync aligns crosshairs across every
 * chart while keeping Comparison and Per-Chain zoom scopes independent.
 */
export function OnchainDashboard({ fetchData = fetchOnchainGrowth }: OnchainDashboardProps) {
  const [metric, setMetric] = useState<OnchainMetric>("active_addresses");
  const [range, setRange] = useState<RangeKey>(DEFAULT_RANGE);
  const [data, setData] = useState<OnchainGrowthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const [globalShowRaw, setGlobalShowRaw] = useState(false);
  const [globalPanelScale, setGlobalPanelScale] = useState<"linear" | "log">("linear");
  const [rawOverrides, setRawOverrides] = useState<Record<string, boolean>>({});
  const [scaleOverrides, setScaleOverrides] = useState<Record<string, "linear" | "log">>({});

  const requestSeq = useRef(0);
  const rafRef = useRef<number | null>(null);
  const pendingHoverRef = useRef<number | null>(null);
  const { dataVersion } = useLiveData();
  const metricRef = useRef(metric);
  metricRef.current = metric;
  const rangeRef = useRef(range);
  rangeRef.current = range;
  const dataRef = useRef(data);
  dataRef.current = data;

  const scheduleHover = useCallback((idx: number | null) => {
    pendingHoverRef.current = idx;
    if (rafRef.current !== null) return;
    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = null;
      setHoverIndex(pendingHoverRef.current);
    });
  }, []);

  useEffect(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    pendingHoverRef.current = null;
    setHoverIndex(null);
  }, [data?.grid_dates]);

  useEffect(() => {
    return () => {
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, []);

  const load = useCallback(
    (m: OnchainMetric, start?: string) => {
      const seq = ++requestSeq.current;
      setLoading(true);
      setError(null);
      fetchData(m, start)
        .then((resp) => {
          if (seq !== requestSeq.current) return;
          setData(resp);
          setLoading(false);
        })
        .catch((err: unknown) => {
          if (seq !== requestSeq.current) return;
          setError(err instanceof Error ? err.message : String(err));
          setLoading(false);
        });
    },
    [fetchData],
  );

  useEffect(() => {
    load("active_addresses");
  }, [load]);

  useEffect(() => {
    if (dataVersion === 0) return;
    const currentData = dataRef.current;
    const start = currentData ? rangeStart(rangeRef.current, currentData.grid_dates) : undefined;
    load(metricRef.current, start);
  }, [dataVersion, load]);

  const startFor = (r: RangeKey) => (data ? rangeStart(r, data.grid_dates) : undefined);

  const onMetric = (m: OnchainMetric) => {
    setMetric(m);
    load(m, startFor(range));
  };
  const onRange = (r: RangeKey) => {
    setRange(r);
    load(metric, startFor(r));
  };

  const gridTimes = useMemo(() => (data ? data.grid_dates.map(isoDateToUtcSeconds) : []), [data]);
  const live = useMemo(() => (data ? data.chains.filter(isLive) : []), [data]);
  const unavailable = useMemo(() => (data ? data.chains.filter((c) => !isLive(c)) : []), [data]);
  const models = useMemo(
    () => new Map(live.map((c) => [c.id, buildPanelModel(c, data?.grid_dates ?? [])])),
    [live, data],
  );

  const [island, setIsland] = useState<IslandApi | null>(null);
  useEffect(() => {
    let cancelled = false;
    loadIslands()
      .then((api) => {
        if (!cancelled) setIsland(api);
      })
      .catch(() => {
        // Panels still render their badges, readout and notes without a plot.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const hoverSync: HoverSyncStore | null = useMemo(
    () =>
      island && data
        ? island.createHoverSync({
            gridDates: data.grid_dates,
            onHover: scheduleHover,
          })
        : null,
    [island, data, scheduleHover],
  );

  const sync: PanelSyncStore | null = useMemo(
    () =>
      island && data
        ? island.createPanelSync({
            gridDates: data.grid_dates,
            gridTimes,
            initialRange: visibleRangeFrom(data.grid_dates, data.comparison.start_date),
            hoverSync,
          })
        : null,
    [island, data, gridTimes, hoverSync],
  );

  const labels = useMemo(() => Object.fromEntries((data?.chains ?? []).map((c) => [c.id, c.label])), [data]);
  const gapBefore = useMemo(
    () => Object.fromEntries([...models.entries()].map(([id, m]) => [id, m.gapBefore])),
    [models],
  );

  const filters = (
    <div data-testid="onchain-filters" className={styles.toolbar}>
      <div className={styles.toolbarGroup}>
        <span className={styles.toolbarLabel}>Metric</span>
        <MetricSelector value={metric} onChange={onMetric} />
      </div>
      <div className={styles.toolbarGroup}>
        <span className={styles.toolbarLabel}>Range</span>
        <RangePicker value={range} onChange={onRange} />
      </div>
      <div className={styles.toolbarGroup}>
        <span className={styles.toolbarLabel}>Panels</span>
        <div role="group" aria-label="Default panel scale">
          <button
            type="button"
            data-testid="onchain-global-scale-linear"
            aria-pressed={globalPanelScale === "linear"}
            onClick={() => {
              setGlobalPanelScale("linear");
              setScaleOverrides({});
            }}
          >
            Linear
          </button>
          <button
            type="button"
            data-testid="onchain-global-scale-log"
            aria-pressed={globalPanelScale === "log"}
            onClick={() => {
              setGlobalPanelScale("log");
              setScaleOverrides({});
            }}
          >
            Log
          </button>
        </div>
        <button
          type="button"
          data-testid="onchain-global-raw-toggle"
          aria-pressed={globalShowRaw}
          className={styles.toolbarBtn}
          onClick={() => {
            setGlobalShowRaw((prev) => !prev);
            setRawOverrides({});
          }}
        >
          Show daily raw
        </button>
      </div>
    </div>
  );

  if (data === null) {
    if (error !== null) {
      return (
        <div className={styles.workbench}>
          <div data-testid="onchain-error" role="alert" className={styles.errorBox}>
            <span>Could not load on-chain growth data: {error}</span>
            <button type="button" data-testid="onchain-retry" onClick={() => load(metric, startFor(range))}>
              Retry
            </button>
          </div>
        </div>
      );
    }
    return (
      <div className={styles.workbench}>
        <div data-testid="onchain-loading">Loading on-chain growth data…</div>
      </div>
    );
  }

  const stale = live.filter((c) => c.status === "stale");
  const primarySeries = live.find((c) => c.series !== null)?.series ?? null;

  return (
    <div data-testid="onchain-dashboard" data-metric={data.metric} className={styles.workbench}>
      {filters}
      {loading && (
        <div data-testid="onchain-refetching" className={styles.refetching}>
          Loading…
        </div>
      )}
      {error !== null && (
        <div data-testid="onchain-error" role="alert" className={styles.errorBox}>
          <span>Could not refresh: {error} — showing the previous data.</span>
          <button type="button" data-testid="onchain-retry" onClick={() => load(metric, startFor(range))}>
            Retry
          </button>
        </div>
      )}

      <div aria-busy={loading} style={{ display: "grid", gap: 20 }}>
        <section data-testid="onchain-shared-provenance" className={styles.provenanceBar}>
          <div className={styles.provenanceTop}>
            <div className={styles.provenanceMeta}>
              {primarySeries ? (
                <>
                  <span>Source: {primarySeries.source}</span> · <span>Method: {primarySeries.method}</span>
                </>
              ) : (
                <span>No live chain archive available for this metric.</span>
              )}
            </div>
            <div className={styles.provenanceAttribution}>
              {usesGrowthepie(data) && <SourceAttributionFooter attribution={data.attribution} />}
            </div>
          </div>
          <details className={styles.methodDrawer} data-testid="onchain-provenance-drawer">
            <summary>Methodology &amp; definitions</summary>
            <p data-testid="onchain-method-note">{methodNote(data.params)}</p>
          </details>
        </section>

        {stale.length > 0 && (
          <div data-testid="onchain-stale-banner" role="note" className={styles.staleBanner}>
            ⚠ Stale data:{" "}
            {stale
              .map((c) => {
                const d = staleDays(c.series?.last_as_of_utc ?? null, data.generated_utc);
                return `${c.label} last updated ${d === null ? "at an unknown time" : `${d} day${d === 1 ? "" : "s"} ago`}`;
              })
              .join("; ")}
          </div>
        )}

        {live.length === 0 ? (
          <div data-testid="onchain-empty" className={styles.emptyBox}>
            No chain has data for this metric yet — every chain below is unavailable.
          </div>
        ) : (
          <ComparisonOverlay
            key={`${data.metric}-${data.comparison.start_date}`}
            series={data.comparison.series}
            chains={data.chains}
            labels={labels}
            gapBefore={gapBefore}
            gridDates={data.grid_dates}
            gridTimes={gridTimes}
            startDate={data.comparison.start_date}
            logScaleDefault={data.comparison.log_scale_default}
            normalizationMethod={data.comparison.normalization_method}
            alternativeMethod={data.comparison.alternative_method}
            statisticalMethod={data.comparison.statistical_method}
            windowDays={data.params.window_days}
            chartHealth={data.chart_health}
            generatedUtc={data.generated_utc}
            hoverSync={hoverSync}
            hoverIndex={hoverIndex}
          />
        )}

        <h2 className={styles.sectionHeading}>Per chain (own scale, EMA7 + EMA28 default)</h2>
        <div data-testid="onchain-panels" className={styles.panelsGrid}>
          {live.map((c) => {
            const panelShowRaw = rawOverrides[c.id] ?? globalShowRaw;
            const panelScale = scaleOverrides[c.id] ?? globalPanelScale;
            return (
              <ChainPanel
                key={c.id}
                chain={c}
                model={models.get(c.id)!}
                gridDates={data.grid_dates}
                gridTimes={gridTimes}
                generatedUtc={data.generated_utc}
                sync={sync}
                hoverIndex={hoverIndex}
                showRaw={panelShowRaw}
                logScale={panelScale === "log"}
                onToggleRaw={() =>
                  setRawOverrides((prev) => ({
                    ...prev,
                    [c.id]: !(prev[c.id] ?? globalShowRaw),
                  }))
                }
                onChangeScale={(nextScale) =>
                  setScaleOverrides((prev) => ({
                    ...prev,
                    [c.id]: nextScale,
                  }))
                }
              />
            );
          })}
        </div>

        {unavailable.length > 0 && (
          <div data-testid="onchain-unavailable-list" className={styles.unavailableGrid}>
            {unavailable.map((c) => (
              <UnavailableChainCard key={c.id} chain={c} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
