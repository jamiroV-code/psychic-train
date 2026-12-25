<script module>
  let nextClipId = 0;
</script>
<script>
  import { untrack } from 'svelte';
  import { scaleLinear, scaleTime, scaleUtc } from 'd3-scale';
  import { Chart, Svg, Axis } from 'layerchart';
  import { layoutEndLabels } from '../lib/chart-end-labels';
  import { geometryPath } from '../lib/chart-geometry';
  import { brusselsAxis } from '../lib/chart-time-format';
  import { normalizeChartPoints, clipChartGeometry, paddedYDomain } from '../lib/chart-geometry';
  import { chartTickFormatter } from '../lib/chart-number-format';
  import { enclosingChartRange } from '../lib/chart-initial-range';
  import { extentOf, fullRange, zoomAt, pan, pinchFactor, wheelFactor, isDoubleTap, shouldHandleWheel, touchActionFor, isoZ } from '../lib/chart-viewport';
  let { series = [], height = 120, label = 'chart', timeframe = null, bands = [], markers = [], signalPoints = [], linkedRange = undefined, onRangeChange = null, profile = 'compact', axisKind = 'price', initialRange = null, sharedDataExtent = null, navigationExtent = null, resetSignal = 0, onLocalZoomChange = null, guideStore = null } = $props();
  const PAD_TOP = 6, PAD_BOTTOM = 26, axisText = { fontSize: 12, fontWeight: 400 };
  let el = $state(null), context = $state(null), width = $state(0), font = $state('400 12px sans-serif'), fontRevision = $state(0), hoverKey = $state(null), requiredHeight = $state(0);
  let range = $state(undefined);
  let guideState = $state({ armed: false, cursorMs: null });
  $effect(() => {
    const store = guideStore;
    if (!store) {
      guideState = { armed: false, cursorMs: null };
      return;
    }
    guideState = store.getState();
    return store.subscribe((next) => { guideState = next; });
  });
  let resetKey = null;
  let lastResetSignal = untrack(() => resetSignal);
  const lines = $derived(series.map(s => ({ ...s, points: normalizeChartPoints(s.points) })));
  const dataExtent = $derived(extentOf(lines.flatMap(l => l.points.map(p => p.time))));
  const full = $derived(sharedDataExtent ?? (dataExtent ? fullRange(dataExtent) : null));
  const bounds = $derived(enclosingChartRange(navigationExtent, full, initialRange));
  const extent = $derived(bounds ? { ...bounds, minSpan: Math.min(dataExtent?.minSpan || 1, Math.max(1, (initialRange?.to ?? bounds.to) - (initialRange?.from ?? bounds.from))) } : null);
  $effect(() => {
    const key = `${timeframe}`;
    untrack(() => { if (resetKey !== null && resetKey !== key) range = undefined; resetKey = key; });
  });
  $effect(() => {
    const sig = resetSignal;
    untrack(() => {
      if (sig !== lastResetSignal) {
        lastResetSignal = sig;
        range = null;
      }
    });
  });
  const requested = $derived(linkedRange !== undefined ? linkedRange : range === undefined ? initialRange : range);
  const view = $derived(requested ?? full);
  const displayView = $derived(view ? view.from === view.to ? { from: view.from - 43200000, to: view.to + 43200000 } : view : null);
  const zoomed = $derived(!!view && !!full && (view.from !== full.from || view.to !== full.to));
  let lastReportedZoom = false;
  $effect(() => {
    const isZoomedNow = zoomed;
    const cb = onLocalZoomChange;
    untrack(() => {
      if (isZoomedNow !== lastReportedZoom) {
        lastReportedZoom = isZoomedNow;
        cb?.(isZoomedNow);
      }
    });
  });
  $effect(() => {
    return () => {
      if (lastReportedZoom) {
        lastReportedZoom = false;
        onLocalZoomChange?.(false);
      }
    };
  });
  const geometries = $derived(lines.map(l => ({ ...l, geometry: displayView ? clipChartGeometry(l.points, displayView) : { segments: [], endpoint: null } })));
  const yDomain = $derived(paddedYDomain(geometries.map(l => l.geometry)));
  const yTicks = $derived(yDomain ? scaleLinear().domain(yDomain).ticks(4) : []);
  const yFormat = $derived(chartTickFormatter(yTicks, axisKind));
  let measureContext;
  function measure(text) { fontRevision; if (!measureContext && typeof document !== 'undefined') measureContext = document.createElement('canvas').getContext('2d'); if (!measureContext) return 0; measureContext.font = font; return measureContext.measureText(String(text)).width; }
  function measureRail(text) { fontRevision; measure(''); if (!measureContext) return 0; measureContext.font = font.replace('12px', '11px'); return measureContext.measureText(String(text)).width; }
  const xAxis = $derived(timeframe && displayView ? brusselsAxis(new Date(displayView.from), new Date(displayView.to), timeframe, 4) : null);
  const left = $derived(Math.min(Math.max(1, width - 2), Math.max(Math.ceil(Math.max(0, ...yTicks.map(v => measure(yFormat(v))))) + 10, Math.ceil(Math.max(0, ...(xAxis?.labels ?? []).map(t => measure(t))) / 2) + 4)));
  const right = $derived(Math.min(Math.max(0, width - left - 1), Math.max(10, Math.ceil(Math.max(0, ...(xAxis?.labels ?? []).map(t => measure(t))) / 2) + 4)));
  const railWidth = $derived(profile === 'comparison' ? Math.min(Math.max(0, width - left - right - 1), 180, Math.max(54, (width - left - right) * .38)) : 0);
  const plotWidth = $derived(Math.max(0, context?.width ?? Math.max(1, width - left - right - railWidth)));
  const actualHeight = $derived(profile === 'comparison' ? Math.max(height, requiredHeight + PAD_TOP + PAD_BOTTOM) : height);
  const plotHeight = $derived(Math.max(0, context?.height ?? Math.max(1, actualHeight - PAD_TOP - PAD_BOTTOM)));
  const x = $derived(context?.xScale ?? (() => NaN));
  const y = $derived(context?.yScale ?? (() => NaN));
  const visibleMarkers = $derived(displayView ? markers.filter(m => { const t = Date.parse(m.timestamp); return Number.isFinite(t) && t >= displayView.from && t <= displayView.to; }) : []);
  const signals = $derived(signalPoints.map(signal => ({ ...signal, time: Date.parse(signal.timestamp) })).filter(signal => Number.isFinite(signal.time) && Number.isFinite(signal.value)));
  const visibleSignals = $derived(displayView && yDomain ? signals.filter(signal => signal.time >= displayView.from && signal.time <= displayView.to && signal.value >= yDomain[0] && signal.value <= yDomain[1]) : []);
  $effect(() => {
    if (!el) return;
    const update = () => { width = el.clientWidth; const style = getComputedStyle(el); font = `400 12px ${style.fontFamily}`; fontRevision += 1; };
    untrack(update); const observer = new ResizeObserver(update); observer.observe(el);
    let active = true; document.fonts?.ready.then(() => { if (active) update(); });
    document.fonts?.addEventListener('loadingdone', update);
    return () => { active = false; observer.disconnect(); document.fonts?.removeEventListener('loadingdone', update); };
  });
  function setRange(next) { range = next; onRangeChange?.(next ? { ...next } : null); }
  function fractionAt(clientX) { return Math.min(1, Math.max(0, (clientX - el.getBoundingClientRect().left - left) / plotWidth)); }
  function excluded(e) { return !!e.target.closest?.('[data-chart-control], [data-chart-rail]'); }
  function reset(e) { if (e && excluded(e)) return; setRange(null); }
  function zoomBy(clientX, factor) { if (extent && view) setRange(zoomAt(view, fractionAt(clientX), factor, extent)); }
  $effect(() => {
    if (!el) return;
    const wheel = e => { if (excluded(e) || !shouldHandleWheel(e)) return; e.preventDefault(); zoomBy(e.clientX, wheelFactor(e.deltaY)); };
    el.addEventListener('wheel', wheel, { passive: false });
    return () => el.removeEventListener('wheel', wheel);
  });
  const pointers = new Map(); let pinchStart = null, lastTap = null;
  function distance() { const [a,b] = [...pointers.values()]; return Math.hypot(a.x-b.x,a.y-b.y); }
  function onPointerDown(e) {
    if (excluded(e)) return;
    if (guideState.armed) {
      if (displayView) {
        guideStore?.setCursor(displayView.from + fractionAt(e.clientX) * (displayView.to - displayView.from));
      }
      return;
    }
    pointers.set(e.pointerId, { x:e.clientX, y:e.clientY });
    if (pointers.size === 2) pinchStart = { dist: distance(), range: view };
    if (e.pointerType !== 'mouse' && pointers.size === 1) { if (lastTap && isDoubleTap(lastTap.ts,e.timeStamp,Math.hypot(e.clientX-lastTap.x,e.clientY-lastTap.y))) { reset(); lastTap=null; } else lastTap={ts:e.timeStamp,x:e.clientX,y:e.clientY}; }
    try { el.setPointerCapture?.(e.pointerId); } catch { /* Synthetic pointers have no capture. */ }
  }
  function onPointerMove(e) {
    if (guideState.armed) {
      if (!excluded(e) && displayView) {
        guideStore?.setCursor(displayView.from + fractionAt(e.clientX) * (displayView.to - displayView.from));
      }
      return;
    }
    const prev=pointers.get(e.pointerId); if (!prev) return; pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if (pointers.size===2 && pinchStart?.range && extent) { const [a,b]=[...pointers.values()]; setRange(zoomAt(pinchStart.range,fractionAt((a.x+b.x)/2),pinchFactor(pinchStart.dist,distance()),extent)); }
    else if (pointers.size===1 && zoomed && extent && view) setRange(pan(view,(e.clientX-prev.x)/plotWidth,extent));
  }
  function onPointerUp(e) {
    const tracked = pointers.delete(e.pointerId);
    if (pointers.size < 2) pinchStart = null;
    if (el?.hasPointerCapture?.(e.pointerId)) el.releasePointerCapture(e.pointerId);
    if (e.type === 'pointercancel' || (e.type === 'lostpointercapture' && tracked)) clearIdentity(e);
  }

  function formatEndPercent(value) {
    if (!Number.isFinite(value)) return null;
    const rounded = Math.round(value * 10) / 10;
    const normalized = Object.is(rounded, -0) ? 0 : rounded;
    const sign = normalized > 0 ? '+' : '';
    return `${sign}${normalized.toFixed(1)}%`;
  }

  function identify(key) { hoverKey = key; }
  const clipId = `comparison-${++nextClipId}`;
  const rail = $derived(
    profile === 'comparison'
      ? layoutEndLabels(
          geometries
            .filter(l => l.geometry.endpoint)
            .map(l => {
              const base = l.label ?? l.key;
              const pct = axisKind === 'percent' ? formatEndPercent(l.geometry.endpoint.value) : null;
              return { key: l.key, text: pct ? `${base} ${pct}` : base, y: y(l.geometry.endpoint.value) };
            }),
          railWidth,
          Math.max(1, height - PAD_TOP - PAD_BOTTOM),
          measureRail,
        )
      : { labels: [], height: Math.max(1, height - PAD_TOP - PAD_BOTTOM) }
  );
  $effect(() => { requiredHeight = rail.height; });
  const rendered = $derived(geometries.map(line => ({
    ...line,
    path: geometryPath(line.geometry, x, y),
    points: line.geometry.segments
      .filter(s => s.length === 1)
      .map(s => ({ x: x(s[0].time), y: y(s[0].value) }))
      .filter(p => Number.isFinite(p.x) && Number.isFinite(p.y)),
  })));
  const tags = $derived(rail.labels.map(tag => { const line=geometries.find(l=>l.key===tag.key); const point=line.geometry.endpoint; return {...tag,color:line.color,connector:`M${x(point.time)},${y(point.value)} L${plotWidth+5},${tag.center}`}; }));
  let owners = $state({ focus: null, pointer: null, touch: null });
  let inputOrder = 0;
  function restoreIdentity() {
    identify(Object.values(owners).filter(Boolean).sort((a, b) => b.order - a.order)[0]?.key ?? null);
  }
  const choose = (key, input) => { owners = { ...owners, [input]: { key, order: ++inputOrder } }; restoreIdentity(); };
  function clearIdentity(event) {
    owners = event?.type === 'pointercancel' || event?.type === 'lostpointercapture'
      ? { ...owners, pointer: null, touch: null }
      : { focus: null, pointer: null, touch: null };
    restoreIdentity();
  }
  function pointerIdentify(event, key) { if (guideState.armed) return; if (event.pointerType !== 'touch') choose(key, 'pointer'); }
  function exit(event, key, input) {
    if (input === 'pointer' && event.relatedTarget?.closest?.('[data-series-key]')?.dataset.seriesKey === key) return;
    if (owners[input]?.key === key) { owners = { ...owners, [input]: null }; restoreIdentity(); }
  }
  $effect(() => {
    const keys = new Set(geometries.filter(l => l.geometry.endpoint).map(l => l.key));
    untrack(() => {
      let changed = false;
      const next = { ...owners };
      for (const input of ['focus', 'pointer', 'touch']) {
        if (next[input] && !keys.has(next[input].key)) { next[input] = null; changed = true; }
      }
      if (changed) { owners = next; restoreIdentity(); }
    });
  });
  $effect(() => {
    const outside = (event) => { if (owners.touch && (!el?.contains(event.target) || event.target.closest?.('[data-series-key]')?.dataset.seriesKey !== owners.touch.key)) { owners = { ...owners, touch: null }; restoreIdentity(); } };
    const escape = (event) => { if (event.key === 'Escape') clearIdentity(); };
    document.addEventListener('pointerdown', outside); document.addEventListener('keydown', escape);
    return () => { document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', escape); };
  });
</script>
<div bind:this={el} class="analytic-plot simple-lines" style={`height:${actualHeight}px;touch-action:${guideState.armed ? 'none' : touchActionFor(zoomed)}`} role={profile === 'comparison' ? 'group' : 'img'} aria-label={label} data-chart-profile={profile} data-zoomed={zoomed ? 'true' : 'false'} data-visible-from={view ? isoZ(view.from) : undefined} data-visible-to={view ? isoZ(view.to) : undefined} data-highlight={hoverKey ?? undefined} ondblclick={e => { if (!guideState.armed) reset(e); }} onpointerdown={onPointerDown} onpointermove={onPointerMove} onpointerup={onPointerUp} onpointercancel={onPointerUp} onlostpointercapture={onPointerUp}>
{#if displayView}
<Chart bind:context x="time" y="value" xScale={timeframe ? scaleUtc() : scaleTime()} xDomain={[new Date(displayView.from),new Date(displayView.to)]} yScale={scaleLinear()} yDomain={yDomain ?? [0,1]} yNice={false} padding={{left, right:right+railWidth,top:PAD_TOP,bottom:PAD_BOTTOM}}>
<Svg>
<defs><clipPath id={clipId}><rect width={plotWidth} height={plotHeight}/></clipPath></defs>
<g clip-path={`url(#${clipId})`} aria-hidden="true" data-marker-count={visibleMarkers.length} data-band-count={bands.length} data-signal-count={visibleSignals.length}>
{#each bands as band}
{@const a=Math.max(0,x(Date.parse(band.from)))}{@const b=Math.min(plotWidth,x(Date.parse(band.to)))}
{#if b>a}<rect class="simple-lines__band simple-lines__band--{band.tint}" data-current={band.current ? 'true' : undefined} x={a} y="0" width={b-a} height={plotHeight}/>{/if}
{/each}
{#each visibleMarkers as marker (marker.id)}{@const px=x(Date.parse(marker.timestamp))}{#if Number.isFinite(px)}<line class="simple-lines__time-marker" data-marker-id={marker.id} data-marker-kind={marker.kind} data-timestamp={marker.timestamp} x1={px} x2={px + 0.01} y1="0" y2={plotHeight}><title>{marker.label ?? marker.timestamp}</title></line>{/if}{/each}
{#if guideState.armed && guideState.cursorMs !== null && Number.isFinite(guideState.cursorMs) && displayView && guideState.cursorMs >= displayView.from && guideState.cursorMs <= displayView.to}{@const gpx=x(guideState.cursorMs)}{#if Number.isFinite(gpx)}<line class="simple-lines__guide-line" data-testid="time-marker-guide" data-guide-timestamp={new Date(Math.round(guideState.cursorMs)).toISOString()} x1={gpx} x2={gpx + 0.01} y1="0" y2={plotHeight} pointer-events="none"/>{/if}{/if}
{#each visibleSignals as signal (signal.timestamp + signal.kind)}
<circle data-testid="btc-signal-point" data-kind={signal.kind} data-timestamp={signal.timestamp} cx={x(signal.time)} cy={y(signal.value)} r="3" fill={signal.kind === 'BUY' ? '#167d47' : '#b63838'}><title>{signal.kind} {signal.timestamp.slice(0, 10)}</title></circle>
{/each}
</g>
{#if yDomain}<Axis placement="left" grid rule ticks={yTicks} format={yFormat} tickLabelProps={axisText}/>{/if}
{#if xAxis}<Axis placement="bottom" rule ticks={xAxis.ticks} format={xAxis.format} tickLabelProps={axisText} tickOcclusion/>{:else}<Axis placement="bottom" rule ticks={4} tickLabelProps={axisText} tickOcclusion/>{/if}
{#if profile === 'comparison'}
  <g clip-path={`url(#${clipId})`}>
    {#each rendered as line (line.key)}
      <g data-series-key={line.key} opacity={hoverKey && hoverKey !== line.key ? .25 : 1}>
        <path data-price-path data-series-key={line.key} d={line.path} fill="none" stroke={line.color} stroke-width={(line.width ?? 2) + (hoverKey === line.key ? 1.5 : 0)} pointer-events="none"/>
        <path data-price-hit role="presentation" aria-hidden="true" data-series-key={line.key} d={line.path} fill="none" stroke="transparent" stroke-width="10" pointer-events="stroke" onpointerenter={e => pointerIdentify(e, line.key)} onpointerleave={e => exit(e, line.key, 'pointer')} onpointerdown={e => { if (e.pointerType === 'touch') choose(line.key, 'touch'); }} onpointercancel={clearIdentity}/>
        {#each line.points as point}
          <circle cx={point.x} cy={point.y} r="2.5" fill={line.color}/>
          <circle role="presentation" aria-hidden="true" data-series-key={line.key} cx={point.x} cy={point.y} r="6" fill="transparent" onpointerenter={e => pointerIdentify(e, line.key)} onpointerleave={e => exit(e, line.key, 'pointer')} onpointerdown={e => { if (e.pointerType === 'touch') choose(line.key, 'touch'); }} onpointercancel={clearIdentity}/>
        {/each}
      </g>
    {/each}
  </g>
  {#each tags as tag (tag.key)}
    <path data-connector data-chart-rail data-series-key={tag.key} role="presentation" aria-hidden="true" d={tag.connector} fill="none" stroke={tag.color} stroke-dasharray="3 3" opacity={hoverKey && hoverKey !== tag.key ? .25 : .7} pointer-events="stroke" onpointerenter={e => pointerIdentify(e, tag.key)} onpointerleave={e => exit(e, tag.key, 'pointer')} onpointerdown={e => { if(e.pointerType === 'touch') choose(tag.key, 'touch'); }} onpointercancel={clearIdentity}/>
    <foreignObject data-chart-rail x={plotWidth + 5} y={tag.top} width={Math.max(1, railWidth - 5)} height={tag.height}>
      <button type="button" data-chart-control data-series-key={tag.key} aria-label={`Highlight ${tag.text}`} aria-pressed={hoverKey === tag.key} class:active={hoverKey === tag.key} style={`--line-color:${tag.color}`} onpointerenter={e => pointerIdentify(e, tag.key)} onpointerleave={e => exit(e, tag.key, 'pointer')} onfocus={() => choose(tag.key, 'focus')} onblur={e => exit(e, tag.key, 'focus')} onpointerdown={e => { e.stopPropagation(); choose(tag.key, e.pointerType === 'touch' ? 'touch' : 'pointer'); }} onpointercancel={clearIdentity} onclick={e => { if(e.detail === 0) choose(tag.key, 'focus'); }} ondblclick={e => e.stopPropagation()}>{#each tag.rows as row}<span>{row}</span>{/each}</button>
    </foreignObject>
  {/each}

{:else if yDomain}
  <g clip-path={`url(#${clipId})`}>
    {#each rendered as line (line.key)}
      {#if line.path}
        <path data-price-path data-series-key={line.key} d={line.path} fill="none" stroke={line.color} stroke-width={line.width ?? 2} stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>
      {/if}
      {#each line.points as point}
        <circle cx={point.x} cy={point.y} r="2.5" fill={line.color} pointer-events="none"/>
      {/each}
    {/each}
  </g>
{/if}
</Svg>
</Chart>
{/if}
{#if zoomed && !onRangeChange}<button data-chart-control type="button" class="simple-lines__reset" data-testid="chart-reset" onclick={() => reset()}>Reset zoom</button>{/if}
</div>
<style>
.simple-lines{position:relative;min-width:0}button{box-sizing:border-box;width:100%;height:100%;min-height:0;border:1px solid transparent;border-left:3px solid var(--line-color);background:var(--an-panel);color:inherit;text-align:left;font:inherit;font-size:11px;line-height:14px;padding:3px 5px;cursor:pointer}button span{display:block;white-space:pre}button.active,button:focus-visible{border-color:var(--line-color);outline:1px solid var(--line-color)}.simple-lines__reset{position:absolute;right:8px;top:6px;width:auto;height:auto;min-height:0;font:inherit;font-size:10px}
</style>

