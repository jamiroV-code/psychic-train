"use client";

// Shared selection for every Pair Trading view (contracts REF section 7). State lives in the URL query so every
// view and a reload agree. Frozen after Phase 01: change only through the contract owner.
//
// Parsing is pure and total: a bad value is dropped and named in `notes` (shown to the user), never guessed.
// The server re-validates every parameter it receives.

import { useCallback, useMemo, useRef } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

export type Mode = "usd" | "btc";
export type Tf = "1m" | "5m" | "15m" | "1h" | "4h" | "1d";
export type ChartTab = "returns" | "co-movement";

export interface Selection {
  long: string | null;
  short: string | null;
  narr: string[];
  anchor: string | null;
  tf: Tf | null;
  mode: Mode;
  wl: number;
  n: number;
  chart: ChartTab;
  cm: string;
  /** Plain-text notes for every value that was dropped while parsing. */
  notes: string[];
}

export const DEFAULT_SELECTION: Selection = {
  long: null,
  short: null,
  narr: [],
  anchor: null,
  tf: null,
  mode: "usd",
  wl: 0.5,
  n: 1000,
  chart: "returns",
  cm: "1h-30d",
  notes: [],
};

const SYMBOL_RE = /^[A-Z0-9_-]{1,24}$/;
const NARR_RE = /^[a-z0-9-]{1,40}$/;
const ANCHOR_RE = /^(day|week|month|bars:[1-9][0-9]{0,5})$/;
const INSTANT_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?Z$/;
const TFS: readonly Tf[] = ["1m", "5m", "15m", "1h", "4h", "1d"];
const MODES: readonly Mode[] = ["usd", "btc"];
const CHARTS: readonly ChartTab[] = ["returns", "co-movement"];
const CM_RE = /^(1h|4h|1d)-(7d|30d|90d)$/;

export interface ParamSource {
  get(name: string): string | null;
}

function parseNumber(raw: string): number | null {
  if (!/^-?\d+(\.\d+)?$/.test(raw)) return null;
  const v = Number(raw);
  return Number.isFinite(v) ? v : null;
}

/**
 * Parse the query. `universe`, when given, drops a leg that is not in the list (with a note); without it the legs
 * are kept as long as they are well-formed.
 */
export function parseSelection(params: ParamSource, universe?: ReadonlySet<string>): Selection {
  const notes: string[] = [];
  const out: Selection = { ...DEFAULT_SELECTION, narr: [], notes };

  for (const leg of ["long", "short"] as const) {
    const raw = params.get(leg);
    if (raw === null || raw === "") continue;
    if (!SYMBOL_RE.test(raw)) {
      notes.push(`${leg === "long" ? "Long" : "Short"} leg "${raw}" is not a valid symbol and was dropped.`);
    } else if (universe && !universe.has(raw)) {
      notes.push(`${leg === "long" ? "Long" : "Short"} leg ${raw} is not in the list and was dropped.`);
    } else {
      out[leg] = raw;
    }
  }
  if (out.long !== null && out.long === out.short) {
    notes.push(`Long and short leg must differ; short leg ${out.short} was dropped.`);
    out.short = null;
  }

  const narr = params.get("narr");
  if (narr) {
    for (const id of narr.split(",")) {
      if (!NARR_RE.test(id)) notes.push(`Narrative "${id}" is not a valid id and was dropped.`);
      else if (!out.narr.includes(id)) out.narr.push(id);
    }
  }

  const anchor = params.get("anchor");
  if (anchor !== null && anchor !== "") {
    if (ANCHOR_RE.test(anchor) || (INSTANT_RE.test(anchor) && !Number.isNaN(Date.parse(anchor)))) {
      out.anchor = anchor;
    } else notes.push(`Anchor "${anchor}" is not valid and was dropped.`);
  }

  const tf = params.get("tf");
  if (tf !== null && tf !== "") {
    if ((TFS as readonly string[]).includes(tf)) out.tf = tf as Tf;
    else notes.push(`Interval "${tf}" is not valid and was dropped.`);
  }

  const mode = params.get("mode");
  if (mode !== null && mode !== "") {
    if ((MODES as readonly string[]).includes(mode)) out.mode = mode as Mode;
    else notes.push(`Mode "${mode}" is not valid and was dropped.`);
  }

  const wl = params.get("wl");
  if (wl !== null && wl !== "") {
    const v = parseNumber(wl);
    if (v !== null && v > 0 && v < 1) out.wl = v;
    else notes.push(`Long weight "${wl}" must be between 0 and 1 and was dropped.`);
  }

  const n = params.get("n");
  if (n !== null && n !== "") {
    const v = parseNumber(n);
    if (v !== null && v > 0) out.n = v;
    else notes.push(`Notional "${n}" must be a positive number and was dropped.`);
  }
  const chart = params.get("chart");
  if (chart !== null && chart !== "") {
    if ((CHARTS as readonly string[]).includes(chart)) out.chart = chart as ChartTab;
    else notes.push(`Chart "${chart}" is not valid and was dropped.`);
  }

  const cm = params.get("cm");
  if (cm !== null && cm !== "") {
    if (cm === "1d-7d") notes.push("Co-movement 1d-7d is not shown: daily returns over 7 days.");
    else if (CM_RE.test(cm)) out.cm = cm;
    else notes.push(`Co-movement window "${cm}" is not valid and was dropped.`);
  }
  return out;
}

/** Query string without defaults, fixed parameter order. */
export function serializeSelection(s: Selection): string {
  const q = new URLSearchParams();
  if (s.long) q.set("long", s.long);
  if (s.short) q.set("short", s.short);
  if (s.narr.length) q.set("narr", s.narr.join(","));
  if (s.anchor) q.set("anchor", s.anchor);
  if (s.tf) q.set("tf", s.tf);
  if (s.mode !== DEFAULT_SELECTION.mode) q.set("mode", s.mode);
  if (s.wl !== DEFAULT_SELECTION.wl) q.set("wl", String(s.wl));
  if (s.n !== DEFAULT_SELECTION.n) q.set("n", String(s.n));
  if (s.chart !== DEFAULT_SELECTION.chart) q.set("chart", s.chart);
  if (s.cm !== DEFAULT_SELECTION.cm) q.set("cm", s.cm);
  return q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
}

export type SelectionUpdate = Partial<Omit<Selection, "notes">>;

/** The query keys this module owns; every other key (`tl_*`, `pt_*`, ...) belongs to a view. */
export const SELECTION_KEYS: readonly string[] = ["long", "short", "narr", "anchor", "tf", "mode", "wl", "n", "chart", "cm"];

/** The query after a selection change: the selection keys rewritten as `serializeSelection` writes them, every other
 *  key of the current query kept as it is and in its order (PT-UI-1 review, D-10: Clear and swap on the Timeline used
 *  to drop `tl_from`, `tl_to`, `tl_lanes` and `tl_asof`). */
export function selectionQuery(current: Iterable<[string, string]>, next: Selection): string {
  const q = new URLSearchParams(serializeSelection(next));
  for (const [k, v] of current) if (!SELECTION_KEYS.includes(k)) q.append(k, v);
  return q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
}

// A selection write and the rendered query it was made over (Bundle B D-B-3). `router.replace` lands after the
// click's tick, so a second change in the same tick (two quick leg clicks) used to start from the rendered query and
// drop the first. A change given as a function of the selection (the leg buttons, swap) now starts from its writer's
// last pending query until the rendered query moves on; a plain change object keeps starting from the rendered one.
export interface PendingWrite {
  path: string;
  from: string;
  qs: string;
}

/** The query a selection change starts from: the pending one while the URL still shows what it was based on. */
export function baseQuery(pending: PendingWrite | null, path: string, rendered: string): string {
  return pending && pending.path === path && pending.from === rendered ? pending.qs : rendered;
}

/**
 * The selection from the URL plus a writer that replaces the query (no scroll). Uses `useSearchParams`, so every
 * component calling it must render inside a `<Suspense>` boundary.
 */
export function usePairSelection(universe?: ReadonlySet<string>): {
  selection: Selection;
  /** A change from the rendered selection, or a function of the latest one (the pending write before its render). */
  update: (change: SelectionUpdate | ((current: Selection) => SelectionUpdate)) => void;
} {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const selection = useMemo(() => parseSelection(params, universe), [params, universe]);
  const pending = useRef<PendingWrite | null>(null);
  const update = useCallback(
    (change: SelectionUpdate | ((current: Selection) => SelectionUpdate)) => {
      const rendered = params.toString();
      const latest = typeof change === "function";
      const base = new URLSearchParams(latest ? baseQuery(pending.current, pathname, rendered) : rendered);
      const current = parseSelection(base, universe);
      const delta = latest ? change(current) : change;
      const next = parseSelection(new URLSearchParams(serializeSelection({ ...current, ...delta })), universe);
      const qs = selectionQuery(base, next);
      pending.current = { path: pathname, from: rendered, qs };
      router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    },
    [params, universe, router, pathname],
  );
  return { selection, update };
}
