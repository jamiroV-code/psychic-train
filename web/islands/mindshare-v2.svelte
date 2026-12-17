<script>
  import { Chart, Svg, Axis, Area } from "layerchart/svg";
  import { scaleUtc, scaleLinear } from "d3-scale";

  /**
   * Mindshare v2 stacked share chart (FR-22, G-UI, D3-9).
   *
   * Per-layer subpath import (`layerchart/svg`) only, UTC epoch-ms time axis (`scaleUtc`),
   * and `.update(nextProps)` via `createLiveProps` in `entry.js`.
   */
  let { dates = [], series = [], height = 240, label = "Narrative mindshare shares (%)" } = $props();

  const toEpochMs = (d) => new Date(`${d}T00:00:00Z`).getTime();
  const axisText = { fontSize: 12, fontWeight: 400 };

  const times = $derived(dates.map((d) => toEpochMs(d)));

  const stackedLayers = $derived.by(() => {
    if (times.length === 0 || series.length === 0) return [];
    const running = times.map(() => 0);
    return series.map((s) => {
      const points = times.map((t, i) => {
        const v = Number.isFinite(s.values[i]) ? Math.max(0, s.values[i]) : 0;
        const y0 = running[i];
        const y1 = Math.min(100, y0 + v);
        running[i] = y1;
        return { time: t, y0, y1 };
      });
      return { id: s.id, name: s.name, color: s.color, points };
    });
  });

  const xDomain = $derived(
    times.length > 0 ? [times[0], times[times.length - 1]] : null,
  );
</script>

<div class="analytic-plot" style="height: {height}px" role="img" aria-label={label}>
  {#if xDomain && stackedLayers.length > 0}
    <Chart
      x="time"
      xScale={scaleUtc()}
      {xDomain}
      y="y1"
      yScale={scaleLinear()}
      yDomain={[0, 100]}
      padding={{ left: 48, bottom: 26, top: 8, right: 16 }}
    >
      <Svg>
        <Axis placement="left" grid rule ticks={4} format={(v) => `${Math.round(v)}%`} tickLabelProps={axisText} />
        <Axis placement="bottom" rule ticks={4} tickLabelProps={axisText} tickOcclusion />
        {#each stackedLayers as layer (layer.id)}
          <Area
            data={layer.points}
            x="time"
            y0="y0"
            y1="y1"
            fill={layer.color}
            fillOpacity={0.78}
            line={{ stroke: layer.color, "stroke-width": 1 }}
          />
        {/each}
      </Svg>
    </Chart>
  {/if}
</div>
