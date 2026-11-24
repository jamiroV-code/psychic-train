<script>
  import { Chart, Svg, Axis, Spline, Rule } from "layerchart";
  import { scaleTime, scaleLinear } from "d3-scale";
  import { toSpreadSeries } from "../lib/pairs-spread-series";

  /**
   * The /pairs spread chart, as the LayerChart pilot.
   *
   * The analytical panel stays light in either shell palette, with the shared
   * plot ink/grid tokens and first series slot.
   *
   * "One source of numerical truth" applies here literally: `spread` values are
   * plotted exactly as the API sent them. Only the date string is turned into a
   * Date so a time scale can position it — no rounding, no resampling, no fill.
   */
  let { points = [], height = 260 } = $props();

  const data = $derived(toSpreadSeries(points));
  const axisText = { fontSize: 12, fontWeight: 400 };
</script>

<div class="spread-chart" style="height: {height}px" data-points={points.length}>
  {#if data.length > 0}
    <Chart
      {data}
      x="date"
      xScale={scaleTime()}
      y="value"
      yScale={scaleLinear()}
      yNice
      padding={{ left: 60, bottom: 26, top: 8, right: 44 }}
    >
      <Svg>
        <Axis placement="left" grid rule tickLabelProps={axisText} />
        <Axis placement="bottom" rule ticks={4} tickLabelProps={axisText} tickOcclusion />
        <!-- A spread oscillates around zero, so the zero line is the reference
             the eye needs; it is drawn under the series, never over it. -->
        <Rule y={0} class="spread-chart__zero" />
        <Spline class="spread-chart__line" />
      </Svg>
    </Chart>
  {/if}
</div>
