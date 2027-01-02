/**
 * Adapts `/api/backtest/trials/{id}` daily dollar series into Step 3 `SyncedStack`
 * panes: cumulative net dollars of candidate and slow mix on top, fall from the top below.
 */

import type { CatalogQuery, CatalogQueryResponse, SeriesAnswer } from "@/lib/quant/catalog-client";
import type { PaneDef } from "@/lib/quant/stack/types";
import type { TrialDetailResponse, TrialSeries } from "@/lib/types/backtest";
import type { ChartHealth } from "@/lib/types/screener";

const DAY_MS = 86_400_000;
const MADE_UP_PATTERN = /made[-_ ]?up|synthetic|fixture/i;

export interface CombinedDailySeries {
  firstDay: string;
  lastDay: string;
  start: number;
  timestampsMs: number[];
  daily: number[];
  cumulative: number[];
  fallFromTop: number[];
  totalNetUsd: number;
  deepestFallUsd: number;
  deepestFallPct: number | null;
}

function parseIsoDayUtcMs(isoDay: string): number {
  const [y, m, d] = isoDay.split("-").map(Number);
  return Date.UTC(y, (m || 1) - 1, d || 1);
}

function formatUtcDay(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10);
}

/**
 * Combines a single-account series (`name`) or two-pocket series (`name/perps` + `name/spot`)
 * into one daily dollar series, plus cumulative sum and fall from the top in USD.
 */
export function combineTrialSeries(
  seriesMap: Readonly<Record<string, TrialSeries>>,
  baseName: "taker-1x" | "slow-mix",
): CombinedDailySeries | null {
  const parts = [seriesMap[baseName], seriesMap[`${baseName}/perps`], seriesMap[`${baseName}/spot`]].filter(
    (part): part is TrialSeries => Boolean(part && Array.isArray(part.daily) && part.daily.length > 0),
  );
  if (parts.length === 0) return null;

  const firstDay = parts[0].first_day;
  const length = Math.min(...parts.map((p) => p.daily.length));
  if (length <= 0) return null;

  const start = parts.reduce((acc, p) => acc + p.start, 0);
  const firstMs = parseIsoDayUtcMs(firstDay);
  const timestampsMs: number[] = new Array(length);
  const daily: number[] = new Array(length);
  const cumulative: number[] = new Array(length);
  const fallFromTop: number[] = new Array(length);

  let runningSum = 0;
  let peakCum = 0;
  let deepestFallUsd = 0;
  let deepestFallPct: number | null = start > 0 ? 0 : null;

  for (let i = 0; i < length; i++) {
    let dayGain = 0;
    for (const part of parts) {
      dayGain += part.daily[i];
    }
    runningSum += dayGain;
    if (runningSum > peakCum) peakCum = runningSum;
    const fall = runningSum - peakCum;
    if (fall < deepestFallUsd) deepestFallUsd = fall;

    if (start > 0) {
      const peakAccount = start + peakCum;
      if (peakAccount > 0) {
        const pct = (fall / peakAccount) * 100;
        if (deepestFallPct === null || pct < deepestFallPct) {
          deepestFallPct = pct;
        }
      }
    }

    timestampsMs[i] = firstMs + i * DAY_MS;
    daily[i] = dayGain;
    cumulative[i] = Math.round(runningSum * 100) / 100;
    fallFromTop[i] = Math.round(fall * 100) / 100;
  }

  return {
    firstDay,
    lastDay: formatUtcDay(timestampsMs[length - 1]),
    start,
    timestampsMs,
    daily,
    cumulative,
    fallFromTop,
    totalNetUsd: cumulative[length - 1],
    deepestFallUsd: Math.round(deepestFallUsd * 100) / 100,
    deepestFallPct: deepestFallPct === null ? null : Math.round(deepestFallPct * 10) / 10,
  };
}

/**
 * Detects whether a trial ran on made-up prices from its recorded numbers, marks, or inputs.
 */
export function isMadeUpPrices(trial: TrialDetailResponse | null | undefined): boolean {
  if (!trial || trial.sealed || !trial.numbers) return false;
  const n = trial.numbers;
  if (n.made_up === true || n.made_up_prices === true || n.synthetic === true) return true;
  if (typeof n.price_source === "string" && MADE_UP_PATTERN.test(n.price_source)) return true;
  if (typeof n.prices === "string" && MADE_UP_PATTERN.test(n.prices)) return true;
  if (typeof n.label === "string" && MADE_UP_PATTERN.test(n.label)) return true;
  if (Array.isArray(n.marks) && n.marks.some((m) => typeof m === "string" && MADE_UP_PATTERN.test(m))) {
    return true;
  }
  if (Array.isArray(n.inputs) && n.inputs.some((s) => typeof s === "string" && MADE_UP_PATTERN.test(s))) {
    return true;
  }
  return false;
}

export interface BacktestStackModel {
  panes: PaneDef[];
  fromMs: number;
  toMs: number;
  candidate: CombinedDailySeries;
  slowMix: CombinedDailySeries | null;
  queryFetcher: (q: CatalogQuery, signal: AbortSignal) => Promise<CatalogQueryResponse>;
}

function makeLineAnswer(
  refId: string,
  timestampsMs: number[],
  values: number[],
  health: ChartHealth,
): SeriesAnswer {
  const fromMs = timestampsMs[0] ?? 0;
  const toMs = timestampsMs[timestampsMs.length - 1] ?? 0;
  return {
    ref_id: refId,
    series_id: refId,
    ohlc_group: null,
    kind: "line",
    cadence: "1d",
    native_step_ms: DAY_MS,
    state: timestampsMs.length > 0 ? "ok" : "empty",
    job_id: null,
    timestamps_ms: timestampsMs,
    values,
    ohlc: null,
    gap_flags: timestampsMs.map(() => false),
    as_of_dates: timestampsMs.map(() => null),
    transform_chain: [],
    causal: true,
    badge: null,
    decimation: {
      method: "none",
      bucket_ms: null,
      native_points: timestampsMs.length,
      output_points: timestampsMs.length,
      loaded_from_ms: fromMs,
      loaded_to_ms: toMs,
    },
    extras: null,
    anchor_ms: null,
    chart_health: health,
  };
}

export function buildBacktestStackModel(
  trial: TrialDetailResponse,
  fallbackHealth: ChartHealth = { state: "current", reasons: [] },
): BacktestStackModel | null {
  if (trial.sealed) return null;
  const candidate = combineTrialSeries(trial.series, "taker-1x");
  if (!candidate) return null;
  const slowMix = combineTrialSeries(trial.series, "slow-mix");
  const health = trial.chart_health ?? fallbackHealth;

  const fromMs = candidate.timestampsMs[0];
  const toMs = candidate.timestampsMs[candidate.timestampsMs.length - 1];

  const cumulativeSeries = [
    {
      refId: "candidate-cum",
      kind: "line" as const,
      seriesId: `backtest:${trial.trial_id}:candidate-cum`,
      label: `${trial.name} (net of costs)`,
      unit: "USD",
    },
    ...(slowMix
      ? [
          {
            refId: "slow-mix-cum",
            kind: "line" as const,
            seriesId: `backtest:${trial.trial_id}:slow-mix-cum`,
            label: "Slow mix (holding the same coins)",
            unit: "USD",
          },
        ]
      : []),
  ];

  const drawdownSeries = [
    {
      refId: "candidate-fall",
      kind: "line" as const,
      seriesId: `backtest:${trial.trial_id}:candidate-fall`,
      label: `${trial.name} fall from top`,
      unit: "USD",
      area: true,
    },
    ...(slowMix
      ? [
          {
            refId: "slow-mix-fall",
            kind: "line" as const,
            seriesId: `backtest:${trial.trial_id}:slow-mix-fall`,
            label: "Slow mix fall from top",
            unit: "USD",
          },
        ]
      : []),
  ];

  const panes: PaneDef[] = [
    {
      paneId: "backtest-cumulative",
      stretch: 2,
      scaleMode: "linear",
      series: cumulativeSeries,
    },
    {
      paneId: "backtest-drawdown",
      stretch: 1,
      scaleMode: "linear",
      series: drawdownSeries,
    },
  ];

  const response: CatalogQueryResponse = {
    generated_at: new Date(toMs).toISOString(),
    request_sha256: trial.trial_id,
    as_of_mode: "latest",
    as_of_ms: null,
    ingest_cutoff: null,
    panes: [
      {
        pane_id: "backtest-cumulative",
        series: [
          makeLineAnswer("candidate-cum", candidate.timestampsMs, candidate.cumulative, health),
          ...(slowMix
            ? [makeLineAnswer("slow-mix-cum", slowMix.timestampsMs, slowMix.cumulative, health)]
            : []),
        ],
      },
      {
        pane_id: "backtest-drawdown",
        series: [
          makeLineAnswer("candidate-fall", candidate.timestampsMs, candidate.fallFromTop, health),
          ...(slowMix
            ? [makeLineAnswer("slow-mix-fall", slowMix.timestampsMs, slowMix.fallFromTop, health)]
            : []),
        ],
      },
    ],
    markers: [],
    problems: {},
  };

  return {
    panes,
    fromMs,
    toMs,
    candidate,
    slowMix,
    queryFetcher: async () => response,
  };
}
