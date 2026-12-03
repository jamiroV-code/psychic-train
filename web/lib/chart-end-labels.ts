export interface EndLabelInput { key: string; text: string; y: number }
export interface EndLabelLayout extends EndLabelInput { rows: string[]; height: number; top: number; center: number }

export function wrapChartLabel(text: string, width: number, measure: (text: string) => number): string[] {
  const rows: string[] = [];
  let row = "";
  for (const char of Array.from(text)) {
    if (char === "\n") { rows.push(row); row = ""; continue; }
    if (row && measure(row + char) > width) { rows.push(row); row = char; } else row += char;
  }
  if (row || !rows.length) rows.push(row);
  return rows;
}
/** Deterministic measured packing. Required height is deliberately uncapped. */
export function layoutEndLabels(inputs: EndLabelInput[], width: number, plotHeight: number, measure: (text: string) => number, lineHeight = 14, gap = 4): { labels: EndLabelLayout[]; height: number } {
  const labels = inputs.map((input) => {
    const rows = wrapChartLabel(input.text, Math.max(1, width - 20), measure);
    return { ...input, rows, height: rows.length * lineHeight + 8, top: 0, center: 0 };
  }).sort((a, b) => a.y - b.y || a.key.localeCompare(b.key));
  const height = Math.max(plotHeight, labels.reduce((sum, l) => sum + l.height, 0) + Math.max(0, labels.length - 1) * gap);
  let bottom = -gap;
  for (const label of labels) { const target = Number.isFinite(label.y) ? label.y : 0; label.top = Math.max(bottom + gap, Math.min(height - label.height, target - label.height / 2)); bottom = label.top + label.height; }
  let top = height + gap;
  for (let i = labels.length - 1; i >= 0; i--) { const label = labels[i]; label.top = Math.min(label.top, top - gap - label.height); label.center = label.top + label.height / 2; top = label.top; }
  return { labels, height };
}
