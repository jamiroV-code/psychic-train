"use client";

// The Co-movement tab of /pair-trading (UI spec 7.3, 5.2; PT-UI-3; UI-25 to UI-28, UI-49): the coin × coin table of r
// for one `cm` window, next to the per-coin grid against BTC in the coin drawer (which stays as it is). Python computes
// r, its 95 % range, Δr in difference mode and the order (`pt_cmo`: aoe, cluster, symbol); this file places them in the
// served order on `MatrixCanvas` and its twin table. Arrow keys move between cells and write the readout; Enter opens
// the inspector with "Open pair" and "Open in timetable" (the pair's rolling correlation is its L1b line there). The
// legs' rows and columns get their outline. Hue stays reserved for the legs; bins are positions, not thresholds.
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type KeyboardEvent } from "react";
import { useUniverseOptional } from "@/components/pair-trading/coins/UniverseProvider";
import { Group, SegButton } from "@/components/pair-trading/screen/Segmented";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { Drawer } from "@/components/pair-trading/shared/Drawer";
import { BIN_EDGES, MatrixCanvas } from "@/components/pair-trading/shared/MatrixCanvas";
import { fetchMatrix, type MatrixQuery } from "@/lib/api/pair-trading/pairs";
import { linkState, pairHref } from "@/lib/pair-trading/links";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { MATRIX_ORDERS, parseViewParams, writeViewParams, type MatrixOrder } from "@/lib/pair-trading/view-params";
import type { CoMoveMatrixResponse } from "@/lib/types/pair-trading/pairs";

const CM_TFS = ["1h", "4h", "1d"] as const;
const CM_WINDOWS = ["7d", "30d", "90d"] as const;
const ORDER_LABEL: Readonly<Record<MatrixOrder, string>> = { aoe: "Eigenvector angle", cluster: "Clusters", symbol: "A to Z" };
const r2 = (v: number) => v.toFixed(2);
const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;

export interface OrderedMatrix {
  symbols: string[];
  r: (number | null)[][];
  low: (number | null)[][];
  high: (number | null)[][];
  used: number[][];
  states: (string | null)[][];
}

/** The matrix in its served order: symbols and every column-wise field permuted by `order`. */
export function ordered(d: CoMoveMatrixResponse): OrderedMatrix {
  const o = d.order;
  const pick = <T,>(m: T[][]) => o.map((i) => o.map((j) => m[i][j]));
  return { symbols: o.map((i) => d.symbols[i]), r: pick(d.r), low: pick(d.low), high: pick(d.high),
           used: pick(d.bars_used), states: pick(d.states) };
}

/** The readout line of one cell (UI spec 7.3): "ARB × OP · r 0.71 · 95 % 0.63 to 0.78 · 708 of 720 bars". */
export function cellReadout(d: CoMoveMatrixResponse, m: OrderedMatrix, i: number, j: number): string {
  const v = m.r[i][j];
  const head = `${m.symbols[i]} × ${m.symbols[j]}`;
  if (v === null) return `${head} · ${d.codes[m.states[i][j] ?? ""] ?? "not computed"}`;
  const range = !d.diff && m.low[i][j] !== null && m.high[i][j] !== null
    ? ` · 95 % ${r2(m.low[i][j] as number)} to ${r2(m.high[i][j] as number)}` : "";
  const what = d.diff ? `Δr ${signed(v)} (90 days earlier to now)` : `r ${r2(v)}`;
  return `${head} · ${what}${range} · ${m.used[i][j]} of ${d.bars_expected} bars`;
}

export interface MatrixTabProps {
  fetchData?: (q: MatrixQuery, signal?: AbortSignal) => Promise<CoMoveMatrixResponse>;
}

export function MatrixTab({ fetchData = fetchMatrix }: MatrixTabProps) {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const universe = useUniverseOptional();
  const { selection, update } = usePairSelection(universe?.symbols);
  const view = parseViewParams(params);
  const shown = useMemo(() => (universe?.data?.coins ?? [])
    .filter((c) => !selection.narr.length || c.narratives.some((n) => selection.narr.includes(n)))
    .map((c) => c.symbol), [universe?.data, selection.narr]);
  // The current set: the legs and `pt_set` when a set is chosen, else the coins the Screen shows (narrative filter).
  const set = view.set.length
    ? [...new Set([selection.long, selection.short, ...view.set].filter((s): s is string => Boolean(s)))]
    : shown;
  const setKey = set.join(",");
  const [data, setData] = useState<CoMoveMatrixResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [cell, setCell] = useState<{ i: number; j: number } | null>(null);
  const [open, setOpen] = useState<{ i: number; j: number } | null>(null);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const [tf, win] = selection.cm.split("-") as [string, string];

  const writeView = (patch: { cmo?: MatrixOrder; cmd?: boolean }) => {
    const q = new URLSearchParams(params.toString());
    const { notes: _notes, ...v } = parseViewParams(q);
    const qs = writeViewParams(q, { ...v, ...patch }).toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  };

  useEffect(() => {
    if (!set.length) return;
    const ctl = new AbortController();
    fetchData({ cm: selection.cm, set: view.set.length ? set : [], order: view.cmo, diff: view.cmd, asof: view.asof },
              ctl.signal)
      .then((d) => {
        setData(d);
        setFailure(null);
      })
      .catch((err: unknown) => {
        if (!ctl.signal.aborted) setFailure({ error: toError(err), at: new Date().toISOString() });
      });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key string carries the set
  }, [fetchData, setKey, selection.cm, view.cmo, view.cmd, view.asof, attempt]);

  const m = useMemo(() => (data ? ordered(data) : null), [data]);
  const onFocusCell = useCallback((c: { i: number; j: number } | null) => setCell(c), []);
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Enter" && cell) {
      e.preventDefault();
      setOpen(cell);
    }
  };
  const state = linkState(params);
  const edges = view.cmd ? BIN_EDGES.diff : BIN_EDGES.r;

  return (
    <section aria-label="Co-movement" className="pt-comatrix" data-testid="pt-comatrix">
      <p className="pt-meta">Correlation of bar returns between every two coins over one window. Past data only; not a forecast.</p>
      <div className="pt-controls" data-testid="pt-matrix-controls">
        <Group label="Bars">
          {CM_TFS.map((t) => (
            <SegButton key={t} on={tf === t} testId={`pt-matrix-tf-${t}`} disabled={t === "1d" && win === "7d"}
                       onClick={() => update({ cm: `${t}-${t === "1d" && win === "7d" ? "30d" : win}` })}>{t}</SegButton>
          ))}
        </Group>
        <Group label="Window">
          {CM_WINDOWS.map((w) => (
            <SegButton key={w} on={win === w} testId={`pt-matrix-win-${w}`} disabled={tf === "1d" && w === "7d"}
                       onClick={() => update({ cm: `${tf}-${w}` })}>{w}</SegButton>
          ))}
        </Group>
        <Group label="Order">
          {MATRIX_ORDERS.map((o) => (
            <SegButton key={o} on={view.cmo === o} testId={`pt-matrix-order-${o}`} onClick={() => writeView({ cmo: o })}>
              {ORDER_LABEL[o]}
            </SegButton>
          ))}
        </Group>
        <Group label="Show">
          <SegButton on={!view.cmd} testId="pt-matrix-mode-r" onClick={() => writeView({ cmd: false })}>r now</SegButton>
          <SegButton on={view.cmd} testId="pt-matrix-mode-diff" onClick={() => writeView({ cmd: true })}>Change over 90 days</SegButton>
        </Group>
      </div>
      <p className="pt-meta" data-testid="pt-matrix-legend">
        {view.cmd ? "|Δr|" : "|r|"} in five equal bins: below {edges[0]}, from {edges[0]}, {edges[1]}, {edges[2]} and {edges[3]},
        lighter to darker; fine 135° lines mark {view.cmd ? "a fall in r" : "a negative r"}; cells without enough bars have
        no fill and wider 45° lines with their reason. {view.cmd ? "Δr = r now − r over the same window ending 90 days earlier." : ""}
      </p>
      {failure && (
        <BlockFailed block="The co-movement matrix" error={failure.error} at={failure.at} onRetry={retry}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-matrix-error" />
      )}
      {!data && !failure && <BlockLoading block="The co-movement matrix" testId="pt-matrix-loading" />}
      {data && m && (
        <>
          <p className="pt-meta" data-testid="pt-matrix-meta">
            {data.symbols.length} coins · {data.tf} bars over {data.window} to {data.end.slice(0, 16).replace("T", " ")} UTC
            {data.end_earlier ? ` · earlier window to ${data.end_earlier.slice(0, 16).replace("T", " ")} UTC` : ""}
            {" "}· order: {ORDER_LABEL[data.order_name]} · coverage rule: {data.coverage_rule}
            {data.unknown.length > 0 && ` · not in the coin list: ${data.unknown.join(", ")}`}
          </p>
          <p className="pt-readout" aria-live="polite" data-testid="pt-matrix-cell-readout">
            {cell ? cellReadout(data, m, cell.i, cell.j) : "Move to a cell to read it; Enter opens it."}
          </p>
          <div onKeyDown={onKey} className="pt-matrix-wrap">
            <MatrixCanvas symbols={m.symbols} values={m.r} diff={data.diff} legs={{ long: selection.long, short: selection.short }}
                          missing={(i, j) => data.codes[m.states[i][j] ?? ""] ?? "not computed"}
                          format={data.diff ? signed : r2} cell={m.symbols.length > 40 ? 10 : 14}
                          label={`Co-movement matrix, ${data.symbols.length} coins, ${data.tf} bars over ${data.window}`}
                          onFocusCell={onFocusCell} testId="pt-matrix" />
          </div>
          <Drawer open={open !== null} onOpenChange={(o) => { if (!o) setOpen(null); }} modal
                  title={open ? `${m.symbols[open.i]} × ${m.symbols[open.j]}` : ""} testId="pt-matrix-inspector">
            {open && (
              <div data-testid="pt-matrix-inspector-body">
                <p>{cellReadout(data, m, open.i, open.j)}</p>
                {open.i !== open.j && (
                  <p>
                    <Link href={pairHref("pair", state, m.symbols[open.i], m.symbols[open.j])} data-testid="pt-matrix-open-pair">Open pair</Link>
                    {" · "}
                    <Link href={pairHref("timeline", state, m.symbols[open.i], m.symbols[open.j])} data-testid="pt-matrix-open-timeline">
                      Open in timetable (rolling correlation on L1b)
                    </Link>
                  </p>
                )}
              </div>
            )}
          </Drawer>
        </>
      )}
    </section>
  );
}
