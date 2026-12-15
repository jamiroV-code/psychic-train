"use client";

// Per-leg evidence on the Pair view (Phase 07; REF 10 row 07, AC-9): for the long and the short leg, next unlocks,
// tagged headlines, other supply evidence (the Phase 06 block, unchanged), narrative and the dated events. The
// two legs' dated events are drawn by the Timeline's swim-lane component in compact mode with their ledger rows.
// Every empty block states its reason; nothing is an empty box. Test ids use `pt-leg-evidence-*`.
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { useLiveData } from "@/components/screener/LiveProvider";
import { EvidenceBlock } from "@/components/pair-trading/supply/EvidenceBlock";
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
import { EVENT_KINDS, type EvidenceResponse, type LegEvidence, type TimelineEvent } from "@/lib/types/pair-trading/timeline";
import type { SupplyEvidenceResponse } from "@/lib/types/pair-trading/supply";

const REASON: Readonly<Record<string, string>> = {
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

export interface LegEvidencePanelProps {
  fetchEvidence?: (long: string, short: string) => Promise<EvidenceResponse>;
}

function Block({ id, title, sources, children }: { id: string; title: string; sources: string[]; children: ReactNode }) {
  return (
    <section className="pt-leg-block" data-testid={id} id={id}>
      <h4>{title}</h4>
      {children}
      <p className="pt-leg-block__source">Source: {sources.length ? sources.join(", ") : "none"}</p>
    </section>
  );
}

function Reason({ id, children }: { id: string; children: ReactNode }) {
  return <p className="pt-leg-block__reason" data-testid={id}>{children}</p>;
}

function LegColumn({ leg }: { leg: LegEvidence }) {
  const p = `pt-leg-evidence-${leg.side}`;
  const supplyDoc = useMemo<SupplyEvidenceResponse>(() => ({
    coin_id: leg.coin_id, symbol: leg.symbol, borrow: leg.supply.borrow, treasury: leg.supply.treasury,
    not_built: leg.supply.not_built, generated_at: "", sources: [], chart_health: null,
  }), [leg]);
  const fetchSupply = useCallback(() => Promise.resolve(supplyDoc), [supplyDoc]);
  const d = leg.dated_events;
  return (
    <div className="pt-leg-col" data-testid={p}>
      <h3>
        <span className={`pt-leg__swatch pt-leg__swatch--${leg.side}`} aria-hidden="true" />
        {leg.side} leg · <strong>{leg.symbol}</strong>
      </h3>
      <Block id={`${p}-unlocks`} title="Next unlocks" sources={leg.unlocks.sources}>
        {leg.unlocks.items.length ? (
          <ul>
            {leg.unlocks.items.map((u) => (
              <li key={u.id}>
                <span className="pt-leg-block__date">{u.end && u.date_precision !== "day" ? `${u.date} to ${u.end} (date: ${u.date_precision})` : u.date}</span>{" "}
                {u.tokens ? `${u.tokens} tokens` : "token amount not stated"} ·{" "}
                {u.pct_circulating.value !== null ? `${u.pct_circulating.value.toFixed(2)}% of circulating supply` : "size unavailable"}
                {u.recipient_label && <> · <span data-source-text="">{u.recipient_label}</span></>}
                <span className="pt-muted"> · checked {u.checked_at}</span>
              </li>
            ))}
          </ul>
        ) : <Reason id={`${p}-unlocks-reason`}>{REASON[leg.unlocks.reason ?? ""]}</Reason>}
      </Block>
      <Block id={`${p}-headlines`} title="Tagged headlines" sources={leg.headlines.sources.slice(0, 4).concat(
        leg.headlines.sources.length > 4 ? [`and ${leg.headlines.sources.length - 4} more`] : [])}>
        {leg.headlines.items.length ? (
          <ul>
            {leg.headlines.items.map((h) => (
              <li key={h.id}>
                <a href={h.url} target="_blank" rel="noreferrer noopener" data-source-text="">{h.title}</a>
                <span className="pt-muted"> {h.publisher_label} · {formatWhen(h.published_at)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <Reason id={`${p}-headlines-reason`}>
            {REASON[leg.headlines.reason ?? ""]} ({formatWhen(leg.headlines.period_start)} to {formatWhen(leg.headlines.period_end)})
          </Reason>
        )}
      </Block>
      <Block id={`${p}-supply`} title="Other supply evidence" sources={leg.supply.sources}>
        {leg.supply.reason && <Reason id={`${p}-supply-reason`}>{REASON[leg.supply.reason]}</Reason>}
        <EvidenceBlock symbol={leg.symbol} fetchEvidence={fetchSupply} />
      </Block>
      <Block id={`${p}-narrative`} title="Narrative" sources={leg.narrative.sources}>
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

export function LegEvidencePanel({ fetchEvidence = getEvidence }: LegEvidencePanelProps) {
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
        <Link className="pt-leg-evidence__link" data-testid="pt-leg-evidence-timeline-link"
              href={`/pair-trading/timeline${query ? `?${query}` : ""}`}>Open on the Timeline</Link>
      </header>
      {error && (
        <BlockFailed block="Leg evidence" error={error.error} at={error.at} onRetry={() => setAttempt((n) => n + 1)}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-leg-evidence-error" />
      )}
      {!data ? (!error && <p className="pt-meta">Loading the leg evidence…</p>) : (
        <>
          <Strip data={data} />
          <div className="pt-leg-evidence__cols">
            {data.legs.map((l) => <LegColumn key={l.side} leg={l} />)}
          </div>
        </>
      )}
    </section>
  );
}
