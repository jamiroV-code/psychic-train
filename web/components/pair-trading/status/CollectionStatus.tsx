"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchCollection } from "@/lib/api/pair-trading/collection";
import { SOURCE_STATE_PHRASE, VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CollectionResponse, CollectorStatus, IntervalCoverage } from "@/lib/types/pair-trading/collection";

export interface CollectionStatusProps {
  fetchData?: () => Promise<CollectionResponse>;
}

const COLLECTOR_PHRASE: Record<CollectorStatus["state"], string> = {
  running: "running",
  "not-running": "not running",
  "not-started": "not started",
};

/** A missing figure reads its state phrase, never a bare 0; a carried value keeps its date. */
function cell<T>(v: Sourced<T>, show: (x: T) => string = String): string {
  if (v.value === null) return VALUE_STATE_PHRASE[v.state];
  const base = show(v.value);
  if (v.state === "source-unavailable") return `${base} (source unavailable since ${formatWhen(v.unavailable_since)})`;
  if (v.state === "stale") return `${base} (stale)`;
  return base;
}

function IntervalRows({ prefix, rows }: { prefix: string; rows: IntervalCoverage[] }) {
  return (
    <>
      {rows.map((r) => (
        <tr key={`${prefix}-${r.interval}`} data-testid={`pt-coll-${prefix}-${r.interval}`}
            data-state={r.last_bar.state}>
          <td>{r.interval}</td>
          <td>{r.covered} of {r.total}</td>
          <td>{cell(r.first_bar, formatWhen)}</td>
          <td>{cell(r.last_bar, formatWhen)}</td>
          <td>{cell(r.gap_count)}</td>
        </tr>
      ))}
    </>
  );
}

const HEAD = (
  <thead>
    <tr>
      <th>Interval</th>
      <th>Coins covered</th>
      <th>First bar</th>
      <th>Newest bar</th>
      <th>Gaps</th>
    </tr>
  </thead>
);

/** Collection block of the status panel: what the collector stored, its gaps, the US-dollar conversion coverage,
 *  the venue budget use against each share and whether the collector is alive. The web app computes nothing. */
export function CollectionStatus({ fetchData = fetchCollection }: CollectionStatusProps) {
  const [data, setData] = useState<CollectionResponse | null>(null);
  const [failure, setFailure] = useState<{ message: string; at: string } | null>(null);

  const load = useCallback(() => {
    fetchData()
      .then((d) => {
        setData(d);
        setFailure(null);
      })
      .catch((err: unknown) =>
        setFailure({ message: err instanceof Error ? err.message : String(err), at: new Date().toISOString() }));
  }, [fetchData]);

  useEffect(load, [load]);

  const note = failure ? (
    <p data-testid="pt-coll-error">
      Collection status could not be updated at {formatWhen(failure.at)}: {failure.message}
      {data ? ` (showing the data of ${formatWhen(data.generated_at)})` : ""}
    </p>
  ) : null;
  if (!data) return note ?? <p>Loading collection status…</p>;
  const c = data.collector;
  return (
    <details data-testid="pt-collection">
      <summary>Collection</summary>
      {note}
      <p data-testid="pt-coll-collector" data-state={c.state}>
        Collector {COLLECTOR_PHRASE[c.state]}
        {c.last_tick ? ` · last tick ${formatWhen(c.last_tick)}` : ""}
        {c.placement ? ` · ${c.placement === "process" ? "own process" : "inside the API"}` : ""}
        {c.last_error ? ` · last error ${c.last_error}` : ""}
        {c.last_notice ? ` · last notice ${c.last_notice}` : ""}
      </p>
      <button type="button" onClick={load} data-testid="pt-coll-refresh">Refresh</button>
      {data.bar_sources.map((s) => (
        <table key={s.source_id} data-testid={`pt-coll-source-${s.source_id}`} data-state={s.state}>
          <caption>
            {s.label}: {SOURCE_STATE_PHRASE[s.state]}
            {s.unavailable_since ? ` since ${formatWhen(s.unavailable_since)}` : ""}
            {s.last_success_at ? ` · last sweep ${formatWhen(s.last_success_at)}` : ""}
          </caption>
          {HEAD}
          <tbody>
            <IntervalRows prefix={s.source_id} rows={s.intervals} />
          </tbody>
        </table>
      ))}
      {data.conversion.map((q) => (
        <table key={q.quote} data-testid={`pt-coll-fx-${q.quote}`}>
          <caption>
            {q.quote} to US dollar: {q.source_id ? `${q.source_id} ${q.market}` : "conversion unavailable"}
          </caption>
          {HEAD}
          <tbody>
            <IntervalRows prefix={`fx-${q.quote}`} rows={q.intervals} />
          </tbody>
        </table>
      ))}
      <table data-testid="pt-coll-budget">
        <caption>Exchange request budget (this program&apos;s share of each limit)</caption>
        <thead>
          <tr>
            <th>Host</th>
            <th>Used / share</th>
            <th>This month</th>
            <th>Halted until</th>
          </tr>
        </thead>
        <tbody>
          {data.budget.map((h) => (
            <tr key={h.host} data-testid={`pt-coll-host-${h.host}`} data-halted={h.halted_until ? "yes" : "no"}>
              <td>{h.host}</td>
              <td>{h.used} / {h.share} {h.unit} per {h.window_seconds} s</td>
              <td>{h.month_share !== null ? `${h.month_used} / ${h.month_share}` : ""}</td>
              <td>{h.halted_until ? formatWhen(h.halted_until) : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
