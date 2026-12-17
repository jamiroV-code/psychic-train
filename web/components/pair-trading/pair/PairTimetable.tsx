"use client";

// The compact timetable on the Pair page (Timetable v2 Slice 5, T 14, frozen Q4; TT-49 to TT-51): the legs' five
// layers, L1 (the pair ratio since the anchor), L1b (the Timeline's strip channels) and the three event lanes, drawn
// by the Timeline's own `Timetable` in compact mode (no fork). It fills the leg evidence's Q4 slot with the frozen
// props `{long, short, range, anchor, onAnchorChange}`: the range is the slot's window, the anchor is `tl_anchor`
// (null: the server default), and "Anchor L1 here" or Shift+A on a mark write it back through `onAnchorChange`. The
// context tier is the Pair page's `tf`, so L1 at the default anchor reads the Pair chart's ratio change (TT-50).
// The event list itself lives in the Events tab (one home per list); "Open on the Timeline" keeps legs, window and
// anchor (TT-51). No attribution here: the page has one.
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useLiveData } from "@/components/screener/LiveProvider";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { tierOf } from "@/components/pair-trading/pair/SpreadCanvas";
import type { Q4SlotProps } from "@/components/pair-trading/evidence/LegEvidencePanel";
import { contextTiles, mergeTiles } from "@/components/pair-trading/timeline/context-tiles";
import { toMs } from "@/components/pair-trading/timeline/layout";
import { assembleLanes, buildEvents, decodeStubs } from "@/components/pair-trading/timeline/stubs";
import { Timetable, type TimetableContext } from "@/components/pair-trading/timeline/Timetable";
import { readSettings, useElementWidth } from "@/components/pair-trading/timeline/TimelineSection";
import { getTimeline, getTimelineContext } from "@/lib/api/pair-trading/timeline";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { readAsof } from "@/lib/pair-trading/view-params";
import type { LaneId, TimelineQuery, TimelineResponseV2 } from "@/lib/types/pair-trading/timeline";
import type { ContextKey, ContextQuery, ContextSeriesResponse } from "@/lib/types/pair-trading/timeline-context";

const EVENT_LANES: readonly LaneId[] = ["headlines", "governance", "supply"];
const L1: ContextKey = "pair-ratio";
/** Label column (UI-33): 112 px in the compact slot, 64 px under 768 px. */
const LABEL_W = 112;
const LABEL_W_NARROW = 64;

export interface PairTimetableFetchers {
  fetchTimeline?: (q: TimelineQuery, signal?: AbortSignal) => Promise<TimelineResponseV2>;
  fetchContext?: (q: ContextQuery, tile: string, signal?: AbortSignal) => Promise<ContextSeriesResponse>;
  now?: () => number;
}

function useNarrow(): boolean {
  const [narrow, setNarrow] = useState(false);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(max-width: 767px)");
    setNarrow(mq.matches);
    const on = (e: MediaQueryListEvent) => setNarrow(e.matches);
    mq.addEventListener?.("change", on);
    return () => mq.removeEventListener?.("change", on);
  }, []);
  return narrow;
}

export function PairTimetable({ long, short, range, anchor, onAnchorChange, fetchTimeline = getTimeline,
                                fetchContext = getTimelineContext, now = Date.now }: Q4SlotProps & PairTimetableFetchers) {
  const params = useSearchParams();
  const { selection } = usePairSelection();
  const { dataVersion } = useLiveData();
  const settings = readSettings(params);
  const tier = tierOf(selection.tf);
  const asof = readAsof(params).asof;
  const win = useMemo(() => ({ from: toMs(range.start), to: toMs(range.end, true) }), [range.start, range.end]);
  const [setBox, measured] = useElementWidth(720);
  const narrow = useNarrow();
  const labelWidth = narrow ? LABEL_W_NARROW : LABEL_W;

  const [data, setData] = useState<TimelineResponseV2 | null>(null);
  const [tiles, setTiles] = useState<ContextSeriesResponse[] | null>(null);
  const [error, setError] = useState<{ what: string; error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const query = useMemo<TimelineQuery>(() => ({ start: range.start, end: range.end, long, short, scope: "legs", asof }),
                                       [range.start, range.end, long, short, asof]);
  useEffect(() => {
    const ctl = new AbortController();
    fetchTimeline(query, ctl.signal)
      .then((d) => { if (!ctl.signal.aborted) setData(d); })
      .catch((e: unknown) => { if (!ctl.signal.aborted) setError({ what: "The legs' timetable", error: toError(e), at: Date.now() }); });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the query carries the request identity
  }, [query, dataVersion, attempt]);

  const channels = useMemo<ContextKey[]>(() => [L1, ...settings.l1b.filter((k) => k !== L1)], [settings.l1b.join(",")]); // eslint-disable-line react-hooks/exhaustive-deps
  const ctxQuery = useMemo<ContextQuery>(() => ({
    channels, tf: tier, anchor, long, short, z_l: settings.zL, c_l: settings.cL, hedge: settings.hedge, z_fit: settings.zFit, asof,
  }), [channels, tier, anchor, long, short, settings.zL, settings.cL, settings.hedge, settings.zFit, asof]);
  const ctxKey = `${JSON.stringify(ctxQuery)}|${win.from}|${win.to}|${dataVersion}|${attempt}`;
  useEffect(() => {
    const ctl = new AbortController();
    const to = Math.min(win.to, now());
    const ids = to > win.from ? contextTiles(win.from, to, win, tier).map((t) => t.id!) : [];
    Promise.all(ids.map((id) => fetchContext(ctxQuery, id, ctl.signal)))
      .then((r) => { if (!ctl.signal.aborted) setTiles(r); })
      .catch((e: unknown) => { if (!ctl.signal.aborted) setError({ what: "The legs' context", error: toError(e), at: Date.now() }); });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key carries the request identity
  }, [ctxKey]);

  const sourceLabel = useCallback((id: string) => data?.sources.find((s) => s.source_id === id)?.label ?? id, [data]);
  const lanes = useMemo(() => (data ? assembleLanes(data, buildEvents(data, decodeStubs(data), sourceLabel), EVENT_LANES, sourceLabel) : []),
                        [data, sourceLabel]);
  const merged = useMemo(() => mergeTiles(tiles ?? []), [tiles]);
  const newestClose = useMemo(() => (tiles ?? []).reduce<string | null>(
    (m, t) => (t.newest_close && (!m || t.newest_close > m) ? t.newest_close : m), null), [tiles]);
  const [cursor, setCursor] = useState<number | null>(null);
  const context = useMemo<TimetableContext>(() => ({
    l1: merged.get(L1) ?? null,
    l1b: settings.l1b.flatMap((k) => merged.get(k) ?? []),
    showL1: true, showL1b: true,
    health: tiles?.at(-1)?.chart_health ?? null, stripHealth: tiles?.at(-1)?.chart_health ?? null,
    asOf: tiles?.at(-1)?.generated_at ?? null, newestClose, title: "Pair ratio since the anchor (loading)",
    onCursor: (t) => { if (t !== null) setCursor(t); },
    onAnchorCursor: () => { if (cursor !== null) onAnchorChange(`${new Date(cursor).toISOString().slice(0, 16)}Z`); },
  }), [merged, settings.l1b, tiles, newestClose, cursor, onAnchorChange]);

  const timelineHref = useMemo(() => {
    const q = new URLSearchParams(params.toString());
    q.set("long", long);
    q.set("short", short);
    q.set("tl_from", range.start);
    q.set("tl_to", range.end);
    if (anchor) q.set("tl_anchor", anchor);
    return `/pair-trading/timeline?${q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":")}`;
  }, [params, long, short, range.start, range.end, anchor]);

  return (
    <section className="pt-pair-timetable" data-testid="pt-pair-timetable" aria-label={`Timetable for ${long} and ${short}`}>
      <div className="pt-chart-head">
        <h3>Timetable, {long} and {short}, {range.start} to {range.end}</h3>
        <Link href={timelineHref} data-testid="pt-pair-timetable-link">Open on the Timeline</Link>
      </div>
      {error && <BlockFailed block={error.what} error={error.error} at={error.at} onRetry={() => { setError(null); setAttempt((n) => n + 1); }}
                             testId="pt-pair-timetable-error" />}
      <div ref={setBox} className="pt-pair-timetable__stage" data-board-surface="comparison">
        {!data ? (!error && <BlockLoading block="The legs' timetable" testId="pt-pair-timetable-loading" />) : (
          <Timetable lanes={lanes} window={win} range={win} width={Math.max(240, measured - labelWidth)} today={now()} selectedId={selectedId}
                     onOpen={(t) => setSelectedId(t.focusId)} context={context} compact labelWidth={labelWidth} interactive
                     tier={tier} onAnchor={(ms) => onAnchorChange(`${new Date(ms).toISOString().slice(0, 16)}Z`)}
                     emission={data.emission_segments} planned={data.planned} />
        )}
      </div>
    </section>
  );
}
