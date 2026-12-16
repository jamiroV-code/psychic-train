// Cross-view links (UI spec 6.10, 8.1). One state object (the legs and every selection key, the timetable range and
// `tl_asof`) builds every link between views, so a pattern seen in one view opens in the next with the same context.
// Pure: no React, no window. Each builder has a round-trip test (`readLinkState(href)` returns the state it was built
// from, with the link's own change applied).
//
// The rows of 8.1 whose target exists today: Screen row -> Pair and Timeline; Pair evidence -> Timeline at the event;
// Timeline inspector -> Pair at the event's t0 anchor. Scatter, matrix, pair-scan and coin-drawer links join with their
// views (PT-UI-2, PT-UI-3).

import { parseSelection, serializeSelection, type ParamSource, type Selection } from "@/lib/pair-trading/selection";
import { readAsof, writeAsof, type Tab } from "@/lib/pair-trading/view-params";

export const VIEW_HREF = {
  screen: "/pair-trading",
  pair: "/pair-trading/pair",
  timeline: "/pair-trading/timeline",
} as const;
export type LinkView = keyof typeof VIEW_HREF;

export interface TimelineRange {
  /** UTC dates, "YYYY-MM-DD", as the timetable writes `tl_from` and `tl_to`. */
  from: string;
  to: string;
}

export interface LinkState {
  selection: Selection;
  asof: string | null;
  range: TimelineRange | null;
}

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

/** The link state of a query (the current URL, or a link's own query). */
export function linkState(params: ParamSource): LinkState {
  const from = params.get("tl_from");
  const to = params.get("tl_to");
  return {
    selection: parseSelection(params),
    asof: readAsof(params).asof,
    range: from && to && DATE_RE.test(from) && DATE_RE.test(to) ? { from, to } : null,
  };
}

/** The state a built link carries: its path and its parsed query. */
export function readLinkState(href: string): { path: string; state: LinkState } {
  const [path, query = ""] = href.split("?");
  return { path, state: linkState(new URLSearchParams(query)) };
}

function query(state: LinkState, range: TimelineRange | null): string {
  const q = new URLSearchParams(serializeSelection(state.selection));
  if (range) {
    q.set("tl_from", range.from);
    q.set("tl_to", range.to);
  }
  writeAsof(q, state.asof);
  return q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
}

/** A view with the state as it is. The range travels only to the Timeline, which reads it. */
export function viewHref(view: LinkView, state: LinkState): string {
  const q = query(state, view === "timeline" ? state.range : null);
  return q ? `${VIEW_HREF[view]}?${q}` : VIEW_HREF[view];
}

/** The current query kept on a section link (SectionNav): every key stays as it is, except a malformed `tl_asof`,
 *  which is dropped so the next page does not repeat the note. */
export function keepQueryHref(href: string, current: ParamSource & Iterable<[string, string]>): string {
  const q = writeAsof(new URLSearchParams([...current]), readAsof(current).asof);
  const s = q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
  return s ? `${href}?${s}` : href;
}

/** Screen row: the row's coin as the given leg (the other leg cleared when it is the same coin), opened in `view`. */
export function rowHref(view: "pair" | "timeline", state: LinkState, symbol: string, leg: "long" | "short"): string {
  const other = leg === "long" ? "short" : "long";
  const selection = { ...state.selection, [leg]: symbol, [other]: state.selection[other] === symbol ? null : state.selection[other] };
  return viewHref(view, { ...state, selection });
}

/** Pair scan row or matrix cell: both legs set (long first), opened in `view` (PT-UI-3; UI spec 8.1). */
export function pairHref(view: "pair" | "timeline", state: LinkState, long: string, short: string): string {
  return viewHref(view, { ...state, selection: { ...state.selection, long, short } });
}

/** Pair evidence -> Timeline at the event: the range given (it holds the event's date), legs and `tl_asof` kept. */
export function timelineAtEventHref(state: LinkState, range: TimelineRange): string {
  return viewHref("timeline", { ...state, range });
}

/** Timeline inspector -> Pair at the event's t0: the anchor becomes the event's UTC instant. */
export function pairAtEventHref(state: LinkState, t0Ms: number): string {
  const anchor = new Date(Math.trunc(t0Ms)).toISOString().replace(/\.000Z$/, "Z");
  return viewHref("pair", { ...state, selection: { ...state.selection, anchor } });
}

/** A `/pair-trading` tab (UI spec 4.2; PT-UI-2a D-P2-3) with the selection and `tl_asof` kept. Screen, the default
 *  tab, writes no `pt_tab`. */
export function tabHref(tab: Tab, state: LinkState): string {
  const q = new URLSearchParams(query(state, null));
  if (tab !== "screen") q.set("pt_tab", tab);
  const s = q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
  return s ? `${VIEW_HREF.screen}?${s}` : VIEW_HREF.screen;
}

/** A `/pair-trading` tab link from the current query (the tab row, the context bar's button): every key kept as it is,
 *  `pt_tab` set (Screen deletes it), a malformed `tl_asof` dropped as in `keepQueryHref`. */
export function keepQueryTabHref(tab: Tab, current: ParamSource & Iterable<[string, string]>): string {
  const q = new URLSearchParams([...current]);
  if (tab === "screen") q.delete("pt_tab");
  else q.set("pt_tab", tab);
  return keepQueryHref(VIEW_HREF.screen, q);
}

/** The id of the long leg's "Tagged headlines" block on the Pair page (`LegEvidencePanel`, PT-UI-2a D-P2-8). */
export const EVIDENCE_HEADLINES_ID = "pt-leg-evidence-long-headlines";

/** The Pair page at its leg evidence's "Tagged headlines" blocks, the selection and `tl_asof` kept (the count line's
 *  target on the Pair page until PT-UI-4 builds the evidence Headlines tab). */
export function evidenceHeadlinesHref(state: LinkState): string {
  return `${viewHref("pair", state)}#${EVIDENCE_HEADLINES_ID}`;
}
