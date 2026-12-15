"use client";

// The Screen table's columns (UI spec 7.1; PT-UI-2b2 D-P2b2-1 to D-P2b2-4): one record per column with its group,
// header, served sort value and cell. Two pinned columns (the coin with its leg buttons, the since-anchor sparkline)
// and four groups: 1 Change, 2 Co-movement, 3 Liquidity and volatility, 4 Events and supply. The web places served
// values only; a missing value reads its phrase, never 0 and never a dot.
import { createContext, useContext, type ReactNode } from "react";
import { MarketCell } from "@/components/pair-trading/coins/MarketCell";
import type { ScreenState } from "@/components/pair-trading/screen/ScreenProvider";
import type { CmColumn } from "@/components/pair-trading/co-movement/CoMoveColumns";
import { AggregatePriceCell } from "@/components/pair-trading/conditions/AggregatePriceCell";
import { NotLoaded } from "@/components/pair-trading/shared/BlockState";
import { RangeTrack } from "@/components/pair-trading/shared/RangeTrack";
import { Sparkline } from "@/components/pair-trading/shared/Sparkline";
import { ValueCell } from "@/components/pair-trading/ValueCell";
import { VALUE_STATE_PHRASE, formatWhen, valueReason } from "@/lib/pair-trading/format-value-state";
import {
  EVENT_FAMILIES, FAMILY_LABEL, UNLOCK_NOTE, countsSince, extent, familyCount, familySources, trackCount, trackDist,
  unlockDate, unlockSize,
} from "@/lib/pair-trading/screen-columns";
import { fmtAxisPct, fmtPct, isDrawn, lineKey, sinceNote, stateNote } from "@/lib/pair-trading/screen-lines";
import type { ColumnGroup } from "@/lib/pair-trading/view-params";
import type { CoMoveResponse, CoMoveRow } from "@/lib/types/pair-trading/co-movement";
import type { ScreenEventsResponse, ScreenEventsRow, ScreenResponse } from "@/lib/types/pair-trading/screen";
import type { UniverseCoin, UniverseResponse } from "@/lib/types/pair-trading/universe";

export const COLUMN_GROUP_LABEL: Readonly<Record<ColumnGroup, string>> = {
  "1": "Change",
  "2": "Co-movement",
  "3": "Liquidity and volatility",
  "4": "Events and supply",
};

/** One loaded block (screen, co-movement or events) as the table reads it. */
export interface Loaded<T> {
  data: T | null;
  error: Error | null;
}

export interface TableCtx {
  universe: UniverseResponse;
  /** Null outside a `ScreenProvider` (the coin list then has no Screen column). */
  screen: ScreenState | null;
  cm: Loaded<CoMoveResponse> | null;
  cmCols: readonly CmColumn[];
  events: Loaded<ScreenEventsResponse> & { loading: boolean };
}

export interface Column {
  key: string;
  group: ColumnGroup;
  /** Header text (the sort button's label, the list-order note, the scatter's axis choice). */
  label: string;
  /** Extra header content after the label (period note, count of coins, "not loaded"). */
  headNote?: ReactNode;
  /** Help text on the header (the family's sources and their states). */
  title?: string;
  /** The served number the column sorts on and the scatter places; absent: not sortable. */
  value?: (c: UniverseCoin) => number | null;
  format?: (x: number) => string;
  cell: (c: UniverseCoin) => ReactNode;
}

/** Latest value since the anchor per symbol, from the server's two lists (sorting uses these numbers only). */
export function sinceAnchorValues(data: ScreenResponse | null): Map<string, number | null> {
  const out = new Map<string, number | null>();
  for (const r of [...(data?.list ?? []), ...(data?.own_start_list ?? [])]) out.set(r.symbol, r.change.value);
  return out;
}

/** The "Since anchor" cell: the served change on its cross-section, the own-start and state notes, and the per-coin
 *  show / hide toggle (SPEC outcome 11). A failed /screen request reads "not loaded" only (UI-56). */
function SinceCell({ symbol, screen }: { symbol: string; screen: ScreenState }) {
  const data = screen.data;
  const line = data?.lines.find((l) => l.symbol === symbol);
  if (!data || !line) {
    return <td data-testid={`pt-since-${symbol}`}>{screen.error ? <NotLoaded /> : "loading"}</td>;
  }
  const row = [...data.list, ...data.own_start_list].find((r) => r.symbol === symbol);
  const labels = new Map(data.sources.map((s) => [s.source_id, s.label]));
  const title = [
    line.source_id ? `${labels.get(line.source_id) ?? line.source_id} ${line.market ?? ""}`.trim() : "",
    line.quote && line.quote !== "USD" ? `${line.quote} → USD via ${labels.get(line.fx_source_id ?? "") ?? line.fx_source_id ?? "no conversion"}` : "",
    line.observed_at ? `newest bar closes ${formatWhen(line.observed_at)}` : "",
    line.unavailable_since ? `source unavailable since ${formatWhen(line.unavailable_since)}` : "",
    valueReason(line.reason),
  ].filter(Boolean).join(" · ");
  if (!isDrawn(line) || !row || row.change.value === null) {
    return (
      <td data-testid={`pt-since-${symbol}`} data-state={line.state} title={title || undefined}>
        {VALUE_STATE_PHRASE[line.state]}
      </td>
    );
  }
  const key = lineKey(line);
  const hidden = screen.hidden.has(key);
  const dist = trackDist(data.distribution?.change);
  const onTrack = dist && row.change.state === "ok" && !line.is_btc_reference && !line.own_start;
  return (
    <td data-testid={`pt-since-${symbol}`} data-state={line.state} title={title || undefined}>
      {onTrack ? (
        <span className="pt-tracked">
          <RangeTrack dist={dist} value={row.change.value} missing={VALUE_STATE_PHRASE[row.change.state]}
                      format={fmtPct} label={`${symbol} since the anchor`} width={84} testId={`pt-track-since-${symbol}`} />
          <span className="pt-range-n"> · {trackCount(data.distribution?.change)}</span>
        </span>
      ) : fmtPct(row.change.value)}
      {line.own_start && <> (own start {line.own_start.date})</>}
      {(stateNote(line, data) || sinceNote(line, data))
        && <> ({[stateNote(line, data), sinceNote(line, data)].filter(Boolean).join(" ")})</>}{" "}
      <button type="button" aria-pressed={!hidden} data-testid={`pt-toggle-${symbol}`} onClick={() => screen.toggle(key)}>
        {hidden ? "show line" : "hide line"}
      </button>
    </td>
  );
}

/** The shared y domain of the sparkline column: the extent of every served line value (stated in its header). */
export function sparkDomain(data: ScreenResponse | null): [number, number] | null {
  if (!data) return null;
  return extent(data.lines.filter(isDrawn).flatMap((l) => l.values));
}

/** The pinned since-anchor sparkline: the coin's served line, breaks at nulls, a lone value as a dot (UI-15). */
export function SparkCell({ symbol, screen, domain }: {
  symbol: string; screen: ScreenState; domain: [number, number] | null;
}) {
  const line = screen.data?.lines.find((l) => l.symbol === symbol);
  if (!screen.data || !line) {
    return <td className="pt-pin pt-pin--spark" data-testid={`pt-spark-${symbol}`}>{screen.error ? <NotLoaded /> : "loading"}</td>;
  }
  if (!isDrawn(line) || !domain) {
    return (
      <td className="pt-pin pt-pin--spark pt-muted" data-testid={`pt-spark-${symbol}`} data-state={line.state}>
        {VALUE_STATE_PHRASE[line.state]}
      </td>
    );
  }
  return (
    <td className="pt-pin pt-pin--spark" data-testid={`pt-spark-${symbol}`}>
      <Sparkline values={line.values} domain={domain} width={88} height={22} label={`${symbol} since the anchor`}
                 testId={`pt-spark-line-${symbol}`} />
    </td>
  );
}

/** The sparkline column's header: the shared scale it states. */
export function sparkHeader(domain: [number, number] | null): string {
  return domain ? `Since anchor, ${fmtAxisPct(domain[0])} to ${fmtAxisPct(domain[1])}` : "Since anchor";
}

function cmCell(ctx: TableCtx, col: CmColumn, c: UniverseCoin, byCoin: Map<string, CoMoveRow>): ReactNode {
  const r = byCoin.get(c.symbol);
  return (
    <td key={col.key} data-testid={`pt-cm-${col.key}-${c.symbol}`}>
      {r ? col.cell(r) : ctx.cm?.error ? <NotLoaded /> : "loading"}
    </td>
  );
}

function eventCell(ctx: TableCtx, key: string, c: UniverseCoin, byCoin: Map<string, ScreenEventsRow>,
                   text: (resp: ScreenEventsResponse, row: ScreenEventsRow) => ReactNode): ReactNode {
  const resp = ctx.events.data;
  const row = byCoin.get(c.symbol);
  return (
    <td key={key} data-testid={`pt-ev-${key}-${c.symbol}`}>
      {resp && row ? text(resp, row) : ctx.events.error ? <NotLoaded /> : resp ? "not in the list" : "loading"}
    </td>
  );
}

/** Every column of the four groups, in display order. */
export function screenColumns(ctx: TableCtx): Column[] {
  const { universe, screen, cm, cmCols, events } = ctx;
  const cols: Column[] = [];
  const names = new Map(universe.narratives.map((n) => [n.id, n.name]));
  const cmByCoin = new Map((cm?.data?.rows ?? []).map((r) => [r.symbol, r]));
  const cmDist = cm?.data?.distribution;
  const cmNotLoaded = cm?.data && cmDist === undefined ? <NotLoaded /> : null;
  const cmColumn = (col: CmColumn): Column => ({
    key: col.key, group: col.group, label: col.header,
    headNote: col.dist ? (cmNotLoaded ?? undefined) : undefined,
    value: col.key === "series" ? undefined : (c) => { const r = cmByCoin.get(c.symbol); return r ? col.value(r) : null; },
    format: col.format,
    cell: (c) => cmCell(ctx, col, c, cmByCoin),
  });
  // Before the first co-movement answer (loading or failed), one stand-in column per group keeps the cells' place:
  // "loading", or the short "not loaded" mark under the block's one failure note (UI-56).
  const shown: readonly CmColumn[] = cmCols.length || !cm ? cmCols : [
    { key: "pending", group: "2", header: "Co-movement with BTC", value: () => null, cell: () => null },
    { key: "pending-3", group: "3", header: "Ratio vol vs BTC per day", value: () => null, cell: () => null },
  ];

  // 1 Change
  if (screen) {
    const since = sinceAnchorValues(screen.data);
    cols.push({
      key: "since", group: "1", label: "Since anchor",
      headNote: screen.data && screen.data.distribution === undefined ? <NotLoaded /> : undefined,
      value: (c) => since.get(c.symbol) ?? null, format: fmtPct,
      cell: (c) => <SinceCell key="since" symbol={c.symbol} screen={screen} />,
    });
  }
  cols.push({
    key: "narr", group: "1", label: "Narratives",
    cell: (c) => (
      <td key="narr" data-testid={`pt-narratives-${c.symbol}`}>
        {universe.narratives_as_of.value === null ? "narratives unavailable"
          : c.unassigned ? "Unassigned" : c.narratives.map((id) => names.get(id) ?? id).join(", ")}
      </td>
    ),
  });

  // 2 Co-movement
  cols.push(...shown.filter((col) => col.group === "2").map(cmColumn));

  // 3 Liquidity and volatility
  for (const m of universe.coins[0]?.markets ?? []) {
    cols.push({
      key: `market-${m.source_id}`, group: "3", label: m.label,
      cell: (c) => {
        const cell = c.markets.find((x) => x.source_id === m.source_id);
        return cell ? <MarketCell key={m.source_id} symbol={c.symbol} cell={cell} /> : <td key={m.source_id} />;
      },
    });
  }
  cols.push(...shown.filter((col) => col.group === "3").map(cmColumn));
  cols.push({
    key: "position", group: "3", label: "Market-value position",
    cell: (c) => <td key="position" data-testid={`pt-position-${c.symbol}`}>{c.market_cap_rank}</td>,
  });
  cols.push({
    key: "price", group: "3", label: "Price source",
    cell: (c) => (
      <td key="price">
        <ValueCell value={c.price_source} testId={`pt-price-source-${c.symbol}`} />
        <AggregatePriceCell symbol={c.symbol} />
      </td>
    ),
  });

  // 4 Events and supply
  const evByCoin = new Map((events.data?.rows ?? []).map((r) => [r.symbol, r]));
  const since = events.data ? countsSince(events.data) : null;
  for (const f of EVENT_FAMILIES) {
    const fam = events.data?.families.find((x) => x.family === f);
    cols.push({
      key: f, group: "4", label: `${FAMILY_LABEL[f]} headlines`,
      headNote: since ? <span className="pt-muted"> {since}</span> : undefined,
      title: fam ? familySources(fam) : undefined,
      value: (c) => { const n = evByCoin.get(c.symbol)?.headlines?.[f]; return typeof n === "number" ? n : null; },
      cell: (c) => eventCell(ctx, f, c, evByCoin, (resp, row) => familyCount(resp, row, f)),
    });
  }
  cols.push({
    key: "unlock", group: "4", label: "Next scheduled unlock",
    cell: (c) => eventCell(ctx, "unlock", c, evByCoin, (_r, row) => (row.next_unlock
      ? unlockDate(row.next_unlock.start, row.next_unlock.prec)
      : <span className="pt-muted">{row.unlock_note ? UNLOCK_NOTE[row.unlock_note] : "none"}</span>)),
  });
  cols.push({
    key: "size", group: "4", label: "Unlock size",
    value: (c) => evByCoin.get(c.symbol)?.next_unlock?.size.value ?? null,
    cell: (c) => eventCell(ctx, "size", c, evByCoin, (_r, row) => (row.next_unlock
      ? <span data-state={row.next_unlock.size.state}>{unlockSize(row.next_unlock.size)}</span>
      : <span className="pt-muted">no unlock</span>)),
  });
  return cols;
}

/** The scatter's link to the table (UI-16): the rows it may place, the brushed coins and the hovered row. */
export interface ScreenTableLink {
  rows: readonly UniverseCoin[];
  columns: readonly Column[];
  legs: { long: string | null; short: string | null };
  picked: ReadonlySet<string> | null;
  setPicked: (next: ReadonlySet<string> | null) => void;
  hover: string | null;
  setHover: (symbol: string | null) => void;
}

const LinkContext = createContext<ScreenTableLink | null>(null);
export const ScreenTableLinkProvider = LinkContext.Provider;

/** The table link, or null outside the coin table. */
export function useScreenTableLink(): ScreenTableLink | null {
  return useContext(LinkContext);
}
