"use client";

// Inspector drawer (Phase 07, CR-P07-6): one event with its source text, link and provenance, or the members of a
// cluster to choose from. Dismissed by Escape or the close button; the caller returns focus to the mark.
import { useEffect, useRef, type ReactNode } from "react";
import { BASIS_PHRASE, KIND_PHRASE, basisStyle, dateText, markName, sizeText } from "@/components/pair-trading/timeline/types";
import { formatWhen } from "@/lib/pair-trading/format-value-state";
import type { TimelineEvent } from "@/lib/types/pair-trading/timeline";

export interface TimelineInspectorDrawerProps {
  events: TimelineEvent[];
  focusId: string | null;
  who: (ev: TimelineEvent) => string;
  onPick: (id: string) => void;
  onClose: () => void;
}

function Fact({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="pt-tl-fact">
      <dt>{term}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export function TimelineInspectorDrawer({ events, focusId, who, onPick, onClose }: TimelineInspectorDrawerProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const picked = events.length === 1 ? events[0] : null;

  useEffect(() => {
    heading.current?.focus();
  }, [events, focusId]);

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
          {picked ? `${KIND_PHRASE[picked.record.kind]} · ${who(picked)}` : `${events.length} events close together`}
        </h3>
        <button type="button" className="pt-tl-inspector__close" onClick={onClose} aria-label="Close the details">×</button>
      </header>
      {picked ? (
        <dl className="pt-tl-facts">
          {picked.title && (
            <Fact term="Title">
              <span data-testid="pt-tl-inspector-title" data-source-text="">{picked.title}</span>
            </Fact>
          )}
          <Fact term="Date">{dateText(picked)}</Fact>
          <Fact term="Date basis">
            {BASIS_PHRASE[basisStyle(picked)]}
            <span className="pt-muted">
              {[picked.record.announced_at && ` · announced ${formatWhen(picked.record.announced_at)}`,
                picked.record.scheduled_for && ` · scheduled ${formatWhen(picked.record.scheduled_for)}`,
                picked.record.observed_at && ` · observed ${formatWhen(picked.record.observed_at)}`].filter(Boolean).join("")}
            </span>
          </Fact>
          {picked.detail?.source_state && (
            <Fact term="State as published"><span data-source-text="">{picked.detail.source_state}</span></Fact>
          )}
          {picked.detail?.recipient_label && (
            <Fact term="Recipient as published"><span data-source-text="">{picked.detail.recipient_label}</span></Fact>
          )}
          {sizeText(picked) && (
            <Fact term="Size">
              {sizeText(picked)}
              {picked.record.size && picked.record.size.value === null && picked.record.size.reason && (
                <span className="pt-muted"> ({picked.record.size.reason})</span>
              )}
            </Fact>
          )}
          {picked.record.revision && <Fact term="Revision">{picked.record.revision}</Fact>}
          <Fact term="Source">
            <span data-testid="pt-tl-inspector-prov">
              {picked.record.prov.source_label} ({picked.record.prov.source_id}) · source time{" "}
              {formatWhen(picked.record.prov.observed_at)} · fetched {formatWhen(picked.record.prov.fetched_at)}
            </span>
          </Fact>
          {picked.url ? (
            <Fact term="Link">
              <a href={picked.url} target="_blank" rel="noreferrer noopener" data-testid="pt-tl-inspector-link" data-source-text="">
                {picked.url}
              </a>
            </Fact>
          ) : (
            <Fact term="Link"><span className="pt-muted">no link from the source</span></Fact>
          )}
        </dl>
      ) : (
        <ul className="pt-tl-members">
          {events.map((e) => (
            <li key={e.record.id}>
              <button type="button" onClick={() => onPick(e.record.id)} aria-label={markName(e, who(e))}>
                <span className="pt-tl-members__date">{dateText(e)}</span>
                <span className="pt-tl-members__kind">{KIND_PHRASE[e.record.kind]}</span>
                {e.title && <span className="pt-tl-members__title" data-source-text="">{e.title}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
