<script>
  import { onMount } from "svelte";
  import { Chart, Canvas, Svg, Axis, Spline, Points } from "layerchart";
  import { scaleUtc, scaleLinear } from "d3-scale";
  import { toLineSegments, clipSegmentToWindow } from "../lib/chart-segments";
  import { perpGapDates } from "../lib/perp-chart";
  import {
    isZoomed, pinchFactor, wheelFactor, isDoubleTap,
    shouldHandleWheel, touchActionFor,
  } from "../lib/chart-viewport";

  let {
    id, store, gridDates, lines, overlay = null, markerDates = [],
    height = 220, label, unit, showXAxis = true,
  } = $props();

  // Every pane reserves the same two gutters, even without axis B. Narrow
  // labels are compact display formatting; the readout keeps full precision.
  const padding = $derived({
    left: width > 0 && width < 480 ? 56 : 76,
    right: width > 0 && width < 480 ? 56 : 76,
    top: 8, bottom: 28,
  });
  const axisText = { fontSize: 12, fontWeight: 400 };
  const compactAxis = new Intl.NumberFormat("en-US", { notation: "compact", maximumSignificantDigits: 2 });
  const compactWideAxis = new Intl.NumberFormat("en-US", { notation: "compact", maximumSignificantDigits: 4 });
  function axisValue(value) {
    const narrow = width > 0 && width < 480;
    if (value !== 0 && Math.abs(value) < 0.001) {
      return value.toExponential(narrow ? 1 : 3).replace("e+", "e");
    }
    return (narrow ? compactAxis : compactWideAxis).format(value);
  }
  const DAY_MS = 86_400_000;
  let plot = $state(null);
  let width = $state(0);
  const extent = $derived({ from: 0, to: Math.max(0, gridDates.length - 1), minSpan: 2 });
  const view = $derived({ from: store.state.from, to: store.state.to });
  const zoomed = $derived(isZoomed(view, extent));
  const combined = $derived(overlay ? [...lines, overlay] : lines);
  const gapDates = $derived(perpGapDates(gridDates, combined));
  const gridIndex = $derived(new Map(gridDates.map((date, index) => [date, index])));

  const prepared = $derived(lines.map(line => ({
    line, segments: toLineSegments(gridDates, line.values, line.gapBefore),
  })));
  const preparedOverlay = $derived(overlay ? {
    line: overlay, segments: toLineSegments(gridDates, overlay.values, overlay.gapBefore),
  } : null);

  function clip(preparedLine, from, to) {
    return {
      line: preparedLine.line,
      segments: preparedLine.segments
        .map(segment => clipSegmentToWindow(segment, from, to))
        .filter(segment => segment.length > 0),
    };
  }
  const visible = $derived(prepared.map(line => clip(line, view.from, view.to)));
  const visibleOverlay = $derived(preparedOverlay ? clip(preparedOverlay, view.from, view.to) : null);

  function domainFor(drawings) {
    let lo = Infinity;
    let hi = -Infinity;
    for (const drawing of drawings) {
      for (const segment of drawing.segments) {
        for (const point of segment) {
          lo = Math.min(lo, point.value);
          hi = Math.max(hi, point.value);
        }
      }
    }
    if (lo === Infinity) return null;
    const margin = lo === hi ? Math.max(Math.abs(lo) * 0.05, 0.000001) : (hi - lo) * 0.08;
    return [lo - margin, hi + margin];
  }
  const yDomain = $derived(domainFor(visible));
  const overlayDomain = $derived(visibleOverlay ? domainFor([visibleOverlay]) : null);
  const xDomain = $derived.by(() => {
    if (!gridDates.length) return null;
    const first = Date.parse(`${gridDates[0]}T00:00:00Z`);
    const from = first + view.from * DAY_MS;
    const to = first + view.to * DAY_MS;
    return from === to
      ? [new Date(from - DAY_MS / 2), new Date(to + DAY_MS / 2)]
      : [new Date(from), new Date(to)];
  });
  const xTicks = $derived(Math.max(2, Math.min(5, Math.floor((width - padding.left - padding.right) / 100))));
  const utcDate = value => new Date(value).toISOString().slice(0, 10);

  onMount(() => store.registerElement(id, plot));

  function fractionForIndex(index) {
    return view.from === view.to ? 0.5 : (index - view.from) / (view.to - view.from);
  }
  const markerLines = $derived(markerDates.flatMap(date => {
    const index = gridIndex.get(date);
    return index !== undefined && index >= view.from && index <= view.to
      ? [{ date, fraction: fractionForIndex(index) }] : [];
  }));
  const hoverFraction = $derived.by(() => {
    const index = store.state.hoverIndex;
    if (index === null || index < view.from || index > view.to) return null;
    return fractionForIndex(index);
  });

  function plotWidth() {
    return Math.max(1, (plot?.clientWidth ?? 0) - padding.left - padding.right);
  }
  function fractionAt(clientX) {
    const rect = plot.getBoundingClientRect();
    return Math.max(0, Math.min(1, (clientX - rect.left - padding.left) / plotWidth()));
  }
  function setHover(clientX) {
    if (!gridDates.length) return;
    store.setHover(Math.max(0, Math.min(gridDates.length - 1,
      Math.round(view.from + fractionAt(clientX) * (view.to - view.from)))));
  }

  $effect(() => {
    if (!plot) return;
    const wheel = event => {
      if (!shouldHandleWheel(event)) return;
      event.preventDefault();
      store.zoomBy(fractionAt(event.clientX), wheelFactor(event.deltaY));
    };
    plot.addEventListener("wheel", wheel, { passive: false });
    return () => plot.removeEventListener("wheel", wheel);
  });

  const pointers = new Map();
  let pinchDistance = null;
  let lastTap = null;
  function distance() {
    const [first, second] = [...pointers.values()];
    return Math.hypot(first.x - second.x, first.y - second.y);
  }
  function pointerDown(event) {
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 2) {
      pinchDistance = distance();
      lastTap = null;
    } else if (event.pointerType !== "mouse") {
      if (lastTap && isDoubleTap(lastTap.time, event.timeStamp,
        Math.hypot(event.clientX - lastTap.x, event.clientY - lastTap.y))) {
        store.reset();
        lastTap = null;
      } else {
        lastTap = { time: event.timeStamp, x: event.clientX, y: event.clientY };
      }
    }
    try {
      plot.setPointerCapture?.(event.pointerId);
    } catch {
      // Synthetic pointers cannot be captured; movement inside the plot still works.
    }
  }
  function pointerMove(event) {
    const previous = pointers.get(event.pointerId);
    if (!previous) {
      if (event.pointerType !== "touch") setHover(event.clientX);
      return;
    }
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 2 && pinchDistance !== null) {
      const nextDistance = distance();
      const [first, second] = [...pointers.values()];
      store.zoomBy(fractionAt((first.x + second.x) / 2), pinchFactor(pinchDistance, nextDistance));
      pinchDistance = nextDistance;
    } else if (pointers.size === 1 && zoomed) {
      store.panBy((event.clientX - previous.x) / plotWidth());
    }
    setHover(event.clientX);
  }
  function pointerUp(event) {
    pointers.delete(event.pointerId);
    if (pointers.size < 2) pinchDistance = null;
  }
</script>

<div
  class="analytic-plot perp-pane-plot"
  bind:this={plot}
  bind:clientWidth={width}
  style="height: {height}px; touch-action: {touchActionFor(zoomed)}"
  role="img"
  aria-label={`${label} (${unit}), closed daily UTC chart`}
  data-gap-dates={JSON.stringify(gapDates)}
  data-gap-count={gapDates.length}
  data-marker-dates={JSON.stringify(markerDates)}
  data-overlay-key={overlay?.key}
  onpointerdown={pointerDown}
  onpointermove={pointerMove}
  onpointerup={pointerUp}
  onpointercancel={pointerUp}
  onpointerleave={() => { if (!pointers.size) store.setHover(null); }}
  ondblclick={() => store.reset()}
>
  {#if xDomain && yDomain}
    <div class="perp-pane-layer">
      <Chart x="date" y="value" xScale={scaleUtc()} yScale={scaleLinear()} {xDomain} {yDomain} {padding} xNice={false} yNice={false}>
        <Canvas>
          {#each visible as drawing (drawing.line.key)}
            {#each drawing.segments as segment}
              {#if segment.length > 1}
                <Spline data={segment} stroke={drawing.line.color} strokeWidth={2} fill="none" />
              {:else}
                <Points data={segment} r={2.5} fill={drawing.line.color} />
              {/if}
            {/each}
          {/each}
        </Canvas>
        <Svg>
          <Axis placement="left" grid rule ticks={4} format={axisValue} tickLabelProps={axisText} />
          {#if showXAxis}<g data-testid="perp-date-axis"><Axis placement="bottom" rule ticks={xTicks} format={utcDate} tickLabelProps={axisText} tickOcclusion /></g>{/if}
        </Svg>
      </Chart>
    </div>
  {/if}
  {#if xDomain && overlayDomain && visibleOverlay}
    <div class="perp-pane-layer perp-pane-overlay">
      <Chart x="date" y="value" xScale={scaleUtc()} yScale={scaleLinear()} {xDomain} yDomain={overlayDomain} {padding} xNice={false} yNice={false}>
        <Canvas>
          {#each visibleOverlay.segments as segment}
            {#if segment.length > 1}
              <Spline data={segment} stroke={visibleOverlay.line.color} strokeWidth={2} fill="none" />
            {:else}
              <Points data={segment} r={2.5} fill={visibleOverlay.line.color} />
            {/if}
          {/each}
        </Canvas>
        <Svg>
          <Axis placement="right" rule ticks={4} format={axisValue} tickLabelProps={axisText} />
          {#if showXAxis && !yDomain}<g data-testid="perp-date-axis"><Axis placement="bottom" rule ticks={xTicks} format={utcDate} tickLabelProps={axisText} tickOcclusion /></g>{/if}
        </Svg>
      </Chart>
    </div>
  {/if}
  {#if xDomain && !yDomain && !overlayDomain && showXAxis}
    <div class="perp-pane-layer">
      <Chart x="date" xScale={scaleUtc()} {xDomain} {padding} xNice={false}>
        <Svg><g data-testid="perp-date-axis"><Axis placement="bottom" rule ticks={xTicks} format={utcDate} tickLabelProps={axisText} tickOcclusion /></g></Svg>
      </Chart>
    </div>
  {/if}
  {#if !yDomain && !overlayDomain}
    <div class="perp-pane-empty">No data in this range.</div>
  {/if}
  <div class="perp-pane-guides" style="left: {padding.left}px; right: {padding.right}px; top: {padding.top}px; bottom: {padding.bottom}px" aria-hidden="true">
    {#each markerLines as marker (marker.date)}
      <div class="perp-pane-marker" style="left: {marker.fraction * 100}%" title={`Condition met on ${marker.date}`}></div>
    {/each}
    {#if hoverFraction !== null}<div class="perp-pane-cursor" style="left: {hoverFraction * 100}%"></div>{/if}
  </div>
</div>

<style>
  .perp-pane-plot { position: relative; min-width: 0; }
  .perp-pane-layer { position: absolute; inset: 0; }
  .perp-pane-overlay { pointer-events: none; background: transparent; }
  .perp-pane-guides { position: absolute; pointer-events: none; overflow: hidden; }
  .perp-pane-marker, .perp-pane-cursor { position: absolute; top: 0; bottom: 0; border-left: 1px solid var(--an-ink-2); }
  .perp-pane-marker { border-left-style: dashed; }
  .perp-pane-empty { display: grid; place-items: center; height: 100%; color: var(--an-ink-2); }
  :global(.perp-pane-plot svg text) { fill: var(--an-ink-2); font-size: 12px; font-weight: 400; font-family: inherit; }
</style>
