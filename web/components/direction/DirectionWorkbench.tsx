"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLiveData } from "@/components/screener/LiveProvider";
import * as api from "@/lib/api/direction";
import { fetchPerpHandover } from "@/lib/api/perp";
import type { DirectionConfig, DirectionHistory, DirectionInput, DirectionLane, DirectionLaneResult, DirectionReading, DirectionSnapshot } from "@/lib/types/direction";
import type { PerpHandoverResponse } from "@/lib/types/perp";
import { DirectionDial } from "./DirectionDial";
import { DirectionConfigEditor } from "./DirectionConfigEditor";

const LANES: DirectionLane[] = ["cycle", "htf", "mtf", "ltf"];
const PERIOD_LABELS: Record<DirectionLane, string> = { cycle: "Broadest context", htf: "Higher-timeframe · dated evidence", mtf: "Closed weekly observations", ltf: "Closed daily observations" };
const errorText = (error: unknown) => error instanceof Error ? error.message : "Request failed";
function label(reading: DirectionReading | null | undefined, lane?: DirectionLane): string {
  return reading == null ? "No current reading" : reading === 1 ? lane === "cycle" ? "Bull" : "Bullish" : reading === -1 ? lane === "cycle" ? "Bear" : "Bearish" : "Neutral";
}
function statusText(status?: string) { return (status ?? "loading").replaceAll("-", " "); }
function time(value: string | null | undefined) { return value ? `${value.replace("T", " ").replace("Z", "")} UTC` : "No recorded time"; }
function observationValue(source: { id: string; value: number | null }) {
  return source.value === null ? "Unavailable" : source.id === "justowling_htf_bottom_evidence" ? source.value.toFixed(1) : String(source.value);
}

function RuleBreakdown({ result }: { result: DirectionLaneResult }) {
  return <>
    <p>{result.reason ?? "Calculated only from your confirmed input readings and this saved configuration."}</p>
    {result.baseline !== null && <p>Own-input balance <strong>{result.baseline.toFixed(4)}</strong>{result.balance !== null && <> → resulting balance <strong>{result.balance.toFixed(4)}</strong></>}. Decision boundary ±{result.boundary ?? "unresolved"}. Rule balances, not probabilities.</p>}
    {result.cycle_context && <p>Cycle {label(result.cycle_context.reading, "cycle")} · influence {result.cycle_context.influence} · accepted observations through {result.cycle_context.data_day}. The Cycle confirmation identifiers are retained in history.</p>}
    {!!result.contributions.length && <ul>{result.contributions.map(c => <li key={c.id}>{c.source_id}: {label(c.reading)} × weight {c.weight}; normalised term {c.weighted_term.toFixed(4)}. Observation {c.data_day}; confirmed {time(c.confirmed_at_utc)}.</li>)}</ul>}
  </>;
}

function InputReview({ input, busy, onDecide }: { input: DirectionInput; busy: boolean; onDecide: (input: DirectionInput, action: "confirm" | "reject" | "revoke", reading: DirectionReading | null) => void }) {
  const [chosen, setChosen] = useState("");
  function confirm(event: FormEvent<HTMLFormElement>) { event.preventDefault(); if (chosen !== "") onDecide(input, "confirm", Number(chosen) as DirectionReading); }
  return <article className="direction-input-card" data-testid={`direction-input-${input.id}`}>
    <header><div><p className="eyebrow">{input.lane.toUpperCase()} · {input.source.period_label}</p><h4>{input.source.label}</h4></div><span className="direction-state">{input.contribute ? `Weight ${input.weight}` : "Watched · excluded"}</span></header>
    <p className="direction-observation"><strong title={input.source.id === "justowling_htf_bottom_evidence" ? `Unrounded input: ${input.source.value}` : undefined}>{observationValue(input.source)}</strong> {input.source.value === null ? "" : input.source.unit}<span>Source observation {input.source.data_day ?? "unavailable"} · {input.source.status}</span></p>
    <p>{input.source.source}. {input.source.transform}. Staleness limit {input.source.staleness_limit_days} days.</p>
    {input.source_id === "justowling_htf_bottom_evidence" && <p><Link href="/bitcoin-context">Open Bitcoin Context evidence and sources →</Link></p>}
    {input.reason && <p className="direction-warning">{input.reason}</p>}
    <div className="direction-reading-comparison"><div><span>Owner-confirmed reading</span><strong>{input.confirmed ? label(input.confirmed.reading) : "Not confirmed"}</strong>{input.confirmed && <small>Observation {input.confirmed.source.data_day} · confirmed {time(input.confirmed.confirmed_at_utc)}<br />Accepted value {observationValue(input.confirmed.source)} {input.confirmed.source.unit}</small>}</div>
      <div><span>{input.suggestion ? "Threshold suggestion" : "Suggestions disabled"}</span><strong>{input.suggestion_reading === null ? "No suggestion" : label(input.suggestion_reading)}</strong><small>{input.rejected_quiet ? "Rejected · quiet until this suggestion/observation changes" : input.pending ? "Pending · never auto-accepted" : input.observation_changed ? "New observation · your accepted reading is unchanged" : "Separate from your confirmation"}</small></div></div>
    <form onSubmit={confirm} className="direction-actions"><label>Your reading<select required value={chosen} onChange={e => setChosen(e.target.value)} disabled={busy || input.source.status !== "ok"}><option value="">Choose explicitly</option><option value="1">Bullish</option><option value="0">Neutral</option><option value="-1">Bearish</option></select></label><button type="submit" disabled={busy || input.source.status !== "ok" || chosen === ""}>Confirm input reading</button>
      {input.pending && <button type="button" disabled={busy || input.source.status !== "ok"} onClick={() => onDecide(input, "reject", null)}>Reject this suggestion</button>}
      {input.confirmed && <button type="button" disabled={busy} onClick={() => onDecide(input, "revoke", null)}>Revoke input reading</button>}
    </form>
  </article>;
}

export function DirectionWorkbench() {
  const [data, setData] = useState<DirectionSnapshot | null>(null);
  const [error, setError] = useState("");
  const [perp, setPerp] = useState<PerpHandoverResponse | null>(null);
  const [perpError, setPerpError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [selected, setSelected] = useState<DirectionLane | "perp">("cycle");
  const [notice, setNotice] = useState("");
  const [history, setHistory] = useState<DirectionHistory | null>(null);
  const [historyError, setHistoryError] = useState("");
  const [historyBusy, setHistoryBusy] = useState(false);
  const generation = useRef(0);
  const historyGeneration = useRef(0);
  const inFlight = useRef(false);
  const { dataVersion } = useLiveData();

  async function load() {
    const token = ++generation.current;
    setLoading(true); setError(""); setPerpError("");
    const results = await Promise.allSettled([api.fetchDirection(), fetchPerpHandover()] as const);
    if (token !== generation.current) return;
    const [direction, handover] = results;
    if (direction.status === "fulfilled") setData(direction.value);
    else { setData(null); setError(errorText(direction.reason)); }
    if (handover.status === "fulfilled") {
      const value = handover.value;
      if (!Array.isArray(value.entries) || (value.status === "confirmed" && value.entries.length === 0)) { setPerp(null); setPerpError("Invalid Perp hand-over response"); }
      else setPerp(value);
    } else { setPerp(null); setPerpError(errorText(handover.reason)); }
    setLoading(false);
  }
  useEffect(() => { void load(); return () => { generation.current++; historyGeneration.current++; }; }, [dataVersion]);

  async function perform(action: () => Promise<unknown>, success: string): Promise<boolean> {
    if (inFlight.current) return false;
    inFlight.current = true; setBusy(true); setNotice("");
    try {
      await action();
      historyGeneration.current++; setHistory(null); setHistoryError(""); setHistoryBusy(false);
      await load(); setNotice(success); return true;
    } catch (cause) { setNotice(errorText(cause)); return false; }
    finally { inFlight.current = false; setBusy(false); }
  }
  function decide(input: DirectionInput, action: "confirm" | "reject" | "revoke", reading: DirectionReading | null) {
    if (!data) return;
    void perform(() => api.decideDirectionInput(data.revision, input.id, input.source.token, action, reading), `Input ${action === "confirm" ? "confirmed" : action === "reject" ? "suggestion rejected" : "reading revoked"}. History preserved.`);
  }
  async function save(revision: string, config: DirectionConfig) {
    return perform(() => api.configureDirection(revision, config), "Model configuration saved as an immutable version. No input was auto-confirmed.");
  }
  async function loadHistory(older = false) {
    if (historyBusy) return;
    const token = ++historyGeneration.current;
    setHistoryBusy(true); setHistoryError("");
    try {
      const next = await api.fetchDirectionHistory(older ? history?.next_before ?? undefined : undefined);
      if (token === historyGeneration.current) setHistory(current => older && current ? { entries: [...current.entries, ...next.entries], next_before: next.next_before } : next);
    } catch (cause) { if (token === historyGeneration.current) setHistoryError(errorText(cause)); }
    finally { if (token === historyGeneration.current) setHistoryBusy(false); }
  }
  const current = selected === "perp" ? null : data?.lanes[selected];
  const laneInputs = data?.inputs.filter(i => i.lane === selected) ?? [];
  const prior = selected === "perp" ? null : data?.prior_readings[selected];
  return <section className="direction-workbench" aria-labelledby="direction-title" data-testid="direction-workbench">
    <header className="direction-section-head"><div><p className="eyebrow">The observatory · three temporal layers</p><h2 id="direction-title">The direction instrument</h2><p>Broad context. Independent horizon evidence. A separate shortest-term trigger.</p></div><div className="direction-actions"><button disabled={loading || busy || editing} onClick={() => { setNotice(""); void load(); }}>Reload readings</button><button disabled={!data || loading || busy} onClick={() => setEditing(value => !value)}>{editing ? "Close configuration" : data?.config ? "Edit model" : "Configure model"}</button></div></header>
    {error && <p className="direction-warning" role="alert">Direction system unavailable: {error}. No current reading is inferred.</p>}
    <p className="direction-load-state" role="status">{loading ? "Reading local model state and eligible Perp hand-over…" : data ? data.config ? `${data.config.name} · source observations retain their own dates` : "First use · choose your source inputs and rules, then explicitly confirm readings." : "Read failed · reload to try again."}</p>
    <div className="direction-overview" aria-busy={loading}>
      <DirectionDial lanes={data?.lanes ?? null} selected={selected} />
      <div className="direction-ledger">
        <p className="direction-order"><span>01 Cycle</span><span>02 Horizons</span><span>03 Perp</span></p>
        <button className="direction-lane direction-lane--cycle" aria-pressed={selected === "cycle"} onClick={() => setSelected("cycle")}><span><small>CYCLE</small><span>{PERIOD_LABELS.cycle}</span></span><span><strong>{label(data?.lanes.cycle.reading, "cycle")}</strong><small>{statusText(data?.lanes.cycle.status)}</small></span></button>
        <div className="direction-horizons">{LANES.slice(1).map(lane => <button key={lane} className="direction-lane" aria-pressed={selected === lane} onClick={() => setSelected(lane)}><span><small>{lane === "htf" ? "△" : lane === "mtf" ? "□" : "○"} {lane.toUpperCase()}</small><span>{PERIOD_LABELS[lane]}</span></span><span><strong>{label(data?.lanes[lane].reading, lane)}</strong><small>{statusText(data?.lanes[lane].status)}{data?.lanes[lane].data_day ? ` · ${data.lanes[lane].data_day}` : ""}</small></span></button>)}</div>
        <button className="direction-lane direction-lane--perp" aria-pressed={selected === "perp"} onClick={() => setSelected("perp")}><span><small>PERP</small><span>Shortest trigger · BTC</span></span><span><strong>{perpError ? "Feed unavailable" : perp?.status === "history unreadable" ? "History unreadable" : perp?.status === "confirmed" ? `${perp.entries.length} confirmed ${perp.entries.length === 1 ? "reading" : "readings"}` : perp ? "No confirmed reading" : "Loading hand-over"}</strong><small>Confirmed and approved sources only</small></span></button>
        <p className="direction-ledger-note">Hand size denotes temporal scope, never strength or confidence. Perp never rewrites the upper readings.</p>
      </div>
    </div>
    <section className="direction-inspector" aria-label="Selected direction reading">
      <header className="direction-section-head"><div><p className="eyebrow">Reading inspector</p><h3>{selected.toUpperCase()} {current ? `· ${label(current.reading, selected as DirectionLane)}` : "· source hand-over"}</h3></div>{data?.config_version && <span className="direction-version" title={data.config_version}>Rules {data.config_version.slice(0, 12)}</span>}</header>
      {selected === "perp" ? <div className="direction-perp">
        {perpError && <p role="alert">Perp feed unavailable: {perpError}. A missing endpoint or failed request is not a neutral reading.</p>}
        {perp?.status === "history unreadable" && <p role="alert">Perp history unreadable. No entry is eligible; preserve the original history for manual recovery.</p>}
        {perp?.status === "no confirmed perp reading" && <p>no confirmed perp reading. Models must be explicitly confirmed and separately approved in the Perp workbench before they can appear here.</p>}
        {perp?.status === "confirmed" && <ul className="direction-perp-entries">{perp.entries.map(e => <li key={e.model_id}><strong>{e.model_name} · {e.reading}</strong><span>Source model {e.model_id} · confirmed version {e.model_version}</span><span>Data day {e.data_day} · owner confirmation {time(e.confirmed_at_utc)}</span><small>A dated owner confirmation, not a newly generated signal. Models remain separate; no expiry or combined score is invented here.</small></li>)}</ul>}
        <Link href="/perp">Open Perp models and local decisions →</Link>
      </div> : current ? <>
        <RuleBreakdown result={current} />
        {selected === "htf" && <p><Link href="/bitcoin-context">Explore Bitcoin Context · optional HTF evidence →</Link></p>}
        {current.reading === null && prior && <p className="direction-warning">Prior recorded result: {label(prior.result.reading, selected)} · oldest input observation {prior.result.data_day}. Recorded {time(prior.recorded_at_utc)} under rules {prior.config_version.slice(0, 12)}. Not a current reading.</p>}
        {!laneInputs.length && <p>No inputs configured for this lane. Open the model editor to select real observations; there is no fallback classification.</p>}
        {laneInputs.map(input => <InputReview key={`${input.id}:${input.source.token}`} input={input} busy={busy || loading || editing} onDecide={decide} />)}
      </> : <p>{loading ? "Loading source and confirmation evidence…" : "Current model state could not be read."}</p>}
    </section>
    <p className="direction-action-notice" role="status">{busy ? "Saving explicit owner action…" : notice}</p>
    {editing && data && <DirectionConfigEditor snapshot={data} busy={busy} onSave={save} onCancel={() => setEditing(false)} />}
    <details className="direction-library"><summary>Real source library {data ? `· ${data.catalogue.length} observations` : ""}</summary><p>Cache-only observations, with their own completed-period and release-lag rules. No interpolation or provider acquisition. An unavailable source is not a zero value.</p>{data && <div className="table-scroll" tabIndex={0} role="region" aria-label="Direction source observations"><table><caption>Numeric input observations, not model conclusions</caption><thead><tr><th>Source / period</th><th>Observation</th><th>As of</th><th>State</th></tr></thead><tbody>{data.catalogue.map(source => <tr key={source.id}><th scope="row">{source.label}<small>{source.period_label}<br />{source.source}</small></th><td title={source.id === "justowling_htf_bottom_evidence" ? `Unrounded input: ${source.value}` : undefined}>{observationValue(source)}{source.value === null ? "" : ` ${source.unit}`}</td><td>{source.data_day ?? "No observation"}</td><td>{source.status}<small>{source.reason ?? source.transform}</small></td></tr>)}</tbody></table></div>}</details>
    <details className="direction-history" onToggle={e => { if (e.currentTarget.open && !history && !historyBusy) void loadHistory(); }}><summary>Immutable model history</summary><p>Configuration versions, observations and explicit decisions remain machine-local. Previous results are not rewritten.</p>{historyError && <p role="alert">History unavailable: {historyError}</p>}{historyBusy && <p role="status">Reading history…</p>}{history && !history.entries.length && <p>No recorded model configuration or input decisions yet.</p>}{history?.entries.map(entry => <article key={entry.revision} className="direction-history-entry"><h4>{entry.event} · {time(entry.recorded_at_utc)}</h4><p>{entry.detail.input_id ? `Input ${entry.detail.input_id} · ` : ""}Rules {entry.config_version?.slice(0, 12) ?? "not configured"}</p><dl>{LANES.map(lane => <div key={lane}><dt>{lane.toUpperCase()}</dt><dd>{label(entry.snapshot.lanes[lane].reading, lane)} · {statusText(entry.snapshot.lanes[lane].status)}</dd></div>)}</dl><details><summary>Exact saved rules and source evidence</summary><pre tabIndex={0}>{JSON.stringify(entry, null, 2)}</pre></details></article>)}{historyError && <button disabled={historyBusy} onClick={() => void loadHistory()}>Reload history</button>}{history?.next_before && <button disabled={historyBusy} onClick={() => void loadHistory(true)}>Older records</button>}</details>
    <footer className="direction-footnote"><span>{data ? `Read ${time(data.generated_utc)} · not the source observation date` : "No model snapshot available"}</span><button disabled={!data || busy || loading || editing} onClick={() => { if (data) void perform(() => api.recordDirectionRefresh(data.revision), "Source/suggestion snapshot recorded. Confirmed readings were not replaced."); }}>Record source snapshot</button></footer>
  </section>;
}
