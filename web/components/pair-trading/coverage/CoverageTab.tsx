"use client";

// The Coverage tab of /pair-trading (UI spec 7.5; PT-UI-2c1 D-P2c-5; UI-18). Per coin: stored of expected bars per
// interval against the store's retention, the venues as the coin table shows them (never summed), the supply curation
// and the governance space; the stored headlines per family over the retention window; then the collection telemetry
// (`/collection`, loaded only when its disclosure opens) and a link to /system. The pair collector runs observe-only,
// so the tab has no control that acts on it. Python computes every figure; this file places them.
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { MarketCell } from "@/components/pair-trading/coins/MarketCell";
import { useUniverseOptional } from "@/components/pair-trading/coins/UniverseProvider";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { CollectionStatus } from "@/components/pair-trading/status/CollectionStatus";
import { CoinDrawerHost, useCoinDrawer } from "@/components/pair-trading/coin/CoinDrawer";
import { fetchCoverage } from "@/lib/api/pair-trading/coverage";
import { VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import { FAMILY_LABEL, familySources } from "@/lib/pair-trading/screen-columns";
import type { CoinIntervalBars, CoverageCoin, CoverageFamily, CoverageResponse,
  GovernanceMapState } from "@/lib/types/pair-trading/coverage";
import type { CurationReason } from "@/lib/types/pair-trading/supply";
import type { UniverseCoin } from "@/lib/types/pair-trading/universe";

const INTERVALS = ["1m", "15m", "1h", "1d"] as const;
const COUNT = new Intl.NumberFormat("en-US");

const CURATION: Readonly<Record<CurationReason, string>> = {
  "has-schedule": "schedule from the project's documents",
  "continuous-emission": "continuous issuance",
  "no-schedule-published": "no schedule published by the project",
  "not-yet-researched": "not yet researched",
  "awaiting-review": "awaiting review",
  "no-file": "no schedule file",
  "source-not-approved": "source not approved",
};
const GOVERNANCE: Readonly<Record<GovernanceMapState, string>> = {
  mapped: "space mapped",
  "not-mapped": "no space mapped",
  "map-unreadable": "space map unreadable",
};

function kept(iv: CoinIntervalBars): string {
  return iv.retention_days === null ? "kept without limit" : `kept ${iv.retention_days} days`;
}

/** The cell's full reading: its accessible name and hover text. */
export function intervalName(symbol: string, iv: CoinIntervalBars): string {
  if (iv.state !== "ok" || iv.stored === null || iv.expected === null) {
    return `${symbol} ${iv.interval}: ${VALUE_STATE_PHRASE[iv.state]}, ${kept(iv)}`;
  }
  return `${symbol} ${iv.interval}: ${COUNT.format(iv.stored)} of ${COUNT.format(iv.expected)} bars stored, ${kept(iv)}, `
    + `first bar ${formatWhen(iv.first_bar)}, last bar ${formatWhen(iv.last_bar)}`
    + (iv.gap_count !== null ? `, ${COUNT.format(iv.gap_count)} gaps` : "");
}

function IntervalCell({ coin, iv }: { coin: CoverageCoin; iv: CoinIntervalBars }) {
  const name = intervalName(coin.symbol, iv);
  const testId = `pt-cov-${coin.symbol}-${iv.interval}`;
  if (iv.state !== "ok" || iv.stored === null || iv.expected === null) {
    return (
      <td data-testid={testId} data-state={iv.state} title={name} aria-label={name}>
        <span className="pt-muted">{VALUE_STATE_PHRASE[iv.state]}</span>
        <span className="pt-cov-kept pt-muted">{kept(iv)}</span>
      </td>
    );
  }
  return (
    <td data-testid={testId} data-state="ok" title={name} aria-label={name} className="pt-num">
      <span className="pt-cov-count">{COUNT.format(iv.stored)} of {COUNT.format(iv.expected)}</span>
      {iv.expected > 0 && (
        <meter className="pt-cov-bar" min={0} max={iv.expected} value={Math.min(iv.stored, iv.expected)}
               aria-hidden="true" />
      )}
      <span className="pt-cov-kept pt-muted">{kept(iv)}</span>
    </td>
  );
}

function supplyText(c: CoverageCoin): string {
  if (!c.supply) return "not in the supply list";
  const { coverage, curation } = c.supply;
  const span = coverage.covered_from && coverage.covered_to ? ` (${coverage.covered_from} to ${coverage.covered_to})` : "";
  return CURATION[curation.reason] + span;
}

function familyText(f: CoverageFamily): string {
  return `${FAMILY_LABEL[f.family]} ${f.count !== null ? COUNT.format(f.count) : "not counted (source unavailable)"}`;
}

function Families({ data }: { data: CoverageResponse }) {
  return (
    <p className="pt-meta pt-cov-families" data-testid="pt-cov-families">
      Stored headlines, {formatWhen(data.window_from).slice(0, 10)} to {formatWhen(data.window_to)}:{" "}
      {data.headline_families.map((f, i) => (
        <span key={f.family} data-testid={`pt-cov-family-${f.family}`} title={familySources(f)}>
          {i > 0 ? " · " : ""}{familyText(f)}
        </span>
      ))}
    </p>
  );
}

function CoverageTable({ data, universe }: { data: CoverageResponse; universe: UniverseCoin[] | null }) {
  const venues = universe?.[0]?.markets ?? [];
  const drawer = useCoinDrawer();
  const bySymbol = new Map((universe ?? []).map((c) => [c.symbol, c]));
  return (
    <div className="pt-table-scroll">
      <table className="pt-table pt-coverage-table" data-testid="pt-coverage-table">
        <caption className="pt-muted">Stored of expected bars per interval, from the store&apos;s retention</caption>
        <thead>
          <tr>
            <th scope="col" className="pt-pin pt-pin--coin">Coin</th>
            {INTERVALS.map((iv) => <th key={iv} scope="col">{iv}</th>)}
            {venues.map((m) => <th key={m.source_id} scope="col">{m.label}</th>)}
            <th scope="col">Supply curation</th>
            <th scope="col">Governance</th>
          </tr>
        </thead>
        <tbody>
          {data.coins.map((c) => {
            const u = bySymbol.get(c.symbol);
            return (
              <tr key={c.symbol} data-testid={`pt-cov-row-${c.symbol}`} data-state={c.state}>
                <th scope="row" className="pt-pin pt-pin--coin" title={c.source_id ? `${c.source_id} ${c.market}` : undefined}>
                  <button type="button" className="pt-symbol" onClick={() => drawer.open(c.symbol)}
                          data-testid={`pt-cov-detail-${c.symbol}`} data-pt-coin-opener={c.symbol} aria-haspopup="dialog">
                    {c.symbol}
                  </button>
                </th>
                {c.intervals.length === 0 ? (
                  <td colSpan={INTERVALS.length} data-testid={`pt-cov-state-${c.symbol}`} data-state={c.state}>
                    <span className="pt-muted">{VALUE_STATE_PHRASE[c.state]}</span>
                  </td>
                ) : c.intervals.map((iv) => <IntervalCell key={iv.interval} coin={c} iv={iv} />)}
                {venues.map((m) => {
                  const cell = u?.markets.find((x) => x.source_id === m.source_id);
                  return cell ? <MarketCell key={m.source_id} symbol={c.symbol} cell={cell} /> : <td key={m.source_id} />;
                })}
                <td data-testid={`pt-cov-supply-${c.symbol}`}>{supplyText(c)}</td>
                <td data-testid={`pt-cov-gov-${c.symbol}`} data-state={c.governance}>{GOVERNANCE[c.governance]}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export interface CoverageTabProps {
  fetchData?: (signal?: AbortSignal) => Promise<CoverageResponse>;
}

export function CoverageTab({ fetchData = fetchCoverage }: CoverageTabProps) {
  const universe = useUniverseOptional();
  const [data, setData] = useState<CoverageResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  useEffect(() => {
    const ctl = new AbortController();
    fetchData(ctl.signal)
      .then((d) => {
        setData(d);
        setFailure(null);
      })
      .catch((err: unknown) => {
        if (!ctl.signal.aborted) setFailure({ error: toError(err), at: new Date().toISOString() });
      });
    return () => ctl.abort();
  }, [fetchData, attempt]);

  return (
    <section aria-label="Coverage" className="pt-coverage" data-testid="pt-coverage">
      {failure && (
        <BlockFailed block="Coverage" error={failure.error} at={failure.at} onRetry={retry}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-coverage-error" />
      )}
      {!data && !failure && <BlockLoading block="Coverage" testId="pt-coverage-loading" />}
      {data && (
        <>
          <CoverageTable data={data} universe={universe?.data?.coins ?? null} />
          <Families data={data} />
          <CoinDrawerHost />
        </>
      )}
      <h3 className="pt-cov-head">Collection</h3>
      <CollectionStatus />
      <p className="pt-meta">
        <Link href="/system" className="pt-target-link" data-testid="pt-cov-system-link">Collector and jobs on /system</Link>
      </p>
    </section>
  );
}
