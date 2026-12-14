"use client";

import { useMemo, useState, type ReactNode } from "react";
import { CoinDetail } from "@/components/pair-trading/coin/CoinDetail";
import { MarketCell } from "@/components/pair-trading/coins/MarketCell";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { ValueCell } from "@/components/pair-trading/ValueCell";
import { AggregatePriceCell } from "@/components/pair-trading/conditions/AggregatePriceCell";
import { SinceAnchorCell, sinceAnchorValues } from "@/components/pair-trading/screen/SinceAnchorCell";
import { useScreen } from "@/components/pair-trading/screen/ScreenProvider";
import { btcVolLine, cmColumns, cmFootnotes } from "@/components/pair-trading/co-movement/CoMoveColumns";
import { useCoMove } from "@/components/pair-trading/co-movement/CoMoveProvider";
import { BlockFailed, BlockLoading, BlockRefused, NotLoaded, serverWords } from "@/components/pair-trading/shared/BlockState";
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

function Coverage({ data }: { data: UniverseResponse }) {
  return (
    <p data-testid="pt-coverage" className="pt-meta">
      Registry rows (before approval):{" "}
      {data.coverage_by_source
        .map((c) => `${c.label} ${c.verified} verified, ${c.unverified} unverified, ${c.absent} without a row`)
        .join(" · ")}
    </p>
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

/**
 * The coin list: every coin of the narrative eligible list with its narratives and one cell per price source.
 * Must render inside `<Suspense>` (reads the selection from the URL). The web app computes nothing.
 */
export function CoinTable({ chart }: { chart?: ReactNode } = {}) {
  const { data, error, failedAt, loading, symbols, reload } = useUniverse();
  const { selection, update } = usePairSelection(symbols);
  const [detail, setDetail] = useState<string | null>(null);
  const screenState = useScreen();
  const [sort, setSort] = useState<{ key: string; dir: "asc" | "desc" } | null>(null);
  const [showMarkets, setShowMarkets] = useState(false);
  const since = useMemo(() => sinceAnchorValues(screenState?.data ?? null), [screenState?.data]);
  const coMove = useCoMove();
  const cmData = coMove?.data ?? null;
  const cmBySymbol = useMemo(() => new Map((cmData?.rows ?? []).map((r) => [r.symbol, r])), [cmData]);
  const cols = useMemo(() => (cmData ? cmColumns(cmData, selection.long ?? selection.short) : []),
    [cmData, selection.long, selection.short]);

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

  if (!data) {
    if (error) {
      return <BlockFailed block="The coin list" error={error} at={failedAt ?? Date.now()} onRetry={reload} testId="pt-api-error" />;
    }
    return loading ? <BlockLoading block="The coin list" rows={6} testId="pt-coin-list-loading" /> : <p>No list.</p>;
  }

  const toggle = (id: string) =>
    update({ narr: filter.active.includes(id) ? filter.active.filter((n) => n !== id) : [...filter.active, id] });
  const unassignedCount = data.coins.filter((c) => c.unassigned).length;
  const names = new Map(data.narratives.map((n) => [n.id, n.name]));
  const sourceCols = data.coins[0]?.markets ?? [];
  const brushed = coMove?.brush && cmData ? new Set(brushFilter(cmData.rows, coMove.brush).map((r) => r.symbol)) : null;
  const inBrush = brushed ? shown.filter((c) => brushed.has(c.symbol)) : shown;
  const sortCol = cols.find((col) => col.key === sort?.key);
  const rows = !sort ? inBrush : sort.key === "since" ? sortByValue(inBrush, (c) => since.get(c.symbol), sort.dir)
    : sortCol ? sortByValue(inBrush, (c) => { const r = cmBySymbol.get(c.symbol); return r ? sortCol.value(r) : null; },
      sort.dir) : inBrush;
  const noValue = sortCol ? inBrush.filter((c) => { const r = cmBySymbol.get(c.symbol); return !r || sortCol.value(r) === null; }).length
    : sort?.key === "since" ? inBrush.filter((c) => typeof since.get(c.symbol) !== "number").length : 0;
  const sortBy = (key: string) =>
    setSort((s) => (s?.key === key ? (s.dir === "desc" ? { key, dir: "asc" } : null) : { key, dir: "desc" }));

  return (
    <section aria-label="Coin list" data-testid="pt-coin-list" className="pt-coin-list">
      {error && (
        <BlockFailed block="The coin list" error={error} at={failedAt ?? Date.now()} onRetry={reload}
                     shownLoadedAt={data.generated_at} testId="pt-api-error" />
      )}
      <div className="pt-narratives">
        <span className="pt-narratives__label">Narratives:</span>
        <div role="group" aria-label="Narrative filter" data-testid="pt-narr-filter" className="pt-chips">
        {data.narratives_as_of.value === null ? (
          <span data-testid="pt-narratives-unavailable">
            narratives unavailable ({VALUE_STATE_PHRASE[data.narratives_as_of.state]})
          </span>
        ) : (
          <>
            {data.narratives.map((n) => (
              <button
                key={n.id}
                type="button"
                aria-pressed={filter.active.includes(n.id)}
                data-testid={`pt-narr-${n.id}`}
                onClick={() => toggle(n.id)}
              >
                {n.name} ({n.count})
              </button>
            ))}
            <button
              type="button"
              aria-pressed={filter.active.includes(UNASSIGNED)}
              data-testid={`pt-narr-${UNASSIGNED}`}
              onClick={() => toggle(UNASSIGNED)}
            >
              Unassigned ({unassignedCount})
            </button>
            {unavailableSince(data.narratives_as_of) ? (
              <span data-testid="pt-narratives-since" className="pt-muted">
                ({unavailableSince(data.narratives_as_of)})
              </span>
            ) : null}
          </>
        )}
        </div>
        <button type="button" onClick={reload}>
          Reload list
        </button>
      </div>
      {filter.notes.map((n) => (
        <p key={n} role="note" data-testid="pt-narr-note" className="pt-meta">
          {n}
        </p>
      ))}
      {chart}
      <p data-testid="pt-shown-counts" className="pt-meta">
        Showing <span data-testid="pt-shown">{shown.length}</span>, hidden{" "}
        <span data-testid="pt-hidden">{data.count - shown.length}</span>, total{" "}
        <span data-testid="pt-total">{data.count}</span>
      </p>
      <Coverage data={data} />
      {detail && <CoinDetail symbol={detail} onClose={() => setDetail(null)} />}
      {screenState && (
        <p data-testid="pt-list-order" className="pt-meta">
          {sort ? `sorted by ${sort.key === "since" ? "Since anchor" : sortCol?.header ?? sort.key} (${sort.dir === "asc" ? "low to high" : "high to low"}); ${noValue} rows without a value last` : "universe order"} · click a header to sort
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
      {brushed && (
        <p data-testid="pt-brush-note" className="pt-meta">
          Showing the {inBrush.length} coins inside the brushed rectangle.{" "}
          <button type="button" data-testid="pt-brush-clear" onClick={() => coMove?.setBrush(null)}>Clear</button>
        </p>
      )}
      {screenState && (
        <button type="button" data-testid="pt-toggle-markets" aria-pressed={showMarkets}
          onClick={() => setShowMarkets((v) => !v)} style={{ marginBottom: 6 }}>
          {showMarkets ? "Show fewer columns" : "Show more columns"}
        </button>
      )}
      <div className={screenState ? "pt-table-scroll" : undefined} data-testid="pt-coin-table-scroll">
      <table data-testid="pt-coin-table" className="pt-table" data-markets={screenState && !showMarkets ? "hidden" : undefined}>
        <thead>
          <tr>
            <th>Symbol</th>
            <th className="pt-src">Name</th>
            <th className="pt-src">Market-value position</th>
            <th>Narratives</th>
            {screenState && (
              <th aria-sort={sort?.key === "since" ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}>
                <button type="button" data-testid="pt-sort-since" className="pt-sort" onClick={() => sortBy("since")}>
                  Since anchor
                </button>
              </th>
            )}
            {sourceCols.map((m) => (
              <th key={m.source_id} className="pt-src">{m.label}</th>
            ))}
            {cols.map((col) => (
              <th key={col.key} aria-sort={sort?.key === col.key ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}>
                {col.key === "series" ? col.header : (
                  <button type="button" data-testid={`pt-sort-${col.key}`} className="pt-sort" onClick={() => sortBy(col.key)}>
                    {col.header}
                  </button>
                )}
              </th>
            ))}
            <th className="pt-src">Price source</th>
            <th>Legs</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => (
            <tr key={c.symbol} data-testid={`pt-coin-row-${c.symbol}`} data-pt-symbol={c.symbol}>
              <td className={legEdgeClass(selection.long === c.symbol ? "long" : selection.short === c.symbol ? "short" : null)
                || undefined}>
                <button type="button" onClick={() => setDetail(c.symbol)} data-testid={`pt-detail-${c.symbol}`}
                  className="pt-symbol"
                  title={c.name.value ?? undefined}>
                  {c.symbol}
                </button>
                {c.lineage.map((l) => (
                  <span key={l.prior_symbol} data-testid={`pt-rename-${c.symbol}`} className="pt-muted" style={{ marginLeft: 6 }}>
                    {l.change === "rename" ? "renamed" : "redenominated"} from {l.prior_symbol}
                  </span>
                ))}
              </td>
              <td className="pt-src">
                <ValueCell value={c.name} />
              </td>
              <td className="pt-src">{c.market_cap_rank}</td>
              <td>
                {data.narratives_as_of.value === null
                  ? "narratives unavailable"
                  : c.unassigned
                    ? "Unassigned"
                    : c.narratives.map((id) => names.get(id) ?? id).join(", ")}
              </td>
              {screenState && <SinceAnchorCell symbol={c.symbol} screen={screenState} />}
              {c.markets.map((m) => (
                <MarketCell key={m.source_id} symbol={c.symbol} cell={m} />
              ))}
              {(() => {
                const r = cmBySymbol.get(c.symbol);
                const cell = (col: (typeof cols)[number]) => (
                  <td key={col.key} data-testid={`pt-cm-${col.key}-${c.symbol}`}>
                    {r ? col.cell(r) : coMove?.error ? <NotLoaded /> : "loading"}
                  </td>
                );
                // A coin whose own state draws nothing reads it once across the value columns (owner mockup); the
                // Series and "Co-movement with <LEG>" columns always keep their own cells.
                if (!r || !NO_SERIES.has(r.state)) return cols.map(cell);
                const valueCols = cols.filter((col) => col.key !== "series" && col.key !== "leg");
                return [
                  <td key="none" colSpan={valueCols.length} data-testid={`pt-cm-none-${c.symbol}`} data-state={r.state}
                    className="pt-muted">
                    {VALUE_STATE_PHRASE[r.state]} · counted in the unavailable coins
                  </td>,
                  ...cols.filter((col) => col.key === "series" || col.key === "leg").map(cell),
                ];
              })()}
              <td className="pt-src">
                <ValueCell value={c.price_source} testId={`pt-price-source-${c.symbol}`} />
                <AggregatePriceCell symbol={c.symbol} />
              </td>
              <td>
                <button
                  type="button"
                  aria-pressed={selection.long === c.symbol}
                  data-testid={`pt-choose-long-${c.symbol}`}
                  className={`pt-leg-button ${selection.long === c.symbol ? legEdgeClass("long") : ""}`}
                  style={screenState && selection.long === c.symbol ? LEG_ON.long : undefined}
                  onClick={() => update({ long: c.symbol, short: selection.short === c.symbol ? null : selection.short })}
                >
                  {screenState ? <span aria-label="Choose as long leg">L</span> : "Choose as long leg"}
                </button>
                <button
                  type="button"
                  aria-pressed={selection.short === c.symbol}
                  data-testid={`pt-choose-short-${c.symbol}`}
                  className={`pt-leg-button ${selection.short === c.symbol ? legEdgeClass("short") : ""}`}
                  style={screenState && selection.short === c.symbol ? LEG_ON.short : undefined}
                  onClick={() => update({ short: c.symbol, long: selection.long === c.symbol ? null : selection.long })}
                >
                  {screenState ? <span aria-label="Choose as short leg">S</span> : "Choose as short leg"}
                </button>
              </td>
            </tr>
          ))}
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
