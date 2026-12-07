"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { useLiveData } from "@/components/screener/LiveProvider";
import * as api from "@/lib/api/perp";
import { loadIslands, type PanelSyncStore, type PerpPaneLine, type PerpPaneProps } from "@/lib/island-loader";
import { formatPerpValue, perpPresetWindow, type PerpRangePreset } from "@/lib/perp-chart";
import { actionAllowed, DEFAULT_PANES, defaultPaneSeries, readoutIndex, seriesKey } from "@/lib/perp-view-model";
import type { PerpAction, PerpHandoverResponse, PerpHistoryEntry, PerpMarkerRule, PerpMarkersResponse, PerpModel, PerpModelsResponse, PerpSeries, PerpSeriesResponse, PerpSymbol } from "@/lib/types/perp";
import { CATEGORICAL as COLORS } from "@/lib/chart-palette";

const EMPTY_DATES: string[] = [];
const message = (error: unknown) => error instanceof Error ? error.message : "Request failed";

export function PerpNotes() {
  return <aside className="perp-notes"><p>Closed daily values (UTC). No live values on this page.</p><p>Signals are indicators, not predictions.</p><p>Markers show where a condition was true. They compute no returns and make no claim.</p><p>Research workbench. Decisions and approvals are stored in local history only. Nothing is sent automatically.</p></aside>;
}

export function PaneReadout({ series, date, index }: { series: PerpSeries; date: string; index: number }) {
  const point = series.points[index];
  return <div className="perp-readout" data-testid="perp-readout" data-series-key={seriesKey(series)} data-date={date} data-value={point?.value ?? undefined}>
    <strong>{series.venue} · {series.label}</strong><span>{date || "no data"} · {formatPerpValue(point?.value ?? null)} {point?.value == null ? "" : series.unit}</span>
    <span>{series.status}{series.reason ? ` · ${series.reason.replaceAll("-", " ")}` : ""}{point?.reason ? ` · ${point.reason.replaceAll("-", " ")}` : ""}</span>
    <span>Source: {point?.source ?? series.source ?? "unavailable"} · as of {point?.as_of_utc ?? series.as_of_utc ?? "no data"}</span>
    <span>Staleness limit: {series.staleness_limit_days} days · {point?.derived || series.derived ? "derived" : point?.origin ?? "no observation"}</span>
    <span>Backfilled from {series.backfill_from ?? "no data"} · collected from {series.forward_from ?? "no data"}{series.display_only ? " · display only" : ""}</span>
  </div>;
}

export function SeriesPicker({ series, selected, onAdd }: { series: PerpSeries[]; selected: string[]; onAdd: (key: string) => void }) {
  const defaults = new Set(DEFAULT_PANES.flatMap(id => defaultPaneSeries(series,id).map(seriesKey)));
  return <div><label>Add a series pane <select className="board-select" value="" disabled={selected.length >= 2} onChange={e => { if(e.target.value) onAdd(e.target.value); }}><option value="">{selected.length >= 2 ? "Six-pane limit reached" : "Choose series"}</option>{series.filter(s => !defaults.has(seriesKey(s)) && !selected.includes(seriesKey(s))).map(s => <option key={seriesKey(s)} value={seriesKey(s)}>{s.venue} · {s.label} ({s.status})</option>)}</select></label><p>Liquidations: source not yet approved</p></div>;
}

export function ModelCards({ models, safe, busy, onAction, labels }: { models: PerpModel[]; safe: boolean; busy: boolean; onAction: (model: PerpModel, action: PerpAction) => void; labels: Map<string,string> }) {
  if (!models.length) return <p>No data models yet. Nothing is handed to the direction model: no confirmed perp reading.</p>;
  return <div className="perp-models">{models.map(model => <article className="regime-panel perp-model" key={model.id} data-testid={`perp-model-card-${model.id}`} data-state={safe ? model.state : "error"}>
    <h3>{model.name} <small>version {model.version}</small></h3><p>Module: {model.module} · Signal range: {model.signal_range.join(", ")}</p>
    <ul>{model.inputs.map(input => <li key={`${input.venue}:${input.series_id}`}>{input.venue} · {labels.get(`${input.venue}:${input.series_id}`) ?? input.series_id} · {formatPerpValue(input.value)} · {input.date ?? "no data"} · as of {input.as_of_utc ?? "no data"}</li>)}</ul>
    <p role="status">{!safe ? "History unreadable" : model.state === "error" ? "Model output not valid. Nothing is shown." : model.state === "insufficient" ? `Insufficient data: ${model.suggestion.reason ?? "no data"}` : model.state === "rejected-quiet" ? `You rejected this suggestion on ${model.quiet_rejection?.rejected_at_utc ?? "unknown date"}. It stays quiet until the model's output changes.` : model.state === "confirmed" ? "Confirmed" : "Pending"}</p>
    {safe && model.state !== "error" && model.state !== "insufficient" && <p>Suggestion: {model.suggestion.reading ?? "no data"} · data day {model.suggestion.data_day ?? "no data"}</p>}
    {safe && model.last_confirmed && <p>Last confirmed: {model.last_confirmed.reading} · {model.last_confirmed.data_day} · at {model.last_confirmed.confirmed_at_utc} · version {model.last_confirmed.model_version}{model.last_confirmed.older_version ? " · confirmed under an older version" : ""}</p>}
    {safe && <p>{model.approved ? "Approved for hand-over" : "Watched-only"}{model.approved_version ? ` · approval version ${model.approved_version}` : ""}{model.approved_older_version ? " · approval preserved from an older version" : ""}</p>}
    <div className="perp-actions">{model.state === "pending" && (["confirm","reject"] as const).map(action => <button key={action} data-testid={`perp-model-${action}`} disabled={!actionAllowed(model,action,safe,busy)} onClick={() => onAction(model,action)}>{action === "confirm" ? "Confirm" : "Reject"}</button>)}<button data-testid={model.approved ? "perp-model-withdraw" : "perp-model-approve"} disabled={!actionAllowed(model,model.approved ? "withdraw" : "approve",safe,busy)} onClick={() => onAction(model,model.approved ? "withdraw" : "approve")}>{model.approved ? "Withdraw approval" : "Approve for hand-over"}</button></div>
  </article>)}</div>;
}

const DEFAULT_PANE_TITLES: Record<string, string> = { "open-interest": "Open interest", rv10: "10-day realised volatility", price: "Price", funding: "Funding" };

function SeriesLoading() {
  return <>
    <div className="perp-controls perp-loading-controls" aria-hidden="true">
      <div><label>Add a series pane<select disabled tabIndex={-1}><option>Loading…</option></select></label><p>Liquidations: source not yet approved</p></div>
      {["Overlay · independent right axis B", "Marker series", "Marker condition"].map(label => <label key={label}>{label}<select disabled tabIndex={-1}><option>Loading…</option></select></label>)}
    </div>
    <div className="perp-actions" aria-hidden="true">{["Earlier", "Later", "Zoom in", "Zoom out", "Reset range"].map(label => <button key={label} disabled tabIndex={-1}>{label}</button>)}<span>Drag to pan; Ctrl/Cmd + wheel to zoom.</span></div>
    {DEFAULT_PANES.map(id => <section key={id} className={`regime-panel perp-pane perp-pane--loading${id === "funding" || id === "open-interest" ? " perp-pane--paired" : ""}`} aria-hidden="true">
      <header className="perp-pane-head"><h2>{DEFAULT_PANE_TITLES[id]}</h2></header>
      <div className="plot-legend perp-loading-legend"><span className="perp-loading-placeholder" /></div>
      <div className="perp-chart-slot" />
      <div className="perp-readouts perp-loading-readouts">{Array.from({ length: id === "funding" ? 3 : id === "open-interest" ? 2 : 1 }, (_, i) => <div className="perp-readout" key={i}>{Array.from({ length: 6 }, (_, row) => <span className="perp-loading-placeholder" key={row} />)}</div>)}</div>
    </section>)}
  </>;
}

function Plot({ props }: { props: PerpPaneProps }) {
  const target = useRef<HTMLDivElement>(null);
  const [error,setError] = useState("");
  const [ready,setReady] = useState(false);
  useEffect(() => { let cancelled=false; let dispose:(()=>void)|undefined; setError(""); setReady(false); loadIslands().then(islands => { if(!cancelled && target.current) { dispose=islands.mountPerpPane(target.current,props); setReady(true); } }).catch(e=>{if(!cancelled)setError(message(e));}); return ()=>{cancelled=true;dispose?.();}; },[props]);
  return <div className={`perp-chart-slot${error ? " perp-chart-slot--error" : ""}`} aria-busy={!ready&&!error}>{error && <p role="alert">Chart unavailable: {error}</p>}<div ref={target} className="perp-plot" />{!ready&&!error&&<p className="perp-chart-loading" role="status">Loading chart…</p>}</div>;
}

export function PerpWorkbench() {
  const [symbol,setSymbol]=useState<PerpSymbol>("BTC");
  const [data,setData]=useState<PerpSeriesResponse|null>(null);
  const [seriesError,setSeriesError]=useState("");
  const [extra,setExtra]=useState<string[]>([]);
  const [overlay,setOverlay]=useState("");
  const [marker,setMarker]=useState("");
  const [rule,setRule]=useState<PerpMarkerRule>("percentile_high");
  const [markers,setMarkers]=useState<PerpMarkersResponse|null>(null);
  const [markerError,setMarkerError]=useState("");
  const [sync,setSync]=useState<PanelSyncStore|null>(null);
  const [hover,setHover]=useState<number|null>(null);
  const [range,setRange]=useState<PerpRangePreset|"custom">("1y");
  const rangeChoice=useRef<PerpRangePreset|"custom">("1y");
  rangeChoice.current=range;
  const manualDates=useRef<{from:string;to:string}|null>(null);
  const [models,setModels]=useState<PerpModelsResponse|null>(null);
  const [history,setHistory]=useState<PerpHistoryEntry[]|null>(null);
  const [handover,setHandover]=useState<PerpHandoverResponse|null>(null);
  const [modelError,setModelError]=useState("");
  const [busy,setBusy]=useState(false);
  const actionInFlight=useRef(false);
  const generation=useRef(0);
  const canonicalGeneration=useRef(0);

  async function reloadCanonical(actionError = "") {
    const token=++canonicalGeneration.current;
    setHistory(null);setHandover(null);
    const results=await Promise.allSettled([api.fetchPerpModels(),api.fetchPerpHistory(),api.fetchPerpHandover()] as const);
    if(token!==canonicalGeneration.current)return;
    const [m,h,a]=results;
    setModels(m.status==="fulfilled"?m.value:null);
    setHistory(h.status==="fulfilled"?h.value:null);
    setHandover(a.status==="fulfilled"?a.value:null);
    setModelError([actionError,...results.filter(r=>r.status==="rejected").map(r=>message((r as PromiseRejectedResult).reason))].filter(Boolean).join("; "));
  }
  const { dataVersion } = useLiveData();
  const prevSymbolRef = useRef<PerpSymbol | null>(null);
  useEffect(()=>{void reloadCanonical();return ()=>{canonicalGeneration.current++;};},[dataVersion]);
  useEffect(()=>{
    const token=++generation.current;let cancelled=false;
    const symbolChanged = prevSymbolRef.current !== symbol;
    prevSymbolRef.current = symbol;
    if (symbolChanged) {
      setData(null);setSeriesError("");setExtra([]);setOverlay("");setMarker("");setMarkers(null);setSync(null);setHover(null);setRange("1y");
    }
    const replaceGrid=(next:PerpSeriesResponse)=>{
      setSync(null);
      setHover(null);
      setData(next);
    };
    api.fetchPerpSeries(symbol).then(async response=>{
      if(cancelled||token!==generation.current)return;
      replaceGrid(response);
      if(response.history_from && response.history_from < (response.grid_dates[0]??response.closed_through)) {
        try { const full=await api.fetchPerpSeries(symbol,response.history_from,response.closed_through); if(!cancelled&&token===generation.current)replaceGrid(full); }
        catch(e){if(!cancelled)setSeriesError(`Older history unavailable: ${message(e)}`);}
      }
    }).catch(e=>{if(!cancelled)setSeriesError(message(e));});
    return ()=>{cancelled=true;};
  },[symbol,dataVersion]);
  useEffect(()=>{
    let cancelled=false;
    if(!data)return;
    setSync(null);
    loadIslands().then(islands=>{
      if(cancelled)return;
      const choice=rangeChoice.current;
      const window=choice==="custom" && manualDates.current
        ? {from:Math.max(0,data.grid_dates.indexOf(manualDates.current.from)),to:Math.max(0,data.grid_dates.indexOf(manualDates.current.to))}
        : perpPresetWindow(data.grid_dates.length,choice==="custom"?"1y":choice);
      const store=islands.createPanelSync({
        gridDates:data.grid_dates,
        gridTimes:data.grid_dates.map(d=>Date.parse(`${d}T00:00:00Z`)/1000),
        initialRange:window,
        onHover:index=>{if(!cancelled)setHover(index);},
        onRangeChange:bounds=>{
          if(cancelled)return;
          manualDates.current={from:data.grid_dates[Math.max(0,Math.floor(bounds.from))],to:data.grid_dates[Math.min(data.grid_dates.length-1,Math.ceil(bounds.to))]};
          setRange("custom");
        },
      });
      setSync(store);
      setRange(choice);
    }).catch(e=>{if(!cancelled)setSeriesError(`Charts unavailable: ${message(e)}`);});
    return()=>{cancelled=true;};
  },[data]);
  const lines=useMemo(()=>new Map((data?.series??[]).map((s,i)=>[seriesKey(s),{key:seriesKey(s),label:`${s.venue} · ${s.label}`,color:COLORS[i%COLORS.length],unit:s.unit,values:s.points.map(p=>p.value),gapBefore:s.points.map(p=>p.gap_before),missing:s.points.map(p=>p.missing)} satisfies PerpPaneLine])),[data]);
  const panes=useMemo(()=>data?[...DEFAULT_PANES.map(id=>({id,series:defaultPaneSeries(data.series,id)})),...extra.map(key=>({id:key,series:data.series.filter(s=>seriesKey(s)===key)}))]:[],[data,extra]);
  const displayed=useMemo(()=>new Set([...panes.flatMap(p=>p.series.map(seriesKey)),...(overlay?[overlay]:[])]),[panes,overlay]);
  useEffect(()=>{if(marker&&!displayed.has(marker))setMarker("");},[displayed,marker]);
  useEffect(()=>{let cancelled=false;setMarkers(null);setMarkerError("");if(!marker||!data||!displayed.has(marker))return;const source=data.series.find(s=>seriesKey(s)===marker);if(!source)return;api.fetchPerpMarkers(symbol,source.venue,source.id,rule,data.grid_dates[0],data.closed_through).then(result=>{if(!cancelled)setMarkers(result);}).catch(e=>{if(!cancelled)setMarkerError(message(e));});return()=>{cancelled=true;};},[symbol,marker,rule,data,displayed]);
  const safe=!!models && models.history_status!=="unreadable" && history!==null && handover!==null && handover.status!=="history unreadable";
  async function act(model:PerpModel,action:PerpAction) {
    if(symbol!=="BTC"||actionInFlight.current||!actionAllowed(model,action,safe,busy))return;
    actionInFlight.current=true;
    let actionError="";
    setBusy(true);setModelError("");
    try { const version={model_version:model.version}; if(action==="confirm"||action==="reject") { const body={...version,reading:model.suggestion.reading!,data_day:model.suggestion.data_day!}; await (action==="confirm"?api.confirmPerpModel:api.rejectPerpModel)(model.id,body); }else await (action==="approve"?api.approvePerpModel:api.withdrawPerpModel)(model.id,version); }
    catch(e){actionError=message(e);}
    finally { await reloadCanonical(actionError);actionInFlight.current=false;setBusy(false); }
  }
  const index=readoutIndex(data?.grid_dates.length??0,hover);
  const labels=useMemo(()=>new Map((data?.series??[]).map(s=>[seriesKey(s),s.label])),[data]);
  return <main className="perp-workbench" data-testid="perp-workbench"><header><p className="eyebrow">Closed-daily research</p><h1>Perp workbench</h1><PerpNotes/></header>
    <FreshnessStrip domain="perp" />
    <div className="perp-toolbar"><div role="group" aria-label="Symbol">{(["BTC","ETH"] as const).map(s=><button key={s} data-testid={`perp-symbol-${s}`} aria-pressed={symbol===s} onClick={()=>setSymbol(s)}>{s}</button>)}</div><div role="group" aria-label="Date range">{(["3m","6m","1y","2y","all"] as const).map(p=><button key={p} disabled={!sync} data-testid={`perp-range-${p}`} aria-pressed={range===p} onClick={()=>{if(data){const w=perpPresetWindow(data.grid_dates.length,p);sync?.setWindow?.(w.from,w.to);setRange(p);}}}>{p.toUpperCase()}</button>)}<span aria-live="polite">{range==="custom"?"Custom range":""}</span></div></div>
    {symbol==="ETH"&&<p className="regime-notice">ETH: display only, never a model input</p>}{seriesError&&<p role="alert">{seriesError}</p>}
    <div className="perp-series-region" aria-busy={!data&&!seriesError}>
    {(!seriesError||data)&&<p className="perp-series-status" role="status">{data?"Closed daily series loaded.":"Loading closed daily series…"}</p>}
    {!data&&!seriesError&&<SeriesLoading/>}
    {data&&<><div className="perp-controls"><SeriesPicker series={data.series} selected={extra} onAdd={key=>setExtra(old=>old.length<2&&!old.includes(key)?[...old,key]:old)}/><label>Overlay · independent right axis B<select className="board-select" data-testid="perp-overlay" value={overlay} onChange={e=>setOverlay(e.target.value)}><option value="">None</option>{data.series.map(s=><option key={seriesKey(s)} value={seriesKey(s)}>{s.venue} · {s.label}</option>)}</select></label><label>Marker series<select className="board-select" data-testid="perp-marker-series" value={marker} onChange={e=>setMarker(e.target.value)}><option value="">None</option>{data.series.filter(s=>displayed.has(seriesKey(s))).map(s=><option key={seriesKey(s)} value={seriesKey(s)}>{s.venue} · {s.label}</option>)}</select></label><label>Marker condition<select className="board-select" data-testid="perp-marker-rule" value={rule} onChange={e=>setRule(e.target.value as PerpMarkerRule)}><option value="percentile_high">High percentile</option><option value="percentile_low">Low percentile</option></select></label></div>
    {markerError&&<p role="alert">Markers unavailable: {markerError}</p>}{markers&&<p>Marker window: {markers.window_days} days · minimum present: {markers.min_present} · threshold: {markers.threshold} · insufficient before {markers.insufficient_before??"none"}</p>}
    <div className="perp-actions" aria-label="Chart navigation"><button disabled={!sync} onClick={()=>sync?.panBy?.(.25)}>Earlier</button><button disabled={!sync} onClick={()=>sync?.panBy?.(-.25)}>Later</button><button disabled={!sync} onClick={()=>sync?.zoomBy?.(.5,1.5)}>Zoom in</button><button disabled={!sync} onClick={()=>sync?.zoomBy?.(.5,1/1.5)}>Zoom out</button><button disabled={!sync} onClick={()=>{sync?.reset?.();setRange("all");}}>Reset range</button><span>Drag to pan; Ctrl/Cmd + wheel to zoom.</span></div>
    {panes.map((pane,i)=><Pane key={pane.id} id={pane.id} series={pane.series} data={data} sync={sync} chartUnavailable={seriesError.startsWith("Charts unavailable:")} lines={lines} overlay={i===0?overlay:""} markers={i===0?markers?.dates??EMPTY_DATES:EMPTY_DATES} last={i===panes.length-1} index={index} onRemove={i>=4?()=>setExtra(old=>old.filter(k=>k!==pane.id)):undefined}/>)}</>}
    </div>
    {symbol==="BTC"&&<section aria-label="Local model decisions"><h2>Models & local decisions</h2><p>Confirmation records a reading. Approval separately permits hand-over. No action happens without a button click.</p>{modelError&&<p role="alert">{modelError}</p>}{!safe&&<p role="status">History unreadable or not yet loaded. All decisions are disabled.</p>}{models?<ModelCards models={models.models} safe={safe} busy={busy} onAction={act} labels={labels}/>:<p>Models unavailable or loading.</p>}{models?.torn_tail ? <p>Ignored incomplete final history lines: {models.torn_tail}. Existing history is preserved.</p>:null}<h3>Hand-over</h3>{safe&&handover?<><p>{handover.status}</p><ul>{handover.entries.map(e=><li key={e.model_id}>{e.model_name}: {e.reading} · {e.data_day} · version {e.model_version} · confirmed at {e.confirmed_at_utc}</li>)}</ul></>:<p>No hand-over claim available while history is unreadable.</p>}<h3>Local confirmation history</h3><p>Private local record · newest first</p>{history===null?<p>History unavailable.</p>:history.length===0?<p>No local decisions yet.</p>:<ol className="perp-history">{history.map((entry,i)=><li key={i}>{entry.ts_utc} · {entry.model_name} · version {entry.model_version} · {entry.event}{entry.reading!==null?` · ${entry.reading} · ${entry.data_day}`:""}</li>)}</ol>}<button disabled={busy} onClick={()=>void reloadCanonical()}>Reload local state</button></section>}
  </main>;
}

function Pane({id,series,data,sync,chartUnavailable,lines,overlay,markers,last,index,onRemove}:{id:string;series:PerpSeries[];data:PerpSeriesResponse;sync:PanelSyncStore|null;chartUnavailable:boolean;lines:Map<string,PerpPaneLine>;overlay:string;markers:string[];last:boolean;index:number;onRemove?:()=>void}) {
  const props=useMemo<PerpPaneProps|null>(()=>sync?{id,store:sync,gridDates:data.grid_dates,lines:series.map(s=>lines.get(seriesKey(s))!),overlay:lines.get(overlay)??null,markerDates:markers,height:180,label:series.map(s=>`${s.venue} ${s.label}`).join(", "),unit:series[0]?.unit??"",showXAxis:last}:null,[id,sync,data,series,lines,overlay,markers,last]);
  const overlaySeries=data.series.find(s=>seriesKey(s)===overlay);
  return <section className={`regime-panel perp-pane${id === "funding" || id === "open-interest" ? " perp-pane--paired" : ""}`} data-testid={`perp-pane-${id}`}><header className="perp-pane-head"><div className="chart-head__title-group"><h2>{DEFAULT_PANE_TITLES[id]??series[0]?.label??id}</h2><ChartStatus health={series[0]?.chart_health ?? data.chart_health ?? { state: series.length > 0 && series.every((s) => s.status === "ok") ? "current" : series.some((s) => s.status !== "unavailable") ? "warning" : "unavailable", reasons: series.map((s) => s.reason).filter((r): r is string => Boolean(r)) }} source={series[0]?.source ?? null} asOf={series[0]?.as_of_utc ?? data.closed_through} reason={series[0]?.reason ?? null} serverTime={data.server_time} testId={`perp-chart-status-${id}`} /></div>{onRemove&&<button onClick={onRemove} aria-label={`Remove ${series[0]?.label??id} pane`}>Remove series</button>}</header><div className="plot-legend">{series.map(s=><span key={seriesKey(s)}><span className="legend-glyph" aria-hidden="true" style={{color:lines.get(seriesKey(s))?.color}}>―</span> {s.venue} · {s.label} · {s.unit}</span>)}{overlaySeries&&<span><span className="legend-glyph" aria-hidden="true" style={{color:lines.get(overlay)?.color}}>―</span> Axis B: {overlaySeries.venue} · {overlaySeries.label} · {overlaySeries.unit}</span>}</div>{props?<Plot props={props}/>:<div className={`perp-chart-slot${chartUnavailable ? " perp-chart-slot--error" : ""}`} aria-busy={!chartUnavailable}><p className={chartUnavailable ? undefined : "perp-chart-loading"} role="status">{chartUnavailable?"Chart unavailable. Source values remain below.":"Loading chart…"}</p></div>}<div className="perp-readouts">{series.map(s=><PaneReadout key={seriesKey(s)} series={s} date={data.grid_dates[index]??""} index={index}/>)}{overlaySeries&&!series.some(s=>seriesKey(s)===overlay)&&<PaneReadout series={overlaySeries} date={data.grid_dates[index]??""} index={index}/>}</div></section>;
}
