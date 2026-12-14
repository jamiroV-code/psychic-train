"use client";

// Linked event ledger (Phase 07, CR-P07-6): the accessible twin and data oracle of the swim lanes. The same event
// ids as the marks, in the server's date order; a row selects its mark and a selected mark highlights its row.
import { useEffect, useRef } from "react";
import { BASIS_PHRASE, KIND_PHRASE, basisStyle, dateText, sizeText } from "@/components/pair-trading/timeline/types";
import type { TimelineEvent } from "@/lib/types/pair-trading/timeline";

export interface TimelineEventLedgerProps {
  events: TimelineEvent[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  who: (ev: TimelineEvent) => string;
  caption?: string;
  testId?: string;
}

export function TimelineEventLedger({ events, selectedId, onSelect, who, caption = "Dated events in date order",
                                      testId = "pt-tl-ledger" }: TimelineEventLedgerProps) {
  const rows = useRef(new Map<string, HTMLTableRowElement>());
  useEffect(() => {
    if (selectedId) rows.current.get(selectedId)?.scrollIntoView?.({ block: "nearest" });
  }, [selectedId]);

  if (!events.length) return <p className="pt-meta" data-testid={`${testId}-empty`}>No dated event in this view.</p>;
  return (
    <div className="pt-tl-ledger" data-testid={testId}>
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Date</th>
            <th scope="col">Coin</th>
            <th scope="col">Kind</th>
            <th scope="col">Detail</th>
            <th scope="col">Source</th>
          </tr>
        </thead>
        <tbody>
          {events.map((e) => {
            const r = e.record;
            const on = r.id === selectedId;
            return (
              <tr key={r.id} ref={(el) => { if (el) rows.current.set(r.id, el); else rows.current.delete(r.id); }}
                  data-testid={`pt-tl-ledger-row-${r.id}`} data-id={r.id} aria-selected={on}
                  className={on ? "is-selected" : undefined} onClick={() => onSelect(r.id)}>
                <td>
                  <button type="button" className="pt-tl-ledger__pick" aria-label={`Show ${KIND_PHRASE[r.kind]} ${dateText(e)}, ${who(e)} on the lanes`}
                          onClick={(ev) => { ev.stopPropagation(); onSelect(r.id); }}>
                    {dateText(e)}
                  </button>
                </td>
                <td>{who(e)}</td>
                <td>
                  {KIND_PHRASE[r.kind]}
                  <span className="pt-muted"> · {BASIS_PHRASE[basisStyle(e)]}</span>
                </td>
                <td>
                  {e.title && <span data-source-text="">{e.title}</span>}
                  {e.detail?.source_state && <span className="pt-muted"> · state as published: <span data-source-text="">{e.detail.source_state}</span></span>}
                  {sizeText(e) && <span>{e.title ? " · " : ""}{sizeText(e)}</span>}
                  {r.revision && <span className="pt-muted"> · revised: {r.revision}</span>}
                  {!e.title && !sizeText(e) && !e.detail?.source_state && <span className="pt-muted">no title from the source</span>}
                </td>
                <td>
                  {e.url
                    ? <a href={e.url} target="_blank" rel="noreferrer noopener">{r.prov.source_label}</a>
                    : r.prov.source_label}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
