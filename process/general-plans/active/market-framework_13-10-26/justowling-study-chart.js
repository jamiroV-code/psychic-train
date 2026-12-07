/* Local visual study only. Values are fictional daily funding percentages, not
 * returns or recommendations. Numeric values use percent units: 0.01 = 0.01%.
 * onSelect({date, values}) exposes ISO dates and venue -> number|null records.
 */
const SVG_NS = 'http://www.w3.org/2000/svg';
const VENUES = [
  { key: 'binance', label: 'Binance', color: 'var(--series-a, #315f65)', dash: '' },
  { key: 'bybit', label: 'Bybit', color: 'var(--series-b, #75502f)', dash: '8 4' },
  { key: 'hyperliquid', label: 'Hyperliquid', color: 'var(--series-c, #514d78)', dash: '2 4' },
];
const RANGE_DAYS = { '1m': 30, '3m': 90, '6m': 180 };
const DAY = 86400000;
const FIRST_DAY = Date.UTC(2026, 4, 27);
const PAGE_SIZE = 12;
let instanceCount = 0;

// One immutable, deterministic set, shared by all ranges and all mounted charts.
const SAMPLES = Object.freeze(Array.from({ length: 180 }, (_, index) => {
  const values = {};
  VENUES.forEach((venue, series) => {
    const cycle = Math.sin(index * 0.147 + series * 1.3) * 0.012;
    const slower = Math.cos(index * 0.053 + series * 0.8) * 0.009;
    const detail = (((index * (17 + series * 6) + series * 19) % 31) - 15) * 0.00034;
    values[venue.key] = Number((cycle + slower + detail + 0.003 - series * 0.0015).toFixed(5));
  });
  return Object.freeze({ date: new Date(FIRST_DAY + index * DAY).toISOString().slice(0, 10), values: Object.freeze(values) });
}));

function hasGap(index, series) {
  // A multi-day outage plus an isolated valid observation (day 160) per venue.
  const shift = series * 3;
  return (index >= 25 + shift && index <= 32 + shift)
    || (index >= 78 + shift && index <= 84 + shift)
    || (index >= 151 + shift && index <= 167 + shift && index !== 160 + shift);
}

function svgNode(name, attributes = {}, text) {
  const node = document.createElementNS(SVG_NS, name);
  Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, String(value)));
  if (text !== undefined) node.textContent = text;
  return node;
}

function formatPercent(value) {
  if (value === null) return 'Missing';
  return `${value > 0 ? '+' : ''}${value.toFixed(5)}%`;
}

function dateLabel(date) {
  return `${date.slice(8, 10)} ${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][Number(date.slice(5, 7)) - 1]}`;
}

/**
 * Mount a dependency-free fictional funding chart into an Element.
 * API: setRange('1m'|'3m'|'6m'), setMode('normal'|'gap'|'error'),
 * setSelectedSeries('all'|'binance'|'bybit'|'hyperliquid'), getState(), destroy().
 * Setters return a fresh state snapshot. `values` are numbers in percent units,
 * never fractional ratios; null means missing (gap) or unavailable (error).
 * The 12-row table paginates through every visible sample, including gaps.
 */
export function mountFundingChart(target, { onSelect = () => {} } = {}) {
  if (!(target instanceof Element)) throw new TypeError('Funding chart target must be an Element.');
  if (typeof onSelect !== 'function') throw new TypeError('onSelect must be a function.');

  const id = `jwf-chart-${++instanceCount}`;
  const root = document.createElement('section');
  root.className = 'jwf-chart';
  root.setAttribute('aria-label', 'Fictional daily funding chart');
  root.innerHTML = `
    <style>
      .jwf-chart { --ink:#27211c; --secondary:#55483d; --quiet:#eee5d8; --rule:#c9bbab; --strong-rule:#857361; --focus:#27211c; --paper:var(--plot,#fffdf8); width:100%; min-width:0; box-sizing:border-box; color:var(--ink); background:var(--plot,#fffdf8); font:400 13px/1.5 var(--sans,system-ui,sans-serif); border:1px solid var(--rule); border-radius:5px; overflow:hidden; }
      .jwf-chart *, .jwf-chart *::before, .jwf-chart *::after { box-sizing:border-box; }
      .jwf-chart .jwf-heading { display:none; }
      .jwf-chart .jwf-heading h3 { font-size:15px; font-weight:600; line-height:1.4; margin:0; color:var(--ink); }
      .jwf-chart .jwf-kicker { margin:0; font-size:12px; color:#465249; }
      .jwf-chart .jwf-legend { display:flex; flex-wrap:wrap; gap:6px; padding:12px 16px 4px; }
      .jwf-chart button { min-height:44px; max-width:100%; border:1px solid var(--strong-rule); border-radius:5px; background:var(--plot,#fffdf8); color:var(--ink); padding:6px 10px; font:600 12px/1.4 var(--sans,system-ui,sans-serif); cursor:pointer; }
      .jwf-chart button[aria-pressed="true"] { background:#eee5d8; color:#27211c; border-color:#27211c; box-shadow:inset 0 -2px #27211c; }
      .jwf-chart button:disabled { cursor:default; color:#65594d; background:#eee5d8; }
      .jwf-chart button:focus-visible, .jwf-chart summary:focus-visible { outline:3px solid #27211c; outline-offset:2px; box-shadow:0 0 0 2px #fffdf8; }
      .jwf-chart .jwf-legend button { display:inline-flex; align-items:center; gap:6px; }
      .jwf-chart .jwf-swatch { width:25px; height:12px; flex:none; }
      .jwf-chart .jwf-isolation { margin:5px 16px 0; color:#465249; font-size:12px; }
      .jwf-chart .jwf-plot { width:100%; display:block; touch-action:pan-y; outline:none; border:3px solid transparent; border-radius:5px; }
      .jwf-chart .jwf-plot:focus-visible { border-color:#27211c; }
      .jwf-chart .jwf-axis { fill:#55483d; font:400 12px var(--sans,system-ui,sans-serif); }
      .jwf-chart .jwf-readout { margin:0 16px 12px; padding:12px; border-block:1px solid var(--rule); background:#f7f1e7; font-variant-numeric:tabular-nums; }
      .jwf-chart .jwf-date { display:block; font-size:13px; font-weight:600; margin-bottom:6px; }
      .jwf-chart .jwf-values { display:grid; grid-template-columns:repeat(auto-fit,minmax(132px,1fr)); gap:6px 14px; margin:0; }
      .jwf-chart .jwf-values div { min-width:0; }
      .jwf-chart .jwf-values dt { font-size:12px; color:#465249; }
      .jwf-chart .jwf-values dd { font-size:14px; font-weight:600; margin:0; }
      .jwf-chart .jwf-help { margin:0 16px 12px; font-size:12px; color:#465249; }
      .jwf-chart .jwf-status { margin:0 16px 12px; color:#644126; font-size:13px; font-weight:600; }
      .jwf-chart .jwf-status[hidden] { display:none; }
      .jwf-chart details { border-top:1px solid var(--rule,#c2c6bc); padding:12px 16px; }
      .jwf-chart summary { cursor:pointer; font-size:12px; font-weight:500; color:#29342f; }
      .jwf-chart .jwf-table-wrap { max-width:100%; margin-top:10px; }
      .jwf-chart table { border-collapse:collapse; table-layout:fixed; width:100%; font:400 12px/1.5 var(--sans,system-ui,sans-serif); color:#27211c; font-variant-numeric:tabular-nums; }
      .jwf-chart caption { text-align:left; font-size:12px; padding:0 0 8px; color:#465249; }
      .jwf-chart th, .jwf-chart td { border-bottom:1px solid var(--rule,#c2c6bc); padding:7px 2px; text-align:right; overflow-wrap:anywhere; vertical-align:top; }
      .jwf-chart th { font-weight:600; text-transform:none; letter-spacing:0; background:#eee5d8; color:#55483d; }
      .jwf-chart th:first-child, .jwf-chart td:first-child { text-align:left; width:25%; }
      .jwf-chart .jwf-pages { display:flex; align-items:center; flex-wrap:wrap; justify-content:space-between; gap:8px; margin-top:10px; }
      .jwf-chart .jwf-page-label { font-size:12px; }
      @media (max-width:380px) {
        .jwf-chart .jwf-heading, .jwf-chart .jwf-legend { padding-left:10px; padding-right:10px; }
        .jwf-chart .jwf-isolation, .jwf-chart .jwf-readout, .jwf-chart .jwf-help, .jwf-chart .jwf-status { margin-left:10px; margin-right:10px; }
        .jwf-chart details { padding-left:10px; padding-right:10px; }
        .jwf-chart .jwf-values { grid-template-columns:1fr; }
        .jwf-chart .jwf-values div { display:flex; flex-wrap:wrap; gap:4px 10px; justify-content:space-between; }
      }
    </style>
    <header class="jwf-heading"><h3>Daily funding</h3><p class="jwf-kicker">Fictional samples · percent (%)</p></header>
    <div class="jwf-legend" role="group" aria-label="Visible funding series"></div>
    <p class="jwf-isolation"></p>
    <svg class="jwf-plot" tabindex="0" role="group" aria-label="Fictional daily funding percentages. Interactive chart." aria-describedby="${id}-help ${id}-readout" preserveAspectRatio="xMidYMid meet"></svg>
    <p class="jwf-status" role="status" hidden></p>
    <div class="jwf-readout" id="${id}-readout" aria-live="polite" aria-atomic="true">
      <time class="jwf-date"></time><dl class="jwf-values"></dl>
    </div>
    <p class="jwf-help" id="${id}-help">Focus chart, then use ← / → for dates; Home / End for first / last. Point or tap to inspect. Exact values and all dates are also available below. No return or trading claim.</p>
    <details><summary>Accessible sample table · complete visible range</summary>
      <div class="jwf-table-wrap"></div>
      <div class="jwf-pages"><button type="button" class="jwf-prev">Previous 12</button><span class="jwf-page-label" aria-live="polite"></span><button type="button" class="jwf-next">Next 12</button></div>
    </details>`;
  target.append(root);

  const plot = root.querySelector('.jwf-plot');
  const legend = root.querySelector('.jwf-legend');
  const isolation = root.querySelector('.jwf-isolation');
  const dateOutput = root.querySelector('.jwf-date');
  const valuesOutput = root.querySelector('.jwf-values');
  const status = root.querySelector('.jwf-status');
  const details = root.querySelector('details');
  const tableWrap = root.querySelector('.jwf-table-wrap');
  const previous = root.querySelector('.jwf-prev');
  const next = root.querySelector('.jwf-next');
  const pageLabel = root.querySelector('.jwf-page-label');
  const aborter = new AbortController();
  const listenerOptions = { signal: aborter.signal };
  let range = '3m';
  let mode = 'normal';
  let selectedSeries = 'all';
  let selectedIndex = SAMPLES.length - 1;
  let page = 0;
  let width = 0;
  let destroyed = false;
  let geometry;
  let cursor;
  const seriesGroups = new Map();
  const markerNodes = new Map();
  const legendButtons = new Map();
  const valueNodes = new Map();
  const labelNodes = new Map();

  function firstIndex() { return SAMPLES.length - RANGE_DAYS[range]; }
  function visible(key) { return selectedSeries === 'all' || selectedSeries === key; }
  function valuesAt(index) {
    const result = {};
    VENUES.forEach((venue, series) => {
      result[venue.key] = mode === 'error' || (mode === 'gap' && hasGap(index, series)) ? null : SAMPLES[index].values[venue.key];
    });
    return result;
  }
  function getState() {
    return {
      range, mode, selectedSeries, date: SAMPLES[selectedIndex].date,
      values: valuesAt(selectedIndex), unit: 'percent', fictional: true,
      visibleStart: SAMPLES[firstIndex()].date, visibleEnd: SAMPLES[SAMPLES.length - 1].date,
      visibleSampleCount: RANGE_DAYS[range], totalSampleCount: SAMPLES.length,
      selectedIndex: selectedIndex - firstIndex(), tablePage: page + 1,
      tablePageCount: Math.ceil(RANGE_DAYS[range] / PAGE_SIZE), destroyed,
    };
  }
  function emitSelection() {
    onSelect({ date: SAMPLES[selectedIndex].date, values: valuesAt(selectedIndex) });
  }
  function updateReadout() {
    const sample = SAMPLES[selectedIndex];
    const values = valuesAt(selectedIndex);
    dateOutput.dateTime = sample.date;
    dateOutput.textContent = `${sample.date} · daily funding (%)`;
    VENUES.forEach(venue => {
      valueNodes.get(venue.key).textContent = mode === 'error' ? 'Unavailable' : formatPercent(values[venue.key]);
      labelNodes.get(venue.key).textContent = `${venue.label}${visible(venue.key) ? '' : ' (hidden line)'}`;
    });
    plot.setAttribute('aria-label', `Fictional daily funding chart. Selected ${sample.date}. ${mode === 'error' ? 'Data unavailable.' : 'Use left and right arrows to inspect dates.'}`);
    if (mode === 'error' || !geometry || !cursor) return;
    const x = geometry.x(selectedIndex);
    cursor.setAttribute('x1', x);
    cursor.setAttribute('x2', x);
    VENUES.forEach(venue => {
      const marker = markerNodes.get(venue.key);
      const value = values[venue.key];
      marker.setAttribute('visibility', visible(venue.key) && value !== null ? 'visible' : 'hidden');
      marker.setAttribute('cx', x);
      if (value !== null) marker.setAttribute('cy', geometry.y(value));
    });
  }
  function updateIsolation() {
    isolation.textContent = selectedSeries === 'all'
      ? 'All three venues shown · solid / dashed / dotted'
      : `${VENUES.find(venue => venue.key === selectedSeries).label} only · other lines hidden; all values remain in the readout and table`;
    legendButtons.forEach((button, key) => button.setAttribute('aria-pressed', String(selectedSeries === key)));
    seriesGroups.forEach((group, key) => group.setAttribute('display', visible(key) ? 'inline' : 'none'));
  }

  const allButton = document.createElement('button');
  allButton.type = 'button';
  allButton.textContent = 'All venues';
  allButton.addEventListener('click', () => setSelectedSeries('all'), listenerOptions);
  legend.append(allButton);
  legendButtons.set('all', allButton);
  VENUES.forEach(venue => {
    const button = document.createElement('button');
    button.type = 'button';
    const swatch = svgNode('svg', { class: 'jwf-swatch', viewBox: '0 0 25 12', 'aria-hidden': 'true' });
    swatch.append(svgNode('line', { x1: 1, x2: 24, y1: 6, y2: 6, stroke: venue.color, 'stroke-width': 2.5, 'stroke-dasharray': venue.dash || 'none' }));
    button.append(swatch, document.createTextNode(venue.label));
    button.setAttribute('aria-label', `Show only ${venue.label}`);
    button.addEventListener('click', () => setSelectedSeries(venue.key), listenerOptions);
    legendButtons.set(venue.key, button);
    legend.append(button);
    const item = document.createElement('div');
    const term = document.createElement('dt');
    const value = document.createElement('dd');
    item.append(term, value);
    valuesOutput.append(item);
    labelNodes.set(venue.key, term);
    valueNodes.set(venue.key, value);
  });

  function renderTable() {
    if (!details.open) return;
    const start = firstIndex() + page * PAGE_SIZE;
    const end = Math.min(start + PAGE_SIZE, SAMPLES.length);
    const table = document.createElement('table');
    const caption = document.createElement('caption');
    caption.textContent = `Fictional daily funding (%). ${mode === 'gap' ? 'Missing = unavailable sample, not zero.' : mode === 'error' ? 'Unavailable = no data, not zero.' : 'Numbers are percentages, not returns.'} Rows ${start - firstIndex() + 1}–${end - firstIndex()} of ${RANGE_DAYS[range]}.`;
    table.append(caption);
    const head = document.createElement('thead');
    const headingRow = document.createElement('tr');
    ['Date (2026)', ...VENUES.map(venue => venue.label)].forEach(label => {
      const cell = document.createElement('th');
      cell.scope = 'col';
      cell.textContent = label;
      headingRow.append(cell);
    });
    head.append(headingRow);
    table.append(head);
    const body = document.createElement('tbody');
    for (let index = start; index < end; index += 1) {
      const row = document.createElement('tr');
      const date = document.createElement('th');
      date.scope = 'row';
      const time = document.createElement('time');
      time.dateTime = SAMPLES[index].date;
      time.textContent = dateLabel(SAMPLES[index].date);
      date.append(time);
      row.append(date);
      const values = valuesAt(index);
      VENUES.forEach(venue => {
        const cell = document.createElement('td');
        cell.textContent = mode === 'error' ? 'Unavailable' : formatPercent(values[venue.key]);
        row.append(cell);
      });
      body.append(row);
    }
    table.append(body);
    tableWrap.replaceChildren(table);
    previous.disabled = page === 0;
    next.disabled = end === SAMPLES.length;
    pageLabel.textContent = `Page ${page + 1} / ${Math.ceil(RANGE_DAYS[range] / PAGE_SIZE)}`;
  }

  function renderPlot() {
    width = Math.max(280, Math.round(plot.getBoundingClientRect().width) || Math.round(root.clientWidth) || 280);
    const height = width < 420 ? 258 : 288;
    const left = 53;
    const right = width - 18;
    const top = 29;
    const bottom = height - 39;
    geometry = {
      x: index => left + ((index - firstIndex()) / (RANGE_DAYS[range] - 1)) * (right - left),
      y: value => bottom - ((value + 0.04) / 0.08) * (bottom - top),
      left, right,
    };
    plot.setAttribute('viewBox', `0 0 ${width} ${height}`);
    plot.setAttribute('height', height);
    plot.replaceChildren();
    seriesGroups.clear();
    markerNodes.clear();
    cursor = null;
    plot.append(svgNode('title', {}, 'Fictional daily funding percentages'));
    plot.append(svgNode('desc', {}, 'Three deterministic fictional venue series. Solid Binance, dashed Bybit, dotted Hyperliquid. Gaps are not connected. Use the HTML readout or complete paginated table for exact values.'));
    if (mode === 'error') {
      plot.append(svgNode('text', { x: width / 2, y: height / 2 - 9, 'text-anchor': 'middle', fill: '#29342f', 'font-size': 16, 'font-family': 'system-ui, sans-serif', 'font-weight': 600 }, 'Funding data unavailable'));
      plot.append(svgNode('text', { x: width / 2, y: height / 2 + 16, 'text-anchor': 'middle', class: 'jwf-axis' }, 'No values shown — not zero.'));
    } else {
      plot.append(svgNode('text', { x: left, y: 16, class: 'jwf-axis' }, 'Funding (%)'));
      [-0.04, 0, 0.04].forEach(tick => {
        const y = geometry.y(tick);
        plot.append(svgNode('line', { x1: left, x2: right, y1: y, y2: y, stroke: tick === 0 ? '#857361' : '#ded5c8', 'stroke-width': 1, 'stroke-dasharray': tick === 0 ? 'none' : '2 4' }));
        plot.append(svgNode('text', { x: left - 8, y: y + 4, 'text-anchor': 'end', class: 'jwf-axis' }, `${tick > 0 ? '+' : ''}${tick.toFixed(2)}`));
      });
      const tickCount = width < 420 ? 2 : width < 640 ? 3 : 4;
      for (let tick = 0; tick < tickCount; tick += 1) {
        const index = firstIndex() + Math.round(tick * (RANGE_DAYS[range] - 1) / (tickCount - 1));
        const x = geometry.x(index);
        plot.append(svgNode('line', { x1: x, x2: x, y1: bottom, y2: bottom + 5, stroke: '#818a80', 'stroke-width': 1 }));
        plot.append(svgNode('text', { x, y: bottom + 23, 'text-anchor': tick === 0 ? 'start' : tick === tickCount - 1 ? 'end' : 'middle', class: 'jwf-axis' }, dateLabel(SAMPLES[index].date)));
      }
      VENUES.forEach((venue, series) => {
        const group = svgNode('g', { 'aria-hidden': 'true' });
        const segments = [];
        let segment = [];
        for (let index = firstIndex(); index < SAMPLES.length; index += 1) {
          if (mode === 'gap' && hasGap(index, series)) {
            if (segment.length) segments.push(segment);
            segment = [];
          } else segment.push(index);
        }
        if (segment.length) segments.push(segment);
        segments.forEach(indices => {
          if (indices.length === 1) {
            const index = indices[0];
            group.append(svgNode('circle', { cx: geometry.x(index), cy: geometry.y(SAMPLES[index].values[venue.key]), r: 3, fill: venue.color }));
          } else {
            const path = indices.map((index, point) => `${point === 0 ? 'M' : 'L'}${geometry.x(index).toFixed(2)},${geometry.y(SAMPLES[index].values[venue.key]).toFixed(2)}`).join(' ');
            group.append(svgNode('path', { d: path, fill: 'none', stroke: venue.color, 'stroke-width': 2.25, 'stroke-dasharray': venue.dash || 'none', 'stroke-linecap': venue.dash === '2 4' ? 'round' : 'butt', 'stroke-linejoin': 'round' }));
          }
        });
        seriesGroups.set(venue.key, group);
        plot.append(group);
      });
      cursor = svgNode('line', { x1: 0, x2: 0, y1: top, y2: bottom, stroke: '#59685c', 'stroke-width': 1, 'stroke-dasharray': '3 4', 'aria-hidden': 'true', 'pointer-events': 'none' });
      plot.append(cursor);
      VENUES.forEach(venue => {
        const marker = svgNode('circle', { r: 4, fill: 'var(--plot, #f7f8f4)', stroke: venue.color, 'stroke-width': 2.5, 'aria-hidden': 'true', 'pointer-events': 'none' });
        markerNodes.set(venue.key, marker);
        plot.append(marker);
      });
    }
    status.hidden = mode === 'normal';
    status.textContent = mode === 'error'
      ? 'Unavailable state: no funding observations can be displayed. Missing values are never treated as zero.'
      : 'Gap study: missing days break each line. Standalone observations remain visible as dots.';
    updateIsolation();
    updateReadout();
  }

  function selectIndex(index) {
    if (destroyed || mode === 'error') return;
    const bounded = Math.max(firstIndex(), Math.min(SAMPLES.length - 1, index));
    if (bounded === selectedIndex) return;
    selectedIndex = bounded;
    updateReadout();
    emitSelection();
  }
  function inspectPointer(event) {
    if (destroyed || mode === 'error' || !geometry) return;
    const bounds = plot.getBoundingClientRect();
    const style = getComputedStyle(plot);
    const borderLeft = Number.parseFloat(style.borderLeftWidth) || 0;
    const borderRight = Number.parseFloat(style.borderRightWidth) || 0;
    const contentWidth = bounds.width - borderLeft - borderRight;
    if (contentWidth <= 0) return;
    const localX = ((event.clientX - bounds.left - borderLeft) / contentWidth) * width;
    const fraction = Math.max(0, Math.min(1, (localX - geometry.left) / (geometry.right - geometry.left)));
    selectIndex(firstIndex() + Math.round(fraction * (RANGE_DAYS[range] - 1)));
  }
  plot.addEventListener('pointermove', inspectPointer, listenerOptions);
  plot.addEventListener('pointerdown', inspectPointer, listenerOptions);
  plot.addEventListener('keydown', event => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    if (event.key === 'Home') selectIndex(firstIndex());
    else if (event.key === 'End') selectIndex(SAMPLES.length - 1);
    else selectIndex(selectedIndex + (event.key === 'ArrowLeft' ? -1 : 1));
  }, listenerOptions);
  details.addEventListener('toggle', renderTable, listenerOptions);
  previous.addEventListener('click', () => { page = Math.max(0, page - 1); renderTable(); }, listenerOptions);
  next.addEventListener('click', () => { page = Math.min(Math.ceil(RANGE_DAYS[range] / PAGE_SIZE) - 1, page + 1); renderTable(); }, listenerOptions);

  function setRange(value) {
    if (!Object.prototype.hasOwnProperty.call(RANGE_DAYS, value)) throw new RangeError('Range must be 1m, 3m or 6m.');
    if (destroyed || range === value) return getState();
    range = value;
    selectedIndex = Math.max(firstIndex(), selectedIndex);
    page = 0;
    renderPlot();
    renderTable();
    emitSelection();
    return getState();
  }
  function setMode(value) {
    if (!['normal', 'gap', 'error'].includes(value)) throw new RangeError('Mode must be normal, gap or error.');
    if (destroyed || mode === value) return getState();
    mode = value;
    renderPlot();
    renderTable();
    emitSelection();
    return getState();
  }
  function setSelectedSeries(value) {
    if (value !== 'all' && !VENUES.some(venue => venue.key === value)) throw new RangeError('Unknown funding venue.');
    if (destroyed || selectedSeries === value) return getState();
    selectedSeries = value;
    updateIsolation();
    updateReadout();
    return getState();
  }

  renderPlot();
  const observer = new ResizeObserver(() => {
    if (destroyed) return;
    const nextWidth = Math.max(280, Math.round(plot.getBoundingClientRect().width) || 280);
    if (nextWidth !== width) renderPlot();
  });
  observer.observe(root);
  emitSelection();

  return {
    setRange, setMode, setSelectedSeries, getState,
    destroy() {
      if (destroyed) return;
      destroyed = true;
      aborter.abort();
      observer.disconnect();
      root.remove();
      seriesGroups.clear();
      markerNodes.clear();
    },
  };
}
