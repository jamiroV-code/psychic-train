<script>
  import { Chart, Svg, Spline, Axis } from "layerchart/svg";
  import { scaleUtc, scaleLinear } from "d3-scale";

  /**
   * Pair Trading Screen (Phase 03 Step D3): one line per coin, percent return since the anchor, on a UTC time axis.
   * Every number comes from the server; `lib/pair-trading/screen-lines.ts` sets the axis and the clipped lists.
   * A null value breaks the line (`defined`), nothing is filled. A line leaving the axis is drawn along the edge and
   * named in the clipped-line notes under the plot (never over the lines). The host sits on the analytical ground
   * (`.analytic-plot`, the same in Paper and Dusk); colours are the `--pt-ink-*` identities from
   * `lib/pair-trading/chart-ink.ts`, never literals. Colour carries identity only: BTC dashed in the darkest plot
   * ink, the chosen legs in two leg colours, other coins thin faint ink, late starts dotted with a marker at their
   * own first point. BTC and the legs are drawn above the faint lines and named at their line ends in the column
   * right of the plot. No up/down colour.
   */
  let {
    times = [],
    series = [],
    lo = -0.05,
    hi = 0.05,
    top = [],
    bottom = [],
    height = 400,
    summary = "",
    dataSeries = "[]",
    format = (v) => String(v),
    axisFormat = (v) => String(v),
    tick = (ms) => new Date(ms).toISOString(),
    labels = {},
    onCursor = null,
  } = $props();

  // Cursor contract (UI spec 6.3; Bundle B D-B-2): `setCursor` places the page's cursor; the island reports the bar
  // under the pointer through `onCursor`, at most once per frame. Neither path touches props or React state.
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
  function nearest(ms) {
    let lo = 0;
    let hi = t.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (t[mid] < ms) lo = mid + 1;
      else hi = mid;
    }
    return lo > 0 && ms - t[lo - 1] < t[lo] - ms ? t[lo - 1] : t[lo];
  }
  function pointer(e) {
    if (!xDomain) return;
    const r = e.currentTarget.getBoundingClientRect();
    const f = (e.clientX - r.left - PAD.left) / (r.width - PAD.left - PAD.right);
    report(f < 0 || f > 1 ? null : nearest(xDomain[0] + f * (xDomain[1] - xDomain[0])));
  }

  // Tick rules (UI-66): the x ticks follow the plot width (about 110 px per label), so no two labels meet; under
  // 640 px the end labels leave the right column for a line under the plot, so they never overlap the plot either.
  let plotW = $state(800);
  const narrow = $derived(plotW < 640);

  const INK = { btc: "var(--pt-ink-btc)", long: "var(--pt-ink-long)", short: "var(--pt-ink-short)", other: "var(--pt-ink-other)" };
  const WIDTH = { btc: 2.5, long: 2.75, short: 2.75, other: 0.8 };
  const OPACITY = { btc: 1, long: 1, short: 1, other: 0.35 };
  const ORDER = { other: 0, btc: 1, short: 2, long: 3 };
  const PAD = $derived({ left: 72, right: narrow ? 28 : 190, top: 22, bottom: 34 });
  const xTicks = $derived(Math.max(2, Math.min(8, Math.floor((plotW - PAD.left - PAD.right) / 110))));

  const t = $derived(times.map((s) => Date.parse(s)));
  const xDomain = $derived(t.length > 1 ? [t[0], t[t.length - 1]] : null);
  const span = $derived(t.length > 1 ? t[t.length - 1] - t[0] : 0);
  const clamp = (v) => (v === null ? null : Math.min(hi, Math.max(lo, v)));

  const lines = $derived(
    [...series]
      .sort((a, b) => ORDER[a.kind] - ORDER[b.kind])
      .map((s) => ({
        ...s,
        points: s.values.map((v, i) => ({ date: t[i], value: clamp(v) })).slice(s.start),
      })),
  );
  const marked = $derived(lines.filter((l) => l.kind !== "other"));
  const LABEL_GAP = 16;
  const plotH = $derived(height - PAD.top - PAD.bottom);
  const placedLabels = $derived.by(() => {
    const items = marked
      .map((l) => ({ l, v: lastValue(l) }))
      .filter((x) => x.v !== null)
      .map((x) => ({ ...x, y: PAD.top + plotH * fy(clamp(x.v)) }))
      .sort((a, b) => a.y - b.y);
    for (let i = 1; i < items.length; i += 1) {
      if (items[i].y - items[i - 1].y < LABEL_GAP) items[i].y = items[i - 1].y + LABEL_GAP;
    }
    return items;
  });
  const lateStarts = $derived(lines.filter((l) => l.late && l.points.length && l.points[0].value !== null));

  const fy = (v) => (hi - v) / (hi - lo);
  const fx = (ms) => (xDomain ? (ms - xDomain[0]) / (xDomain[1] - xDomain[0]) : 0);
  const left = (f) => `calc(${PAD.left}px + (100% - ${PAD.left + PAD.right}px) * ${f})`;

  function lastValue(l) {
    for (let i = l.values.length - 1; i >= 0; i -= 1) if (l.values[i] !== null) return l.values[i];
    return null;
  }
</script>

<div class="pt-screen" role="img" aria-label={summary} data-testid="pt-chart" data-series={dataSeries}>
  <div class="pt-screen__plot" style="height: {height}px" bind:clientWidth={plotW}
    onpointermove={pointer} onpointerleave={() => report(null)}>
    <div class="pt-screen__ylabel" style="top: {PAD.top}px; height: {plotH}px">% change since anchor (USD)</div>
    {#if xDomain}
      <Chart x="date" xScale={scaleUtc()} {xDomain} y="value" yScale={scaleLinear()} yDomain={[lo, hi]} padding={PAD}>
        <Svg>
          <Axis placement="left" grid rule ticks={7} format={axisFormat} tickLabelProps={{ class: "pt-screen__tick" }} />
          <Axis placement="bottom" rule ticks={xTicks} format={(d) => tick(+d, span)}
            tickLabelProps={{ class: "pt-screen__tick pt-screen__tick--x" }} />
          <Spline data={[{ date: t[0], value: 0 }, { date: t[t.length - 1], value: 0 }]}
            style="stroke: var(--an-axis)" stroke-width="1" />
          {#each lines as line (line.key)}
            <Spline
              data={line.points}
              defined={(d) => d.value !== null}
              style="stroke: {INK[line.kind]}"
              strokeWidth={WIDTH[line.kind]}
              opacity={OPACITY[line.kind]}
              stroke-dasharray={line.kind === "btc" ? "7 4" : line.late ? "2 3" : undefined}
              data-key={line.key}
            />
          {/each}
        </Svg>
      </Chart>
      <div class="pt-screen__overlay">
        <div class="pt-screen__anchor" style="left: {left(0)}; top: {PAD.top}px; height: {plotH}px"
          data-testid="pt-anchor-marker"><span>anchor 0%</span></div>
        {#each lateStarts as l (l.key)}
          <div class="pt-screen__start"
            style="left: {left(fx(l.points[0].date))}; top: {PAD.top + plotH * fy(0)}px" title="{l.symbol} own start">
          </div>
        {/each}
        {#if cursorMs !== null && xDomain && cursorMs >= xDomain[0] && cursorMs <= xDomain[1]}
          <div class="pt-screen__cursor" data-testid="pt-chart-cursor" data-ms={cursorMs}
            style="left: {left(fx(cursorMs))}; top: {PAD.top}px; height: {plotH}px"></div>
        {/if}
        {#each (narrow ? [] : placedLabels) as { l, v, y } (l.key)}
          <div class="pt-screen__label" style="top: {y}px; color: {INK[l.kind]}"
            data-testid="pt-line-label-{l.symbol}" data-kind={l.kind}>
            {labels[l.kind] ? labels[l.kind](l.symbol) : l.symbol} {format(v)}
          </div>
        {/each}
      </div>
    {/if}
  </div>
  {#if narrow && placedLabels.length}
    <p class="pt-screen__ends" style="margin-left: {PAD.left}px">
      {#each placedLabels as { l, v }, i (l.key)}{i ? " · " : ""}<span style="color: {INK[l.kind]}"
        data-testid="pt-line-label-{l.symbol}" data-kind={l.kind}>{labels[l.kind] ? labels[l.kind](l.symbol) : l.symbol} {format(v)}</span>{/each}
    </p>
  {/if}
  {#if top.length || bottom.length}
    <div class="pt-screen__clipped" style="margin-left: {PAD.left}px">
      {#if top.length}
        <p data-testid="pt-clipped-top">
          Clipped at the top (axis stops at {axisFormat(hi)}), peak / end:
          {#each top as c, i (c.symbol)}{i ? " · " : " "}<span data-testid="pt-clipped-{c.symbol}">{c.symbol} peak {format(c.extreme)} / end {format(c.end)}</span>{/each}
        </p>
      {/if}
      {#if bottom.length}
        <p data-testid="pt-clipped-bottom">
          Clipped at the bottom (axis stops at {axisFormat(lo)}), low / end:
          {#each bottom as c, i (c.symbol)}{i ? " · " : " "}<span data-testid="pt-clipped-{c.symbol}">{c.symbol} low {format(c.extreme)} / end {format(c.end)}</span>{/each}
        </p>
      {/if}
    </div>
  {/if}
</div>

<style>
  .pt-screen {
    width: 100%;
    font-size: 12px;
    color: var(--an-ink-2);
  }
  .pt-screen__plot {
    position: relative;
    width: 100%;
  }
  .pt-screen :global(.pt-screen__tick) {
    font-size: 12px;
    fill: var(--an-ink-2);
    stroke: none;
  }
  /* The time labels sit a little lower so the first one never touches the bottom value label. */
  .pt-screen :global(.pt-screen__tick--x) {
    transform: translateY(6px);
  }
  .pt-screen__ylabel {
    position: absolute;
    left: 0;
    width: 16px;
    writing-mode: vertical-rl;
    transform: rotate(180deg);
    text-align: center;
    font-size: 12px;
    color: var(--an-ink-2);
  }
  .pt-screen__overlay {
    position: absolute;
    inset: 0;
    pointer-events: none;
  }
  .pt-screen__anchor {
    position: absolute;
    border-left: 1px dashed var(--an-axis);
  }
  /* Above the plot, in its top margin: inside it the coin lines ran through the words (19-12-26). */
  .pt-screen__anchor span {
    position: absolute;
    top: -19px;
    left: 4px;
    white-space: nowrap;
    font-size: 12px;
    color: var(--an-ink-2);
  }
  .pt-screen__start {
    position: absolute;
    width: 7px;
    height: 7px;
    margin: -3.5px 0 0 -3.5px;
    border: 1.5px solid var(--an-ink-2);
    border-radius: 50%;
  }
  .pt-screen__label {
    position: absolute;
    right: 0;
    width: 180px;
    transform: translateY(-50%);
    font-weight: 600;
    white-space: nowrap;
  }
  .pt-screen__cursor {
    position: absolute;
    border-left: 1px solid var(--an-ink-2);
  }
  .pt-screen__ends {
    margin: 4px 0;
    font-weight: 600;
  }
  .pt-screen__clipped p {
    margin: 4px 0;
    line-height: 1.4;
    color: var(--an-ink-2);
  }
</style>
