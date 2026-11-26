"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { fetchBitcoinContext } from "@/lib/api/bitcoin-context";
import type { BitcoinContextResponse, EvidenceHistoryPoint } from "@/lib/types/bitcoin-context";
import styles from "./BitcoinContext.module.css";

const number = (value: number | null, digits = 2) => value === null ? "Unavailable" : value.toLocaleString(undefined, { maximumFractionDigits: digits });
const moment = (value: string | null | undefined) => value ? value.replace(/\.\d+(?=Z$)/, "").replace("T", " ").replace("Z", " UTC") : "Not recorded";
const signed = (value: number | null) => value === null ? "Unavailable" : (value > 0 ? "+" : "") + value.toFixed(3);

function History({ rows }: { rows: EvidenceHistoryPoint[] }) {
  const [range, setRange] = useState("year");
  const [selected, setSelected] = useState<number | null>(null);
  const last = rows.at(-1)?.data_day;
  const lower = last ? new Date(Date.parse(last) - 365 * 86400000).toISOString().slice(0, 10) : "";
  const visible = range === "all" ? rows : rows.filter(p => p.data_day >= lower);
  const index = Math.min(selected ?? visible.length - 1, visible.length - 1);
  const active = visible[index];
  const paths: { path: string; profile: string }[] = [];
  let path = "", profile = "";
  visible.forEach((p, i) => {
    if (p.score === null || p.status !== "ok" || p.profile !== profile) {
      if (path) paths.push({ path, profile });
      path = "";
    }
    profile = p.profile;
    if (p.score !== null && p.status === "ok") {
      const x = visible.length > 1 ? 900 * i / (visible.length - 1) : 450;
      const y = 194 - p.score * 1.78;
      path += (path ? "L" : "M") + x.toFixed(2) + "," + y.toFixed(2);
    }
  });
  if (path) paths.push({ path, profile });
  return <section className={styles.panel} aria-labelledby="context-history-title">
    <div className={styles.sectionHead}><div><p className="eyebrow">Dated observations</p><h2 id="context-history-title">Evidence through time</h2></div><div className={styles.actions} aria-label="History range"><button aria-pressed={range === "year"} onClick={() => { setRange("year"); setSelected(null); }}>1 year</button><button aria-pressed={range === "all"} onClick={() => { setRange("all"); setSelected(null); }}>All retained</button></div></div>
    <p className={styles.note}>Revised-history reconstruction at 12:30 UTC on the following day, using modeled publication lags. Not an as-published backtest. Gaps are unavailable, not zero.</p>
    {visible.length ? <>
      <div className={styles.chart}>
        <div className={styles.axis} aria-hidden="true"><span>100</span><span>50</span><span>0</span></div>
        <svg viewBox="0 0 900 210" preserveAspectRatio="none" role="img" aria-label="Retained evidence scores from zero to one hundred; missing dates and profile transitions are not joined">
          {[16, 105, 194].map(y => <line key={y} x1="0" x2="900" y1={y} y2={y} className={styles.grid} />)}
          {paths.map((p, i) => <path key={i} d={p.path} fill="none" className={styles.trace} strokeDasharray={p.profile === "pre-ETF-14" ? "7 5" : undefined} vectorEffect="non-scaling-stroke" />)}
          {active?.score !== null && active?.score !== undefined && active.status === "ok" && <circle cx={visible.length > 1 ? 900 * index / (visible.length - 1) : 450} cy={194 - active.score * 1.78} r="4" className={styles.cursor} vectorEffect="non-scaling-stroke" />}
        </svg>
      </div>
      <div className={styles.dateAxis}><span>{visible[0].data_day}</span><span>{visible.at(-1)?.data_day}</span></div>
      <label className={styles.historyControl}>Inspect a data day<input type="range" min={0} max={Math.max(0, visible.length - 1)} value={Math.max(0, index)} onChange={e => setSelected(Number(e.target.value))} /></label>
      <output className={styles.historyReadout} aria-live="polite">{active?.data_day} · {number(active?.score ?? null, 1)}{active?.score !== null && active?.score !== undefined ? " / 100" : ""} · {active?.profile} · {active?.status}{active?.reason ? " — " + active.reason : ""}</output>
      <p className={styles.note}>Solid: 16 factors. Dashed: historical pre-ETF 14-factor profile; a different denominator, not equivalent coverage. No fallback to 14 factors after ETF launch.</p>
    </> : <p className={styles.empty}>No retained history yet. Historical gaps and warmups will remain visible after collection.</p>}
  </section>;
}

export function BitcoinContext() {
  const [data, setData] = useState<BitcoinContextResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [filter, setFilter] = useState("");
  const ticket = useRef(0);
  async function load() {
    const current = ++ticket.current;
    setBusy(true); setError("");
    try { const result = await fetchBitcoinContext(); if (ticket.current === current) setData(result); }
    catch (e) { if (ticket.current === current) { setData(null); setError(e instanceof Error ? e.message : "Local evidence could not be read"); } }
    finally { if (ticket.current === current) setBusy(false); }
  }
  useEffect(() => { void load(); return () => { ticket.current++; }; }, []);
  const evidence = data?.evidence;
  const factors = evidence?.components ?? [];
  const filtered = factors.filter(f => (f.label + " " + f.description).toLowerCase().includes(filter.toLowerCase()));
  return <div className={styles.workbench} data-testid="bitcoin-context">
    <header className={styles.pageHead}><div><p className="eyebrow">The observatory · HTF evidence</p><h1>Bitcoin Context</h1><p>Long-horizon evidence. Transparent inputs. Your interpretation.</p></div><button disabled={busy} onClick={() => void load()}>{busy ? "Reading local evidence…" : "Reload retained data"}</button></header>
    {error && <p role="alert" className={styles.warning}>{error}</p>}
    <section className={styles.hero} aria-labelledby="context-score-title" aria-busy={busy}>
      <div><p className="eyebrow">Independent · sixteen-factor method</p><h2 id="context-score-title">Relative bottom evidence</h2><p className={styles.score} data-testid="context-score">{evidence?.score === null || evidence?.score === undefined ? "—" : evidence.score.toFixed(1)}<span>/ 100</span></p><p className={styles.scoreState}>{busy ? "Reading" : data?.status ?? "Unavailable"}{evidence?.score !== null && evidence?.status === "stale" ? " · dated prior, not current" : ""}</p><p className={styles.note}>Higher means more bottom-like evidence under this heuristic. Not a probability, forecast, or trading instruction.</p></div>
      <dl className={styles.facts}><div><dt>Crypto data day</dt><dd>{evidence?.data_day ?? "Unavailable"}</dd></div><div><dt>Factor coverage</dt><dd>{evidence ? evidence.available_weight.toFixed(2) + " / " + evidence.expected_weight.toFixed(2) + " weight" : "Not collected"}</dd></div><div><dt>Membership</dt><dd>{evidence?.profile ?? "No observation"}</dd></div><div><dt>Evaluation cut</dt><dd>{moment(evidence?.evaluated_at)}</dd></div><div><dt>Last collection</dt><dd>{moment(data?.collected_at)}</dd></div><div><dt>Availability basis</dt><dd>{evidence?.availability_basis === "first_seen" ? "Actually first seen" : evidence ? "Modeled lag · revised history" : "Unavailable"}</dd></div></dl>
    </section>
    {(data?.reason || evidence?.reason) && <p className={styles.warning} role="status">{data?.reason ?? evidence?.reason}</p>}
    {evidence?.status !== "ok" && data?.last_valid && <p className={styles.note}>Last valid reconstructed aggregate: {number(data.last_valid.score, 1)} / 100 on {data.last_valid.data_day}, {data.last_valid.profile}. Display only, not a current replacement.</p>}
    <History rows={data?.history ?? []} />
    <section className={styles.panel} aria-labelledby="context-factors-title">
      <div className={styles.sectionHead}><div><p className="eyebrow">Inside the score</p><h2 id="context-factors-title">The evidence ledger</h2></div><label className={styles.search}>Find a factor<input type="search" value={filter} onChange={e => setFilter(e.target.value)} placeholder="Name or definition" /></label></div>
      <p className={styles.note}>One aggregate HTF input, not sixteen independent confirmations. Each applicable factor is required; missing data never becomes a neutral value or a larger weight for the others.</p>
      <p className={styles.note}>On narrow screens, scroll the ledger sideways for evidence, values and dates.</p>
      {factors.length ? <div className={styles.tableScroll} tabIndex={0} role="region" aria-label="Sixteen-factor evidence ledger">
        <table>
          <caption>Normalized evidence is −1 to +1. Raw units and source dates are separate.</caption>
          <thead><tr><th scope="col">Factor / definition</th><th scope="col">Evidence</th><th scope="col">Raw measure</th><th scope="col">Weight</th><th scope="col">Measurement dates</th><th scope="col">State</th></tr></thead>
          <tbody>{filtered.map(f => <tr key={f.id} data-testid={"context-factor-" + f.id}>
            <th scope="row"><details><summary>{f.label}</summary><p>{f.description}</p>{f.reason && <p>{f.reason}</p>}<p>Availability: {f.availability_basis}. Weighted term: {signed(f.contribution)}.</p></details></th>
            <td className={styles.numeric}>{signed(f.value)}</td>
            <td className={styles.numeric}>{f.raw_value === null && f.status === "ok" ? "Composite" : number(f.raw_value, 6)}<small>{f.unit}</small></td>
            <td className={styles.numeric}>{f.weight.toFixed(2)}</td>
            <td>{Object.keys(f.measurement_dates).length ? Object.entries(f.measurement_dates).map(([period, date]) => <span key={period}>{period}: {date}<br /></span>) : f.data_day ?? "Unavailable"}<small>{f.lag_days !== null ? `${Object.keys(f.measurement_dates).length ? "Oldest: " : ""}${f.lag_days} days behind crypto day` : "No measurement date"}</small></td>
            <td><span className={styles.state}>{f.status.replaceAll("_", " ")}</span></td>
          </tr>)}</tbody>
        </table>
        {!filtered.length && <p>No factors match this filter.</p>}
      </div> : <p className={styles.empty}>No factor generation has been retained. The page does not manufacture inputs or start collection.</p>}
    </section>
    <section className={styles.panel} aria-labelledby="context-method-title"><p className="eyebrow">Read the fine print</p><h2 id="context-method-title">Sources & method</h2><div className={styles.methodGrid}>
      <div><h3>Market & chain data</h3><p><a href="https://coinmetrics.io/" target="_blank" rel="noreferrer">Coin Metrics Community</a> daily fixings, not venue OHLC. <a href="https://creativecommons.org/licenses/by-nc/4.0/" target="_blank" rel="noreferrer">CC BY-NC 4.0</a>; noncommercial purpose only.</p><p><a href="https://bitview.space/" target="_blank" rel="noreferrer">Bitview</a> provider-native oracle valuation and <strong>150-day LTH</strong> cohort. <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">CC BY 4.0</a> insofar as the provider holds rights. Pre-2015 legacy-price rights remain qualified, not certified cleared.</p></div>
      <div><h3>Stress & ETF proxies</h3><p><a href="https://www.financialresearch.gov/financial-stress-index/" target="_blank" rel="noreferrer">OFR Financial Stress Index</a>, not NFCI; published federal aggregate, with revisions and distinct publication lag.</p><p><a href="https://bgeometrics.com/terms/" target="_blank" rel="noreferrer">BGeometrics</a> reported/revisable BTC aggregate; <strong>fund completeness unverified</strong>. USD flow is estimated. The positive-flow-weighted price is not actual investor cost basis. Historical holes remain unavailable.</p></div>
    </div><p className={styles.note}>Independent definitions and transformations; not a faithful BitcoinBottom implementation. Source correlations and retrospectively selected weights do not establish independent evidence or predictive validity.</p>
    {evidence && <details className={styles.provenance}><summary>Computation identity & source versions</summary><p>Algorithm: {evidence.algorithm}</p><p>Method: <code>{evidence.method_hash}</code></p><p>Evidence: <code>{evidence.semantic_digest}</code></p><ul>{evidence.provenance.map(p => <li key={p.id}><strong>{p.provider} · {p.id}</strong><span>Version {p.version} · {p.unit}</span>{p.data_day && <span>Measurement {p.data_day} · first seen {moment(p.first_seen_at)}</span>}</li>)}</ul></details>}
    </section>
    <footer className={styles.footer}><p>Want this in your direction rulebook? Select Bitcoin Context as one optional <strong>HTF</strong> source, set your own rules and explicitly confirm your reading. Nothing is installed automatically.</p><Link href="/#direction-title">Open the direction instrument →</Link></footer>
  </div>;
}
