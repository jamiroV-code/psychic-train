"use client";

// Linked event ledger: the accessible twin of the lanes. On the Timeline page it lists one server page (100 ids,
// date order) of `/timeline/ledger` with "Previous page" and "Next page" (D1b-2); the titles and links come from
// `/timeline/events`. On the Pair page it lists the two legs' Phase 07 events. A row selects its mark and a selected
// mark highlights its row.
import { useEffect, useRef } from "react";
import { eventFromV1 } from "@/components/pair-trading/timeline/stubs";
import { MISSING_PHRASE } from "@/components/pair-trading/timeline/detail-cache";
import {
  BASIS_PHRASE, KIND_PHRASE, basisStyle, dateText, sizeText, type TimetableEvent,
} from "@/components/pair-trading/timeline/types";
import type { TimelineEvent } from "@/lib/types/pair-trading/timeline";

/** One event with its detail: null while it loads; `missing` when the index no longer holds it. */
export interface DetailedEvent {
  ev: TimetableEvent;
  detail: TimelineEvent | null;
  missing: boolean;
}

/** Phase 07 events (the Pair page) as detailed events. */
export function detailedFromV1(events: readonly TimelineEvent[], who: (ev: TimelineEvent) => string): DetailedEvent[] {
  return events.map((e) => ({ ev: eventFromV1(e, who(e)), detail: e, missing: false }));
}

export interface LedgerPager {
  page: number;
  pages: number;
  onPage: (page: number) => void;
}

export type TimelineEventLedgerProps = {
  selectedId: string | null;
  onSelect: (id: string) => void;
  caption?: string;
  testId?: string;
  pager?: LedgerPager;
} & ({ rows: DetailedEvent[]; events?: never; who?: never }
  | { events: TimelineEvent[]; who: (ev: TimelineEvent) => string; rows?: never });

function DetailCell({ ev, detail, missing }: DetailedEvent) {
  const size = sizeText(ev);
  if (!detail) {
    return (
      <>
        <span className="pt-muted">{missing ? MISSING_PHRASE : "Loading the details…"}</span>
        {size && <span> · {size}</span>}
      </>
    );
  }
  return (
    <>
      {detail.title && <span data-source-text="">{detail.title}</span>}
      {detail.detail?.source_state && <span className="pt-muted"> · state as published: <span data-source-text="">{detail.detail.source_state}</span></span>}
      {size && <span>{detail.title ? " · " : ""}{size}</span>}
      {detail.record.revision && <span className="pt-muted"> · revised: {detail.record.revision}</span>}
      {!detail.title && !size && !detail.detail?.source_state && <span className="pt-muted">no title from the source</span>}
    </>
  );
}

export function TimelineEventLedger(props: TimelineEventLedgerProps) {
  const { selectedId, onSelect, caption = "Dated events in date order", testId = "pt-tl-ledger", pager } = props;
  const rows = props.rows ?? detailedFromV1(props.events, props.who);
  const els = useRef(new Map<string, HTMLTableRowElement>());
  useEffect(() => {
    if (selectedId) els.current.get(selectedId)?.scrollIntoView?.({ block: "nearest" });
  }, [selectedId]);

  if (!rows.length && !pager) return <p className="pt-meta" data-testid={`${testId}-empty`}>No dated event in this view.</p>;
  return (
    <div className="pt-tl-ledger" data-testid={testId}>
      {pager && (
        <div className="pt-tl-ledger__pager" role="group" aria-label="Ledger pages">
          <button type="button" disabled={pager.page <= 1} onClick={() => pager.onPage(pager.page - 1)}>Previous page</button>
          <span data-testid={`${testId}-page`}>page {pager.page} of {pager.pages}</span>
          <button type="button" disabled={pager.page >= pager.pages} onClick={() => pager.onPage(pager.page + 1)}>Next page</button>
        </div>
      )}
      {!rows.length ? <p className="pt-meta" data-testid={`${testId}-empty`}>No dated event in this view.</p> : (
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
            {rows.map((row) => {
              const { ev, detail } = row;
              const on = ev.id === selectedId;
              return (
                <tr key={ev.id} ref={(el) => { if (el) els.current.set(ev.id, el); else els.current.delete(ev.id); }}
                    data-testid={`pt-tl-ledger-row-${ev.id}`} data-id={ev.id} aria-selected={on}
                    className={on ? "is-selected" : undefined} onClick={() => onSelect(ev.id)}>
                  <td>
                    <button type="button" className="pt-tl-ledger__pick" aria-label={`Show ${KIND_PHRASE[ev.kind]} ${dateText(ev)}, ${ev.who} on the lanes`}
                            onClick={(e) => { e.stopPropagation(); onSelect(ev.id); }}>
                      {dateText(ev)}
                    </button>
                  </td>
                  <td>{ev.who}</td>
                  <td>
                    {KIND_PHRASE[ev.kind]}
                    <span className="pt-muted"> · {BASIS_PHRASE[basisStyle(ev)]}</span>
                  </td>
                  <td><DetailCell {...row} /></td>
                  <td>
                    {detail
                      ? (detail.url
                        ? <a href={detail.url} target="_blank" rel="noreferrer noopener">{detail.record.prov.source_label}</a>
                        : detail.record.prov.source_label)
                      : <span className="pt-muted">{row.missing ? MISSING_PHRASE : "loading"}</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
