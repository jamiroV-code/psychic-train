export type ChartAxisKind = "price" | "percent" | "rsi";

/** Precision belongs to the entire tick set, not to independent labels. */
export function formatChartTicks(ticks: readonly number[], kind: ChartAxisKind = "price"): string[] {
  const suffix = kind === "percent" ? "%" : "";
  const render = (v: number, precision: number, scientific = false) => {
    if (!Number.isFinite(v)) return "";
    if (v === 0) return `0${suffix}`;
    const magnitude = Math.abs(v);
    const unit = magnitude >= 1e12 ? [1e12, "T"] as const : magnitude >= 1e9 ? [1e9, "B"] as const : magnitude >= 1e6 ? [1e6, "M"] as const : magnitude >= 1e3 ? [1e3, "k"] as const : [1, ""] as const;
    const n = v / unit[0];
    const text = scientific ? v.toExponential(precision) : n.toFixed(precision).replace(/(\.\d*?[1-9])0+$|\.0+$/, "$1");
    return `${text}${scientific ? "" : unit[1]}${suffix}`;
  };
  const roundTrips = (label: string, value: number) => {
    if (!Number.isFinite(value)) return label === "";
    const suffix = label.match(/[kMBT]$/)?.[0];
    const scale = suffix === "k" ? 1e3 : suffix === "M" ? 1e6 : suffix === "B" ? 1e9 : suffix === "T" ? 1e12 : 1;
    const numeric = Number.parseFloat(label);
    return Number.isFinite(numeric) && Math.abs(numeric * scale - value) <= 1e-6 * Math.max(1, Math.abs(value));
  };
  for (let precision = 0; precision <= 14; precision++) {
    const labels = ticks.map((v) => render(v, precision));
    if (labels.every((label, i) => ticks[i] === 0 || !/^[-]?0(?:%|[kMBT])?$/.test(label)) && labels.every((label, i) => roundTrips(label, ticks[i])) && labels.every((label, i) => !labels.slice(0, i).some((other, j) => other === label && ticks[j] !== ticks[i]))) return labels;
  }
  for (let precision = 1; precision <= 16; precision++) {
    const labels = ticks.map((v) => render(v, precision, true));
    if (labels.every((label, i) => !labels.slice(0, i).some((other, j) => other === label && ticks[j] !== ticks[i]))) return labels;
  }
  return ticks.map((v) => `${Object.is(v, -0) ? 0 : v}${suffix}`);
}

export function chartTickFormatter(ticks: readonly number[], kind: ChartAxisKind = "price"): (value: number) => string {
  const labels = formatChartTicks(ticks, kind);
  const byValue = new Map(ticks.map((value, i) => [value, labels[i]]));
  return (value) => byValue.get(value) ?? formatChartTicks([value], kind)[0];
}
