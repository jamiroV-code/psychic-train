"use client";

// Inspector drawer: one event with its source text, link and provenance, or the members of a cluster to choose
// from. The detail is fetched lazily (`/timeline/events`); until it arrives the drawer says so, and an id the index
// no longer holds reads "no longer in the index". Dismissed by Escape or the close button; the caller returns focus
// to the mark.
import { useEffect, useRef, type ReactNode } from "react";
import { MISSING_PHRASE } from "@/components/pair-trading/timeline/detail-cache";
import { detailedFromV1, type DetailedEvent } from "@/components/pair-trading/timeline/TimelineEventLedger";
import { BASIS_PHRASE, KIND_PHRASE, basisStyle, dateText, sizeText } from "@/components/pair-trading/timeline/types";
import { formatWhen, valueReason } from "@/lib/pair-trading/format-value-state";
import type { TimelineEvent } from "@/lib/types/pair-trading/timeline";

export type TimelineInspectorDrawerProps = {
  focusId: string | null;
  onPick: (id: string) => void;
  onClose: () => void;
  /** "Anchor L1 here (t0 = 100)" (Slice 2, D2-11): anchors L1 at the event's t0, the last 1h close at or before its
   *  effective time (frozen 4.4); the Timeline passes it, the Pair page does not. */
  onAnchor?: (instant: string) => void;
} & ({ items: DetailedEvent[]; events?: never; who?: never }
  | { events: TimelineEvent[]; who: (ev: TimelineEvent) => string; items?: never });

function Fact({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="pt-tl-fact">
      <dt>{term}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Facts({ ev, detail, missing }: DetailedEvent) {
  if (!detail) {
    return <p className="pt-meta" data-testid="pt-tl-inspector-loading">{missing ? `This event is ${MISSING_PHRASE}.` : "Loading the details…"}</p>;
  }
  const r = detail.record;
  return (
    <dl className="pt-tl-facts">
      {detail.title && (
        <Fact term="Title">
          <span data-testid="pt-tl-inspector-title" data-source-text="">{detail.title}</span>
        </Fact>
      )}
      <Fact term="Date">{dateText(ev)}</Fact>
      <Fact term="Date basis">
        {BASIS_PHRASE[basisStyle(ev)]}
        <span className="pt-muted">
          {[r.announced_at && ` · announced ${formatWhen(r.announced_at)}`,
            r.scheduled_for && ` · scheduled ${formatWhen(r.scheduled_for)}`,
            r.observed_at && ` · observed ${formatWhen(r.observed_at)}`].filter(Boolean).join("")}
        </span>
      </Fact>
      {detail.detail?.source_state && (
        <Fact term="State as published"><span data-source-text="">{detail.detail.source_state}</span></Fact>
      )}
      {detail.detail?.recipient_label && (
        <Fact term="Recipient as published"><span data-source-text="">{detail.detail.recipient_label}</span></Fact>
      )}
      {sizeText(ev) && (
        <Fact term="Size">
          {sizeText(ev)}
          {r.size && r.size.value === null && r.size.reason && <span className="pt-muted"> ({valueReason(r.size.reason)})</span>}
        </Fact>
      )}
      {r.revision && <Fact term="Revision">{r.revision}</Fact>}
      <Fact term="Source">
        <span data-testid="pt-tl-inspector-prov">
          {r.prov.source_label} ({r.prov.source_id}) · source time {formatWhen(r.prov.observed_at)} · fetched {formatWhen(r.prov.fetched_at)}
        </span>
      </Fact>
      {detail.url ? (
        <Fact term="Link">
          <a href={detail.url} target="_blank" rel="noreferrer noopener" data-testid="pt-tl-inspector-link" data-source-text="">
            {detail.url}
          </a>
        </Fact>
      ) : (
        <Fact term="Link"><span className="pt-muted">no link from the source</span></Fact>
      )}
    </dl>
  );
}

const HOUR_MS = 3_600_000;

/** An event's t0 (frozen 4.4): the last 1h bar close at or before its effective time, as a `tl_anchor` instant. */
export function eventT0(startMs: number): string {
  return `${new Date(Math.floor(startMs / HOUR_MS) * HOUR_MS).toISOString().slice(0, 16)}Z`;
}

export function TimelineInspectorDrawer(props: TimelineInspectorDrawerProps) {
  const { focusId, onPick, onClose, onAnchor } = props;
  const items = props.items ?? detailedFromV1(props.events, props.who);
  const heading = useRef<HTMLHeadingElement>(null);
  const picked = items.length === 1 ? items[0] : null;
  const ids = items.map((i) => i.ev.id).join(" ");

  useEffect(() => {
    heading.current?.focus();
  }, [ids, focusId]);

  return (
    <aside className="pt-tl-inspector" data-testid="pt-tl-inspector" role="dialog" aria-modal="false"
           aria-labelledby="pt-tl-inspector-heading"
           onKeyDown={(e) => {
             if (e.key === "Escape") {
               e.stopPropagation();
               onClose();
             }
           }}>
      <header className="pt-tl-inspector__head">
        <h3 id="pt-tl-inspector-heading" ref={heading} tabIndex={-1}>
          {picked ? `${KIND_PHRASE[picked.ev.kind]} · ${picked.ev.who}` : `${items.length} events close together`}
        </h3>
        <button type="button" className="pt-tl-inspector__close" onClick={onClose} aria-label="Close the details">×</button>
      </header>
      {picked && onAnchor && (
        <button type="button" className="pt-tl-inspector__anchor" data-testid="pt-tl-inspector-anchor"
                onClick={() => onAnchor(eventT0(picked.ev.startMs))}>
          Anchor L1 here (t0 = 100)
        </button>
      )}
      {picked ? <Facts {...picked} /> : (
        <ul className="pt-tl-members">
          {items.map(({ ev, detail }) => (
            <li key={ev.id}>
              {/* The name is the visible text (SC 2.5.3): the kind, then the date, then the source title. */}
              <button type="button" onClick={() => onPick(ev.id)}>
                <span className="pt-tl-members__kind">{KIND_PHRASE[ev.kind]}</span>{" "}
                <span className="pt-tl-members__date">{dateText(ev)}</span>{" "}
                {detail?.title && <span className="pt-tl-members__title" data-source-text="">{detail.title}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
