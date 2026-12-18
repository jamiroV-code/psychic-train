"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { fetchSupplyEvidence, fetchSupplyRevisions, fetchSupplyUnlocks } from "@/lib/api/pair-trading/supply";
import { EvidenceBlock } from "@/components/pair-trading/supply/EvidenceBlock";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { VALUE_STATE_PHRASE, valueReason } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type {
  CurationState,
  KindCode,
  Measured,
  RevisionValue,
  SupplyRevisionsResponse,
  SupplyEvidenceResponse,
  SupplyUnlocksResponse,
  UnlockEvent,
  UnlockRevision,
} from "@/lib/types/pair-trading/supply";

// Plain tables in the section's Paper/Dusk tokens (pt-table, pt-muted): no size-based colour, no countdown.
const CELL = { padding: "3px 10px", textAlign: "left" as const, borderBottom: "1px solid var(--sh-rule-soft)",
               verticalAlign: "top" as const };
const NUM = { ...CELL, textAlign: "right" as const, whiteSpace: "nowrap" as const };
const TOKENS = new Intl.NumberFormat("en-US", { maximumFractionDigits: 8 });
const USD = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

const KIND_PHRASE: Record<KindCode, string> = {
  "one-off": "one-off release",
  "step-change": "step change",
  "continuous-emission": "continuous emission",
  "as-published": "as published",
};

const CHANGE_PHRASE: Record<UnlockRevision["change"], string> = {
  moved: "date changed",
  resized: "amount changed",
  added: "added",
  removed: "removed",
};

type MeasureKey = "pct_circulating" | "pct_max_supply" | "usd_value" | "usd_vs_average_daily_volume";
const MEASURES: [MeasureKey, string][] = [
  ["pct_circulating", "% of circulating supply"],
  ["pct_max_supply", "% of maximum supply (fully diluted)"],
  ["usd_value", "US-dollar value"],
  ["usd_vs_average_daily_volume", "vs average daily volume"],
];

/** "10000000" -> "10,000,000"; exact decimal strings keep their digits. */
function tokens(v: string): string {
  const [whole, frac] = v.split(".");
  return TOKENS.format(BigInt(whole)) + (frac ? `.${frac}` : "");
}

function curationLine(c: CurationState, recordedOn: string | null): string {
  const none = "no unlock schedule in the source: ";
  switch (c.reason) {
    case "has-schedule":
      return `Schedule from the project's own documents, recorded in the archive on ${recordedOn ?? "no date"}`;
    case "continuous-emission":
      return `Continuous issuance: no dated unlock event; yearly rows below (recorded ${recordedOn ?? "no date"})`;
    case "no-schedule-published":
      return `${none}no unlock schedule published by the project (checked ${c.checked_at ?? "no date"})`;
    case "not-yet-researched":
      return `${none}not yet researched`;
    case "awaiting-review":
      return `${none}awaiting review`;
    case "no-file":
      return `${none}no schedule file for this coin`;
    case "source-not-approved":
      return `${none}source not approved for display`;
  }
}

/** PT-Supply-PIT (UI-41): a past unlock valued at the last close before it says so; an unlock still ahead (or one
 *  dated only to the month) keeps the close-date label "not as of the event". Rates carry no event date. */
function valuationNote(m: Measured): string {
  if (!("event_id" in m) || !("date" in m)) return "";
  return "valued_at_event" in m && m.valued_at_event ? " (the last close before the event)" : ", not as of the event";
}

/** One measure: value with its source and date, or its state phrase with the reason. */
function measureText(key: MeasureKey, m: Measured, perYear: boolean): string {
  const v: Sourced<number> = m[key];
  if (v.value === null) return `${VALUE_STATE_PHRASE[v.state]}${v.reason ? `: ${valueReason(v.reason)}` : ""}`;
  const suffix = perYear ? " per year" : "";
  const flag = v.state === "ok" ? "" : ` (${VALUE_STATE_PHRASE[v.state]}${v.reason ? `: ${valueReason(v.reason)}` : ""})`;
  if (key === "pct_circulating" || key === "pct_max_supply") {
    return `${v.value.toFixed(3)}%${suffix} · via CoinGecko ${m.inputs.supply_date ?? ""}${flag}`;
  }
  if (key === "usd_value") {
    return `US$${USD.format(v.value)}${suffix} · ${m.inputs.venue ?? ""} close ${m.inputs.price_date ?? ""}${flag}`
      + valuationNote(m);
  }
  return `${v.value.toFixed(3)} × ${m.inputs.days_used ?? ""}-day average daily volume`
    + ` (${m.inputs.window_start ?? ""} to ${m.inputs.window_end ?? ""}, ${m.inputs.venue ?? ""})${flag}`;
}

function MeasureCells({ id, m, perYear }: { id: string; m: Measured; perYear: boolean }) {
  return (
    <>
      {MEASURES.map(([key]) => (
        <td key={key} style={CELL} data-testid={`pt-supply-m-${id}-${key}`} data-state={m[key].state}>
          {measureText(key, m, perYear)}
        </td>
      ))}
    </>
  );
}

function flagsText(e: UnlockEvent): ReactNode {
  if (e.flag_basis === null) return "none stated";
  const parts = [];
  if (e.treasury_transfer !== null) parts.push(`treasury transfer: ${e.treasury_transfer ? "yes" : "no"}`);
  if (e.relocked !== null) parts.push(`re-locked: ${e.relocked ? "yes" : "no"}`);
  return (
    <>
      {parts.join("; ")} · project statement{" "}
      {e.flag_source_url && <a href={e.flag_source_url} rel="noreferrer" target="_blank">link</a>}
    </>
  );
}

function dateText(e: UnlockEvent): string {
  return e.date_precision === "day" ? e.date : `${e.date} (${e.date_precision}, to ${e.end ?? "no end"})`;
}

function valueText(v: RevisionValue | null): string {
  if (!v) return "";
  if (v.rate_percent !== null || v.rate_base !== null) {
    return `${v.rate_percent ?? "rule only"}% of ${v.rate_base ?? ""}${v.stated_base_amount ? ` ${v.stated_base_amount}` : ""}`;
  }
  return [v.date, v.end ? `to ${v.end}` : null, v.tokens ? tokens(v.tokens) : null,
          v.tokens_per_year ? `${tokens(v.tokens_per_year)} per year` : null].filter(Boolean).join(" ");
}

/** The amount a `resized` record compares: tokens, the yearly rate or the stated rate with its base amount. */
function amountText(v: RevisionValue | null): string {
  if (!v) return "";
  if (v.tokens !== null) return tokens(v.tokens);
  if (v.tokens_per_year !== null) return `${tokens(v.tokens_per_year)} per year`;
  return valueText(v);
}

function revisionText(r: UnlockRevision): string {
  const head = `${CHANGE_PHRASE[r.change]} · first seen ${r.first_seen_on}`;
  const values = r.change === "added" ? `now ${valueText(r.later)}`
    : r.change === "removed" ? `was ${valueText(r.earlier)}`
    : r.change === "moved" ? `${r.earlier?.date ?? ""} → ${r.later?.date ?? ""}`
    : `${amountText(r.earlier)} → ${amountText(r.later)}`;
  const gap = r.gap_days > 0 ? ` · after ${r.gap_days} day${r.gap_days === 1 ? "" : "s"} without archive` : "";
  return `${head} · ${values}${gap}`;
}

export interface SupplyBlockProps {
  symbol: string;
  fetchUnlocks?: (symbol: string) => Promise<SupplyUnlocksResponse>;
  fetchRevisions?: (symbol: string) => Promise<SupplyRevisionsResponse>;
  fetchEvidence?: (symbol: string) => Promise<SupplyEvidenceResponse>;
  /** Changing it reloads the data (the drawer keeps what it has when a reload fails). */
  reloadKey?: number;
}

/** "Unlocks and supply" in the coin drawer (Phase 06 Stage 2a): the archived curated schedule with the four size
 *  measures, yearly rows, stated rates, revisions and the archive days that are missing. The web app computes
 *  nothing; every missing figure shows its state. */
export function SupplyBlock({ symbol, fetchUnlocks = fetchSupplyUnlocks, fetchRevisions = fetchSupplyRevisions,
                              fetchEvidence = fetchSupplyEvidence, reloadKey = 0 }: SupplyBlockProps) {
  const [data, setData] = useState<SupplyUnlocksResponse | null>(null);
  const [revs, setRevs] = useState<SupplyRevisionsResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const shown = useRef<string | null>(null);

  useEffect(() => {
    let live = true;
    if (shown.current !== symbol) {
      setData(null);
      setRevs(null);
      shown.current = symbol;
    }
    const fail = (err: unknown) => {
      if (live) setFailure({ error: toError(err), at: new Date().toISOString() });
    };
    fetchUnlocks(symbol).then((d) => {
      if (!live) return;
      setData(d);
      setFailure(null);
    }).catch(fail);
    fetchRevisions(symbol).then((r) => live && setRevs(r)).catch(fail);
    return () => {
      live = false;
    };
  }, [symbol, fetchUnlocks, fetchRevisions, reloadKey, attempt]);

  return (
    <section aria-label="Unlocks and supply" data-testid="pt-supply-block">
      <h4>Unlocks and supply</h4>
      {failure && (
        <BlockFailed block="Unlock data" error={failure.error} at={failure.at} onRetry={() => setAttempt((n) => n + 1)}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-supply-error" />
      )}
      {!data && !failure && <BlockLoading block="Unlock data" testId="pt-supply-loading" />}
      {data && (
        <div data-testid="pt-supply-unlocks">
          <p data-testid="pt-supply-curation" data-reason={data.curation.reason}>
            {curationLine(data.curation, data.schedule_recorded_on)}
          </p>
          {data.events.length > 0 && (
            <div className="pt-table-scroll">
              <table data-testid="pt-supply-events" className="pt-table" style={{ borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    <th style={CELL}>Date</th>
                    <th style={CELL}>Tokens</th>
                    <th style={CELL}>Recipient (as published)</th>
                    <th style={CELL}>Kind</th>
                    {MEASURES.map(([k, label]) => <th key={k} style={CELL}>{label}</th>)}
                    <th style={CELL}>Flags</th>
                    <th style={CELL}>Project link</th>
                  </tr>
                </thead>
                <tbody>
                  {data.events.map((e) => (
                    <tr key={e.id} data-testid={`pt-supply-event-${e.id}`}>
                      <td style={CELL}>
                        {dateText(e)}
                        {e.reconstructed_from && (
                          <div className="pt-muted" data-testid={`pt-supply-reconstructed-${e.id}`}>
                            reconstructed from the schedule as published on {e.reconstructed_from}
                          </div>
                        )}
                      </td>
                      <td style={NUM} data-testid={`pt-supply-tokens-${e.id}`}>
                        {e.tokens !== null ? tokens(e.tokens) : `${tokens(e.tokens_per_year ?? "0")} per year`}
                      </td>
                      <td style={CELL} data-source-text="" data-testid={`pt-supply-recipient-${e.id}`}>
                        {e.recipient_label ?? "recipients not stated"}
                      </td>
                      <td style={CELL} data-testid={`pt-supply-kind-${e.id}`}>{KIND_PHRASE[e.kind_text]}</td>
                      <MeasureCells id={e.id} m={e} perYear={e.tokens === null} />
                      <td style={CELL} data-testid={`pt-supply-flags-${e.id}`}>{flagsText(e)}</td>
                      <td style={CELL}>
                        <a href={e.source_url} rel="noreferrer" target="_blank">source</a> · checked {e.checked_at}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {data.unclassified > 0 && (
            <p data-testid="pt-supply-unclassified">
              {data.unclassified} event{data.unclassified === 1 ? "" : "s"} shown as published (unclassified):
              the project&apos;s document does not state how the release happens.
            </p>
          )}
          {data.emission_rates.map((r) => (
            <p key={r.id} data-testid={`pt-supply-rate-${r.id}`}>
              Continuous emission {tokens(r.tokens_per_year)} per year from {r.start ?? "no date"}
              {r.end ? ` to ${r.end}` : " (open-ended)"} ·{" "}
              <span data-source-text="">{r.recipient_label ?? "recipients not stated"}</span>
              {" · "}{MEASURES.map(([k, label]) => `${label}: ${measureText(k, r, true)}`).join(" · ")}
            </p>
          ))}
          {data.rate_rows.map((r) => (
            <p key={r.id} data-testid={`pt-supply-issuance-${r.id}`}>
              Stated rate {r.rate_percent !== null ? `${r.rate_percent}% per year` : "(rule only)"} since {r.valid_from}:{" "}
              <q data-source-text="">{r.rate_text ?? ""}</q>{" · "}
              {r.issuance_per_year_calculated.value !== null
                ? `${tokens(r.issuance_per_year_calculated.value)} per year, ${r.label ?? ""}`
                : `${VALUE_STATE_PHRASE[r.issuance_per_year_calculated.state]}: ${valueReason(r.issuance_per_year_calculated.reason)}`}
              {" · "}<a href={r.source_url} rel="noreferrer" target="_blank">source</a> · checked {r.checked_at}
            </p>
          ))}
        </div>
      )}
      {revs && (
        <div data-testid="pt-supply-revisions">
          <h5>Schedule changes found in the archive</h5>
          {revs.revisions.length === 0 ? (
            <p>No change between archived days{revs.first_effective_on ? ` since ${revs.first_effective_on}` : ""}.</p>
          ) : (
            <ul>
              {revs.revisions.map((r) => (
                <li key={`${r.id}-${r.change}`} data-testid={`pt-supply-rev-${r.id}-${r.change}`}>{revisionText(r)}</li>
              ))}
            </ul>
          )}
          {revs.gaps.length > 0 && (
            <ul>
              {revs.gaps.map((g) => (
                <li key={g.start} data-testid={`pt-supply-gap-${g.start}`} data-kind={g.kind}>
                  {g.kind === "archive_gap" ? "archive gap" : "entry not effective (awaiting review)"}: {g.start} to {g.end}{" "}
                  ({g.days} day{g.days === 1 ? "" : "s"}, not filled)
                </li>
              ))}
            </ul>
          )}
          {revs.last_archive_on && (
            <p data-testid="pt-supply-last-archive">
              Archive read through {revs.last_archive_on}; later days are not compared.
            </p>
          )}
        </div>
      )}
      <EvidenceBlock symbol={symbol} fetchEvidence={fetchEvidence} reloadKey={reloadKey} />
    </section>
  );
}
