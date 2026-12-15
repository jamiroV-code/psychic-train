"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ChartStatus } from "@/components/chart/ChartStatus";
import { CoinStatePhrase } from "@/components/pair-trading/headlines/CoinStatePhrase";
import { utc } from "@/components/pair-trading/headlines/RefreshControl";
import type { SourceStatus } from "@/lib/types/pair-trading/common";
import type { EventType, HeadlineCoinState, HeadlineItem, HeadlineLane } from "@/lib/types/pair-trading/headlines";
import type { ChartHealth } from "@/lib/types/screener";

const EVENT_LABELS: Record<EventType, string> = {
  listing: "Listing", delisting: "Delisting", "caution-notice": "Caution notice",
  "deposit-withdrawal-suspension": "Deposit/withdrawal suspension", "token-migration": "Token migration",
  other: "Other notice",
};

export interface HeadlineListProps {
  lane: HeadlineLane;
  label: string;
  items: HeadlineItem[];
  rows: SourceStatus[];
  health: ChartHealth | null;
  collectedAt: string | null;
  /** Per leg symbol, the named state where this lane has nothing for that leg ("my two legs"). */
  states?: Record<string, HeadlineCoinState>;
}

function Item({ item }: { item: HeadlineItem }) {
  const others = item.other_source_count;
  return (
    <li data-testid="pt-headline-item" className="pt-headline">
      <span className="pt-headline-meta">{item.publisher_label} · {utc(item.published_at)}</span>
      <a href={item.url} target="_blank" rel="noopener noreferrer" data-source-text>{item.title}</a>
      {item.source_state && <span className="pt-headline-meta" data-source-text> ({item.source_state})</span>}
      <span className="pt-headline-facts">
        {item.event_type && <span>{EVENT_LABELS[item.event_type]}</span>}
        {item.scope === "market-wide" && <span>market-wide</span>}
        {item.coins.map((t) => (
          <span key={t.coin_id}>
            {t.symbol} (tagged by {t.rule}: <span data-source-text>{t.matched_text}</span>)
          </span>
        ))}
        {others > 0 && <span>also reported by {others} other source{others === 1 ? "" : "s"}</span>}
      </span>
    </li>
  );
}

/** Items shown at first and added per click (UI spec 7.9, UI-58). */
export const LANE_STEP = 20;

/** One lane's list with its own ChartStatus; lanes are never mixed. `/headlines` serves a lane oldest first, so the
 *  lane shows the 20 newest served items (the end of the list, in served order) and "Show 20 more" adds the 20
 *  before them (UI spec 7.9; no new request, PT-UI-2a D-P2-10). Focus stays on the button; when the last click shows
 *  the rest and the button goes, focus moves to the first item that click added. */
export function HeadlineList({ lane, label, items, rows, health, collectedAt, states }: HeadlineListProps) {
  const down = rows.length > 0 && rows.every((r) => r.state !== "ok");
  const phrases = Object.entries(states ?? {});
  const [limit, setLimit] = useState(LANE_STEP);
  const listId = useId();
  const list = useRef<HTMLUListElement | null>(null);
  const focusFirst = useRef(false);
  const shown = items.slice(Math.max(0, items.length - limit));
  const more = items.length > shown.length;
  useEffect(() => {
    if (focusFirst.current && !more) list.current?.querySelector<HTMLElement>("li a")?.focus();
    focusFirst.current = false;
  }, [limit, more]);
  return (
    <section className="pt-headlines-list" data-testid={`pt-headlines-list-${lane}`} aria-label={label}>
      <header className="pt-headlines-head">
        <h3>{label}</h3>
        <ChartStatus health={health} source={rows.map((r) => r.label).join(", ")} fetchedAt={collectedAt}
                     reason={down ? "source_unavailable" : null} testId={`pt-headlines-status-${lane}`} />
      </header>
      {phrases.map(([sym, st]) => <CoinStatePhrase key={sym} symbol={sym} state={st} />)}
      {items.length === 0 && phrases.length === 0 && <p className="pt-meta">No items in this period.</p>}
      {items.length > 0 && <ul id={listId} ref={list}>{shown.map((i) => <Item key={i.id} item={i} />)}</ul>}
      {items.length > LANE_STEP && (
        <p className="pt-headlines-more" data-testid={`pt-headlines-more-${lane}`}>
          <span data-testid={`pt-headlines-count-${lane}`}>Showing {shown.length} of {items.length}</span>
          {more && (
            <>
              {" · "}
              <button type="button" aria-controls={listId} data-testid={`pt-headlines-show-more-${lane}`}
                      onClick={() => {
                        focusFirst.current = true;
                        setLimit((n) => n + LANE_STEP);
                      }}>
                Show {LANE_STEP} more
              </button>
            </>
          )}
        </p>
      )}
    </section>
  );
}
