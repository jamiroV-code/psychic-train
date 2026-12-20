"use client";

// The Pairs tab of /pair-trading (UI spec 7.2; PT-UI-3; UI-21 to UI-24): the pair scan, described only. The set is the
// chosen legs plus the coins of `pt_set` (at most 30 coins, 435 pairs); every unordered pair once, long first as the
// set lists them, with a ⇄ link that opens it the other way round. Python computes every figure and orders the rows
// (server pages of 100, nulls last with their codes); this file places them. No rank numbers and no "top" wording.
// "Add to journal" waits for PT-UI-5 (no placeholder).
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { useUniverseOptional } from "@/components/pair-trading/coins/UniverseProvider";
import { Group, SegButton } from "@/components/pair-trading/screen/Segmented";
import { BlockFailed, BlockLoading, serverWords, toError } from "@/components/pair-trading/shared/BlockState";
import { RangeTrack } from "@/components/pair-trading/shared/RangeTrack";
import { Sparkline } from "@/components/pair-trading/shared/Sparkline";
import { fetchPairScan } from "@/lib/api/pair-trading/pairs";
import { linkState, pairHref, type LinkState } from "@/lib/pair-trading/links";
import { extent } from "@/lib/pair-trading/screen-columns";
import { MAX_PANELS, StudySmallMultiples } from "@/components/pair-trading/timeline/StudySmallMultiples";
import { SCAN_STUDY_DEFAULT } from "@/lib/api/pair-trading/timeline";
import { studyAllowed, useJournal } from "@/components/pair-trading/shared/JournalTray";
import { usePairSelection, type Selection } from "@/lib/pair-trading/selection";
import { MAX_SET, parseViewParams, writeViewParams } from "@/lib/pair-trading/view-params";
import {
  trackDist, type PairScanQuery, type PairScanResponse, type PairScanRow, type ScanCorr, type ScanHedge, type ScanSort,
  type ScanTf, type ScanValue, type ScanZFit,
} from "@/lib/types/pair-trading/pairs";

/** The scan's coins: the legs first (long, short), then `pt_set` in its order, each once, at most 30 (435 pairs). */
export const SCAN_MAX = 30;
export function scanSet(selection: Pick<Selection, "long" | "short">, set: readonly string[]): string[] {
  return [...new Set([selection.long, selection.short, ...set].filter((s): s is string => Boolean(s)))].slice(0, SCAN_MAX);
}

const r2 = (v: number) => v.toFixed(2);
const signed = (v: number, d = 2) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(d)}`;
const pct = (v: number) => `${signed(v * 100, 1)} %`;

interface Column {
  key: ScanSort;
  label: string;
  title: string;
}

export const SCAN_COLUMNS: readonly Column[] = [
  { key: "pair", label: "Pair", title: "Long / short as the set lists them" },
  { key: "corr_20d", label: "r 20 d", title: "Correlation of the legs' bar returns over 20 days, with its 95 % range" },
  { key: "corr_60d", label: "r 60 d", title: "Correlation of the legs' bar returns over 60 days" },
  { key: "corr_90d", label: "r 90 d", title: "Correlation of the legs' bar returns over 90 days" },
  { key: "corr_change_20d_vs_90d", label: "r 20 d − 90 d", title: "r over 20 days minus r over 90 days" },
  { key: "spread_vol_per_day", label: "Spread vol / day", title: "Standard deviation of the log-spread returns per day, 30 days" },
  { key: "spread_standardized", label: "Spread z", title: "Latest z of the log spread over the window" },
  { key: "share_below", label: "Share below (daily)", title: "Share of the pair's own daily z values in the past 365 days below the latest daily z" },
  { key: "hedge_ratio", label: "β", title: "Hedge ratio: β of ln long on ln short over the window" },
  { key: "ratio_change_since_anchor", label: "Ratio since anchor", title: "Change of the long/short price ratio since the anchor" },
  { key: "coverage", label: "Coverage", title: "Bars used of expected over 90 days (80 % rule)" },
];

function Missing({ code, codes }: { code: string | null; codes: Record<string, string> }) {
  return <span className="pt-muted" data-code={code ?? undefined}>{code ? codes[code] ?? code : "not computed"}</span>;
}

function CorrCell({ c, codes, testId }: { c: ScanCorr; codes: Record<string, string>; testId: string }) {
  if (c.r === null) return <td data-testid={testId}><Missing code={c.code} codes={codes} /></td>;
  const range = c.low !== null && c.high !== null ? `95 % range ${r2(c.low)} to ${r2(c.high)}; ` : "";
  return (
    <td className="pt-num" data-testid={testId} title={`${range}${c.bars_used} of ${c.bars_expected} returns`}>
      {r2(c.r)}
    </td>
  );
}

function ValueTd({ v, codes, fmt, testId }: { v: ScanValue; codes: Record<string, string>; fmt: (x: number) => string; testId: string }) {
  return v.value === null
    ? <td data-testid={testId}><Missing code={v.code} codes={codes} /></td>
    : <td className="pt-num" data-testid={testId}>{fmt(v.value)}</td>;
}

/** "62 % of this pair's z values in the past 365 days were lower" with the count beside it (UI spec 8.2). */
export function shareSentence(row: PairScanRow): string | null {
  const s = row.share_below;
  if (s.value === null) return null;
  return `${Math.round(s.value * 100)} % of this pair's z values in the past ${s.days} days were lower (of ${s.days_with_z} daily bars)`;
}

function ScanRow({ row, data, spark, state }: {
  row: PairScanRow; data: PairScanResponse; spark: [number, number] | null; state: LinkState;
}) {
  const id = `${row.long}-${row.short}`;
  const codes = data.codes;
  const share = row.share_below;
  return (
    <tr data-testid={`pt-scan-row-${id}`}>
      <th scope="row" className="pt-pin pt-pin--coin">
        <span className="pt-scan-pair">{row.long} / {row.short}</span>{" "}
        <Link href={pairHref("pair", state, row.short, row.long)} className="pt-scan-swap" data-testid={`pt-scan-swap-${id}`}
              aria-label={`Open ${row.short} long, ${row.long} short`}>⇄</Link>
        <span className="pt-scan-links">
          <Link href={pairHref("pair", state, row.long, row.short)} data-testid={`pt-scan-open-${id}`}>Open pair</Link>
          {" · "}
          <Link href={pairHref("timeline", state, row.long, row.short)} data-testid={`pt-scan-timeline-${id}`}>Open in timetable</Link>
        </span>
      </th>
      <CorrCell c={row.corr_20d} codes={codes} testId={`pt-scan-${id}-corr_20d`} />
      <CorrCell c={row.corr_60d} codes={codes} testId={`pt-scan-${id}-corr_60d`} />
      <CorrCell c={row.corr_90d} codes={codes} testId={`pt-scan-${id}-corr_90d`} />
      <ValueTd v={row.corr_change_20d_vs_90d} codes={codes} fmt={(x) => signed(x)} testId={`pt-scan-${id}-corr_change`} />
      <ValueTd v={row.spread_vol_per_day} codes={codes} fmt={(x) => `${(x * 100).toFixed(2)} %`} testId={`pt-scan-${id}-spread_vol`} />
      <ValueTd v={row.spread_standardized} codes={codes} fmt={(x) => signed(x)} testId={`pt-scan-${id}-z`} />
      <td data-testid={`pt-scan-${id}-share`}>
        <RangeTrack dist={trackDist(share.dist)} value={share.z_latest} format={(x) => signed(x)}
                    missing={share.code ? codes[share.code] ?? share.code : "not computed"}
                    label={`Daily z of ${row.long}/${row.short}`} shareBelow={shareSentence(row)}
                    testId={`pt-scan-${id}-track`} />
        {share.value === null && share.dist.n > 0 && <Missing code={share.code} codes={codes} />}
      </td>
      <ValueTd v={row.hedge_ratio} codes={codes} fmt={r2} testId={`pt-scan-${id}-beta`} />
      <td data-testid={`pt-scan-${id}-ratio`} className="pt-num">
        {row.ratio_change_since_anchor.value === null
          ? <Missing code={row.ratio_change_since_anchor.code} codes={codes} />
          : pct(row.ratio_change_since_anchor.value)}
        {spark && row.ratio_spark.length > 1 && (
          <Sparkline values={row.ratio_spark} domain={spark} width={88} height={22}
                     label={`${row.long}/${row.short} ratio since the anchor`} testId={`pt-scan-${id}-spark`} />
        )}
      </td>
      <td data-testid={`pt-scan-${id}-coverage`} className="pt-num">
        {row.coverage.bars_used} of {row.coverage.bars_expected}
      </td>
    </tr>
  );
}

/** The set editor: the legs (from the selection bar) and the coins of `pt_set`, added by symbol or from the Screen's
 *  narrative filter, removed one by one. Writes `pt_set` and keeps every other key. */
function SetEditor({ set, legs, onSet, symbols, narrCoins }: {
  set: string[]; legs: string[]; onSet: (next: string[]) => void; symbols: readonly string[]; narrCoins: string[];
}) {
  const [text, setText] = useState("");
  const add = (e: FormEvent) => {
    e.preventDefault();
    const s = text.trim().toUpperCase();
    if (s && symbols.includes(s) && !set.includes(s) && !legs.includes(s)) onSet([...set, s].slice(0, MAX_SET));
    setText("");
  };
  return (
    <div className="pt-scan-set" data-testid="pt-scan-set">
      <span className="pt-control__label">Set</span>
      {legs.map((s) => <span key={s} className="pt-chip pt-chip--leg" data-testid={`pt-scan-leg-${s}`}>{s} (leg)</span>)}
      {set.filter((s) => !legs.includes(s)).map((s) => (
        <button key={s} type="button" className="pt-chip" data-testid={`pt-scan-set-${s}`} aria-label={`Remove ${s} from the set`}
                onClick={() => onSet(set.filter((x) => x !== s))}>
          {s} ×
        </button>
      ))}
      <form onSubmit={add} className="pt-scan-add">
        <label>
          <span className="visually-hidden">Add a coin to the set</span>
          <input type="text" list="pt-scan-symbols" value={text} onChange={(e) => setText(e.target.value)}
                 placeholder="Add a coin" data-testid="pt-scan-add-input" size={10} />
        </label>
        <datalist id="pt-scan-symbols">{symbols.map((s) => <option key={s} value={s} />)}</datalist>
        <button type="submit" data-testid="pt-scan-add">Add</button>
      </form>
      {narrCoins.length > 0 && (
        <button type="button" data-testid="pt-scan-from-screen" onClick={() => onSet(narrCoins.slice(0, MAX_SET))}>
          Use the Screen&apos;s coins ({Math.min(narrCoins.length, MAX_SET)})
        </button>
      )}
    </div>
  );
}

export interface PairsTabProps {
  fetchData?: (q: PairScanQuery, signal?: AbortSignal) => Promise<PairScanResponse>;
}

export function PairsTab({ fetchData = fetchPairScan }: PairsTabProps) {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const universe = useUniverseOptional();
  const symbols = useMemo(() => universe?.data?.coins.map((c) => c.symbol) ?? [], [universe?.data]);
  const { selection } = usePairSelection(universe?.symbols);
  const view = parseViewParams(params);
  const legs = [selection.long, selection.short].filter((s): s is string => Boolean(s));
  const set = scanSet(selection, view.set);
  const setKey = set.join(",");
  const narrCoins = useMemo(() => (universe?.data?.coins ?? [])
    .filter((c) => !selection.narr.length || c.narratives.some((n) => selection.narr.includes(n)))
    .map((c) => c.symbol), [universe?.data, selection.narr]);
  const [tf, setTf] = useState<ScanTf>("1d");
  const [zL, setZL] = useState(60);
  const [hedge, setHedge] = useState<ScanHedge>("unit");
  const [zFit, setZFit] = useState<ScanZFit>("same");
  const [sort, setSort] = useState<ScanSort>("pair");
  const [dir, setDir] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<PairScanResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const [multiples, setMultiples] = useState(false);              // UI 8.3: one study call per pair, only when opened
  const journal = useJournal();                                   // UI 8.4: the pre-register switch gates them too
  const [skipPrereg, setSkipPrereg] = useState(false);

  const writeSet = (next: string[]) => {
    const q = new URLSearchParams(params.toString());
    const { notes: _notes, ...v } = parseViewParams(q);
    const qs = writeViewParams(q, { ...v, set: next }).toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    setPage(1);
  };

  useEffect(() => {
    if (set.length < 2) return;
    const ctl = new AbortController();
    fetchData({ set, tf, zL, hedge, zFit, anchor: selection.anchor, sort, dir, page, asof: view.asof }, ctl.signal)
      .then((d) => {
        setData(d);
        setFailure(null);
      })
      .catch((err: unknown) => {
        if (!ctl.signal.aborted) setFailure({ error: toError(err), at: new Date().toISOString() });
      });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key string carries the set
  }, [fetchData, setKey, tf, zL, hedge, zFit, selection.anchor, sort, dir, page, view.asof, attempt]);

  const onSort = (key: ScanSort) => {
    if (key === sort) setDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSort(key);
      setDir(key === "pair" ? "asc" : "desc");
    }
    setPage(1);
  };
  const state = linkState(params);
  const spark = data ? extent(data.rows.flatMap((r) => r.ratio_spark)) : null;

  return (
    <section aria-label="Pairs" className="pt-pairs" data-testid="pt-pairs">
      <p className="pt-meta">Every pair of the set once, described only: past data, not a forecast, in the order you sort by.</p>
      <SetEditor set={view.set} legs={legs} onSet={writeSet} symbols={symbols} narrCoins={narrCoins} />
      <div className="pt-controls" data-testid="pt-scan-controls">
        <Group label="Bars">
          {(["1d", "4h"] as const).map((t) => (
            <SegButton key={t} on={tf === t} testId={`pt-scan-tf-${t}`} onClick={() => { setTf(t); setPage(1); }}>{t}</SegButton>
          ))}
        </Group>
        <Group label="z window">
          {[20, 60, 90].map((n) => (
            <SegButton key={n} on={zL === n} testId={`pt-scan-zl-${n}`} onClick={() => { setZL(n); setPage(1); }}>{n} d</SegButton>
          ))}
        </Group>
        <Group label="Hedge">
          {(["unit", "ols"] as const).map((h) => (
            <SegButton key={h} on={hedge === h} testId={`pt-scan-hedge-${h}`} onClick={() => { setHedge(h); setPage(1); }}>
              {h === "unit" ? "β = 1" : "OLS β"}
            </SegButton>
          ))}
        </Group>
        <Group label="Fit">
          {(["same", "prior"] as const).map((f) => (
            <SegButton key={f} on={zFit === f} testId={`pt-scan-fit-${f}`} onClick={() => { setZFit(f); setPage(1); }}>
              {f === "same" ? "same window" : "prior window"}
            </SegButton>
          ))}
        </Group>
      </div>
      {set.length < 2 ? (
        <p className="pt-meta" data-testid="pt-scan-empty">Choose both legs or add at least two coins to the set to scan their pairs.</p>
      ) : (
        <>
          {failure && (
            <BlockFailed block="The pair scan" error={failure.error} at={failure.at} onRetry={retry}
                         shownLoadedAt={data?.generated_at ?? null} testId="pt-scan-error" />
          )}
          {failure && serverWords(failure.error) && <p className="pt-meta">{serverWords(failure.error)}</p>}
          {!data && !failure && <BlockLoading block="The pair scan" testId="pt-scan-loading" />}
          {data && (
            <>
              <p className="pt-meta" data-testid="pt-scan-meta">
                {data.total} pair{data.total === 1 ? "" : "s"} of {data.symbols.length} coin{data.symbols.length === 1 ? "" : "s"} · {data.tf} bars to {data.newest_close.slice(0, 16).replace("T", " ")} UTC
                {" "}· daily z to {data.newest_daily_close.slice(0, 10)} · anchor {data.anchor_resolved.instant.slice(0, 16).replace("T", " ")} UTC
                {data.unknown.length > 0 && ` · not in the coin list: ${data.unknown.join(", ")}`}
              </p>
              <div className="pt-table-scroll">
                <table className="pt-table pt-scan-table" data-testid="pt-scan-table">
                  <caption className="visually-hidden">Pair scan, page {data.page} of {data.pages}</caption>
                  <thead>
                    <tr>
                      {SCAN_COLUMNS.map((c) => (
                        <th key={c.key} scope="col" title={c.title}
                            aria-sort={sort === c.key ? (dir === "asc" ? "ascending" : "descending") : undefined}>
                          <button type="button" className="pt-sort" data-testid={`pt-scan-sort-${c.key}`} onClick={() => onSort(c.key)}>
                            {c.label}
                          </button>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.rows.map((r) => <ScanRow key={`${r.long}-${r.short}`} row={r} data={data} spark={spark} state={state} />)}
                  </tbody>
                </table>
              </div>
              <details className="pt-tl-multiples-wrap" data-testid="pt-scan-multiples"
                       onToggle={(e) => setMultiples((e.target as HTMLDetailsElement).open)}>
                <summary>
                  {Math.min(MAX_PANELS, data.rows.length) === 1
                    ? "Event-aligned view for the first pair"
                    : `Event-aligned view for the first ${Math.min(MAX_PANELS, data.rows.length)} pairs`}
                </summary>
                {multiples && !studyAllowed(journal, skipPrereg) && (
                  <p className="pt-meta" data-testid="pt-scan-multiples-prereg">
                    Pre-registration is on: write the open journal entry's question first.{" "}
                    <button type="button" onClick={() => setSkipPrereg(true)}>View without pre-registering</button>
                  </p>
                )}
                {multiples && studyAllowed(journal, skipPrereg) && (
                  <StudySmallMultiples pairs={data.rows.slice(0, MAX_PANELS)} query={{ asof: view.asof }} options={SCAN_STUDY_DEFAULT} />
                )}
              </details>
              {data.pages > 1 && (
                <nav aria-label="Scan pages" className="pt-pager" data-testid="pt-scan-pager">
                  <button type="button" disabled={data.page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
                  <span className="pt-meta">Page {data.page} of {data.pages}</span>
                  <button type="button" disabled={data.page >= data.pages} onClick={() => setPage((p) => p + 1)}>Next</button>
                </nav>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
