"use client";

import { useEffect, useState } from "react";
import { fetchOnboarding as readOnboarding } from "@/lib/api/discovery";
import type { OnboardingCoin, OnboardingResponse } from "@/lib/types/discovery";

const SOURCE_LABELS = { wikipedia: "Wikipedia", trends: "Google Trends", reddit_x: "Reddit / X" } as const;

const FILTER_STYLE: Record<NonNullable<OnboardingCoin["filter"]>, { label: string; cls: string }> = {
  approved: { label: "Passes the filter", cls: "border-emerald-600/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300" },
  rejected: { label: "Filtered out", cls: "border-red-600/40 bg-red-500/10 text-red-700 dark:text-red-300" },
  "not-in-snapshot": { label: "Not in today's list", cls: "border-border bg-muted text-muted-foreground" },
};

function FilterBadge({ coin }: { coin: OnboardingCoin }) {
  if (!coin.filter) return null;
  const s = FILTER_STYLE[coin.filter];
  return <span data-testid={`filter-${coin.symbol}`} data-filter={coin.filter}
    className={`rounded border px-2 py-0.5 text-sm ${s.cls}`}>
    {s.label}{coin.filter === "rejected" && coin.filter_reason ? `: ${coin.filter_reason}` : ""}</span>;
}

function TelegramBadge({ coin }: { coin: OnboardingCoin }) {
  if (!coin.telegram) return null;
  const rated = coin.telegram === "rated";
  return <span data-testid={`telegram-${coin.symbol}`}
    className={`rounded border px-2 py-0.5 text-sm ${rated ? "border-emerald-600/40 text-emerald-700 dark:text-emerald-300" : "border-amber-600/40 bg-amber-500/10 text-amber-700 dark:text-amber-300"}`}>
    Telegram: {rated ? "rated" : "pending"}</span>;
}

/** Local evidence only. Placement and mode changes remain owner file edits. */
export function NewCoinsPanel({ fetchOnboarding = readOnboarding }: {
  fetchOnboarding?: () => Promise<OnboardingResponse>;
}) {
  const [data, setData] = useState<OnboardingResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let cancelled = false;
    setData(null);
    setFailed(false);
    fetchOnboarding().then((value) => {
      if (!cancelled) setData(value);
    }).catch(() => {
      if (!cancelled) setFailed(true);
    });
    return () => { cancelled = true; };
  }, [fetchOnboarding, attempt]);

  if (failed) return <div role="alert"><p>New coins could not be loaded.</p>
    <button type="button" onClick={() => setAttempt((n) => n + 1)}>Retry</button></div>;
  if (!data) return <p role="status">Loading new coins…</p>;
  return <section aria-label="New coins" className="space-y-6 py-6">
    <header className="space-y-2">
      <h2 className="text-xl font-semibold">New coins</h2>
      {data.universe_count != null && <p data-testid="universe-count" className="text-base font-medium">
        {data.universe_count} coins in the universe now</p>}
      {data.mode === "shadow" && <p data-testid="onboarding-shadow">shadow: the universe is not changed</p>}
      <p className="text-sm text-muted-foreground">{data.probation_days} snapshots in the top 100 to join.
        {" "}Exit after {data.exit_days} snapshots outside rank {data.exit_band_rank}.
        {data.as_of && <> Last snapshot: {data.as_of}.</>}</p>
    </header>
    {data.status !== "ok" ? <p data-testid="onboarding-unavailable">
      {data.status === "corrupt" ? "The onboarding ledger could not be read. Its stored file has been kept." : "No onboarding ledger yet. The next daily refresh will create it."}
    </p> : data.coins.length === 0 ? <p>No new coins to review.</p> :
      <ul className="divide-y divide-border">
        {data.coins.map((coin) => <li key={coin.symbol} className="space-y-3 py-5">
          <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <h3 className="font-mono text-lg font-semibold">{coin.symbol}</h3>
            <FilterBadge coin={coin} />
            <TelegramBadge coin={coin} />
            {coin.rank != null && <span data-testid={`rank-${coin.symbol}`}>rank {coin.rank}</span>}
            {coin.days_in_universe != null
              ? <span data-testid={`days-${coin.symbol}`}>in the universe for {coin.days_in_universe} day{coin.days_in_universe === 1 ? "" : "s"}</span>
              : <span>{coin.state}</span>}
            <span>{coin.days_in_top100} of {data.probation_days} snapshots in the top 100</span>
          </div>
          <p>Class: {coin.class.replace(/_/g, " ")} · {coin.class_source === "auto" ? "automatic" : "owner"}</p>
          {Object.keys(coin.class_evidence).length > 0 && <details>
            <summary>Class evidence</summary><pre className="whitespace-pre-wrap break-words text-sm">{JSON.stringify(coin.class_evidence, null, 2)}</pre>
          </details>}
          <dl className="space-y-2">
            {(Object.keys(SOURCE_LABELS) as (keyof typeof SOURCE_LABELS)[]).map((source) => <div key={source} className="flex flex-wrap gap-x-3">
              <dt className="font-medium">{SOURCE_LABELS[source]}</dt>
              <dd className="break-words">{coin.sources[source].value ?? `${coin.sources[source].state}: ${coin.sources[source].reason}`}</dd>
            </div>)}
          </dl>
          {coin.pending.length === 0 ? <p>Pending: none</p> : <div><p>Pending review</p><ul>
            {coin.pending.map((item) => <li key={item.source}>{item.source}: {item.reason}</li>)}
          </ul></div>}
          {coin.proposal.length > 0 && <div><p>Narrative proposals — owner placement only</p><ul>
            {coin.proposal.map((item) => <li key={`${item.narrative}-${item.category}`}>{item.narrative} · category: {item.category}</li>)}
          </ul></div>}
        </li>)}
      </ul>}
  </section>;
}
