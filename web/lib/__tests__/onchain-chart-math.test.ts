import { describe, expect, it } from "vitest";
import {
  computePanelYDomain,
  computeSparseLogTicks,
  filterCohortAndSelection,
  findVisibleCeilingSpikes,
} from "@/lib/onchain-chart-math";
import { makeResponse } from "@/components/onchain/__tests__/fixtures";

describe("onchain-chart-math", () => {
  describe("computeSparseLogTicks", () => {
    it("returns [] for invalid or degenerate bounds", () => {
      expect(computeSparseLogTicks(0, 100, 200)).toEqual([]);
      expect(computeSparseLogTicks(-5, 100, 200)).toEqual([]);
      expect(computeSparseLogTicks(100, 100, 200)).toEqual([]);
      expect(computeSparseLogTicks(200, 100, 200)).toEqual([]);
      expect(computeSparseLogTicks(Number.NaN, 100, 200)).toEqual([]);
      expect(computeSparseLogTicks(10, Number.POSITIVE_INFINITY, 200)).toEqual([]);
      expect(computeSparseLogTicks(10, 100, 0)).toEqual([]);
    });

    it("guarantees >= minSpacingPx separation and prioritizes 10^k ticks for >100x spans", () => {
      const ticks = computeSparseLogTicks(10, 100_000, 180, 26);
      expect(ticks).toEqual(expect.arrayContaining([10, 100, 1000, 10_000, 100_000]));
      const logMin = Math.log10(10);
      const logSpan = Math.log10(100_000) - logMin;
      const ys = ticks.map((t) => ((Math.log10(t) - logMin) / logSpan) * 180);
      for (let i = 1; i < ys.length; i++) {
        expect(ys[i] - ys[i - 1]).toBeGreaterThanOrEqual(26 - 1e-6);
      }
    });

    it("provides sub-decade fallback ticks for <10x spans", () => {
      const narrow = computeSparseLogTicks(100, 115, 200, 26);
      expect(narrow.length).toBeGreaterThanOrEqual(2);
      expect(narrow.every((t) => t >= 100 && t <= 115)).toBe(true);

      const moderate = computeSparseLogTicks(100, 500, 200, 26);
      expect(moderate.length).toBeGreaterThanOrEqual(3);
    });
  });

  describe("computePanelYDomain", () => {
    it("filters non-finite values and non-positive values in log mode", () => {
      expect(computePanelYDomain({ visibleValues: [null, undefined, Number.NaN], yCap: null, logScale: false })).toBeNull();
      expect(computePanelYDomain({ visibleValues: [0, -10, null], yCap: null, logScale: true })).toBeNull();
      const logDomain = computePanelYDomain({ visibleValues: [0, -5, 10, 100], yCap: null, logScale: true })!;
      expect(logDomain[0]).toBeGreaterThan(0);
      expect(logDomain[1]).toBeGreaterThan(100);
    });

    it("handles flat min === max safely in both linear and log modes", () => {
      const flatLinear = computePanelYDomain({ visibleValues: [50, 50, null] as readonly (number | null | undefined)[], yCap: null, logScale: false })!;
      expect(flatLinear[0]).toBeLessThan(50);
      expect(flatLinear[1]).toBeGreaterThan(50);

      const flatZero = computePanelYDomain({ visibleValues: [0, 0], yCap: null, logScale: false })!;
      expect(flatZero[0]).toBe(0);
      expect(flatZero[1]).toBeGreaterThan(0);

      const flatLog = computePanelYDomain({ visibleValues: [50, 50], yCap: null, logScale: true })!;
      expect(flatLog[0]).toBeGreaterThan(0);
      expect(flatLog[0]).toBeLessThan(50);
      expect(flatLog[1]).toBeGreaterThan(50);
    });

    it("clamps spikes to yCap with headroom and guards against yCap <= 0 or yCap < min", () => {
      const capped = computePanelYDomain({ visibleValues: [100, 120, 1500], yCap: 200, logScale: false })!;
      expect(capped[1]).toBeGreaterThanOrEqual(200);
      expect(capped[1]).toBeLessThan(300);

      const cappedLog = computePanelYDomain({ visibleValues: [100, 120, 1500], yCap: 200, logScale: true })!;
      expect(cappedLog[0]).toBeGreaterThan(0);
      expect(cappedLog[1]).toBeGreaterThanOrEqual(200);
      expect(cappedLog[1]).toBeLessThan(300);

      // Ignore negative yCap in log mode
      const negCapLog = computePanelYDomain({ visibleValues: [10, 100], yCap: -5, logScale: true })!;
      expect(negCapLog[1]).toBeGreaterThan(100);

      // Guard against yCap < min inversion
      const inverted = computePanelYDomain({ visibleValues: [500, 600], yCap: 200, logScale: false })!;
      expect(inverted[0]).toBeLessThan(inverted[1]);
      expect(inverted[1]).toBeGreaterThan(600);
    });
  });

  describe("findVisibleCeilingSpikes", () => {
    it("resolves spikes inside [lo, hi] as union of spikeDates and value > yCap", () => {
      const gridDates = ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"];
      const value = [100, 900, 120, 800];
      const spikes = findVisibleCeilingSpikes({
        gridDates,
        lo: 1,
        hi: 3,
        value,
        spikeDates: ["2026-01-02"],
        yCap: 500,
      });
      expect(spikes).toEqual([
        { i: 1, date: "2026-01-02", value: 900 },
        { i: 3, date: "2026-01-04", value: 800 },
      ]);
      expect(
        findVisibleCeilingSpikes({
          gridDates,
          lo: 2,
          hi: 2,
          value,
          spikeDates: ["2026-01-02"],
          yCap: 500,
        }),
      ).toEqual([]);
    });
  });

  describe("filterCohortAndSelection", () => {
    it("filters all/core/late, handles hiddenIds, unknown chain default, and soloId intersection", () => {
      const resp = makeResponse();
      const extraSeries = { ...resp.comparison.series[0], chain_id: "unknown-chain" };
      const allSeries = [...resp.comparison.series, extraSeries];

      const core = filterCohortAndSelection({
        series: allSeries,
        chains: resp.chains,
        cohort: "core",
        hiddenIds: new Set(),
        soloId: null,
      });
      // Unknown chain defaults limited_history = false -> included in core; robinhood excluded
      expect(core.map((s) => s.chain_id)).toContain("unknown-chain");
      expect(core.map((s) => s.chain_id)).not.toContain("robinhood");

      const late = filterCohortAndSelection({
        series: allSeries,
        chains: resp.chains,
        cohort: "late",
        hiddenIds: new Set(),
        soloId: null,
      });
      expect(late.map((s) => s.chain_id)).toEqual(["robinhood"]);

      // All hidden -> []
      const allHidden = filterCohortAndSelection({
        series: resp.comparison.series,
        chains: resp.chains,
        cohort: "all",
        hiddenIds: new Set(resp.comparison.series.map((s) => s.chain_id)),
        soloId: null,
      });
      expect(allHidden).toEqual([]);

      // Solo intersected with cohort
      const soloMismatch = filterCohortAndSelection({
        series: resp.comparison.series,
        chains: resp.chains,
        cohort: "late",
        hiddenIds: new Set(),
        soloId: "ethereum",
      });
      expect(soloMismatch).toEqual([]);

      const soloMatch = filterCohortAndSelection({
        series: resp.comparison.series,
        chains: resp.chains,
        cohort: "core",
        hiddenIds: new Set(["ethereum"]),
        soloId: "ethereum",
      });
      expect(soloMatch.map((s) => s.chain_id)).toEqual(["ethereum"]);
    });
  });
});
