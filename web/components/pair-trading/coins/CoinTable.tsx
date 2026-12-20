"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { CoinDrawerHost, useCoinDrawer } from "@/components/pair-trading/coin/CoinDrawer";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { useScreen } from "@/components/pair-trading/screen/ScreenProvider";
import { ColumnGroupChips, useColumnGroup } from "@/components/pair-trading/screen/ColumnGroupChips";
import { useScreenEvents } from "@/components/pair-trading/screen/ScreenEventsProvider";
import {
  ScreenTableLinkProvider, SparkCell, screenColumns, sparkDomain, sparkHeader, type Column, type TableCtx,
} from "@/components/pair-trading/screen/ScreenColumns";
import { btcVolLine, cmColumns, cmFootnotes } from "@/components/pair-trading/co-movement/CoMoveColumns";
import { useCoMove } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { BlockFailed, BlockLoading, BlockRefused, serverWords } from "@/components/pair-trading/shared/BlockState";
import { legEdgeClass } from "@/components/pair-trading/shared/LegEdge";
import { useKeyBinding } from "@/components/pair-trading/shared/SectionKeys";
import { brushFilter, cmCaption } from "@/lib/pair-trading/co-movement";
import { sortByValue } from "@/lib/pair-trading/screen-lines";
import { PT_INK, PT_ON_INK } from "@/lib/pair-trading/chart-ink";
import { VALUE_STATE_PHRASE, formatWhen, unavailableSince } from "@/lib/pair-trading/format-value-state";
import { usePairSelection } from "@/lib/pair-trading/selection";
import type { UniverseCoin, UniverseResponse } from "@/lib/types/pair-trading/universe";

const UNASSIGNED = "unassigned";
/** Co-movement row states where the coin itself has no series (the value columns merge into one cell). */
const NO_SERIES: ReadonlySet<string> = new Set(["no-market-data-source", "identity-unverified", "not-collected-yet"]);
/** The chosen leg's button, filled in the leg identity the chart uses (palette tokens, lib/pair-trading/chart-ink.ts). */
const LEG_ON = {
  long: { background: PT_INK.long, borderColor: PT_INK.long, color: PT_ON_INK, fontWeight: 600 },
  short: { background: PT_INK.short, borderColor: PT_INK.short, color: PT_ON_INK, fontWeight: 600 },
} as const;

function inFilter(coin: UniverseCoin, narr: string[]): boolean {
  if (narr.length === 0) return true;
  return narr.some((id) => (id === UNASSIGNED ? coin.unassigned : coin.narratives.includes(id)));
}

/** The registry summary, one line per venue (UI-63): "Binance USD-M: 51 verified · 3 unverified · 18 without a row". */
function Coverage({ data }: { data: UniverseResponse }) {
  return (
    <div data-testid="pt-coverage" className="pt-meta pt-registry">
      <span className="pt-registry__head">Registry rows before approval</span>
      <ul className="pt-registry__list">
        {data.coverage_by_source.map((c) => (
          <li key={c.source_id} data-testid={`pt-coverage-${c.source_id}`}>
            {c.label}: {c.verified} verified · {c.unverified} unverified · {c.absent} without a row
          </li>
        ))}
      </ul>
    </div>
  );
}

/** The narrative ids from the URL that can apply: known ids (plus Unassigned) while narratives are available. */
function narrativeFilter(data: UniverseResponse | null, narr: string[]) {
  if (!data) return { active: [] as string[], notes: [] as string[] };
  const available = data.narratives_as_of.value !== null;  // a failed source keeps its last list
  const known = new Set([...data.narratives.map((n) => n.id), UNASSIGNED]);
  const active = available ? narr.filter((id) => known.has(id)) : [];
  const notes = narr
    .filter((id) => !active.includes(id))
    .map((id) =>
      available
        ? `Narrative "${id}" is not in the list and was ignored.`
        : `Narrative filter "${id}" was ignored: narratives unavailable.`,
    );
  return { active, notes };
}

function NarrativeChips({ data, active, onToggle }: {
  data: UniverseResponse; active: string[]; onToggle: (id: string) => void;
}) {
  const unassignedCount = data.coins.filter((c) => c.unassigned).length;
  return (
    <div role="group" aria-label="Narrative filter" data-testid="pt-narr-filter" className="pt-chips">
      {data.narratives_as_of.value === null ? (
        <span data-testid="pt-narratives-unavailable">
          narratives unavailable ({VALUE_STATE_PHRASE[data.narratives_as_of.state]})
        </span>
      ) : (
        <>
          {data.narratives.map((n) => (
            <button key={n.id} type="button" aria-pressed={active.includes(n.id)} data-testid={`pt-narr-${n.id}`}
                    onClick={() => onToggle(n.id)}>
              {n.name} ({n.count})
            </button>
          ))}
          <button type="button" aria-pressed={active.includes(UNASSIGNED)} data-testid={`pt-narr-${UNASSIGNED}`}
                  onClick={() => onToggle(UNASSIGNED)}>
            Unassigned ({unassignedCount})
          </button>
          {unavailableSince(data.narratives_as_of) ? (
            <span data-testid="pt-narratives-since" className="pt-muted">({unavailableSince(data.narratives_as_of)})</span>
          ) : null}
        </>
      )}
    </div>
  );
}

/**
 * The coin list: every coin of the narrative eligible list, two pinned columns (the coin with its leg buttons, the
 * since-anchor sparkline) and one of four column groups (UI spec 7.1; PT-UI-2b2). Must render inside `<Suspense>`
 * (reads the selection from the URL). The web app computes nothing; it places served values.
 */
export function CoinTable({ chart }: { chart?: ReactNode } = {}) {
  const { data, error, failedAt, loading, symbols, reload } = useUniverse();
  const { selection, update } = usePairSelection(symbols);
  const [group, setGroup] = useColumnGroup();
  const drawer = useCoinDrawer();
  const screenState = useScreen();
  const [sort, setSort] = useState<{ key: string; dir: "asc" | "desc" } | null>(null);
  const [picked, setPicked] = useState<ReadonlySet<string> | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  const coMove = useCoMove();
  const events = useScreenEvents(screenState !== null && group === "4");   // group 4 only (UI spec 5.3)
  const cmData = coMove?.data ?? null;
  const cmBySymbol = useMemo(() => new Map((cmData?.rows ?? []).map((r) => [r.symbol, r])), [cmData]);
  const cmCols = useMemo(() => (cmData ? cmColumns(cmData, selection.long ?? selection.short) : []),
    [cmData, selection.long, selection.short]);
  const columns = useMemo<Column[]>(() => {
    if (!data) return [];
    const ctx: TableCtx = {
      universe: data, screen: screenState, cmCols,
      events: { data: events.data, error: events.error, loading: events.loading },
      cm: coMove ? { data: cmData, error: coMove.error } : null,
    };
    return screenColumns(ctx);
  }, [data, screenState, cmCols, coMove, cmData, events.data, events.error, events.loading]);
  const domain = useMemo(() => sparkDomain(screenState?.data ?? null), [screenState?.data]);

  const filter = useMemo(() => narrativeFilter(data, selection.narr), [data, selection.narr]);
  const shown = useMemo(
    () => (data ? data.coins.filter((c) => inFilter(c, filter.active)) : []),
    [data, filter.active],
  );

  // `l` and `s` on a focused coin row set it as the long or the short leg, as its Long and Short buttons do.
  const chooseFromRow = (leg: "long" | "short") => (e: KeyboardEvent) => {
    const row = e.target instanceof Element ? e.target.closest<HTMLElement>("tr[data-pt-symbol]") : null;
    const symbol = row?.dataset.ptSymbol;
    if (!symbol) return false;
    const other = leg === "long" ? "short" : "long";
    update({ [leg]: symbol, [other]: selection[other] === symbol ? null : selection[other] });
  };
  useKeyBinding({ keys: "l", label: "Set the focused coin row as the long leg", run: chooseFromRow("long") });
  useKeyBinding({ keys: "s", label: "Set the focused coin row as the short leg", run: chooseFromRow("short") });

  const link = useMemo(() => ({
    rows: shown, columns, legs: { long: selection.long, short: selection.short }, picked, setPicked, hover, setHover,
  }), [shown, columns, selection.long, selection.short, picked, hover]);

  // A picked column group is brought into view next to the pinned coin column: on a phone the group's columns start
  // past the right edge, and the pick looked like it did nothing (19-12-26).
  const scrollBox = useRef<HTMLDivElement>(null);
  const loaded = data !== null && data !== undefined;
  useEffect(() => {
    const box = scrollBox.current;
    if (box && group === "1") { box.scrollLeft = 0; return; }
    const head = box?.querySelector<HTMLElement>("thead th:not(.pt-pin)");
    // Every pinned column that stays (coin and, wider than a phone, the sparkline), so the group's first column is
    // not under them (20-12-26, 1024 px: "ot approved").
    const pins = [...(box?.querySelectorAll<HTMLElement>("thead th.pt-pin") ?? [])]
      .filter((th) => getComputedStyle(th).position === "sticky");
    if (!box || !head || box.scrollWidth <= box.clientWidth) return;
    box.scrollLeft = Math.max(0, head.offsetLeft - pins.reduce((w, th) => w + th.offsetWidth, 0));
  }, [group, loaded]);
  if (!data) {
    if (error) {
      return <BlockFailed block="The coin list" error={error} at={failedAt ?? Date.now()} onRetry={reload} testId="pt-api-error" />;
    }
    return loading ? <BlockLoading block="The coin list" rows={6} testId="pt-coin-list-loading" /> : <p>No list.</p>;
  }

  const toggle = (id: string) =>
    update({ narr: filter.active.includes(id) ? filter.active.filter((n) => n !== id) : [...filter.active, id] });
  const groupCols = columns.filter((c) => c.group === group);
  const brushed = coMove?.brush && cmData ? new Set(brushFilter(cmData.rows, coMove.brush).map((r) => r.symbol)) : null;
  const inBrush = shown.filter((c) => (!brushed || brushed.has(c.symbol)) && (!picked || picked.has(c.symbol)));
  const sortCol = columns.find((col) => col.key === sort?.key && col.value);
  const rows = sort && sortCol?.value ? sortByValue(inBrush, sortCol.value, sort.dir) : inBrush;
  const noValue = sortCol?.value ? inBrush.filter((c) => sortCol.value!(c) === null).length : 0;
  const sortBy = (key: string) =>
    setSort((s) => (s?.key === key ? (s.dir === "desc" ? { key, dir: "asc" } : null) : { key, dir: "desc" }));
  const clearBrush = () => {
    coMove?.setBrush(null);
    setPicked(null);
  };

  const rowCells = (c: UniverseCoin): ReactNode[] => {
    const r = cmBySymbol.get(c.symbol);
    if (group !== "2" || !r || !NO_SERIES.has(r.state)) return groupCols.map((col) => col.cell(c));
    // A coin whose own state draws nothing reads it once across the value columns (owner mockup); the Series and
    // "Co-movement with <LEG>" columns keep their own cells.
    const keep = (key: string) => key === "series" || key === "leg";
    const values = groupCols.filter((col) => !keep(col.key));
    return [
      <td key="none" colSpan={values.length} data-testid={`pt-cm-none-${c.symbol}`} data-state={r.state} className="pt-muted">
        {VALUE_STATE_PHRASE[r.state]} · counted in the unavailable coins
      </td>,
      ...groupCols.filter((col) => keep(col.key)).map((col) => col.cell(c)),
    ];
  };

  return (
    <section aria-label="Coin list" data-testid="pt-coin-list" className="pt-coin-list">
      {error && (
        <BlockFailed block="The coin list" error={error} at={failedAt ?? Date.now()} onRetry={reload}
                     shownLoadedAt={data.generated_at} testId="pt-api-error" />
      )}
      <ScreenTableLinkProvider value={link}>{chart}</ScreenTableLinkProvider>
      <div className="pt-table-headrow">
        <ColumnGroupChips group={group} onPick={setGroup} />
        <div className="pt-narratives">
          <span className="pt-narratives__label">Narratives:</span>
          <NarrativeChips data={data} active={filter.active} onToggle={toggle} />
          <button type="button" onClick={reload}>Reload list</button>
        </div>
      </div>
      {filter.notes.map((n) => (
        <p key={n} role="note" data-testid="pt-narr-note" className="pt-meta">{n}</p>
      ))}
      <p data-testid="pt-shown-counts" className="pt-meta">
        Showing <span data-testid="pt-shown">{shown.length}</span>, hidden{" "}
        <span data-testid="pt-hidden">{data.count - shown.length}</span>, total{" "}
        <span data-testid="pt-total">{data.count}</span>
      </p>
      <Coverage data={data} />
      <CoinDrawerHost />
      {screenState && (
        <p data-testid="pt-list-order" className="pt-meta">
          {sort ? `sorted by ${sortCol?.label ?? sort.key} (${sort.dir === "asc" ? "low to high" : "high to low"}); ${noValue} rows without a value last` : "universe order"} · click a header to sort
        </p>
      )}
      {cmData && (
        <p data-testid="pt-cm-list-span" className="pt-meta">
          {cmData.reference.span.value
            ? `${cmData.tf} bars, ${cmData.window} = ${cmData.reference.span.value.bars_expected} returns ending ${formatWhen(cmData.reference.span.value.end)}`
            : "BTC series unavailable for co-movement"} · <span data-testid="pt-btc-vol">{btcVolLine(cmData)}</span>
        </p>
      )}
      {coMove?.error && (serverWords(coMove.error) ? (
        <BlockRefused words={serverWords(coMove.error)!} at={coMove.failedAt ?? Date.now()}
                      shownLoadedAt={cmData?.generated_at ?? null} testId="pt-cm-list-error" />
      ) : (
        <BlockFailed block="Co-movement" error={coMove.error} at={coMove.failedAt ?? Date.now()} onRetry={coMove.reload}
                     shownLoadedAt={cmData?.generated_at ?? null} testId="pt-cm-list-error" />
      ))}
      {group === "4" && events.error && (
        <BlockFailed block="Events and supply" error={events.error} at={events.failedAt ?? Date.now()} onRetry={events.retry}
                     shownLoadedAt={events.data?.generated_at ?? null} testId="pt-ev-error" />
      )}
      {group === "4" && events.data?.headlines_reason === "headlines_not_retained" && (
        <p data-testid="pt-ev-retention" className="pt-meta" role="note">
          {events.data.counted_from
            ? `Headlines before ${formatWhen(events.data.counted_from)} are not retained: the counts start there, after the anchor (headlines_not_retained).`
            : "No headline of this window is retained (headlines_not_retained)."}
        </p>
      )}
      {(brushed || picked) && (
        <p data-testid="pt-brush-note" className="pt-meta">
          Showing the {inBrush.length} coins inside the brushed rectangle.{" "}
          <button type="button" data-testid="pt-brush-clear" onClick={clearBrush}>Clear</button>
        </p>
      )}
      <div className="pt-table-scroll" data-testid="pt-coin-table-scroll" ref={scrollBox}>
      <table data-testid="pt-coin-table" className="pt-table pt-coin-table" data-group={group}>
        <thead>
          <tr>
            <th className="pt-pin pt-pin--coin" scope="col">Coin</th>
            {screenState && <th className="pt-pin pt-pin--spark" scope="col" data-testid="pt-spark-head">{sparkHeader(domain)}</th>}
            {groupCols.map((col) => (
              <th key={col.key} scope="col" title={col.title}
                  aria-sort={sort?.key === col.key ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}>
                {col.value ? (
                  <button type="button" data-testid={`pt-sort-${col.key}`} className="pt-sort" onClick={() => sortBy(col.key)}>
                    {col.label}
                  </button>
                ) : col.label}
                {col.headNote}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => {
            const leg = selection.long === c.symbol ? "long" : selection.short === c.symbol ? "short" : null;
            return (
              <tr key={c.symbol} data-testid={`pt-coin-row-${c.symbol}`} data-pt-symbol={c.symbol}
                  data-hover={hover === c.symbol ? "true" : undefined}
                  onMouseEnter={() => setHover(c.symbol)} onMouseLeave={() => setHover(null)}
                  onFocus={() => setHover(c.symbol)}>
                <td className={`pt-pin pt-pin--coin ${legEdgeClass(leg)}`.trim()}>
                  <button type="button" onClick={() => drawer.open(c.symbol)} data-testid={`pt-detail-${c.symbol}`}
                    data-pt-coin-opener={c.symbol} aria-haspopup="dialog"
                    className="pt-symbol"
                    title={c.name.value ? `${c.name.value}${unavailableSince(c.name) ? ` (${unavailableSince(c.name)})` : ""}` : undefined}>
                    {c.symbol}
                  </button>
                  {c.lineage.map((l) => (
                    <span key={l.prior_symbol} data-testid={`pt-rename-${c.symbol}`} className="pt-muted" style={{ marginLeft: 6 }}>
                      {l.change === "rename" ? "renamed" : "redenominated"} from {l.prior_symbol}
                    </span>
                  ))}
                  <span className="pt-leg-buttons">
                    <button
                      type="button"
                      aria-pressed={selection.long === c.symbol}
                      data-testid={`pt-choose-long-${c.symbol}`}
                      className={`pt-leg-button ${selection.long === c.symbol ? legEdgeClass("long") : ""}`}
                      style={screenState && selection.long === c.symbol ? LEG_ON.long : undefined}
                      onClick={() => update((s) => ({ long: c.symbol, short: s.short === c.symbol ? null : s.short }))}
                      aria-label={`Set ${c.symbol} as the long leg`}
                    >
                      Long
                    </button>
                    <button
                      type="button"
                      aria-pressed={selection.short === c.symbol}
                      data-testid={`pt-choose-short-${c.symbol}`}
                      className={`pt-leg-button ${selection.short === c.symbol ? legEdgeClass("short") : ""}`}
                      style={screenState && selection.short === c.symbol ? LEG_ON.short : undefined}
                      onClick={() => update((s) => ({ short: c.symbol, long: s.long === c.symbol ? null : s.long }))}
                      aria-label={`Set ${c.symbol} as the short leg`}
                    >
                      Short
                    </button>
                  </span>
                </td>
                {screenState && <SparkCell symbol={c.symbol} screen={screenState} domain={domain} />}
                {rowCells(c)}
              </tr>
            );
          })}
        </tbody>
      </table>
      </div>
      {cmData && cmFootnotes(cmData).length > 0 && (
        <p data-testid="pt-cm-footnotes" className="pt-meta">{cmFootnotes(cmData).join(" · ")}</p>
      )}
      {cmData && <p data-testid="pt-cm-list-caption" className="pt-meta">{cmCaption(cmData.tf)}</p>}
    </section>
  );
}
