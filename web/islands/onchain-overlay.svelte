<script module>
  let nextOverlayClipId = 0;
</script>

<script>
  import { untrack } from "svelte";
  import { Chart, Svg, Axis } from "layerchart";
  import { scaleTime, scaleLinear, scaleLog } from "d3-scale";
  import { clipChartGeometry, geometryPath } from "../lib/chart-geometry";
  import { layoutEndLabels } from "../lib/chart-end-labels";
  import { computeSparseLogTicks } from "../lib/onchain-chart-math";
  import {
    pinchFactor,
    wheelFactor,
    isDoubleTap,
    shouldHandleWheel,
    touchActionFor,
  } from "../lib/chart-viewport";

  /**
   * The /onchain normalised comparison overlay (Quant Workbench split-engine).
   *
   * Migrated to LayerChart `<Svg>` for crisp multi-series vector paths, hover
   * spotlight dimming (`data-series-key`), non-colliding right-rail end labels
   * (`layoutEndLabels`), sparse log ticks, and linked crosshair (`hoverSync`).
   */
  let {
    store,
    gridDates = [],
    lines = [],
    logScale = false,
    format = (v) => String(v),
    height = 320,
    label = "chart",
    hoveredChainId = null,
    onHoverChain = null,
  } = $props();

  const PAD_TOP = 8;
  const PAD_BOTTOM = 26;
  const axisText = { fontSize: 12, fontWeight: 400 };
  const clipId = `onchain-overlay-clip-${++nextOverlayClipId}`;

  let el = $state(null);
  let context = $state(null);
  let width = $state(0);
  let font = $state("400 12px sans-serif");
  let fontRevision = $state(0);
  let requiredHeight = $state(0);
  let localHoverKey = $state(null);
  let userZoomed = $state(false);

  const bounds = $derived(store.visibleBounds());
  const zoomed = $derived(bounds.lo > 0 || bounds.hi < Math.max(0, gridDates.length - 1));

  const xRangeMs = $derived.by(() => {
    if (!gridDates.length) return null;
    const fromMs = Date.parse(`${gridDates[bounds.lo]}T00:00:00Z`);
    const toMs = Date.parse(`${gridDates[bounds.hi]}T00:00:00Z`);
    if (!Number.isFinite(fromMs) || !Number.isFinite(toMs)) return null;
    return fromMs === toMs
      ? { from: fromMs - 43_200_000, to: toMs + 43_200_000 }
      : { from: fromMs, to: toMs };
  });

  function buildGeometryPoints(dates, values, gapBefore = [], positiveOnly = false) {
    const pts = [];
    let sawGap = false;
    for (let i = 0; i < dates.length; i++) {
      if (gapBefore[i] === true) sawGap = true;
      const v = values[i];
      if (v === null || v === undefined || !Number.isFinite(v)) continue;
      if (positiveOnly && v <= 0) continue;
      const time = Date.parse(`${dates[i]}T00:00:00Z`);
      if (!Number.isFinite(time)) continue;
      pts.push({ time, value: v, breakBefore: pts.length > 0 && sawGap });
      sawGap = false;
    }
    return pts;
  }

  const prepared = $derived(
    lines.map((line) => ({
      key: line.key,
      label: line.label ?? line.key,
      color: line.color,
      points: buildGeometryPoints(gridDates, line.values, line.gapBefore, logScale),
    })),
  );

  const geometries = $derived(
    prepared.map((line) => ({
      ...line,
      geometry: xRangeMs
        ? clipChartGeometry(line.points, xRangeMs)
        : { segments: [], endpoint: null },
    })),
  );

  const yDomain = $derived.by(() => {
    let min = Infinity;
    let max = -Infinity;
    for (const line of geometries) {
      for (const seg of line.geometry.segments) {
        for (const p of seg) {
          if (logScale && p.value <= 0) continue;
          if (p.value < min) min = p.value;
          if (p.value > max) max = p.value;
        }
      }
    }
    if (!Number.isFinite(min) || !Number.isFinite(max)) return null;
    if (min === max) {
      return logScale ? [Math.max(min * 0.5, Number.EPSILON), max * 2] : [min - 1, max + 1];
    }
    if (logScale) {
      return [Math.max(min * 0.9, Number.EPSILON), max * 1.1];
    }
    const pad = (max - min) * 0.08;
    return [min - pad, max + pad];
  });

  let measureContext;
  function measure(text) {
    fontRevision;
    if (!measureContext && typeof document !== "undefined") {
      measureContext = document.createElement("canvas").getContext("2d");
    }
    if (!measureContext) return 0;
    measureContext.font = font;
    return measureContext.measureText(String(text)).width;
  }
  function measureRail(text) {
    fontRevision;
    measure("");
    if (!measureContext) return 0;
    measureContext.font = font.replace("12px", "11px");
    return measureContext.measureText(String(text)).width;
  }

  const actualHeight = $derived(Math.max(height, requiredHeight + PAD_TOP + PAD_BOTTOM));
  const provisionalPlotHeight = $derived(Math.max(40, actualHeight - PAD_TOP - PAD_BOTTOM));

  const yTicks = $derived.by(() => {
    if (!yDomain) return [];
    if (logScale) {
      return computeSparseLogTicks(yDomain[0], yDomain[1], provisionalPlotHeight, 26);
    }
    return scaleLinear().domain(yDomain).ticks(4);
  });

  const left = $derived(
    Math.min(
      Math.max(48, width - 2),
      Math.max(54, Math.ceil(Math.max(0, ...yTicks.map((v) => measure(format(v))))) + 14),
    ),
  );
  const right = 10;
  const railWidth = $derived(
    width > 0
      ? Math.min(Math.max(0, width - left - right - 1), 175, Math.max(76, (width - left - right) * 0.28))
      : 120,
  );
  const plotWidth = $derived(context?.width ?? Math.max(1, width - left - right - railWidth));
  const plotHeight = $derived(context?.height ?? Math.max(1, actualHeight - PAD_TOP - PAD_BOTTOM));

  const x = $derived(context?.xScale ?? (() => NaN));
  const y = $derived.by(() => {
    if (context?.yScale) return context.yScale;
    if (!yDomain) return () => NaN;
    const scale = logScale ? scaleLog().domain(yDomain) : scaleLinear().domain(yDomain);
    return scale.range([Math.max(1, height - PAD_TOP - PAD_BOTTOM), 0]);
  });

  $effect(() => {
    if (!el) return;
    const update = () => {
      width = el.clientWidth;
      const style = getComputedStyle(el);
      font = `400 12px ${style.fontFamily}`;
      fontRevision += 1;
    };
    untrack(update);
    const observer = new ResizeObserver(update);
    observer.observe(el);
    let active = true;
    document.fonts?.ready.then(() => {
      if (active) update();
    });
    document.fonts?.addEventListener("loadingdone", update);
    return () => {
      active = false;
      observer.disconnect();
      document.fonts?.removeEventListener("loadingdone", update);
    };
  });

  const rail = $derived(
    yDomain
      ? layoutEndLabels(
          geometries
            .filter((l) => l.geometry.endpoint)
            .map((l) => {
              const ep = l.geometry.endpoint;
              return {
                key: l.key,
                text: `${l.label} ${format(ep.value)}`,
                y: y(ep.value),
              };
            }),
          railWidth,
          Math.max(1, height - PAD_TOP - PAD_BOTTOM),
          measureRail,
        )
      : { labels: [], height: Math.max(1, height - PAD_TOP - PAD_BOTTOM) },
  );
  $effect(() => {
    requiredHeight = rail.height;
  });

  const rendered = $derived(
    geometries.map((line) => ({
      ...line,
      path: geometryPath(line.geometry, x, y),
      points: line.geometry.segments
        .filter((s) => s.length === 1)
        .map((s) => ({ x: x(s[0].time), y: y(s[0].value) }))
        .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y)),
    })),
  );

  const tags = $derived(
    rail.labels
      .map((tag) => {
        const line = geometries.find((l) => l.key === tag.key);
        const point = line?.geometry.endpoint;
        if (!line || !point) return null;
        const px = x(point.time);
        const py = y(point.value);
        if (!Number.isFinite(px) || !Number.isFinite(py)) return null;
        return {
          ...tag,
          color: line.color,
          connector: `M${px},${py} L${plotWidth + 5},${tag.center}`,
        };
      })
      .filter(Boolean),
  );

  // Spotlight state (line hit, rail label, or legend pill from React)
  let owners = $state({ focus: null, pointer: null, touch: null });
  let inputOrder = 0;
  function restoreIdentity() {
    const next = Object.values(owners)
      .filter(Boolean)
      .sort((a, b) => b.order - a.order)[0]?.key ?? null;
    localHoverKey = next;
    onHoverChain?.(next);
  }
  const choose = (key, input) => {
    owners = { ...owners, [input]: { key, order: ++inputOrder } };
    restoreIdentity();
  };
  function clearIdentity(event) {
    owners =
      event?.type === "pointercancel" || event?.type === "lostpointercapture"
        ? { ...owners, pointer: null, touch: null }
        : { focus: null, pointer: null, touch: null };
    restoreIdentity();
  }
  function pointerIdentify(event, key) {
    if (event.pointerType !== "touch") choose(key, "pointer");
  }
  function exit(event, key, input) {
    if (input === "pointer" && event.relatedTarget?.closest?.("[data-series-key]")?.dataset.seriesKey === key) return;
    if (owners[input]?.key === key) {
      owners = { ...owners, [input]: null };
      restoreIdentity();
    }
  }

  $effect(() => {
    const keys = new Set(geometries.filter((l) => l.geometry.endpoint).map((l) => l.key));
    untrack(() => {
      let changed = false;
      const next = { ...owners };
      for (const input of ["focus", "pointer", "touch"]) {
        if (next[input] && !keys.has(next[input].key)) {
          next[input] = null;
          changed = true;
        }
      }
      if (changed) {
        owners = next;
        restoreIdentity();
      }
    });
  });

  $effect(() => {
    const outside = (event) => {
      if (
        owners.touch &&
        (!el?.contains(event.target) ||
          event.target.closest?.("[data-series-key]")?.dataset.seriesKey !== owners.touch.key)
      ) {
        owners = { ...owners, touch: null };
        restoreIdentity();
      }
    };
    const escape = (event) => {
      if (event.key === "Escape") clearIdentity();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  });

  const activeKey = $derived(localHoverKey ?? hoveredChainId ?? null);

  // Linked vertical crosshair from shared hoverSync
  const crosshairX = $derived.by(() => {
    const idx = store.state.hoverIndex;
    if (idx === null || idx < bounds.lo || idx > bounds.hi || !gridDates[idx]) return null;
    const ms = Date.parse(`${gridDates[idx]}T00:00:00Z`);
    const px = x(ms);
    if (!Number.isFinite(px) || px < 0 || px > plotWidth) return null;
    return px;
  });

  function fractionAt(clientX) {
    if (!el) return 0.5;
    const rect = el.getBoundingClientRect();
    return Math.min(1, Math.max(0, (clientX - rect.left - left) / Math.max(1, plotWidth)));
  }

  function excluded(event) {
    return !!event.target?.closest?.("[data-chart-control], [data-chart-rail]");
  }

  function reset(event) {
    if (event && excluded(event)) return;
    userZoomed = false;
    store.reset?.();
  }

  $effect(() => {
    if (!el) return;
    const wheel = (event) => {
      if (excluded(event) || !shouldHandleWheel(event)) return;
      event.preventDefault();
      userZoomed = true;
      if (store.zoomBy) {
        store.zoomBy(fractionAt(event.clientX), wheelFactor(event.deltaY));
      } else {
        store.zoomAt(fractionAt(event.clientX), event.deltaY);
      }
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  });

  const pointers = new Map();
  let pinchStart = null;
  let lastTap = null;
  function distance() {
    const [a, b] = [...pointers.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  }
  function onpointerdown(event) {
    if (excluded(event)) return;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 2) {
      pinchStart = { dist: distance() };
      lastTap = null;
    } else if (event.pointerType !== "mouse" && pointers.size === 1) {
      if (
        lastTap &&
        isDoubleTap(lastTap.ts, event.timeStamp, Math.hypot(event.clientX - lastTap.x, event.clientY - lastTap.y))
      ) {
        reset();
        lastTap = null;
      } else {
        lastTap = { ts: event.timeStamp, x: event.clientX, y: event.clientY };
      }
    }
    try {
      el.setPointerCapture?.(event.pointerId);
    } catch {
      // Synthetic pointers have no capture.
    }
  }
  function onpointermove(event) {
    if (excluded(event)) return;
    const prev = pointers.get(event.pointerId);
    if (prev) {
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (pointers.size === 2 && pinchStart && store.zoomBy) {
        const [a, b] = [...pointers.values()];
        const nextDist = distance();
        userZoomed = true;
        store.zoomBy(fractionAt((a.x + b.x) / 2), pinchFactor(pinchStart.dist, nextDist));
        pinchStart = { dist: nextDist };
      } else if (pointers.size === 1 && zoomed && store.panBy) {
        userZoomed = true;
        store.panBy((event.clientX - prev.x) / Math.max(1, plotWidth));
      }
    }
    if (event.pointerType !== "touch" && gridDates.length > 0) {
      const f = fractionAt(event.clientX);
      const i = Math.round(bounds.lo + f * (bounds.hi - bounds.lo));
      store.setHover(Math.min(bounds.hi, Math.max(bounds.lo, i)));
    }
  }
  function onpointerup(event) {
    const tracked = pointers.delete(event.pointerId);
    if (pointers.size < 2) pinchStart = null;
    if (el?.hasPointerCapture?.(event.pointerId)) el.releasePointerCapture(event.pointerId);
    if (event.type === "pointercancel" || (event.type === "lostpointercapture" && tracked)) clearIdentity(event);
  }
  function onpointerleave() {
    if (!pointers.size) store.setHover(null);
  }
</script>

<div
  class="analytic-plot onchain-overlay-plot"
  bind:this={el}
  style="height: {actualHeight}px; touch-action: {touchActionFor(zoomed)}"
  role="img"
  aria-label={label}
  data-zoomed={zoomed ? "true" : "false"}
  data-highlight={activeKey ?? undefined}
  ondblclick={reset}
  {onpointerdown}
  {onpointermove}
  onpointerup={onpointerup}
  onpointercancel={onpointerup}
  onlostpointercapture={onpointerup}
  {onpointerleave}
>
  {#if xRangeMs && yDomain}
    <Chart
      bind:context
      x="time"
      xScale={scaleTime()}
      xDomain={[new Date(xRangeMs.from), new Date(xRangeMs.to)]}
      y="value"
      yScale={logScale ? scaleLog() : scaleLinear()}
      {yDomain}
      xNice={false}
      yNice={false}
      padding={{ left, right: right + railWidth, top: PAD_TOP, bottom: PAD_BOTTOM }}
    >
      <Svg>
        <defs>
          <clipPath id={clipId}>
            <rect width={plotWidth} height={plotHeight} />
          </clipPath>
        </defs>
        <Axis
          placement="left"
          grid
          rule
          ticks={yTicks}
          format={(v) => format(v)}
          tickLabelProps={axisText}
        />
        <Axis placement="bottom" rule ticks={4} tickLabelProps={axisText} tickOcclusion />

        <g clip-path={`url(#${clipId})`}>
          {#each rendered as line (line.key)}
            <g
              data-series-key={line.key}
              opacity={activeKey && activeKey !== line.key ? 0.22 : 1}
            >
              {#if line.path}
                <path
                  d={line.path}
                  fill="none"
                  stroke={line.color}
                  stroke-width={activeKey === line.key ? 3 : 2}
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  pointer-events="none"
                />
                <path
                  role="presentation"
                  aria-hidden="true"
                  data-series-key={line.key}
                  d={line.path}
                  fill="none"
                  stroke="transparent"
                  stroke-width="10"
                  pointer-events="stroke"
                  onpointerenter={(e) => pointerIdentify(e, line.key)}
                  onpointerleave={(e) => exit(e, line.key, "pointer")}
                  onpointerdown={(e) => {
                    if (e.pointerType === "touch") choose(line.key, "touch");
                  }}
                  onpointercancel={clearIdentity}
                />
              {/if}
              {#each line.points as point}
                <circle cx={point.x} cy={point.y} r="2.5" fill={line.color} pointer-events="none" />
                <circle
                  role="presentation"
                  aria-hidden="true"
                  data-series-key={line.key}
                  cx={point.x}
                  cy={point.y}
                  r="6"
                  fill="transparent"
                  onpointerenter={(e) => pointerIdentify(e, line.key)}
                  onpointerleave={(e) => exit(e, line.key, "pointer")}
                  onpointerdown={(e) => {
                    if (e.pointerType === "touch") choose(line.key, "touch");
                  }}
                  onpointercancel={clearIdentity}
                />
              {/each}
            </g>
          {/each}

          {#if crosshairX !== null}
            <line
              data-testid="onchain-comparison-crosshair"
              x1={crosshairX}
              x2={crosshairX + 0.01}
              y1="0"
              y2={plotHeight}
              stroke="var(--an-ink-2)"
              stroke-width="1"
              stroke-dasharray="3 3"
              pointer-events="none"
            />
          {/if}
        </g>

        {#each tags as tag (tag.key)}
          <path
            data-connector
            data-chart-rail
            data-series-key={tag.key}
            role="presentation"
            aria-hidden="true"
            d={tag.connector}
            fill="none"
            stroke={tag.color}
            stroke-dasharray="3 3"
            opacity={activeKey && activeKey !== tag.key ? 0.22 : 0.7}
            pointer-events="stroke"
            onpointerenter={(e) => pointerIdentify(e, tag.key)}
            onpointerleave={(e) => exit(e, tag.key, "pointer")}
            onpointerdown={(e) => {
              if (e.pointerType === "touch") choose(tag.key, "touch");
            }}
            onpointercancel={clearIdentity}
          />
          <foreignObject
            data-chart-rail
            x={plotWidth + 5}
            y={tag.top}
            width={Math.max(1, railWidth - 5)}
            height={tag.height}
          >
            <button
              type="button"
              data-chart-control
              data-series-key={tag.key}
              aria-label={`Highlight ${tag.text}`}
              aria-pressed={activeKey === tag.key}
              class:active={activeKey === tag.key}
              style={`--line-color:${tag.color}`}
              onpointerenter={(e) => pointerIdentify(e, tag.key)}
              onpointerleave={(e) => exit(e, tag.key, "pointer")}
              onfocus={() => choose(tag.key, "focus")}
              onblur={(e) => exit(e, tag.key, "focus")}
              onpointerdown={(e) => {
                e.stopPropagation();
                choose(tag.key, e.pointerType === "touch" ? "touch" : "pointer");
              }}
              onpointercancel={clearIdentity}
              onclick={(e) => {
                if (e.detail === 0) choose(tag.key, "focus");
              }}
              ondblclick={(e) => e.stopPropagation()}
            >
              {#each tag.rows as row}
                <span>{row}</span>
              {/each}
            </button>
          </foreignObject>
        {/each}
      </Svg>
    </Chart>
  {:else}
    <div class="onchain-overlay-empty">No active series in the current selection.</div>
  {/if}
  {#if userZoomed}
    <button
      data-chart-control
      type="button"
      class="onchain-overlay-reset"
      style="left: {left + 8}px"
      data-testid="onchain-comparison-reset-zoom"
      onclick={() => reset()}
    >
      Reset zoom
    </button>
  {/if}
</div>

<style>
  .onchain-overlay-plot {
    position: relative;
    min-width: 0;
  }
  .onchain-overlay-empty {
    display: grid;
    place-items: center;
    height: 100%;
    font-size: 13px;
    color: var(--an-ink-2);
  }
  :global(.app-main) .onchain-overlay-plot button[data-chart-control] {
    box-sizing: border-box;
    width: 100%;
    height: 100%;
    min-height: 0;
    border: 1px solid transparent;
    border-left: 3px solid var(--line-color);
    border-radius: 0;
    background: var(--an-panel);
    color: var(--an-ink-1);
    text-align: left;
    font: inherit;
    font-size: 11px;
    line-height: 14px;
    padding: 3px 5px;
    cursor: pointer;
  }
  :global(.app-main) .onchain-overlay-plot button[data-chart-control]:hover {
    background: var(--an-panel);
    color: var(--an-ink-1);
  }
  :global(.app-main) .onchain-overlay-plot button[data-chart-control] span {
    display: block;
    white-space: pre;
  }
  :global(.app-main) .onchain-overlay-plot button[data-chart-control].active,
  :global(.app-main) .onchain-overlay-plot button[data-chart-control]:focus-visible {
    border-color: var(--line-color);
    outline: 1px solid var(--line-color);
  }
  :global(.app-main) .onchain-overlay-plot button[data-chart-control].onchain-overlay-reset {
    position: absolute;
    top: 6px;
    width: auto !important;
    height: auto !important;
    min-height: 0;
    background: var(--an-panel);
    color: var(--an-ink-1);
    font: inherit;
    font-size: 11px;
    padding: 2px 6px;
    border: 1px solid var(--an-axis) !important;
    border-left: 1px solid var(--an-axis) !important;
    border-radius: 4px;
  }
</style>
