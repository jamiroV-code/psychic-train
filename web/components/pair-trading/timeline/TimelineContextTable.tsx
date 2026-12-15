"use client";

// Context twin table (frozen 13, PLAN D2-14, TT-29): a closed <details> under L1 listing, for the committed window,
// each bar close (UTC) with every drawn line's value or its gap phrase, and β and bar counts where served. The anchor
// row reads "anchor: opens of the bar starting here" (D2-2). Values as served; the table computes nothing.
import { fmtValue, valueAt, type MergedChannel } from "@/components/pair-trading/timeline/context-tiles";
import type { Win } from "@/components/pair-trading/timeline/layout";

const MAX_ROWS = 2000;
const utc = (t: number) => `${new Date(t).toISOString().slice(0, 16).replace("T", " ")} UTC`;

export function TimelineContextTable({ l1, l1b, window: win, anchorMs }: {
  l1: MergedChannel | null; l1b: readonly MergedChannel[]; window: Win; anchorMs: number | null;
}) {
  const first = l1?.lines[0];
  const idx: number[] = [];
  if (first) for (let i = 0; i < first.t.length && idx.length < MAX_ROWS; i++) if (first.t[i] >= win.from && first.t[i] <= win.to) idx.push(i);
  const beta = l1?.extra.beta;
  const used = l1?.extra.bars_used;
  const expected = l1?.scalars.bars_expected;
  const cell = (ch: MergedChannel, line: number, t: number) => {
    const l = ch.lines[line];
    const k = l.t.indexOf(t);
    if (k >= 0) {
      const v = l.v[k];
      if (v !== null) return fmtValue(v, ch.unit);
      return l.gaps.find((g) => g.from < t && t <= g.to)?.phrase ?? "no value";
    }
    return valueAt(l, t, ch.unit)?.text ?? "no value";
  };
  return (
    <details className="pt-tl-ctx-table" data-testid="pt-tl-ctx-table">
      <summary>Table of the context values in this window ({idx.length} bar closes)</summary>
      {l1 && first ? (
        <div className="pt-table-scroll">
          <table className="pt-table">
            <thead>
              <tr>
                <th scope="col">Bar close (UTC)</th>
                {l1.lines.map((l) => <th key={l.key} scope="col">{l.label}{l.note ? ` (${l.note})` : ""}</th>)}
                {beta && <th scope="col">β</th>}
                {used && <th scope="col">Bars used{typeof expected === "number" ? ` of ${expected}` : ""}</th>}
                {l1b.map((c) => <th key={c.key} scope="col">{c.key}{c.window ? ` (${c.window})` : ""}</th>)}
              </tr>
            </thead>
            <tbody>
              {idx.map((i) => {
                const t = first.t[i];
                return (
                  <tr key={t} data-testid="pt-tl-ctx-table-row" data-t={t}>
                    <th scope="row">{t === anchorMs ? `${utc(t)} (anchor: opens of the bar starting here)` : utc(t)}</th>
                    {l1.lines.map((l, k) => <td key={l.key}>{cell(l1, k, t)}</td>)}
                    {beta && <td>{typeof beta[i] === "number" ? (beta[i] as number).toFixed(4) : "no value"}</td>}
                    {used && <td>{used[i] ?? "no value"}</td>}
                    {l1b.map((c) => <td key={c.key}>{c.lines.map((_, k) => cell(c, k, t)).join(" · ")}</td>)}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : <p className="pt-meta">No context values loaded for this window.</p>}
    </details>
  );
}
