<script>
  import { Chart, Svg, Spline, Axis } from "layerchart";
  import { scaleUtc, scaleLinear } from "d3-scale";

  /**
   * Pair Trading Screen (Phase 03 Step D3): one line per coin, percent return since the anchor, on a UTC time axis.
   * Every number comes from the server; `lib/pair-trading/screen-lines.ts` sets the axis and the clipped lists.
   * A null value breaks the line (`defined`), nothing is filled. A line leaving the axis is drawn along the edge and
   * named in the edge box. Colour carries identity only: BTC dark and dashed, the chosen legs in two leg colours,
   * other coins light grey, late starts dotted with a marker at their own first point. No up/down colour.
   */
  let {
    times = [],
    series = [],
    lo = -0.05,
    hi = 0.05,
    top = [],
    bottom = [],
    height = 380,
    summary = "",
    dataSeries = "[]",
    format = (v) => String(v),
    axisFormat = (v) => String(v),
    tick = (ms) => new Date(ms).toISOString(),
    labels = {},
  } = $props();

  const COLOR = { btc: "#1f2937", long: "#2563eb", short: "#c2410c", other: "#c4c8cf" };
  const ORDER = { other: 0, btc: 1, short: 2, long: 3 };
  const PAD = { left: 52, right: 150, top: 10, bottom: 22 };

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
  const lateStarts = $derived(lines.filter((l) => l.late && l.points.length && l.points[0].value !== null));

  const fy = (v) => (hi - v) / (hi - lo);
  const fx = (ms) => (xDomain ? (ms - xDomain[0]) / (xDomain[1] - xDomain[0]) : 0);
  const left = (f) => `calc(${PAD.left}px + (100% - ${PAD.left + PAD.right}px) * ${f})`;
  const topOf = (f) => `calc(${PAD.top}px + (100% - ${PAD.top + PAD.bottom}px) * ${f})`;

  function lastValue(l) {
    for (let i = l.values.length - 1; i >= 0; i -= 1) if (l.values[i] !== null) return l.values[i];
    return null;
  }
</script>

<div class="pt-screen" style="height: {height}px" role="img" aria-label={summary} data-testid="pt-chart"
  data-series={dataSeries}>
  {#if top.length}
    <div class="pt-screen__edge pt-screen__edge--top" data-testid="pt-clipped-top">
      Clipped at the top (axis stops at {axisFormat(hi)}):
      {#each top as c, i (c.symbol)}{i ? " · " : " "}<span data-testid="pt-clipped-{c.symbol}">{c.symbol} peak {format(c.extreme)} / end {format(c.end)}</span>{/each}
    </div>
  {/if}
  {#if xDomain}
    <Chart x="date" xScale={scaleUtc()} {xDomain} y="value" yScale={scaleLinear()} yDomain={[lo, hi]} padding={PAD}>
      <Svg>
        <Axis placement="left" grid rule ticks={6} format={axisFormat} />
        <Axis placement="bottom" rule ticks={5} format={(d) => tick(+d, span)} />
        <Spline data={[{ date: t[0], value: 0 }, { date: t[t.length - 1], value: 0 }]} stroke="#6b7280"
          stroke-width="1" />
        {#each lines as line (line.key)}
          <Spline
            data={line.points}
            defined={(d) => d.value !== null}
            stroke={COLOR[line.kind]}
            stroke-width={line.kind === "other" ? 1 : 2}
            stroke-dasharray={line.kind === "btc" ? "6 4" : line.late ? "2 3" : undefined}
            data-key={line.key}
          />
        {/each}
      </Svg>
    </Chart>
    <div class="pt-screen__overlay">
      <div class="pt-screen__anchor" style="left: {left(0)}" data-testid="pt-anchor-marker">anchor 0%</div>
      {#each lateStarts as l (l.key)}
        <div class="pt-screen__start" style="left: {left(fx(l.points[0].date))}; top: {topOf(fy(0))}"
          title="{l.symbol} own start"></div>
      {/each}
      {#each marked as l (l.key)}
        {@const v = lastValue(l)}
        {#if v !== null}
          <div class="pt-screen__label" style="top: {topOf(fy(clamp(v)))}; color: {COLOR[l.kind]}"
            data-testid="pt-line-label-{l.symbol}" data-kind={l.kind}>
            {labels[l.kind] ? labels[l.kind](l.symbol) : l.symbol} {format(v)}
          </div>
        {/if}
      {/each}
    </div>
  {/if}
  {#if bottom.length}
    <div class="pt-screen__edge pt-screen__edge--bottom" data-testid="pt-clipped-bottom">
      Clipped at the bottom (axis stops at {axisFormat(lo)}):
      {#each bottom as c, i (c.symbol)}{i ? " · " : " "}<span data-testid="pt-clipped-{c.symbol}">{c.symbol} low {format(c.extreme)} / end {format(c.end)}</span>{/each}
    </div>
  {/if}
</div>

<style>
  .pt-screen {
    position: relative;
    width: 100%;
    font-size: 11px;
  }
  .pt-screen__overlay {
    position: absolute;
    inset: 0;
    pointer-events: none;
  }
  .pt-screen__anchor {
    position: absolute;
    top: 0;
    bottom: 22px;
    border-left: 1px dashed #6b7280;
    padding-left: 3px;
    color: #374151;
  }
  .pt-screen__start {
    position: absolute;
    width: 6px;
    height: 6px;
    margin: -3px 0 0 -3px;
    border: 1px solid #374151;
    border-radius: 50%;
    background: #fff;
  }
  .pt-screen__label {
    position: absolute;
    right: 4px;
    width: 140px;
    transform: translateY(-50%);
    font-weight: 600;
    white-space: nowrap;
  }
  .pt-screen__edge {
    position: absolute;
    left: 56px;
    right: 150px;
    z-index: 1;
    padding: 2px 6px;
    border: 1px solid #9ca3af;
    background: #fff;
    color: #111827;
  }
  .pt-screen__edge--top {
    top: 0;
  }
  .pt-screen__edge--bottom {
    bottom: 22px;
  }
</style>
