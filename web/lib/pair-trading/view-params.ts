// View keys of the Pair Trading section (UI spec 4.2) next to the frozen selection keys of `selection.ts`. Same rules:
// parsing is pure and total, a bad value is dropped and named in `notes`, never guessed. PT-UI-1 parses every key;
// the slices that build each view act on them (tabs PT-UI-2, pair scan and matrix PT-UI-3, workbench PT-UI-4).
//
// `tl_asof` belongs to the timetable (frozen 4.5). Until Timetable Slice 2 ships its control, this module is the one
// parser every page uses: it keeps the key on every link and nothing reads it for data (PT-UI-1 PLAN D-P1-3).

import type { ParamSource } from "@/lib/pair-trading/selection";

export const TABS = ["screen", "pairs", "co-movement", "conditions", "headlines", "coverage"] as const;
export type Tab = (typeof TABS)[number];
/** Screen column groups, keys `1` to `4` (UI spec 7.1). */
export const COLUMN_GROUPS = ["1", "2", "3", "4"] as const;
export type ColumnGroup = (typeof COLUMN_GROUPS)[number];
/** Matrix orders (UI spec 7.3). */
export const MATRIX_ORDERS = ["aoe", "cluster", "symbol"] as const;
export type MatrixOrder = (typeof MATRIX_ORDERS)[number];
export const CANVASES = ["ratio", "legs", "spread-z"] as const;
export type Canvas = (typeof CANVASES)[number];
export const EVIDENCE_TABS = ["context", "activity", "supply", "headlines", "events"] as const;
export type EvidenceTab = (typeof EVIDENCE_TABS)[number];
/** Canvas share in percent (UI spec 6.13), or the whole width. */
export type Split = number | "full";

/** At most 30 coins besides the legs (UI spec 7.2). */
export const MAX_SET = 30;
export const SPLIT_MIN = 40;
export const SPLIT_MAX = 80;

export interface ViewParams {
  tab: Tab;
  cols: ColumnGroup;
  set: string[];
  cmo: MatrixOrder;
  cmd: boolean;
  coin: string | null;
  canvas: Canvas;
  split: Split | null;
  ev: EvidenceTab;
  /** `tl_asof`: a UTC instant, or null for live. */
  asof: string | null;
  notes: string[];
}

export const DEFAULT_VIEW: ViewParams = {
  tab: "screen",
  cols: "1",
  set: [],
  cmo: "aoe",
  cmd: false,
  coin: null,
  canvas: "ratio",
  split: null,
  ev: "context",
  asof: null,
  notes: [],
};

const SYMBOL_RE = /^[A-Z0-9_-]{1,24}$/;
const INSTANT_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?Z$/;

function oneOf<T extends string>(params: ParamSource, key: string, allowed: readonly T[], what: string,
                                  notes: string[]): T | null {
  const raw = params.get(key);
  if (raw === null || raw === "") return null;
  if ((allowed as readonly string[]).includes(raw)) return raw as T;
  notes.push(`${what} "${raw}" is not valid and was dropped.`);
  return null;
}

/** `tl_asof`: a UTC ISO instant ending in `Z` that is a real date. A local time, a bare date or garbage is dropped
 *  with a note. */
export function readAsof(params: ParamSource): { asof: string | null; note: string | null } {
  const raw = params.get("tl_asof");
  if (raw === null || raw === "") return { asof: null, note: null };
  if (INSTANT_RE.test(raw) && !Number.isNaN(Date.parse(raw))) return { asof: raw, note: null };
  return { asof: null, note: `"As known on" value "${raw}" is not a UTC instant and was dropped.` };
}

/** Set or clear `tl_asof` on a query. Only a valid UTC instant is written. */
export function writeAsof(q: URLSearchParams, asof: string | null): URLSearchParams {
  const { asof: ok } = readAsof({ get: () => asof });
  if (ok) q.set("tl_asof", ok);
  else q.delete("tl_asof");
  return q;
}

export function parseViewParams(params: ParamSource): ViewParams {
  const notes: string[] = [];
  const out: ViewParams = { ...DEFAULT_VIEW, set: [], notes };

  out.tab = oneOf(params, "pt_tab", TABS, "Tab", notes) ?? out.tab;
  out.cols = oneOf(params, "pt_cols", COLUMN_GROUPS, "Column group", notes) ?? out.cols;
  out.cmo = oneOf(params, "pt_cmo", MATRIX_ORDERS, "Matrix order", notes) ?? out.cmo;
  out.canvas = oneOf(params, "pt_canvas", CANVASES, "Canvas", notes) ?? out.canvas;
  out.ev = oneOf(params, "pt_ev", EVIDENCE_TABS, "Evidence tab", notes) ?? out.ev;

  const set = params.get("pt_set");
  if (set) {
    for (const s of set.split(",")) {
      if (!SYMBOL_RE.test(s)) notes.push(`Set coin "${s}" is not a valid symbol and was dropped.`);
      else if (out.set.includes(s)) continue;
      else if (out.set.length >= MAX_SET) notes.push(`Set coin ${s} was dropped: the set holds at most ${MAX_SET} coins.`);
      else out.set.push(s);
    }
  }

  const cmd = params.get("pt_cmd");
  if (cmd !== null && cmd !== "") {
    if (cmd === "1") out.cmd = true;
    else notes.push(`Matrix difference "${cmd}" is not valid and was dropped.`);
  }

  const coin = params.get("pt_coin");
  if (coin !== null && coin !== "") {
    if (SYMBOL_RE.test(coin)) out.coin = coin;
    else notes.push(`Coin "${coin}" is not a valid symbol and was dropped.`);
  }

  const split = params.get("pt_split");
  if (split !== null && split !== "") {
    const v = /^\d{2}$/.test(split) ? Number(split) : NaN;
    if (split === "full") out.split = "full";
    else if (v >= SPLIT_MIN && v <= SPLIT_MAX) out.split = v;
    else notes.push(`Canvas width "${split}" must be ${SPLIT_MIN} to ${SPLIT_MAX} or full and was dropped.`);
  }

  const { asof, note } = readAsof(params);
  out.asof = asof;
  if (note) notes.push(note);
  return out;
}

/** The view keys without defaults, fixed order; writes into `q` (other keys are kept) and returns it. */
export function writeViewParams(q: URLSearchParams, v: Omit<ViewParams, "notes">): URLSearchParams {
  const put = (key: string, value: string | null) => (value === null ? q.delete(key) : q.set(key, value));
  put("pt_tab", v.tab !== DEFAULT_VIEW.tab ? v.tab : null);
  put("pt_cols", v.cols !== DEFAULT_VIEW.cols ? v.cols : null);
  put("pt_set", v.set.length ? v.set.join(",") : null);
  put("pt_cmo", v.cmo !== DEFAULT_VIEW.cmo ? v.cmo : null);
  put("pt_cmd", v.cmd ? "1" : null);
  put("pt_coin", v.coin);
  put("pt_canvas", v.canvas !== DEFAULT_VIEW.canvas ? v.canvas : null);
  put("pt_split", v.split === null ? null : String(v.split));
  put("pt_ev", v.ev !== DEFAULT_VIEW.ev ? v.ev : null);
  return writeAsof(q, v.asof);
}
