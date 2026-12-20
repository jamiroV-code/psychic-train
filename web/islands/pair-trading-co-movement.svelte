<script>
  import { scaleLinear, scaleLog } from "d3-scale";

  /**
   * Pair Trading co-movement scatter (Phase 03 Step CM7; REF 17.3). x = correlation of returns with BTC on the
   * fixed -0.2..1.0 domain (lower values sit at the left edge; the page lists them), y = ratio volatility vs BTC per
   * day on a log scale. Neutral dots in faint plot ink; only the chosen legs keep their leg colour and a label; the
   * hovered coin is labelled; no threshold line. Colours are the `--pt-ink-*` identities and the analytical tokens
   * (`lib/pair-trading/chart-ink.ts`; the host sits on `.analytic-plot`), never literals. Dragging a rectangle reports
   * it in data space (`onBrush`), which filters the coin list; the page's Clear button resets it.
   */
  let {
    dots = [],
    height = 360,
    summary = "",
    onBrush = null,
    brush = null,
    format = (v) => String(v),
    formatVol = (v) => String(v),
  } = $props();

  // Cursor contract (UI spec 6.3; Bundle B D-B-2): the scatter has no time axis, so a page cursor has no place here
  // and the pointer reports no time (no `onCursor` call). The handle still takes `setCursor`, so the page subscribes
  // the three Pair Trading islands alike.
  export function setCursor(_ms) {}

  const PAD = { left: 68, right: 16, top: 12, bottom: 38 };
  const LABEL_CHAR_W = 6.5;   // the label's font: an upper bound per character
  const INK = { long: "var(--pt-ink-long)", short: "var(--pt-ink-short)", other: "var(--pt-ink-other)" };
  let width = $state(800);
  let hover = $state(null);
  let drag = $state(null);

  const ys = $derived(dots.map((d) => d.y).filter((v) => v > 0));
  const yDomain = $derived(ys.length ? [Math.min(...ys) * 0.9, Math.max(...ys) * 1.1] : [0.001, 1]);
  const x = $derived(scaleLinear().domain([-0.2, 1.0]).range([PAD.left, width - PAD.right]));
  const y = $derived(scaleLog().domain(yDomain).range([height - PAD.bottom, PAD.top]));
  const xTicks = [-0.2, 0, 0.2, 0.4, 0.6, 0.8, 1.0];
  const yTicks = $derived(y.ticks(4));
  const placed = $derived(
    dots.filter((d) => d.y > 0).map((d) => ({ ...d, px: x(Math.max(-0.2, Math.min(1, d.x))), py: y(d.y) })),
  );

  function point(e) {
    const r = e.currentTarget.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  }
  function down(e) {
    if (!onBrush) return;
    const [px, py] = point(e);
    drag = { x0: px, y0: py, x1: px, y1: py };
  }
  function move(e) {
    const [px, py] = point(e);
    if (drag) drag = { ...drag, x1: px, y1: py };
    let best = null;
    for (const d of placed) {
      const dist = Math.hypot(d.px - px, d.py - py);
      if (dist < 8 && (!best || dist < best.dist)) best = { key: d.key, dist };
    }
    hover = best ? best.key : null;
  }
  function up() {
    if (!drag) return;
    const { x0, x1, y0, y1 } = drag;
    drag = null;
    if (Math.abs(x1 - x0) < 4 || Math.abs(y1 - y0) < 4) return;
    onBrush({ x0: x.invert(x0), x1: x.invert(x1), y0: y.invert(y0), y1: y.invert(y1) });
  }
  const rect = $derived(
    drag
      ? { x: Math.min(drag.x0, drag.x1), y: Math.min(drag.y0, drag.y1), w: Math.abs(drag.x1 - drag.x0), h: Math.abs(drag.y1 - drag.y0) }
      : brush
        ? { x: x(Math.min(brush.x0, brush.x1)), y: y(Math.max(brush.y0, brush.y1)), w: Math.abs(x(brush.x1) - x(brush.x0)),
            h: Math.abs(y(brush.y0) - y(brush.y1)) }
        : null,
  );
</script>

<div class="pt-cm" bind:clientWidth={width} data-testid="pt-cm-scatter" data-dots={JSON.stringify(dots.map((d) => ({ symbol: d.symbol, kind: d.kind })))}>
  <svg {width} {height} role="img" aria-label={summary} onpointerdown={down} onpointermove={move} onpointerup={up}
    onpointerleave={() => { hover = null; drag = null; }}>
    {#each xTicks as t (t)}
      <line x1={x(t)} x2={x(t)} y1={PAD.top} y2={height - PAD.bottom} class="grid" />
      <text x={x(t)} y={height - PAD.bottom + 14} text-anchor="middle">{t.toFixed(1)}</text>
    {/each}
    {#each yTicks as t (t)}
      <line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} class="grid" />
      <text x={PAD.left - 4} y={y(t) + 3} text-anchor="end">{formatVol(t)}</text>
    {/each}
    <text x={(PAD.left + width - PAD.right) / 2} y={height - 2} text-anchor="middle">correlation of returns with BTC</text>
    <text x={12} y={(PAD.top + height - PAD.bottom) / 2} transform="rotate(-90 12 {(PAD.top + height - PAD.bottom) / 2})"
      text-anchor="middle">ratio volatility vs BTC per day (log)</text>
    {#each placed as d (d.key)}
      <circle cx={d.px} cy={d.py} r={d.kind === "other" ? 3.5 : 5} style:fill={INK[d.kind]} data-key={d.key}
        fill-opacity={d.kind === "other" ? 0.6 : 1} />
    {/each}
    <!-- Labels after every dot, on a halo of the plot ground: a dot drawn later never covers a label (19-12-26). -->
    {#each placed as d (d.key)}
      {#if d.kind !== "other" || hover === d.key}
        <!-- A label that would pass the right edge ends left of its dot (20-12-26, 375 px: "SOL 0.86" cut). -->
        {@const text = `${d.symbol} ${format(d.x)}`}
        {@const flip = d.px + 7 + text.length * LABEL_CHAR_W > width - 2}
        <text x={flip ? d.px - 7 : d.px + 7} y={d.py - 6} text-anchor={flip ? "end" : "start"} class="label"
          style:fill={INK[d.kind]}>{text}</text>
      {/if}
    {/each}
    {#if rect}
      <rect x={rect.x} y={rect.y} width={rect.w} height={rect.h} class="brush" data-testid="pt-cm-brush" />
    {/if}
  </svg>
</div>

<style>
  .pt-cm {
    width: 100%;
    font-size: 12px;
    user-select: none;
  }
  .grid {
    stroke: var(--an-grid);
  }
  text {
    fill: var(--an-ink-2);
  }
  .label {
    font-weight: 600;
    paint-order: stroke;
    stroke: var(--an-bg);
    stroke-width: 4px;
    stroke-linejoin: round;
  }
  .brush {
    fill: color-mix(in srgb, var(--an-ink-3) 12%, transparent);
    stroke: var(--an-axis);
    stroke-dasharray: 4 3;
  }
</style>
