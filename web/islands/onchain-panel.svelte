<script>
  import { Chart, Canvas, Svg, Spline, Points, Area, Axis } from "layerchart";
  import { scaleTime, scaleLinear, scaleLog } from "d3-scale";
  import { clipSegmentToWindow, toLineSegments } from "../lib/chart-segments";
  import { formatCount } from "../lib/onchain-view-model";
  import {
    computePanelYDomain,
    computeSparseLogTicks,
    findVisibleCeilingSpikes,
  } from "../lib/onchain-chart-math";
  import {
    pinchFactor,
    wheelFactor,
    isDoubleTap,
    shouldHandleWheel,
    touchActionFor,
  } from "../lib/chart-viewport";

  /**
   * One /onchain chain panel (Canvas + SVG Hybrid).
   *
   * Default layers: EMA7 (muted) + EMA28 (bold) + pre-launch context +
   * floor/ramp markers. Daily Raw line is toggleable (`showRaw`). Server-
   * computed `yCap` suppresses single-day spike distortion while drawing
   * explicit unclipped SVG ceiling markers (`▲`) at `y = yScale(yCap)`.
   */
  let {
    store,
    chainId = "",
    gridDates = [],
    value = [],
    preLaunchValue = [],
    ema7 = [],
    ema28 = [],
    gapBefore = [],
    markers = [],
    showRaw = false,
    logScale = false,
    yCap = null,
    spikeDates = [],
    color,
    rawColor,
    preLaunchColor,
    preLaunchFill,
    floorColor,
    rampColor,
    height = 220,
    label = "chart",
  } = $props();

  const PAD = { left: 60, bottom: 26, top: 8, right: 16 };
  const axisText = { fontSize: 12, fontWeight: 400 };

  let plot = $state(null);
  let context = $state(null);
  let width = $state(0);

  const bounds = $derived(store.visibleBounds());
  const zoomed = $derived(bounds.lo > 0 || bounds.hi < Math.max(0, gridDates.length - 1));

  function sanitizeForScale(arr, positiveOnly) {
    if (!positiveOnly) return arr;
    return arr.map((v) => (v !== null && v !== undefined && Number.isFinite(v) && v > 0 ? v : null));
  }

  const rawSegments = $derived(toLineSegments(gridDates, sanitizeForScale(value, logScale), gapBefore));
  const preSegments = $derived(toLineSegments(gridDates, sanitizeForScale(preLaunchValue, logScale), gapBefore));
  const ema7Segments = $derived(toLineSegments(gridDates, sanitizeForScale(ema7, logScale), gapBefore));
  const ema28Segments = $derived(toLineSegments(gridDates, sanitizeForScale(ema28, logScale), gapBefore));

  function cut(segments) {
    return {
      drawn: segments
        .map((s) => clipSegmentToWindow(s, bounds.lo, bounds.hi))
        .filter((s) => s.length > 1),
      isolated: segments
        .filter((s) => s.length === 1)
        .map((s) => s[0])
        .filter((p) => p.i >= bounds.lo && p.i <= bounds.hi),
    };
  }

  const raw = $derived(showRaw ? cut(rawSegments) : { drawn: [], isolated: [] });
  const pre = $derived(cut(preSegments));
  const e7 = $derived(cut(ema7Segments));
  const e28 = $derived(cut(ema28Segments));

  const indexByDate = $derived(new Map(gridDates.map((d, i) => [d, i])));
  const markerPoints = $derived(
    markers
      .map((m) => {
        const i = indexByDate.get(m.date);
        if (i === undefined || i < bounds.lo || i > bounds.hi) return null;
        const v = ema28[i] ?? value[i];
        if (v === null || v === undefined || !Number.isFinite(v)) return null;
        if (logScale && v <= 0) return null;
        return { i, date: new Date(`${m.date}T00:00:00Z`), value: v, kind: m.kind };
      })
      .filter(Boolean),
  );

  const xDomain = $derived.by(() => {
    if (!gridDates.length) return null;
    const fromMs = Date.parse(`${gridDates[bounds.lo]}T00:00:00Z`);
    const toMs = Date.parse(`${gridDates[bounds.hi]}T00:00:00Z`);
    return fromMs === toMs
      ? [new Date(fromMs - 43_200_000), new Date(toMs + 43_200_000)]
      : [new Date(fromMs), new Date(toMs)];
  });

  const yDomain = $derived.by(() => {
    const visibleValues = [];
    const groups = showRaw ? [raw, pre, e7, e28] : [pre, e7, e28];
    for (const group of groups) {
      for (const seg of group.drawn) for (const p of seg) visibleValues.push(p.value);
      for (const p of group.isolated) visibleValues.push(p.value);
    }
    return computePanelYDomain({ visibleValues, yCap, logScale });
  });

  const plotWidth = $derived(context?.width ?? Math.max(1, (width || 400) - PAD.left - PAD.right));
  const plotHeight = $derived(context?.height ?? Math.max(40, height - PAD.top - PAD.bottom));
  const yTicks = $derived(
    yDomain && logScale ? computeSparseLogTicks(yDomain[0], yDomain[1], plotHeight, 26) : 4,
  );

  const x = $derived(context?.xScale ?? (() => NaN));
  const y = $derived(context?.yScale ?? (() => NaN));

  const crosshairX = $derived.by(() => {
    const idx = store.state.hoverIndex;
    if (idx === null || idx < bounds.lo || idx > bounds.hi || !gridDates[idx]) return null;
    const ms = Date.parse(`${gridDates[idx]}T00:00:00Z`);
    const px = x(ms);
    if (!Number.isFinite(px) || px < 0 || px > plotWidth) return null;
    return px;
  });

  const ceilingSpikes = $derived.by(() => {
    if (!yDomain) return [];
    const spikes = findVisibleCeilingSpikes({
      gridDates,
      lo: bounds.lo,
      hi: bounds.hi,
      value,
      spikeDates,
      yCap,
    });
    const capCoord =
      yCap !== null && Number.isFinite(yCap) && (!logScale || yCap > 0) && yCap <= yDomain[1]
        ? y(yCap)
        : 8;
    const sy = Number.isFinite(capCoord) ? Math.max(8, Math.min(plotHeight - 4, capCoord)) : 8;
    return spikes
      .map((s) => {
        const sx = x(Date.parse(`${s.date}T00:00:00Z`));
        if (!Number.isFinite(sx) || sx < 0 || sx > plotWidth) return null;
        return { ...s, sx, sy };
      })
      .filter(Boolean);
  });

  function currentPlotWidth() {
    return Math.max(1, (plot?.clientWidth ?? 0) - PAD.left - PAD.right);
  }
  function fractionAt(clientX) {
    if (!plot) return 0.5;
    const rect = plot.getBoundingClientRect();
    return Math.min(1, Math.max(0, (clientX - rect.left - PAD.left) / currentPlotWidth()));
  }

  $effect(() => {
    if (!plot) return;
    const wheel = (event) => {
      if (!shouldHandleWheel(event)) return;
      event.preventDefault();
      if (store.zoomBy) {
        store.zoomBy(fractionAt(event.clientX), wheelFactor(event.deltaY));
      } else {
        store.zoomAt(fractionAt(event.clientX), event.deltaY);
      }
    };
    plot.addEventListener("wheel", wheel, { passive: false });
    return () => plot.removeEventListener("wheel", wheel);
  });

  const pointers = new Map();
  let pinchStart = null;
  let lastTap = null;
  function distance() {
    const [a, b] = [...pointers.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  }
  function onpointerdown(event) {
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 2) {
      pinchStart = { dist: distance() };
      lastTap = null;
    } else if (event.pointerType !== "mouse" && pointers.size === 1) {
      if (
        lastTap &&
        isDoubleTap(lastTap.ts, event.timeStamp, Math.hypot(event.clientX - lastTap.x, event.clientY - lastTap.y))
      ) {
        store.reset?.();
        lastTap = null;
      } else {
        lastTap = { ts: event.timeStamp, x: event.clientX, y: event.clientY };
      }
    }
    try {
      plot.setPointerCapture?.(event.pointerId);
    } catch {
      // Synthetic pointers cannot be captured.
    }
  }
  function onpointermove(event) {
    const prev = pointers.get(event.pointerId);
    if (prev) {
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (pointers.size === 2 && pinchStart && store.zoomBy) {
        const [a, b] = [...pointers.values()];
        const nextDist = distance();
        store.zoomBy(fractionAt((a.x + b.x) / 2), pinchFactor(pinchStart.dist, nextDist));
        pinchStart = { dist: nextDist };
      } else if (pointers.size === 1 && zoomed && store.panBy) {
        store.panBy((event.clientX - prev.x) / currentPlotWidth());
      }
    }
    if (event.pointerType !== "touch" && gridDates.length > 0) {
      const f = fractionAt(event.clientX);
      const i = Math.round(bounds.lo + f * (bounds.hi - bounds.lo));
      store.setHover(Math.min(bounds.hi, Math.max(bounds.lo, i)));
    }
  }
  function onpointerup(event) {
    pointers.delete(event.pointerId);
    if (pointers.size < 2) pinchStart = null;
    if (plot?.hasPointerCapture?.(event.pointerId)) plot.releasePointerCapture(event.pointerId);
  }
  function onpointerleave() {
    if (!pointers.size) store.setHover(null);
  }
</script>

<div
  class="analytic-plot onchain-panel-plot"
  style="height: {height}px; touch-action: {touchActionFor(zoomed)}"
  role="img"
  aria-label={label}
  bind:this={plot}
  bind:clientWidth={width}
  data-zoomed={zoomed ? "true" : "false"}
  ondblclick={() => store.reset?.()}
  {onpointerdown}
  {onpointermove}
  onpointerup={onpointerup}
  onpointercancel={onpointerup}
  onlostpointercapture={onpointerup}
  {onpointerleave}
>
  {#if xDomain && yDomain}
    <Chart
      bind:context
      x="date"
      xScale={scaleTime()}
      {xDomain}
      y="value"
      yScale={logScale ? scaleLog() : scaleLinear()}
      {yDomain}
      xNice={false}
      yNice={false}
      padding={PAD}
    >
      <Svg>
        <Axis
          placement="left"
          grid
          rule
          ticks={yTicks}
          format={(v) => formatCount(v)}
          tickLabelProps={axisText}
        />
        <Axis placement="bottom" rule ticks={4} tickLabelProps={axisText} tickOcclusion />
      </Svg>

      <Canvas>
        <!-- Pre-launch first, so real values always sit on top of context. -->
        {#each pre.drawn as segment, s (s)}
          <Area data={segment} fill={preLaunchFill} line={{ stroke: preLaunchColor, strokeWidth: 1 }} />
        {/each}

        {#if showRaw}
          {#each raw.drawn as segment, s (s)}
            <Spline data={segment} stroke={rawColor} strokeWidth={1} opacity={0.35} />
          {/each}
          {#if raw.isolated.length > 0}
            <Points data={raw.isolated} r={2} fill={color} />
          {/if}
        {/if}

        {#each e7.drawn as segment, s (s)}
          <Spline data={segment} stroke={color} strokeWidth={1.35} opacity={0.62} />
        {/each}
        {#if e7.isolated.length > 0}
          <Points data={e7.isolated} r={1.75} fill={color} />
        {/if}

        {#each e28.drawn as segment, s (s)}
          <Spline data={segment} stroke={color} strokeWidth={2.25} />
        {/each}
        {#if e28.isolated.length > 0}
          <Points data={e28.isolated} r={2} fill={color} />
        {/if}

        {#if markerPoints.length > 0}
          <!-- Floor is filled, ramp is hollow: both remain identifiable without hue. -->
          <Points
            data={markerPoints.filter((m) => m.kind === "floor")}
            r={3.5}
            fill={floorColor}
          />
          <Points
            data={markerPoints.filter((m) => m.kind !== "floor")}
            r={3.5}
            fill="#fffdf8"
            stroke={rampColor}
            strokeWidth={2}
          />
        {/if}
      </Canvas>

      <Svg>
        <g pointer-events="none">
          {#if crosshairX !== null}
            <line
              data-testid={chainId ? `onchain-panel-${chainId}-crosshair` : undefined}
              x1={crosshairX}
              x2={crosshairX + 0.01}
              y1="0"
              y2={plotHeight}
              stroke="var(--an-ink-2)"
              stroke-width="1"
              stroke-dasharray="3 3"
            />
          {/if}
        </g>

        {#each ceilingSpikes as spike (spike.date)}
          <g
            data-testid="onchain-spike-marker"
            data-spike-date={spike.date}
            transform={`translate(${spike.sx}, ${spike.sy})`}
          >
            <path d="M 0 -6 L -5 4 L 5 4 Z" fill={color} stroke="#fffdf8" stroke-width="1" />
            <title>{`${spike.date}: ${formatCount(spike.value)} (exceeds ceiling)`}</title>
          </g>
        {/each}
      </Svg>
    </Chart>
  {:else}
    <div class="onchain-panel-empty">No positive readings in this range.</div>
  {/if}
</div>

<style>
  .onchain-panel-plot {
    position: relative;
    min-width: 0;
  }
  .onchain-panel-empty {
    display: grid;
    place-items: center;
    height: 100%;
    font-size: 12px;
    color: var(--an-ink-2);
  }
</style>
