"use client";

import { useCallback, useEffect, useState, type CSSProperties } from "react";
import { fetchCollection } from "@/lib/api/pair-trading/collection";
import { SOURCE_STATE_PHRASE, VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { SourceState, Sourced, ValueState } from "@/lib/types/pair-trading/common";
import type { CollectionResponse, CollectorStatus, IntervalCoverage } from "@/lib/types/pair-trading/collection";

export interface CollectionStatusProps {
  fetchData?: () => Promise<CollectionResponse>;
}

const COLLECTOR_PHRASE: Record<CollectorStatus["state"], string> = {
  running: "running",
  "not-running": "not running",
  "not-started": "not started",
};

/** The value state a source heading already states, so a cell in that state shows its value alone. */
const HEADING_VALUE_STATE: Record<SourceState, ValueState> = {
  ok: "ok",
  stale: "stale",
  unavailable: "source-unavailable",
  "not-approved": "source-not-approved",
  "not-collected-yet": "not-collected-yet",
};

// Inline styles, as the other pair-trading components (CoinDetail, SelectionBar): plain tables, no colour.
const TABLE: CSSProperties = { borderCollapse: "collapse", margin: "4px 0 16px" };
const CAPTION: CSSProperties = { captionSide: "top", textAlign: "left", fontWeight: 600, padding: "4px 0" };
const CELL: CSSProperties = { padding: "2px 20px 2px 0", textAlign: "left", verticalAlign: "top" };
const NUM: CSSProperties = { ...CELL, textAlign: "right" };
const HEAD_CELL: CSSProperties = { ...CELL, fontWeight: 600, whiteSpace: "nowrap" };
const HEAD_NUM: CSSProperties = { ...NUM, fontWeight: 600, whiteSpace: "nowrap" };
const FULL_TEXT: CSSProperties = { whiteSpace: "pre-wrap", wordBreak: "break-all", margin: "4px 0 0" };
const REASON_MAX = 140;

/** B-l (CR-P06-REASON): one fixed phrase per closed reason code (`PAIR_TRADING_CLOSED_CODES`); an unknown code reads
 *  "unclassified error". Counts and free text stay in the status file and the log. */
export const REASON_PHRASE: Record<string, string> = {
  ok: "",
  not_started: "not started",
  collector_stopped: "collector stopped",
  heartbeat_stale: "collector heartbeat late",
  missing_api_key: "API key missing",
  rate_limited: "rate limited",
  monthly_budget_reached: "monthly request budget reached",
  budget_exhausted: "request share used up",
  halted: "requests halted",
  source_unavailable: "source unavailable",
  source_stale: "source data old",
  source_not_approved: "source not approved",
  archive_gap: "archive gap",
  archive_flagged: "review needed",
  unreadable_store: "stored file unreadable",
  timeout: "timed out",
  network_error: "network error",
  http_4xx: "request refused (HTTP 4xx)",
  http_5xx: "source server error (HTTP 5xx)",
  corrupt_telemetry: "status file unreadable",
  unknown_error: "unclassified error",
};

export function reasonPhrase(code: string | null | undefined): string {
  if (!code) return "";
  return Object.prototype.hasOwnProperty.call(REASON_PHRASE, code) ? REASON_PHRASE[code] : "unclassified error";
}

/** A missing figure reads its state phrase, never a bare 0; a carried value names its state only when the source
 *  heading does not already say it. */
function cell<T>(v: Sourced<T>, heading: ValueState, show: (x: T) => string = String): string {
  if (v.value === null) return VALUE_STATE_PHRASE[v.state];
  const base = show(v.value);
  if (v.state === heading || v.state === "ok") return base;
  if (v.state === "source-unavailable") return `${base} (source unavailable since ${formatWhen(v.unavailable_since)})`;
  return `${base} (${VALUE_STATE_PHRASE[v.state]})`;
}

const allMissing = (rows: IntervalCoverage[]) =>
  rows.every((r) => r.first_bar.value === null && r.last_bar.value === null && r.gap_count.value === null);

/** " (no bars for 1m, 15m)" or " (identity unverified for 1m)": the state of every interval of a source without bars. */
function missingNote(rows: IntervalCoverage[], headingPhrase: string): string {
  const groups = new Map<string, string[]>();
  for (const r of rows) {
    const phrase = VALUE_STATE_PHRASE[r.last_bar.state];
    groups.set(phrase, [...(groups.get(phrase) ?? []), r.interval]);
  }
  const parts = [...groups].map(([p, ivs]) => `${p === headingPhrase ? "no bars" : p} for ${ivs.join(", ")}`);
  return ` (${parts.join("; ")})`;
}

/** "2026-11-20T21:50:12Z: bars-1m: OSError: ... 'C:\\a\\b\\f.parquet'" -> time, job and a short reason: the exception
 *  type and message when there is one, file paths cut to the file name, at most `REASON_MAX` characters. */
export function shortEntry(text: string): { at: string | null; job: string | null; reason: string } {
  const timed = /^(\d{4}-\d{2}-\d{2}T[\d:.]+Z): ([\s\S]*)$/.exec(text);
  const at = timed ? timed[1] : null;
  let rest = timed ? timed[2] : text;
  const jobbed = /^([\w.-]+): ([\s\S]*)$/.exec(rest);
  const job = jobbed ? jobbed[1] : null;
  rest = jobbed ? jobbed[2] : rest;
  const exc = /\b([A-Z]\w*(?:Error|Exception|Timeout))\b[\s\S]*$/.exec(rest);
  let reason = (exc ? exc[0] : rest)
    .replace(/'?[A-Za-z]:(?:\\+[^\\'"\s]+)*\\+([^\\'"\s]+)'?/g, "$1")   // also a repr's doubled backslashes
    .replace(/'?(?:\/[^/'"\s]+)+\/([^/'"\s]+)'?/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
  if (reason.length > REASON_MAX) reason = `${reason.slice(0, REASON_MAX - 1)}…`;
  return { at, job, reason };
}

function EntryLine({ label, text, testId }: { label: string; text: string; testId: string }) {
  const e = shortEntry(text);
  return (
    <details data-testid={testId}>
      <summary>
        {label} {e.at ? formatWhen(e.at) : ""} · {e.job ? `${e.job}: ` : ""}{e.reason}
      </summary>
      <p style={FULL_TEXT}>{text}</p>
    </details>
  );
}

function CoverageTable({ testId, prefix, caption, heading, rows }: {
  testId: string; prefix: string; caption: string; heading: ValueState; rows: IntervalCoverage[];
}) {
  return (
    <table data-testid={testId} style={TABLE}>
      <caption style={CAPTION}>{caption}</caption>
      <thead>
        <tr>
          <th scope="col" style={HEAD_CELL}>Interval</th>
          <th scope="col" style={HEAD_NUM}>Coins covered</th>
          <th scope="col" style={HEAD_CELL}>First bar</th>
          <th scope="col" style={HEAD_CELL}>Newest bar</th>
          <th scope="col" style={HEAD_NUM}>Gaps</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={`${prefix}-${r.interval}`} data-testid={`pt-coll-${prefix}-${r.interval}`}
              data-state={r.last_bar.state}>
            <th scope="row" style={HEAD_CELL}>{r.interval}</th>
            <td style={NUM}>{r.covered} of {r.total}</td>
            <td style={CELL}>{cell(r.first_bar, heading, formatWhen)}</td>
            <td style={CELL}>{cell(r.last_bar, heading, formatWhen)}</td>
            <td style={NUM}>{cell(r.gap_count, heading)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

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
      </p>
      {c.last_error ? <EntryLine label="Last error" text={c.last_error} testId="pt-coll-last-error" /> : null}
      {c.last_notice ? <EntryLine label="Last notice" text={c.last_notice} testId="pt-coll-last-notice" /> : null}
      <button type="button" onClick={load} data-testid="pt-coll-refresh">Refresh</button>
      {data.bar_sources.map((s) => {
        const heading = `${s.label}: ${SOURCE_STATE_PHRASE[s.state]}`
          + (s.unavailable_since ? ` since ${formatWhen(s.unavailable_since)}` : "")
          + (s.last_success_at ? ` · last sweep ${formatWhen(s.last_success_at)}` : "");
        if (allMissing(s.intervals)) {
          return (
            <p key={s.source_id} data-testid={`pt-coll-source-${s.source_id}`} data-state={s.state}>
              {heading}{missingNote(s.intervals, SOURCE_STATE_PHRASE[s.state])}
            </p>
          );
        }
        return (
          <CoverageTable key={s.source_id} testId={`pt-coll-source-${s.source_id}`} prefix={s.source_id}
                         caption={heading} heading={HEADING_VALUE_STATE[s.state]} rows={s.intervals} />
        );
      })}
      {data.conversion.map((q) => {
        const src = data.sources.find((s) => s.source_id === q.source_id);
        const heading = `${q.quote} to US dollar: ${q.source_id ? `${q.source_id} ${q.market}` : "conversion unavailable"}`
          + (src ? ` · ${SOURCE_STATE_PHRASE[src.state]}` : "")
          + (src?.unavailable_since ? ` since ${formatWhen(src.unavailable_since)}` : "")
          + (src?.last_success_at ? ` · last sweep ${formatWhen(src.last_success_at)}` : "")
          + (reasonPhrase(src?.reason) ? ` · ${reasonPhrase(src?.reason)}` : "");
        if (allMissing(q.intervals)) {
          return (
            <p key={q.quote} data-testid={`pt-coll-fx-${q.quote}`}>
              {heading}{missingNote(q.intervals, "")}
            </p>
          );
        }
        return (
          <CoverageTable key={q.quote} testId={`pt-coll-fx-${q.quote}`} prefix={`fx-${q.quote}`} caption={heading}
                         heading={src ? HEADING_VALUE_STATE[src.state] : "ok"} rows={q.intervals} />
        );
      })}
      <table data-testid="pt-coll-budget" style={TABLE}>
        <caption style={CAPTION}>Exchange request budget (this program&apos;s share of each limit)</caption>
        <thead>
          <tr>
            <th scope="col" style={HEAD_CELL}>Host</th>
            <th scope="col" style={HEAD_NUM}>Used / share</th>
            <th scope="col" style={HEAD_NUM}>This month</th>
            <th scope="col" style={HEAD_CELL}>Halted until</th>
          </tr>
        </thead>
        <tbody>
          {data.budget.map((h) => (
            <tr key={h.host} data-testid={`pt-coll-host-${h.host}`} data-halted={h.halted_until ? "yes" : "no"}>
              <th scope="row" style={HEAD_CELL}>{h.host}</th>
              <td style={NUM}>{h.used} / {h.share} {h.unit} per {h.window_seconds} s</td>
              <td style={NUM}>{h.month_share !== null ? `${h.month_used} / ${h.month_share}` : h.window_seconds === 60 ? "no monthly limit (per-minute limit only)" : `no monthly limit (only the per-${h.window_seconds} s limit)`}</td>
              <td style={CELL}>{h.halted_until ? formatWhen(h.halted_until) : "not halted"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
