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

/** One lane's list with its own ChartStatus; lanes are never mixed. */
export function HeadlineList({ lane, label, items, rows, health, collectedAt, states }: HeadlineListProps) {
  const down = rows.length > 0 && rows.every((r) => r.state !== "ok");
  const phrases = Object.entries(states ?? {});
  return (
    <section className="pt-headlines-list" data-testid={`pt-headlines-list-${lane}`} aria-label={label}>
      <header className="pt-headlines-head">
        <h3>{label}</h3>
        <ChartStatus health={health} source={rows.map((r) => r.label).join(", ")} fetchedAt={collectedAt}
                     reason={down ? "source_unavailable" : null} testId={`pt-headlines-status-${lane}`} />
      </header>
      {phrases.map(([sym, st]) => <CoinStatePhrase key={sym} symbol={sym} state={st} />)}
      {items.length === 0 && phrases.length === 0 && <p className="pt-meta">No items in this period.</p>}
      {items.length > 0 && <ul>{items.map((i) => <Item key={i.id} item={i} />)}</ul>}
    </section>
  );
}
