"use client";

// Linked event ledger: the accessible twin of the lanes. On the Timeline page it lists one server page (100 ids) of
// `/timeline/ledger` with "Previous page" and "Next page" (D1b-2): the visible window by default with "N of M in this
// window" and a "Whole range" toggle, facets, and sorting by date, coin or kind done on the server (frozen 7.3,
// TT-47, TT-73; the rows keep the served order). The titles and links come from `/timeline/events`. On the Pair page
// it lists the two legs' Phase 07 events. A row selects its mark and a selected mark highlights its row.
import { useEffect, useRef } from "react";
import { eventFromV1 } from "@/components/pair-trading/timeline/stubs";
import { MISSING_PHRASE } from "@/components/pair-trading/timeline/detail-cache";
import {
  BASIS_PHRASE, KIND_PHRASE, basisStyle, dateText, sizeText, type TimetableEvent,
} from "@/components/pair-trading/timeline/types";
import {
  COIN_FOOTPRINT_FIELDS, PAIR_FOOTPRINT_FIELDS,
  type AlignBy, type FootprintSort, type LedgerDir, type LedgerSort, type Orient, type TimelineEvent,
} from "@/lib/types/pair-trading/timeline";
import { ALIGN_LABEL, ORIENT_LABEL, fieldUnit, measuredText, sortLabel } from "./footprint-copy";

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

/** The server-side ledger controls (frozen 7.3): window or whole range with its count, sort, facets. */
export interface LedgerControls {
  whole: boolean;
  onWhole: (whole: boolean) => void;
  /** Events listed (after facets) and events in the whole query range. */
  shown: number;
  ofTotal: number;
  sort: LedgerSort;
  dir: LedgerDir;
  onSort: (sort: LedgerSort) => void;
  facetCounts: Record<string, Record<string, number>>;
  facets: readonly string[];
  onFacet: (facet: string) => void;
  /** Slice 6 (frozen 7.3, TT-48): footprint columns sorted on the server, with the page's served values. */
  footprint?: {
    hasLegs: boolean;
    alignBy: AlignBy;
    orient: Orient;
    onAlign: (a: AlignBy) => void;
    onOrient: (o: Orient) => void;
    values: readonly { value: number | null; reason: string | null }[] | null;
  };
}

const isFootprint = (s: LedgerSort): s is FootprintSort => s.includes(".");

const SORT_COLS: readonly { sort: LedgerSort; label: string }[] = [
  { sort: "date", label: "Date" }, { sort: "coin", label: "Coin" }, { sort: "kind", label: "Kind" },
];
const FACET_LABEL: Readonly<Record<string, string>> = {
  layer: "Layer", kind: "Kind", family: "Family", coin: "Coin", basis: "Date basis", known_after_event: "Known after the event",
  in_span: "Inside a multi-family span",
};
const facetValue = (name: string, v: string) =>
  name === "kind" ? KIND_PHRASE[v as keyof typeof KIND_PHRASE] ?? v
    : name === "known_after_event" || name === "in_span" ? (v === "true" ? "yes" : "no") : v.replace(/[-_]/g, " ");

function FootprintControls({ c, testId }: { c: LedgerControls; testId: string }) {
  const f = c.footprint!;
  const options: FootprintSort[] = [
    ...(f.hasLegs ? PAIR_FOOTPRINT_FIELDS.map((x) => `pair.${x}` as FootprintSort) : []),
    ...COIN_FOOTPRINT_FIELDS.map((x) => `coin.${x}` as FootprintSort),
  ];
  return (
    <div className="pt-tl-ledger__footprint" role="group" aria-label="Sort by a measured column">
      <label>
        Sort by a measured column{" "}
        <select data-testid={`${testId}-fp-sort`} value={isFootprint(c.sort) ? c.sort : ""}
                onChange={(e) => { if (e.target.value) c.onSort(e.target.value as FootprintSort); }}>
          <option value="">(date, coin or kind)</option>
          {options.map((o) => <option key={o} value={o}>{sortLabel(o)}</option>)}
        </select>
      </label>
      <label>
        Aligned by{" "}
        <select data-testid={`${testId}-fp-align`} value={f.alignBy} onChange={(e) => f.onAlign(e.target.value as AlignBy)}>
          {(Object.keys(ALIGN_LABEL) as AlignBy[]).map((a) => <option key={a} value={a}>{ALIGN_LABEL[a]}</option>)}
        </select>
      </label>
      {f.hasLegs && (
        <label>
          Orientation{" "}
          <select data-testid={`${testId}-fp-orient`} value={f.orient} onChange={(e) => f.onOrient(e.target.value as Orient)}>
            {(Object.keys(ORIENT_LABEL) as Orient[]).map((o) => <option key={o} value={o}>{ORIENT_LABEL[o]}</option>)}
          </select>
        </label>
      )}
    </div>
  );
}

function Controls({ c, testId }: { c: LedgerControls; testId: string }) {
  const names = Object.keys(FACET_LABEL).filter((n) => Object.keys(c.facetCounts[n] ?? {}).length);
  return (
    <div className="pt-tl-ledger__controls">
      <p className="pt-meta" data-testid={`${testId}-count`}>
        {c.shown} of {c.ofTotal} {c.whole ? "in the whole range" : "in this window"}
      </p>
      <label className="pt-tl-ledger__whole">
        <input type="checkbox" checked={c.whole} onChange={(e) => c.onWhole(e.target.checked)}
               data-testid={`${testId}-whole`} /> Whole range
      </label>
      {c.footprint && <FootprintControls c={c} testId={testId} />}
      {names.length > 0 && (
        <details className="pt-tl-ledger__facets" data-testid={`${testId}-facets`}>
          <summary>Filter{c.facets.length ? ` (${c.facets.length})` : ""}</summary>
          {names.map((n) => (
            <fieldset key={n}>
              <legend>{FACET_LABEL[n]}</legend>
              {Object.entries(c.facetCounts[n]).map(([v, count]) => {
                const f = `${n}:${v}`;
                return (
                  <label key={f}>
                    <input type="checkbox" checked={c.facets.includes(f)} onChange={() => c.onFacet(f)}
                           data-testid={`${testId}-facet-${n}-${v}`} /> {facetValue(n, v)} ({count})
                  </label>
                );
              })}
            </fieldset>
          ))}
        </details>
      )}
    </div>
  );
}

function captionFor(c: LedgerControls): string {
  const dir = c.dir === "asc" ? "ascending" : "descending";
  if (!isFootprint(c.sort)) return `Dated events by ${c.sort}, ${dir}`;
  const f = c.footprint;
  const how = f ? `, aligned by ${ALIGN_LABEL[f.alignBy]}${c.sort.startsWith("pair.") ? `, ${ORIENT_LABEL[f.orient]}` : ""}` : "";
  return `Dated events by ${sortLabel(c.sort)}, ${dir}${how}; events without a value come last`;
}

function SortHead({ c, sort, label }: { c?: LedgerControls; sort: LedgerSort; label: string }) {
  if (!c) return <th scope="col">{label}</th>;
  const on = c.sort === sort;
  return (
    <th scope="col" aria-sort={on ? (c.dir === "asc" ? "ascending" : "descending") : "none"}>
      <button type="button" className="pt-tl-ledger__sort" data-testid={`pt-tl-ledger-sort-${sort}`} onClick={() => c.onSort(sort)}>
        {label}{on ? (c.dir === "asc" ? " ↑" : " ↓") : ""}
      </button>
    </th>
  );
}

export type TimelineEventLedgerProps = {
  selectedId: string | null;
  onSelect: (id: string) => void;
  caption?: string;
  /** The page or its details are still on their way: the empty list reads "Loading", not "no event". */
  loading?: boolean;
  testId?: string;
  pager?: LedgerPager;
  controls?: LedgerControls;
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
  const { selectedId, onSelect, caption = "Dated events in date order", testId = "pt-tl-ledger", pager, controls,
          loading = false } = props;
  const rows = props.rows ?? detailedFromV1(props.events, props.who);
  const els = useRef(new Map<string, HTMLTableRowElement>());
  useEffect(() => {
    if (selectedId) els.current.get(selectedId)?.scrollIntoView?.({ block: "nearest" });
  }, [selectedId]);

  // While the page or its details are on their way the list says so, never "no event" (20-12-26, live: 2,523 events).
  const empty = loading
    ? <p className="pt-meta" role="status" data-testid={`${testId}-loading`}>Loading the events…</p>
    : <p className="pt-meta" data-testid={`${testId}-empty`}>No dated event in this view.</p>;
  if (!rows.length && !pager) return empty;
  const fpSort = controls && isFootprint(controls.sort) ? controls.sort : null;
  const fpValues = controls?.footprint?.values ?? null;
  return (
    <div className="pt-tl-ledger" data-testid={testId}>
      {controls && <Controls c={controls} testId={testId} />}
      {pager && (
        <div className="pt-tl-ledger__pager" role="group" aria-label="Ledger pages">
          <button type="button" disabled={pager.page <= 1} onClick={() => pager.onPage(pager.page - 1)}>Previous page</button>
          <span data-testid={`${testId}-page`}>page {pager.page} of {pager.pages}</span>
          <button type="button" disabled={pager.page >= pager.pages} onClick={() => pager.onPage(pager.page + 1)}>Next page</button>
        </div>
      )}
      {!rows.length ? empty : (
        <div className="pt-tl-ledger__scroll" data-testid={`${testId}-scroll`}>
        <table>
          <caption>{controls ? captionFor(controls) : caption}</caption>
          <thead>
            <tr>
              {SORT_COLS.map((s) => <SortHead key={s.sort} c={controls} sort={s.sort} label={s.label} />)}
              {fpSort && <SortHead c={controls} sort={fpSort} label={sortLabel(fpSort)} />}
              <th scope="col">Detail</th>
              <th scope="col">Source</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => {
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
                  {fpSort && (
                    <td data-testid={`pt-tl-ledger-fp-${ev.id}`}
                        className={fpValues?.[i]?.value === null ? "pt-muted" : undefined}>
                      {fpValues?.[i] ? measuredText(fieldUnit(fpSort), fpValues[i].value, fpValues[i].reason) : "loading"}
                    </td>
                  )}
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
        </div>
      )}
    </div>
  );
}
