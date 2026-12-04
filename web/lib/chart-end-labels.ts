export interface EndLabelInput { key: string; text: string; y: number }
export interface EndLabelLayout extends EndLabelInput { rows: string[]; height: number; top: number; center: number }

function fits(text: string, width: number, measure: (text: string) => number): boolean {
  const measured = measure(text);
  return !Number.isFinite(measured) || measured <= width;
}

function wrapChars(token: string, width: number, measure: (text: string) => number): string[] {
  const out: string[] = [];
  let row = "";
  for (const char of Array.from(token)) {
    if (row && !fits(row + char, width, measure)) {
      out.push(row);
      row = char;
    } else {
      row += char;
    }
  }
  if (row) out.push(row);
  return out;
}

export function wrapChartLabel(text: string, width: number, measure: (text: string) => number): string[] {
  const rows: string[] = [];
  for (const segment of text.split("\n")) {
    const tokens = segment.trim() ? segment.trim().split(/\s+/) : [];
    if (!tokens.length) {
      rows.push("");
      continue;
    }
    let row = "";
    for (const token of tokens) {
      const candidate = row ? `${row} ${token}` : token;
      if (fits(candidate, width, measure)) {
        row = candidate;
      } else if (row) {
        rows.push(row);
        if (fits(token, width, measure)) {
          row = token;
        } else {
          const parts = wrapChars(token, width, measure);
          rows.push(...parts.slice(0, -1));
          row = parts[parts.length - 1] ?? "";
        }
      } else {
        const parts = wrapChars(token, width, measure);
        rows.push(...parts.slice(0, -1));
        row = parts[parts.length - 1] ?? "";
      }
    }
    if (row) rows.push(row);
  }
  return rows.length ? rows : [""];
}
/** Deterministic measured packing. Required height is deliberately uncapped. */
export function layoutEndLabels(inputs: EndLabelInput[], width: number, plotHeight: number, measure: (text: string) => number, lineHeight = 14, gap = 4): { labels: EndLabelLayout[]; height: number } {
  if (!Number.isFinite(width) || width <= 20) {
    return { labels: [], height: Math.max(0, plotHeight) };
  }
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
