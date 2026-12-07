import type { ChainGrowth, ComparisonSeries } from "./types/onchain";

export type OnchainCohortFilter = "all" | "core" | "late";

export interface PanelYDomainInput {
  visibleValues: readonly (number | null | undefined)[];
  yCap: number | null;
  logScale: boolean;
}

export interface CeilingSpikePoint {
  i: number;
  date: string;
  value: number;
}

/**
 * Compute sparse logarithmic axis ticks separated by at least `minSpacingPx`.
 *
 * - For >100x spans, performs a two-pass selection prioritizing `10^k` ticks
 *   before filling `2x` / `5x` intermediates so decade anchors never collide.
 * - For <10x spans, falls back to finer sub-decade ticks so narrow log ranges
 *   still show readable spacing.
 */
export function computeSparseLogTicks(
  min: number,
  max: number,
  plotHeight: number,
  minSpacingPx = 26,
): number[] {
  if (
    !Number.isFinite(min) ||
    !Number.isFinite(max) ||
    !Number.isFinite(plotHeight) ||
    !Number.isFinite(minSpacingPx) ||
    min <= 0 ||
    max <= 0 ||
    min >= max ||
    plotHeight <= 0 ||
    minSpacingPx <= 0
  ) {
    return [];
  }

  const logMin = Math.log10(min);
  const logMax = Math.log10(max);
  const logSpan = logMax - logMin;
  if (!(logSpan > 0)) return [];

  const yOf = (v: number) => ((Math.log10(v) - logMin) / logSpan) * plotHeight;
  const fitsSpacing = (candidate: number, kept: readonly number[]) =>
    kept.every((k) => Math.abs(yOf(candidate) - yOf(k)) >= minSpacingPx);

  const minExp = Math.floor(logMin) - 1;
  const maxExp = Math.ceil(logMax) + 1;
  const inRange = (v: number) => v >= min * (1 - 1e-9) && v <= max * (1 + 1e-9);
  const ratio = max / min;

  if (ratio > 100) {
    const kept: number[] = [];
    for (let exp = minExp; exp <= maxExp; exp++) {
      const p10 = 10 ** exp;
      if (inRange(p10) && fitsSpacing(p10, kept)) {
        kept.push(p10);
      }
    }
    const subCandidates: number[] = [];
    for (let exp = minExp; exp <= maxExp; exp++) {
      const base = 10 ** exp;
      for (const mult of [2, 5]) {
        const v = mult * base;
        if (inRange(v)) subCandidates.push(v);
      }
    }
    for (const v of subCandidates) {
      if (fitsSpacing(v, kept)) kept.push(v);
    }
    return kept.sort((a, b) => a - b);
  }

  const mults = ratio < 10 ? [1, 1.5, 2, 3, 4, 5, 6, 7, 8, 9] : [1, 2, 5];
  const candidates: number[] = [];
  for (let exp = minExp; exp <= maxExp; exp++) {
    const base = 10 ** exp;
    for (const m of mults) {
      const v = m * base;
      if (inRange(v)) candidates.push(v);
    }
  }
  const kept: number[] = [];
  for (const v of candidates) {
    if (fitsSpacing(v, kept)) kept.push(v);
  }

  if (ratio < 10 && kept.length < 2) {
    // Very narrow log spans (e.g. 100..115): fall back to clean linear steps.
    const rawStep = (max - min) / Math.max(2, Math.floor(plotHeight / minSpacingPx));
    const pow = 10 ** Math.floor(Math.log10(rawStep));
    const norm = rawStep / pow;
    const niceMult = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10;
    const step = niceMult * pow;
    if (step > 0 && Number.isFinite(step)) {
      const first = Math.ceil(min / step) * step;
      const linearKept: number[] = [];
      for (let v = first; v <= max * (1 + 1e-9); v += step) {
        const rounded = Number(v.toPrecision(10));
        if (inRange(rounded) && fitsSpacing(rounded, linearKept)) {
          linearKept.push(rounded);
        }
      }
      if (linearKept.length >= kept.length) return linearKept;
    }
  }

  return kept;
}

/**
 * Compute the y-domain for a per-chain panel from visible plotted values and
 * optional server-computed `yCap`.
 *
 * Never computes spikes client-side; clamps the upper bound cleanly at `yCap`
 * (with headroom so `▲` markers are never clipped) while guarding against
 * flat series, negative log caps, and domain inversion (`yCap < min`).
 */
export function computePanelYDomain({ visibleValues, yCap, logScale }: PanelYDomainInput): [number, number] | null {
  const valid: number[] = [];
  for (const v of visibleValues) {
    if (v === null || v === undefined || !Number.isFinite(v)) continue;
    if (logScale && v <= 0) continue;
    valid.push(v);
  }
  if (valid.length === 0) return null;

  let min = valid[0];
  let max = valid[0];
  for (let i = 1; i < valid.length; i++) {
    if (valid[i] < min) min = valid[i];
    if (valid[i] > max) max = valid[i];
  }

  const validCap = yCap !== null && Number.isFinite(yCap) && (!logScale || yCap > 0) && yCap >= min ? yCap : null;
  const effectiveMax = validCap !== null && max > validCap ? validCap : max;

  if (effectiveMax === min) {
    if (logScale) {
      const lo = min * 0.85;
      let hi = min * 1.15;
      if (validCap !== null && max > validCap && hi < validCap) hi = validCap * 1.02;
      return [lo, hi];
    }
    const pad = min === 0 ? 1 : Math.abs(min) * 0.08;
    const lo = min >= 0 ? Math.max(0, min - pad) : min - pad;
    let hi = min + pad;
    if (validCap !== null && max > validCap && hi < validCap) hi = validCap * 1.02;
    return [lo, hi];
  }

  if (logScale) {
    const logLo = Math.log10(min);
    const logHi = Math.log10(effectiveMax);
    const pad = (logHi - logLo) * 0.06;
    const lo = 10 ** (logLo - pad);
    let hi = 10 ** (logHi + pad);
    if (validCap !== null && max > validCap && hi < validCap) hi = validCap * 1.02;
    return [lo, hi];
  }

  const pad = (effectiveMax - min) * 0.06;
  const lo = min >= 0 ? Math.max(0, min - pad) : min - pad;
  let hi = effectiveMax + pad;
  if (validCap !== null && max > validCap && hi < validCap) hi = validCap * 1.02;
  return [lo, hi];
}

/**
 * Return visible spike points inside `[lo, hi]` from server `spikeDates` or
 * raw values exceeding `yCap`, regardless of whether the raw line is shown.
 */
export function findVisibleCeilingSpikes(params: {
  gridDates: readonly string[];
  lo: number;
  hi: number;
  value: readonly (number | null | undefined)[];
  spikeDates: readonly string[];
  yCap: number | null;
}): CeilingSpikePoint[] {
  const { gridDates, lo, hi, value, spikeDates, yCap } = params;
  if (gridDates.length === 0) return [];
  const start = Math.max(0, Math.min(lo, gridDates.length - 1));
  const end = Math.min(gridDates.length - 1, Math.max(lo, hi));
  if (end < start || hi < 0 || lo >= gridDates.length) return [];

  const spikeSet = new Set(spikeDates);
  const validCap = yCap !== null && Number.isFinite(yCap) ? yCap : null;
  const out: CeilingSpikePoint[] = [];

  for (let i = start; i <= end; i++) {
    const v = value[i];
    if (v === null || v === undefined || !Number.isFinite(v)) continue;
    const date = gridDates[i];
    if (spikeSet.has(date) || (validCap !== null && v > validCap)) {
      out.push({ i, date, value: v });
    }
  }
  return out;
}

/**
 * Filter comparison series by cohort (`all | core | late`), `hiddenIds`, and
 * `soloId` (intersected with the active cohort).
 */
export function filterCohortAndSelection(params: {
  series: readonly ComparisonSeries[];
  chains: readonly ChainGrowth[];
  cohort: OnchainCohortFilter;
  hiddenIds: ReadonlySet<string>;
  soloId: string | null;
}): ComparisonSeries[] {
  const { series, chains, cohort, hiddenIds, soloId } = params;
  const limitedByChain = new Map(chains.map((c) => [c.id, Boolean(c.limited_history)]));
  const cohortFiltered =
    cohort === "all"
      ? [...series]
      : series.filter((s) => {
          const isLimited = limitedByChain.get(s.chain_id) ?? false;
          return cohort === "late" ? isLimited : !isLimited;
        });

  if (soloId !== null) {
    return cohortFiltered.filter((s) => s.chain_id === soloId);
  }
  return cohortFiltered.filter((s) => !hiddenIds.has(s.chain_id));
}
