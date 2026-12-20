<script>
  import { Chart, Svg, Spline, Axis } from "layerchart/svg";
  import { scaleUtc, scaleLinear } from "d3-scale";

  /**
   * Pair Trading ratio (Phase 04 Step E2): the ratio of the long leg's price to the short leg's on a true UTC time
   * axis. Every number and position comes from `components/pair-trading/pair/ratio-geometry.ts`: points with null
   * where either leg has no US-dollar close (the line breaks there, nothing is bridged), one band per gap from its
   * start to its end (real width), left ticks in ratio levels, right ticks as change since the anchor (only when the
   * anchor value exists). Used for the main chart and the 48-hour inset. Analytical ground (`.analytic-plot` host),
   * plot ink only, no literal colour; the ratio line carries no up/down colour.
   */
  let {
    points = [],
    lo = 0,
    hi = 1,
    left = [],
    right = null,
    bands = [],
    anchor = null,
    height = 320,
    summary = "",
    geometry = "{}",
    ylabel = "",
    tick = (ms) => new Date(ms).toISOString(),
    testid = "pt-ratio",
    onCursor = null,
  } = $props();

  // Cursor contract (UI spec 6.3; Bundle B D-B-2): `setCursor` places the page's cursor; the pointer reports the
  // nearest bar time through `onCursor`, at most once per frame. Wired on the Pair page in PT-UI-4.
  let cursorMs = $state(null);
  export function setCursor(ms) {
    cursorMs = ms;
  }
  let pending = null;
  let frame = 0;
  function report(ms) {
    pending = ms;
    if (frame || !onCursor) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      onCursor?.(pending);
    });
  }
  function pointer(e) {
    if (!xDomain) return;
    const r = e.currentTarget.getBoundingClientRect();
    const f = (e.clientX - r.left - PAD.left) / (r.width - PAD.left - PAD.right);
    if (f < 0 || f > 1) return report(null);
    const ms = xDomain[0] + f * (xDomain[1] - xDomain[0]);
    let best = points[0].ms;
    for (const p of points) if (Math.abs(p.ms - ms) < Math.abs(best - ms)) best = p.ms;
    report(best);
  }

  // Tick rules (UI-66): about 110 px per x label; the right pad keeps the last label inside the host.
  let plotW = $state(800);
  const PAD = $derived({ left: 72, right: right ? 72 : 28, top: 14, bottom: 34 });
  const xTicks = $derived(Math.max(2, Math.min(6, Math.floor((plotW - PAD.left - PAD.right) / 110))));
  const data = $derived(points.map((p) => ({ date: p.ms, value: p.v })));
  const xDomain = $derived(points.length > 1 ? [points[0].ms, points[points.length - 1].ms] : null);
  const span = $derived(xDomain ? xDomain[1] - xDomain[0] : 0);
  const plotH = $derived(height - PAD.top - PAD.bottom);
  const fy = (v) => (hi - v) / (hi - lo);
  const left_ = (f) => `calc(${PAD.left}px + (100% - ${PAD.left + PAD.right}px) * ${f})`;
</script>

<div class="pt-ratio" role="img" aria-label={summary} data-testid={testid} data-geometry={geometry}>
  <div class="pt-ratio__plot" style="height: {height}px" bind:clientWidth={plotW}
    onpointermove={pointer} onpointerleave={() => report(null)}>
    <div class="pt-ratio__ylabel" style="top: {PAD.top}px; height: {plotH}px">{ylabel}</div>
    {#if xDomain}
      <Chart x="date" xScale={scaleUtc()} {xDomain} y="value" yScale={scaleLinear()} yDomain={[lo, hi]} padding={PAD}>
        <Svg>
          <Axis placement="left" grid rule ticks={left.map((t) => t.value)} format={(v) => left.find((t) => t.value === v)?.label ?? String(v)}
            tickLabelProps={{ class: "pt-ratio__tick" }} />
          <Axis placement="bottom" rule ticks={xTicks} format={(d) => tick(+d, span)}
            tickLabelProps={{ class: "pt-ratio__tick pt-ratio__tick--x" }} />
          <Spline {data} defined={(d) => d.value !== null} style="stroke: var(--an-ink-1)" strokeWidth={2} />
        </Svg>
      </Chart>
      <div class="pt-ratio__overlay">
        {#each bands as b (b.start)}
          <div class="pt-ratio__gap" data-testid="{testid}-gap" data-start={b.start} data-end={b.end}
            style="left: {left_(b.x0)}; width: calc((100% - {PAD.left + PAD.right}px) * {b.x1 - b.x0}); top: {PAD.top}px; height: {plotH}px"
            title="No price on both legs {b.start} to {b.end}"></div>
        {/each}
        {#if anchor}
          <div class="pt-ratio__anchor" style="left: {left_(0)}; top: {PAD.top + plotH * fy(anchor.value)}px"
            data-testid="{testid}-anchor"><span class:below={anchor.below ? fy(anchor.value) < 0.75 : fy(anchor.value) < 0.25}>{anchor.label}</span></div>
        {/if}
        {#if right}
          {#each right as t, k (k)}
            <div class="pt-ratio__right" style="top: {PAD.top + plotH * fy(left[k].value)}px">{t.label}</div>
          {/each}
        {/if}
        {#if cursorMs !== null && xDomain && cursorMs >= xDomain[0] && cursorMs <= xDomain[1]}
          <div class="pt-ratio__cursor" data-testid="{testid}-cursor" data-ms={cursorMs}
            style="left: {left_((cursorMs - xDomain[0]) / (xDomain[1] - xDomain[0]))}; top: {PAD.top}px; height: {plotH}px"></div>
        {/if}
      </div>
    {/if}
  </div>
</div>

<style>
  .pt-ratio {
    width: 100%;
    font-size: 12px;
    color: var(--an-ink-2);
  }
  .pt-ratio__plot {
    position: relative;
    width: 100%;
  }
  .pt-ratio :global(.pt-ratio__tick) {
    font-size: 12px;
    fill: var(--an-ink-2);
    stroke: none;
  }
  .pt-ratio :global(.pt-ratio__tick--x) {
    transform: translateY(6px);
  }
  .pt-ratio__ylabel {
    position: absolute;
    left: 0;
    width: 16px;
    writing-mode: vertical-rl;
    transform: rotate(180deg);
    text-align: center;
    font-size: 12px;
    color: var(--an-ink-2);
  }
  .pt-ratio__overlay {
    position: absolute;
    inset: 0;
    pointer-events: none;
  }
  .pt-ratio__gap {
    position: absolute;
    background: var(--an-grid);
    opacity: 0.6;
  }
  .pt-ratio__anchor {
    position: absolute;
    width: 7px;
    height: 7px;
    margin: -3.5px 0 0 -3.5px;
    border: 1.5px solid var(--an-ink-1);
    border-radius: 50%;
  }
  .pt-ratio__anchor span {
    position: absolute;
    left: 6px;
    bottom: 6px;               /* above the point: the line falls after the anchor */
    padding: 0 2px;
    white-space: nowrap;
    color: var(--an-ink-2);
    /* A halo, not a box: the line stays visible around the letters (20-12-26: the box hid the line's start). */
    text-shadow: 0 0 2px var(--an-bg), 0 0 2px var(--an-bg), 0 0 3px var(--an-bg);
  }
  .pt-ratio__anchor span.below {
    bottom: auto;
    top: 6px;                  /* the line rises after the anchor: the label goes under the point */
  }
  .pt-ratio__right {
    position: absolute;
    right: 0;
    width: 64px;
    transform: translateY(-50%);
    text-align: left;
    color: var(--an-ink-2);
  }
  .pt-ratio__cursor {
    position: absolute;
    border-left: 1px solid var(--an-ink-2);
  }
</style>
