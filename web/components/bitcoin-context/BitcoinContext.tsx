"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { scaleLinear, scaleLog } from "d3-scale";
import { fetchBitcoinContext } from "@/lib/api/bitcoin-context";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useLiveData } from "@/components/screener/LiveProvider";
import type { BitcoinContextResponse, ComparisonHistory, ComparisonPoint, EvidenceHistoryPoint } from "@/lib/types/bitcoin-context";
import type { ChartHealth } from "@/lib/types/screener";
import styles from "./BitcoinContext.module.css";

const number = (value: number | null, digits = 2) => value === null ? "Unavailable" : value.toLocaleString(undefined, { maximumFractionDigits: digits });
const moment = (value: string | null | undefined) => value ? value.replace(/\.\d+(?=Z$)/, "").replace("T", " ").replace("Z", " UTC") : "Not recorded";
const signed = (value: number | null) => value === null ? "Unavailable" : (value > 0 ? "+" : "") + value.toFixed(3);

const DAY_MS = 86400000;
const PLOT_WIDTH = 900;
const PLOT_HEIGHT = 260;
const PLOT_TOP = 16;
const PLOT_BOTTOM = 244;
type HistoryDay = { data_day: string; time: number; primary?: EvidenceHistoryPoint; comparison?: ComparisonPoint };
type HistorySegment = { path: string; dot: { x: number; y: number } | null; start: string };
type PriceScale = "log" | "linear";
const scoreY = (value: number) => PLOT_BOTTOM - value * (PLOT_BOTTOM - PLOT_TOP) / 100;
const utcDay = (day: string) => Date.parse(day + "T00:00:00Z");
const validScore = (point: { score: number | null; status: string } | undefined) =>
  point?.status === "ok" && point.score !== null && Number.isFinite(point.score) ? point.score : null;

function historySegments(days: HistoryDay[], value: (day: HistoryDay) => number | null, x: (time: number) => number, y: (value: number) => number): HistorySegment[] {
  const segments: HistorySegment[] = [];
  let path = "", start = "", previous = 0, count = 0, dot: HistorySegment["dot"] = null;
  const flush = () => {
    if (path) segments.push({ path, start, dot: count === 1 ? dot : null });
    path = ""; count = 0; dot = null;
  };
  for (const day of days) {
    const sample = value(day);
    if (sample === null || !Number.isFinite(sample)) { flush(); continue; }
    if (path && day.time - previous !== DAY_MS) flush();
    const point = { x: x(day.time), y: y(sample) };
    if (!path) { start = day.data_day; dot = point; }
    path += (path ? "L" : "M") + point.x.toFixed(2) + "," + point.y.toFixed(2);
    count++; previous = day.time;
  }
  flush();
  return segments;
}

function priceDomain(days: HistoryDay[], scale: PriceScale): [number, number] | null {
  let min = Infinity, max = -Infinity;
  for (const day of days) {
    const value = day.comparison?.btc_price_usd;
    if (value === null || value === undefined || !Number.isFinite(value) || value <= 0) continue;
    min = Math.min(min, value); max = Math.max(max, value);
  }
  if (!Number.isFinite(min)) return null;
  if (scale === "log") return [min / 1.05, max * 1.05];
  const padding = max === min ? Math.max(max * .05, 1) : (max - min) * .05;
  return [Math.max(0, min - padding), max + padding];
}

function History({
  rows,
  comparison,
  chartHealth,
  collectedAt,
  fallbackReason,
}: {
  rows: EvidenceHistoryPoint[];
  comparison: ComparisonHistory | null;
  chartHealth?: ChartHealth | null;
  collectedAt?: string | null;
  fallbackReason?: string | null;
}) {
  const [range, setRange] = useState("all");
  const [selectedDay, setSelectedDay] = useState<string | null>(null);
  const [priceScale, setPriceScale] = useState<PriceScale>("log");
  const [shown, setShown] = useState({ "full-16": true, "pre-ETF-14": true, "core-13": true, price: true });
  const days = useMemo(() => {
    const joined = new Map<string, HistoryDay>();
    for (const primary of rows) joined.set(primary.data_day, { data_day: primary.data_day, time: utcDay(primary.data_day), primary });
    for (const point of comparison?.rows ?? []) {
      const day: HistoryDay = joined.get(point.data_day) ?? { data_day: point.data_day, time: utcDay(point.data_day) };
      day.comparison = point;
      joined.set(point.data_day, day);
    }
    return [...joined.values()].sort((a, b) => a.time - b.time);
  }, [rows, comparison]);
  const visible = useMemo(() => {
    const last = days.at(-1)?.time;
    return range === "all" || last === undefined ? days : days.filter(day => day.time >= last - 365 * DAY_MS);
  }, [days, range]);
  const selectedIndex = selectedDay === null ? -1 : visible.findIndex(day => day.data_day === selectedDay);
  const index = selectedIndex < 0 ? visible.length - 1 : selectedIndex;
  const active = visible[index];
  const plot = useMemo(() => {
    const first = visible[0]?.time ?? 0, last = visible.at(-1)?.time ?? first;
    const x = (time: number) => first === last ? PLOT_WIDTH / 2 : PLOT_WIDTH * (time - first) / (last - first);
    const domain = priceDomain(visible, priceScale);
    const axisScale = domain ? (priceScale === "log" ? scaleLog() : scaleLinear()).domain(domain).range([PLOT_BOTTOM, PLOT_TOP]) : null;
    const priceY = (value: number) => axisScale ? axisScale(value) : PLOT_BOTTOM;
    const formatTick = axisScale?.tickFormat(7);
    const ticks: { value: number; y: number }[] = [];
    for (const value of axisScale?.ticks(7).reverse() ?? []) {
      const y = priceY(value);
      if (formatTick?.(value) && (!ticks.length || y - ticks[ticks.length - 1].y >= 24)) ticks.push({ value, y });
    }
    const priceValue = (day: HistoryDay) => {
      const value = day.comparison?.btc_price_usd ?? null;
      return value !== null && (!Number.isFinite(value) || value <= 0) ? null : value;
    };
    return {
      x, priceY, priceValue,
      full: historySegments(visible, day => day.primary?.profile === "full-16" ? validScore(day.primary) : null, x, scoreY),
      historical: historySegments(visible, day => day.primary?.profile === "pre-ETF-14" ? validScore(day.primary) : null, x, scoreY),
      core: historySegments(visible, day => validScore(day.comparison), x, scoreY),
      price: historySegments(visible, priceValue, x, priceY),
      ticks,
    };
  }, [visible, priceScale]);
  const labels = new Map([...(comparison?.included_factors ?? []), ...(comparison?.excluded_factors ?? [])].map(factor => [factor.id, factor.label]));
  const missingLabels = (ids: string[] | undefined) => ids?.map(id => labels.get(id) ?? id.replaceAll("_", " ")).join(", ");
  const primaryScore = validScore(active?.primary), coreScore = validScore(active?.comparison);
  const activePrice = active ? plot.priceValue(active) : null;
  const nextDay = active ? new Date(active.time + DAY_MS).toISOString().slice(0, 10) : "";
  const series = [
    { id: "full-16" as const, label: "Primary · full 16", className: styles.primaryTrace, dash: undefined, segments: plot.full, value: active?.primary?.profile === "full-16" ? primaryScore : null, y: scoreY },
    { id: "pre-ETF-14" as const, label: "Primary · pre-ETF 14", className: styles.historicalTrace, dash: "7 5", segments: plot.historical, value: active?.primary?.profile === "pre-ETF-14" ? primaryScore : null, y: scoreY },
    { id: "core-13" as const, label: "Core13 · research", className: styles.coreTrace, dash: "3 4", segments: plot.core, value: coreScore, y: scoreY },
    { id: "price" as const, label: "BTC · right USD axis", className: styles.priceTrace, dash: "12 4 2 4", segments: plot.price, value: active ? plot.priceValue(active) : null, y: plot.priceY },
  ];
  function inspectAt(clientX: number, element: SVGSVGElement) {
    const bounds = element.getBoundingClientRect();
    if (!bounds.width || !visible.length) return;
    const ratio = Math.max(0, Math.min(1, (clientX - bounds.left) / bounds.width));
    const target = visible[0].time + ratio * (visible[visible.length - 1].time - visible[0].time);
    let left = 0, right = visible.length - 1;
    while (left < right) {
      const mid = Math.floor((left + right) / 2);
      if (visible[mid].time < target) left = mid + 1; else right = mid;
    }
    const nearest = left > 0 && target - visible[left - 1].time < visible[left].time - target ? left - 1 : left;
    setSelectedDay(visible[nearest].data_day);
  }
  return <section className={styles.panel} aria-labelledby="context-history-title">
    <div className={styles.sectionHead}><div><p className="eyebrow">Dated observations</p><div className="chart-head__title-group"><h2 id="context-history-title" style={{ margin: 0 }}>Evidence through time</h2><ChartStatus testId="bitcoin-context-chart-status" health={chartHealth} source="htf-evidence" asOf={days.at(-1)?.data_day ?? null} fetchedAt={collectedAt} reason={fallbackReason} /></div></div><div className={styles.actions} role="group" aria-label="History range"><button aria-pressed={range === "year"} onClick={() => { setRange("year"); setSelectedDay(null); }}>1 year</button><button aria-pressed={range === "all"} onClick={() => { setRange("all"); setSelectedDay(null); }}>All retained</button></div></div>
    <p className={styles.note}>Primary coverage is unchanged: solid full-16 and dashed historical pre-ETF-14 have different denominators. Core13 is a separate research-only profile across its entire valid history, never a primary fallback or a Direction input.</p>
    {!comparison && <p className={styles.note}>Supplemental Core13 history and BTC price are not materialized. Reading this page does not acquire data or calculate a comparison.</p>}
    {visible.length ? <>
      <div className={styles.plotPanel}>
        <fieldset className={styles.seriesControls}><legend>Visible history series</legend><div className={styles.seriesButtons}>{series.map(item => <button key={item.id} type="button" aria-pressed={shown[item.id]} onClick={() => setShown(current => ({ ...current, [item.id]: !current[item.id] }))}><svg viewBox="0 0 36 12" aria-hidden="true"><line x1="1" x2="35" y1="6" y2="6" className={`${styles.trace} ${item.className}`} strokeDasharray={item.dash} /></svg>{item.label}</button>)}</div></fieldset>
        <fieldset className={styles.scaleControls}><legend>BTC price scale · right axis</legend><div className={styles.actions}><button type="button" aria-pressed={priceScale === "log"} onClick={() => setPriceScale("log")}>Log USD</button><button type="button" aria-pressed={priceScale === "linear"} onClick={() => setPriceScale("linear")}>Linear USD</button></div></fieldset>
        <div className={styles.axisTitles}><span>Score · 0–100</span><span>BTC · USD ({priceScale})</span></div>
        <div className={styles.chart}>
          <div className={styles.axis} aria-hidden="true">{[100, 50, 0].map(value => <span key={value} style={{ top: `${100 * scoreY(value) / PLOT_HEIGHT}%` }}>{value}</span>)}</div>
          <svg viewBox="0 0 900 260" preserveAspectRatio="none" role="img" aria-label="Primary and Core13 evidence scores, with BTC price on a separate right USD axis" aria-describedby="context-history-help" data-price-scale={priceScale} onPointerMove={event => inspectAt(event.clientX, event.currentTarget)} onClick={event => inspectAt(event.clientX, event.currentTarget)}>
            {[PLOT_TOP, (PLOT_TOP + PLOT_BOTTOM) / 2, PLOT_BOTTOM].map(y => <line key={y} x1="0" x2={PLOT_WIDTH} y1={y} y2={y} className={styles.grid} />)}
            {series.filter(item => shown[item.id]).map(item => <g key={item.id}>
              {item.segments.map(segment => <g key={segment.start}><path data-series={item.id} d={segment.path} fill="none" className={`${styles.trace} ${item.className}`} strokeDasharray={item.dash} vectorEffect="non-scaling-stroke" />{segment.dot && <circle cx={segment.dot.x} cy={segment.dot.y} r="2.5" className={`${styles.point} ${item.className}`} vectorEffect="non-scaling-stroke" />}</g>)}
            </g>)}
            {active && <line x1={plot.x(active.time)} x2={plot.x(active.time)} y1={PLOT_TOP} y2={PLOT_BOTTOM} className={styles.crosshair} />}
            {active && series.filter(item => shown[item.id] && item.value !== null && Number.isFinite(item.value)).map(item => <circle key={item.id} data-series={item.id} cx={plot.x(active.time)} cy={item.y(item.value!)} r="4" className={`${styles.cursor} ${item.className}`} vectorEffect="non-scaling-stroke" />)}
          </svg>
          <div className={`${styles.axis} ${styles.priceAxis}`} aria-label="BTC price axis in USD">{plot.ticks.length ? plot.ticks.map(tick => <span key={tick.value} style={{ top: `${100 * tick.y / PLOT_HEIGHT}%` }}><data value={tick.value}>{tick.value.toLocaleString(undefined, { notation: "compact", maximumSignificantDigits: 3 })}</data></span>) : <span className={styles.noPrice}>No price</span>}</div>
        </div>
        <div className={styles.dateAxis}><span>{visible[0].data_day}</span><span>{visible.at(-1)?.data_day}</span></div>
      </div>
      <p id="context-history-help" className={styles.note}>Point or click to inspect one UTC data day, or use the keyboard slider. Missing, null and nonconsecutive days are not joined. Primary profile changes also break the line.</p>
      <label className={styles.historyControl}>Inspect a data day (UTC)<input type="range" min={0} max={Math.max(0, visible.length - 1)} value={Math.max(0, index)} aria-valuetext={active?.data_day} onChange={event => setSelectedDay(visible[Number(event.target.value)]?.data_day ?? null)} /></label>
      {active && <div className={styles.historyReadout} role="status" aria-live="polite" aria-atomic="true">
        <p className={styles.readoutDate}><time data-testid="history-date" dateTime={active.data_day}>{active.data_day}</time> · UTC data day</p>
        <dl className={styles.readoutGrid}>
          <div><dt>Primary evidence</dt><dd data-testid="history-primary"><strong>{number(primaryScore, 1)}{primaryScore !== null ? " / 100" : ""}</strong><span>{active.primary?.profile ?? "No retained primary observation"} · {active.primary?.status ?? "unavailable"}</span>{active.primary?.reason && <span>{active.primary.reason}</span>}{!!active.comparison?.primary_missing_factors.length && <span>Missing: {missingLabels(active.comparison.primary_missing_factors)}</span>}</dd></div>
          <div><dt>Core13 · research only</dt><dd data-testid="history-core-13"><strong>{number(coreScore, 1)}{coreScore !== null ? " / 100" : ""}</strong><span>Fixed 13 · 7.71 total weight · {active.comparison?.status ?? "unavailable"}</span>{active.comparison?.reason && <span>{active.comparison.reason}</span>}{!!active.comparison?.missing_factors.length && <span>Missing: {missingLabels(active.comparison.missing_factors)}</span>}</dd></div>
          <div><dt>BTC price · USD</dt><dd data-testid="history-btc-price"><strong>{activePrice === null ? "Unavailable" : <data value={activePrice}>{activePrice.toLocaleString(undefined, { style: "currency", currency: "USD", maximumFractionDigits: activePrice < 1 ? 6 : 2 })}</data>}</strong><span>Coin Metrics PriceUSD · {nextDay} 00:00 UTC fixing for this data day</span></dd></div>
        </dl>
        <p className={styles.note}>Modeled reconstructed score availability: {nextDay} 12:30 UTC, after the BTC fixing above.</p>
      </div>}
    </> : <p className={styles.empty}>No retained history yet. Historical gaps and warmups will remain visible after collection.</p>}
    {comparison && <details className={styles.comparisonMethod}><summary>Fixed Core13 membership & price provenance</summary><p>{comparison.label}. All 13 factors are required, with the original weights and normalized components: score = 50 × (1 + weighted sum / 7.71). The denominator and membership do not change with the date.</p><p>Excluded from the entire comparison: {comparison.excluded_factors.map(factor => factor.label).join("; ")}.</p><ul>{comparison.included_factors.map(factor => <li key={factor.id}>{factor.label} · {factor.weight.toFixed(2)}</li>)}</ul><p>{comparison.price_source.provider} · USD · {comparison.price_source.description}</p><p>Comparison method: <code>{comparison.method_hash}</code></p></details>}
    <p className={styles.note}>Core13 does not fill primary coverage. Early history remains unavailable until every included factor and its warmup is valid. The excluded factors are OFR financial stress and both ETF proxies.</p>
    <p className={styles.note}>The BTC overlay is a visual comparison, not causal strategy performance. A day D score reconstructed at D+1 12:30 UTC cannot imply trading at the earlier D price fixing (D+1 00:00 UTC). Modeled publication lags, revised history and retrospectively selected weights are not an as-published or calibrated trading backtest.</p>
  </section>;
}

export function BitcoinContext() {
  const [data, setData] = useState<BitcoinContextResponse | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [filter, setFilter] = useState("");
  const ticket = useRef(0);
  const { dataVersion } = useLiveData();
  async function load() {
    const current = ++ticket.current;
    setBusy(true); setError("");
    try { const result = await fetchBitcoinContext(); if (ticket.current === current) setData(result); }
    catch (e) { if (ticket.current === current) { setData(null); setError(e instanceof Error ? e.message : "Local evidence could not be read"); } }
    finally { if (ticket.current === current) setBusy(false); }
  }
  useEffect(() => { void load(); return () => { ticket.current++; }; }, [dataVersion]);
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
    <History
      rows={data?.history ?? []}
      comparison={data?.comparison ?? null}
      chartHealth={
        data?.chart_health ?? {
          state: error
            ? "unavailable"
            : data?.status === "ok"
              ? "current"
              : data?.status === "stale"
                ? "warning"
                : "unavailable",
          reasons: error ? ["request-failed"] : data?.reason ? [data.reason] : [],
        }
      }
      collectedAt={data?.collected_at ?? null}
      fallbackReason={error ? "request-failed" : data?.reason ?? null}
    />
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
