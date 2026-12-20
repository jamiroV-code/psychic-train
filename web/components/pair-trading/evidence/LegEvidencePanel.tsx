"use client";

// Per-leg evidence on the Pair view (Phase 07; REF 10 row 07, AC-9; UI spec 7.7): for the long and the short leg, next
// unlocks, tagged headlines, other supply evidence, narrative and the dated events. One home per list (PT-UI-4):
// "Next unlocks", "Tagged headlines" and "Other supply evidence" are one line per leg with the count and a link to
// the evidence tab that holds the list (Supply, Headlines); "Narrative" and "Dated events" stay in full. Every empty
// block states its reason; nothing is an empty box. The compact timetable slot (frozen Q4, D-C-7) is reserved here
// with the fixed props `{long, short, range, anchor, onAnchorChange}`. Test ids use `pt-leg-evidence-*`.
import { useEffect, useMemo, useRef, useState, type ComponentType, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useLiveData } from "@/components/screener/LiveProvider";
import { BlockFailed, toError } from "@/components/pair-trading/shared/BlockState";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { TimelineEventLedger } from "@/components/pair-trading/timeline/TimelineEventLedger";
import { TimelineInspectorDrawer } from "@/components/pair-trading/timeline/TimelineInspectorDrawer";
import { TimelineSwimlanesSvg, type OpenTarget } from "@/components/pair-trading/timeline/TimelineSwimlanesSvg";
import { useElementWidth } from "@/components/pair-trading/timeline/TimelineSection";
import { centerOn, coverageLabel, toMs, type Win } from "@/components/pair-trading/timeline/layout";
import { KIND_PHRASE, buildLanes } from "@/components/pair-trading/timeline/types";
import { getEvidence } from "@/lib/api/pair-trading/timeline";
import { formatWhen, unavailableSince } from "@/lib/pair-trading/format-value-state";
import { usePairSelection } from "@/lib/pair-trading/selection";
import { parseViewParams, writeViewParams, type EvidenceTab } from "@/lib/pair-trading/view-params";
import { EVENT_KINDS, type EvidenceResponse, type LegEvidence, type TimelineEvent } from "@/lib/types/pair-trading/timeline";

export const REASON: Readonly<Record<string, string>> = {
  "no-unlock-schedule-in-source": "no unlock schedule in the source",
  "schedule-has-no-upcoming-unlock": "the schedule has no upcoming unlock",
  "source-unavailable": "source unavailable",
  "source-not-approved": "source not approved",
  "no-headlines-in-period": "no headlines in this period",
  "cannot-be-collected": "headlines cannot be collected for this coin",
  "not-covered": "not covered",
  "not-collected-yet": "not collected yet",
  unassigned: "no narrative assigned",
  "narrative-list-unavailable": "narrative list unavailable",
};
const LABEL_W = 112;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

/** The compact timetable slot's props (UI spec 7.7, frozen Q4, D-C-7): fixed, so Timetable Slice 5 fills the slot with
 *  `PairTimetable` without a layout change. `range` in ISO dates; `anchor` is `tl_anchor` (null: the default). */
export interface Q4SlotProps {
  long: string;
  short: string;
  range: { start: string; end: string };
  anchor: string | null;
  onAnchorChange: (anchor: string | null) => void;
}
/** The slot's reserved height (UI-33); its label column is 168 px (112 px compact, 96 px under 768 px). */
export const Q4_MIN_HEIGHT = 260;

export interface LegEvidencePanelProps {
  fetchEvidence?: (long: string, short: string) => Promise<EvidenceResponse>;
  /** The compact timetable in the Q4 slot; absent: the two legs' dated events in the swim-lane strip. */
  slot?: ComponentType<Q4SlotProps>;
}

/** A link to an evidence tab of this page (`pt_ev`), every other key kept. */
function useTabHref(): (tab: EvidenceTab) => string {
  const params = useSearchParams();
  const pathname = usePathname();
  return (tab) => {
    const q = new URLSearchParams(params.toString());
    const { notes: _notes, ...view } = parseViewParams(q);
    const qs = writeViewParams(q, { ...view, ev: tab }).toString();
    return `${pathname}${qs ? `?${qs}` : ""}#pt-evidence`;
  };
}

/** One line for a list that lives in an evidence tab: the count and the link, or the stated reason (UI spec 7.7). */
function CountLine({ id, count, noun, reason, tab, label }: {
  id: string; count: number; noun: string; reason: ReactNode; tab: string; label: string;
}) {
  return count > 0 ? (
    <p className="pt-leg-block__count" data-testid={`${id}-count`}>
      {count} {noun}{count === 1 ? "" : "s"} · <Link href={tab} data-testid={`${id}-link`} scroll={false}>{label}</Link>
    </p>
  ) : <Reason id={`${id}-reason`}>{reason}</Reason>;
}

/** Source ids in words: the served label of each source, the id only where none is served. */
type LabelOf = (id: string) => string;

function Block({ id, title, sources, children, label = (x) => x }: { id: string; title: string; sources: string[];
                                                                   children: ReactNode; label?: LabelOf }) {
  return (
    <section className="pt-leg-block" data-testid={id} id={id}>
      <h4>{title}</h4>
      {children}
      <p className="pt-leg-block__source">Source: {sources.length ? sources.map(label).join(", ") : "none"}</p>
    </section>
  );
}

function Reason({ id, children }: { id: string; children: ReactNode }) {
  return <p className="pt-leg-block__reason" data-testid={id}>{children}</p>;
}

function LegColumn({ leg, label }: { leg: LegEvidence; label: LabelOf }) {
  const p = `pt-leg-evidence-${leg.side}`;
  const href = useTabHref();
  const d = leg.dated_events;
  const supplyCount = leg.supply.borrow.length + leg.supply.treasury.length;
  return (
    <div className="pt-leg-col" data-testid={p}>
      <h3>
        <span className={`pt-leg__swatch pt-leg__swatch--${leg.side}`} aria-hidden="true" />
        {leg.side} leg · <strong>{leg.symbol}</strong>
      </h3>
      <Block id={`${p}-unlocks`} label={label} title="Next unlocks" sources={leg.unlocks.sources}>
        <CountLine id={`${p}-unlocks`} count={leg.unlocks.items.length} noun="upcoming unlock" tab={href("supply")}
                   label="in the Supply tab" reason={REASON[leg.unlocks.reason ?? ""]} />
        {leg.unlocks.items[0] && <p className="pt-muted" data-testid={`${p}-unlocks-next`}>next {leg.unlocks.items[0].date}</p>}
      </Block>
      <Block id={`${p}-headlines`} label={label} title="Tagged headlines" sources={leg.headlines.sources.slice(0, 4).concat(
        leg.headlines.sources.length > 4 ? [`and ${leg.headlines.sources.length - 4} more`] : [])}>
        <CountLine id={`${p}-headlines`} count={leg.headlines.items.length} noun="tagged headline" tab={href("headlines")}
                   label="in the Headlines tab"
                   reason={<>{REASON[leg.headlines.reason ?? ""]} ({formatWhen(leg.headlines.period_start)} to {formatWhen(leg.headlines.period_end)})</>} />
      </Block>
      <Block id={`${p}-supply`} label={label} title="Other supply evidence" sources={leg.supply.sources}>
        {leg.supply.reason ? <Reason id={`${p}-supply-reason`}>{REASON[leg.supply.reason]}</Reason> : (
          <CountLine id={`${p}-supply`} count={supplyCount} noun="supply evidence item" tab={href("supply")}
                     label="in the Supply tab" reason="no borrow sample or treasury list for this coin" />
        )}
      </Block>
      <Block id={`${p}-narrative`} label={label} title="Narrative" sources={leg.narrative.sources}>
        {leg.narrative.items.length ? (
          <p>
            {leg.narrative.items.map((n) => `${n.name}${n.primary ? " (primary)" : ""}`).join(", ")}
            {unavailableSince({ state: leg.narrative.state, unavailable_since: leg.narrative.unavailable_since ?? null })
              ? <span data-testid={`${p}-narrative-since`} className="pt-muted"> ({unavailableSince(
                { state: leg.narrative.state, unavailable_since: leg.narrative.unavailable_since ?? null })})</span>
              : null}
          </p>
        ) : <Reason id={`${p}-narrative-reason`}>{REASON[leg.narrative.reason ?? ""]}</Reason>}
      </Block>
      <Block id={`${p}-dated`} title="Dated events" sources={[...new Set(d.row.events.map((e) => e.record.prov.source_label))]}>
        {d.row.events.length ? (
          <p>{d.row.events.length} dated event{d.row.events.length === 1 ? "" : "s"} from {d.window_start} to {d.window_end}, drawn above</p>
        ) : (
          <Reason id={`${p}-dated-reason`}>
            no dated event in the window {d.window_start} to {d.window_end}
            {d.row.coverage.map((c) => `; ${KIND_PHRASE[c.kind]}: ${coverageLabel(c)}`).join("")}
          </Reason>
        )}
      </Block>
    </div>
  );
}

function Strip({ data }: { data: EvidenceResponse }) {
  const [setStage, measured] = useElementWidth(720 + LABEL_W);
  const width = Math.max(280, measured - LABEL_W);
  const first = data.legs[0].dated_events;
  const span = useMemo<Win>(() => ({ from: toMs(first.window_start), to: toMs(first.window_end, true) }), [first]);
  const [win, setWin] = useState<Win>(span);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [open, setOpen] = useState<OpenTarget | null>(null);
  const trigger = useRef<HTMLElement | null>(null);
  useEffect(() => setWin(span), [span]);
  const rows = data.legs.map((l) => l.dated_events.row);
  const lanes = useMemo(() => buildLanes(rows, [], [], ["headlines", "governance", "supply"], EVENT_KINDS, (id) => id,
                                         { legsOnly: true }), [rows]);
  const byId = useMemo(() => {
    const m = new Map<string, { ev: TimelineEvent; who: string; order: number }>();
    rows.forEach((r, i) => r.events.forEach((e) => m.set(e.record.id, { ev: e, who: r.symbol ?? r.row_id, order: i })));
    return m;
  }, [rows]);
  const ledger = [...byId.values()].sort((a, b) => toMs(a.ev.record.start) - toMs(b.ev.record.start) || a.order - b.order)
    .map((x) => x.ev);
  const who = (ev: TimelineEvent) => byId.get(ev.record.id)?.who ?? ev.record.coin_id ?? "market-wide";
  const select = (id: string) => {
    setSelectedId(id);
    const t = byId.get(id) && toMs(byId.get(id)!.ev.record.start);
    if (t && (t < win.from || t > win.to)) setWin(centerOn(win, t, span));
  };
  const today = toMs(data.generated_at.slice(0, 10));
  const openEvents = open ? open.ids.flatMap((id) => (byId.has(id) ? [byId.get(id)!.ev] : [])) : [];
  return (
    <div className="pt-leg-evidence__strip" data-testid="pt-leg-evidence-strip">
      <p className="pt-meta">Dated events of both legs from {first.window_start} to {first.window_end}</p>
      <div className="pt-tl-stage pt-tl-stage--compact" data-board-surface="comparison" ref={setStage}>
        <TimelineSwimlanesSvg lanes={lanes} window={win} range={span} width={width} today={today} compact
                              labelWidth={LABEL_W} selectedId={selectedId}
                              onOpen={(t, el) => { trigger.current = el; setSelectedId(t.focusId); setOpen(t); }} />
        {open && openEvents.length > 0 && (
          <TimelineInspectorDrawer events={openEvents} focusId={open.focusId} who={who}
                                   onPick={(id) => { setSelectedId(id); setOpen({ ids: [id], focusId: id }); }}
                                   onClose={() => { setOpen(null); trigger.current?.focus(); }} />
        )}
      </div>
      <TimelineEventLedger events={ledger} selectedId={selectedId} onSelect={select} who={who}
                           caption="Dated events of both legs in date order" />
    </div>
  );
}

/** The reserved Q4 slot (UI-33): fixed height and label column, filled by `slot` or the dated-events strip. */
function Q4Slot({ data, slot: Slot }: { data: EvidenceResponse; slot?: ComponentType<Q4SlotProps> }) {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const anchor = params.get("tl_anchor");
  // The Timeline's window when the page carries one (TT-51: links keep the window both ways), else the evidence window.
  const from = params.get("tl_from");
  const to = params.get("tl_to");
  const range = useMemo(() => (from && to && DATE_RE.test(from) && DATE_RE.test(to) && from < to ? { start: from, end: to }
    : { start: data.legs[0].dated_events.window_start, end: data.legs[0].dated_events.window_end }), [data, from, to]);
  const onAnchorChange = (next: string | null) => {
    const q = new URLSearchParams(params.toString());
    if (next) q.set("tl_anchor", next);
    else q.delete("tl_anchor");
    const qs = q.toString().replace(/%3A/g, ":");
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  };
  return (
    <div className="pt-q4-slot" data-testid="pt-q4-slot" style={{ minHeight: Q4_MIN_HEIGHT }}>
      {Slot ? <Slot long={data.legs[0].symbol} short={data.legs[1].symbol} range={range} anchor={anchor}
                    onAnchorChange={onAnchorChange} /> : <Strip data={data} />}
    </div>
  );
}

export function LegEvidencePanel({ fetchEvidence = getEvidence, slot }: LegEvidencePanelProps) {
  const { selection } = usePairSelection();
  const params = useSearchParams();
  const { dataVersion } = useLiveData();
  const [data, setData] = useState<EvidenceResponse | null>(null);
  const [error, setError] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const { long, short } = selection;

  useEffect(() => {
    if (!long || !short) return;
    let live = true;
    fetchEvidence(long, short)
      .then((d) => { if (live) { setData(d); setError(null); } })
      .catch((err: unknown) => { if (live) setError({ error: toError(err), at: Date.now() }); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the legs carry the request identity
  }, [long, short, dataVersion, attempt]);

  if (!long || !short) {
    return (
      <section className="pt-leg-evidence" data-testid="pt-leg-evidence">
        <p className="pt-meta" data-testid="pt-leg-evidence-empty">Choose a long and a short leg to see their evidence.</p>
      </section>
    );
  }
  const query = params.toString();
  return (
    <section className="pt-leg-evidence" data-testid="pt-leg-evidence" aria-labelledby="pt-leg-evidence-title">
      <header className="pt-tl-head">
        <h2 id="pt-leg-evidence-title">Leg evidence</h2>
        {data && <ChartStatus health={data.chart_health} source="Pair Trading evidence" asOf={data.generated_at}
                              testId="pt-leg-evidence-status" />}
        <AsofNotApplied />
        {/* The slot's timetable has its own link (with its window and anchor): one link, not two. */}
        {!slot && (
          <Link className="pt-leg-evidence__link" data-testid="pt-leg-evidence-timeline-link"
                href={`/pair-trading/timeline${query ? `?${query}` : ""}`}>Open on the Timeline</Link>
        )}
      </header>
      {error && (
        <BlockFailed block="Leg evidence" error={error.error} at={error.at} onRetry={() => setAttempt((n) => n + 1)}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-leg-evidence-error" />
      )}
      {!data ? (!error && <p className="pt-meta">Loading the leg evidence…</p>) : (
        <>
          <Q4Slot data={data} slot={slot} />
          <div className="pt-leg-evidence__cols">
            {data.legs.map((l) => (
              <LegColumn key={l.side} leg={l} label={(id) => data.sources.find((x) => x.source_id === id)?.label ?? id} />
            ))}
          </div>
        </>
      )}
    </section>
  );
}
