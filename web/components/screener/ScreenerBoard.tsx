"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useOptionalChartMarkers } from "@/components/chart/ChartMarkersProvider";
import { TimeMarkerArmedBar } from "@/components/chart/TimeMarkerArmedBar";
import { CoinGroup, type GroupOption } from "@/components/screener/CoinGroup";
import { DrillDownView } from "@/components/screener/DrillDownView";
import { useLiveData } from "@/components/screener/LiveProvider";
import { RegroupDialog } from "@/components/screener/RegroupDialog";
import { SpaghettiChart } from "@/components/screener/SpaghettiChart";
import { useVariant } from "@/components/screener/VariantProvider";
import type { ChartRange } from "@/lib/island-loader";
import { enclosingChartRange, initialDailyRange } from "@/lib/chart-initial-range";
import { fetchLayout as fetchLayoutDefault, saveLayout as saveLayoutDefault } from "@/lib/api/layout";
import { fetchChartView, fetchScreenerBoard, fetchSpaghetti as fetchSpaghettiDefault } from "@/lib/api/screener";
import { addCoin as addCoinDefault, removalMessage, removeCoin as removeCoinDefault } from "@/lib/api/watchlist";
import {
  addGroup,
  arrange,
  deleteGroup,
  findCoin,
  moveCoin,
  moveCoinToGroup,
  moveGroup,
  renameGroup,
  toggleLine,
  sortGroup,
  type SortKey,
} from "@/lib/layout-state";
import { shareStructure, VOLATILE } from "@/lib/same-data";
import type { Layout, LayoutUpdate } from "@/lib/types/layout";
import { useBoardLayout } from "@/lib/use-board-layout";
import {
  type ChartView,
  type ScreenerBoardResponse,
  type SpaghettiResponse,
  type Timeframe,
} from "@/lib/types/screener";

export interface ScreenerBoardProps {
  // Injectable for tests (avoids requiring a real fetch/network layer);
  // defaults to the real API client in the app.
  fetchBoard?: (timeframe?: Timeframe) => Promise<ScreenerBoardResponse>;
  fetchChart?: (symbol: string, timeframe: Timeframe) => Promise<ChartView>;
  // T37 / S6: the spaghetti chart below the grid follows the board timeframe.
  fetchSpaghetti?: (timeframe: Timeframe) => Promise<SpaghettiResponse>;
  // T41 / S5b: the saved layout and the watchlist edits.
  fetchLayout?: () => Promise<Layout>;
  saveLayout?: (update: LayoutUpdate) => Promise<Layout>;
  addCoin?: (symbol: string, groupId?: string) => Promise<unknown>;
  removeCoin?: (symbol: string) => Promise<unknown>;
  initialTimeframe?: Timeframe;
}

// T41 / S5b: while a just-added coin has no chart yet, the board is fetched
// again this long after the add (at most twice), then left to the live ticks.
const ADD_RETRY_MS = [4_000, 12_000];

function chartMissing(data: ScreenerBoardResponse, symbol: string): boolean {
  const coin = data.coins.find((c) => c.symbol === symbol);
  return !coin || !coin.chart.available;
}

function errorText(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}

export function ScreenerBoard({
  fetchBoard = fetchScreenerBoard,
  fetchChart = fetchChartView,
  fetchSpaghetti = fetchSpaghettiDefault,
  fetchLayout = fetchLayoutDefault,
  saveLayout = saveLayoutDefault,
  addCoin = addCoinDefault,
  removeCoin = removeCoinDefault,
  initialTimeframe,
}: ScreenerBoardProps) {
  // T47 / S9C: timeframes and text follow the variant (crypto without a provider).
  const variant = useVariant();
  const markers = useOptionalChartMarkers();
  const guideStore = markers?.guideStore ?? null;
  const [guideArmed, setGuideArmed] = useState(false);

  useEffect(() => {
    if (!guideStore) {
      setGuideArmed(false);
      return;
    }
    setGuideArmed(guideStore.getState().armed);
    return guideStore.subscribe((next) => {
      setGuideArmed((prev) => (prev === next.armed ? prev : next.armed));
    });
  }, [guideStore]);

  // Amendment 2 (AC-16): ONE global timeframe control lifted here, passed
  // down to every CoinPanel/MiniChart — not an independent per-panel toggle.
  const [timeframe, setTimeframe] = useState<Timeframe>(initialTimeframe ?? variant.initialTimeframe);
  const unresolvedEntry = useRef(variant.id === "equities" && initialTimeframe === undefined);
  const requestId = useRef(0);
  const [regroup, setRegroup] = useState(false);
  const [initialRange, setInitialRange] = useState<ChartRange | null>(null);
  const entryClock = useRef<string | null>(null);
  const explicitRange = useRef(false);
  const [resetSignal, setResetSignal] = useState(0);
  const [zoomedUnlinked, setZoomedUnlinked] = useState<ReadonlySet<string>>(() => new Set());

  const selectTimeframe = useCallback((tf: Timeframe) => {
    ++requestId.current;
    unresolvedEntry.current = false;
    resolvedEntryEffect.current = null;
    entryClock.current = null;
    explicitRange.current = false;
    guideStore?.setArmed(false);
    setInitialRange(null);
    setSharedRange(null);
    setZoomedUnlinked((prev) => (prev.size === 0 ? prev : new Set()));
    setError(null);
    setBoard(null);
    setBoardSettled(false);
    setTimeframe(tf);
  }, [guideStore]);

  const handleLocalZoomChange = useCallback((symbol: string, zoomed: boolean) => {
    setZoomedUnlinked((prev) => {
      const has = prev.has(symbol);
      if (has === zoomed) return prev;
      const next = new Set(prev);
      if (zoomed) next.add(symbol);
      else next.delete(symbol);
      return next;
    });
  }, []);

  const [board, setBoard] = useState<ScreenerBoardResponse | null>(null);
  const [boardSettled, setBoardSettled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [drillDownSymbol, setDrillDownSymbol] = useState<string | null>(null);
  // One absolute domain for every mini chart; null explicitly selects full history.
  const [sharedRange, setSharedRange] = useState<ChartRange | null>(null);
  const changeSharedRange = useCallback((range: ChartRange | null) => {
    explicitRange.current = true;
    setSharedRange(range);
  }, []);

  // T43 / S11b + RFC-004: every live check (`tick`) and completion (`dataVersion`)
  // refetches the CURRENT timeframe with structural sharing.
  const { tick, dataVersion } = useLiveData();
  // Resolving an omitted equity interval adopts the response; it is not a
  // second request. A new poll/client or deliberate selection still fetches.
  const resolvedEntryEffect = useRef<{ timeframe: Timeframe; tick: typeof tick; dataVersion: typeof dataVersion; fetcher: typeof fetchBoard } | null>(null);

  useEffect(() => {
    const resolution = resolvedEntryEffect.current;
    resolvedEntryEffect.current = null;
    if (resolution?.timeframe === timeframe && resolution.tick === tick && resolution.dataVersion === dataVersion && resolution.fetcher === fetchBoard) return;
    const id = ++requestId.current;
    const unresolved = unresolvedEntry.current;
    fetchBoard(unresolved ? undefined : timeframe)
      .then((data) => {
        if (id !== requestId.current) return;
        if (unresolved) {
          unresolvedEntry.current = false;
          if (data.timeframe !== timeframe) resolvedEntryEffect.current = { timeframe: data.timeframe, tick, dataVersion, fetcher: fetchBoard };
          setTimeframe(data.timeframe);
        } else if (data.timeframe !== timeframe) {
          throw new Error("Server returned a different board interval");
        }
        if (!entryClock.current && data.server_time && Number.isFinite(Date.parse(data.server_time))) {
          entryClock.current = data.server_time;
          if (data.timeframe === "1d") {
            const range = initialDailyRange(data.server_time);
            setInitialRange(range);
            if (!explicitRange.current) setSharedRange(range);
          }
        }
        setBoard((prev) => shareStructure(prev, data, VOLATILE));
        setError(null);
        setBoardSettled(true);
      })
      .catch((err: unknown) => {
        if (id !== requestId.current) return;
        setError(errorText(err));
        setBoardSettled(true);
      });
    return () => { if (id === requestId.current) ++requestId.current; };
  }, [timeframe, fetchBoard, tick, dataVersion]);

  // T41 / S5b: the layout (groups, order, hidden lines). Order is derived
  // here from the board's coins and the layout, never stored, so a tick
  // that keeps the same coins keeps every object below.
  const { layout, status, notice, saveError, announcement, announce, commit, reload, retry } = useBoardLayout(
    fetchLayout,
    saveLayout,
  );
  const editable = status === "ready";
  const [reloadToken, setReloadToken] = useState(0);
  const [actionError, setActionError] = useState("");

  const visibleBoard = board?.timeframe === timeframe && !unresolvedEntry.current ? board : null;
  const computedExtent = useMemo(() => {
    let from = Infinity;
    let to = -Infinity;
    for (const coin of visibleBoard?.coins ?? []) {
      for (const points of [coin.chart.price, coin.chart.rsi]) {
        for (const point of points) {
          const t = Date.parse(point.timestamp);
          if (Number.isFinite(t)) { from = Math.min(from, t); to = Math.max(to, t); }
        }
      }
    }
    return Number.isFinite(from) ? { from, to } : null;
  }, [visibleBoard]);
  const extentRef = useRef(computedExtent);
  if (!(computedExtent === extentRef.current || (computedExtent && extentRef.current && computedExtent.from === extentRef.current.from && computedExtent.to === extentRef.current.to))) extentRef.current = computedExtent;
  const sharedDataExtent = extentRef.current;
  const computedNavigation = useMemo(() => enclosingChartRange(initialRange, sharedDataExtent), [initialRange, sharedDataExtent]);
  const navigationRef = useRef(computedNavigation);
  if (!(computedNavigation === navigationRef.current || (computedNavigation && navigationRef.current && computedNavigation.from === navigationRef.current.from && computedNavigation.to === navigationRef.current.to))) navigationRef.current = computedNavigation;
  const navigationExtent = navigationRef.current;
  const knownCapabilities = board?.available_timeframes;
  const hasUnknownCapabilities = board?.coins.some((coin) => coin.chart.source_info?.supported_timeframes == null);
  const boardTimeframes = variant.timeframes.filter((tf) =>
    !knownCapabilities?.length || hasUnknownCapabilities || knownCapabilities.includes(tf) || tf === timeframe);
  const symbolsKey = visibleBoard ? visibleBoard.coins.map((c) => c.symbol).join(",") : "";
  const layoutGroups = layout?.groups;
  const groups = useMemo(
    () => arrange(layoutGroups ?? [], symbolsKey ? symbolsKey.split(",") : []),
    [layoutGroups, symbolsKey],
  );
  const optionsKey = JSON.stringify(groups.map((g) => [g.id, g.name]));
  const groupOptions = useMemo<GroupOption[]>(
    () => (JSON.parse(optionsKey) as [string, string][]).map(([id, name]) => ({ id, name })),
    [optionsKey],
  );
  const panels = useMemo(() => new Map((visibleBoard?.coins ?? []).map((c) => [c.symbol, c])), [visibleBoard]);
  const hiddenLines = editable ? layout?.hidden_lines : undefined;

  // Callbacks below read the latest values from refs, so they stay stable
  // and the memo panels are not re-rendered by a new function.
  const latest = useRef({ groups, panels, hidden: layout?.hidden_lines ?? [], timeframe, tick, dataVersion, fetchBoard, addCoin, removeCoin, regroup });
  latest.current = { groups, panels, hidden: layout?.hidden_lines ?? [], timeframe, tick, dataVersion, fetchBoard, addCoin, removeCoin, regroup };
  const addBoardCoin = useCallback((symbol: string, groupId?: string) => {
    ++requestId.current;
    return latest.current.addCoin(symbol, groupId);
  }, []);
  const alive = useRef(true);
  const retryTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  // The data-testid to focus after the next render (a moved control, a heading).
  const focusNext = useRef<string | null>(null);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      if (retryTimer.current !== null) clearTimeout(retryTimer.current);
      retryTimer.current = null;
    };
  }, []);

  useEffect(() => {
    const target = focusNext.current;
    if (!target) return;
    focusNext.current = null;
    const escaped = typeof CSS !== "undefined" && typeof CSS.escape === "function"
      ? CSS.escape(target)
      : target.replace(/["\\]/g, "\\$&");
    document.querySelector<HTMLElement>(`[data-testid="${escaped}"]`)?.focus({ preventScroll: true });
  });

  const refreshBoard = useCallback(async (): Promise<ScreenerBoardResponse | null> => {
    const { timeframe: tf, fetchBoard: fetcher } = latest.current;
    const id = ++requestId.current;
    try {
      const unresolved = unresolvedEntry.current;
      const data = await fetcher(unresolved ? undefined : tf);
      if (!alive.current || id !== requestId.current || latest.current.timeframe !== tf) return null;
      if (unresolved) {
        unresolvedEntry.current = false;
        if (data.timeframe !== tf) resolvedEntryEffect.current = { timeframe: data.timeframe, tick: latest.current.tick, dataVersion: latest.current.dataVersion, fetcher };
        setTimeframe(data.timeframe);
      } else if (data.timeframe !== tf) throw new Error("Server returned a different board interval");
      if (!entryClock.current && data.server_time && Number.isFinite(Date.parse(data.server_time))) {
        entryClock.current = data.server_time;
        if (data.timeframe === "1d") {
          const range = initialDailyRange(data.server_time);
          setInitialRange(range);
          if (!explicitRange.current) setSharedRange(range);
        }
      }
      setBoard((prev) => shareStructure(prev, data, VOLATILE));
      setError(null);
      setBoardSettled(true);
      return data;
    } catch (err) {
      if (alive.current && id === requestId.current && latest.current.timeframe === tf) setError(errorText(err));
      return null;
    }
  }, []);

  const retryUntilCharted = useCallback(
    (symbol: string) => {
      if (retryTimer.current !== null) clearTimeout(retryTimer.current);
      const step = (i: number) => {
        if (i >= ADD_RETRY_MS.length) return;
        const wait = ADD_RETRY_MS[i] - (i > 0 ? ADD_RETRY_MS[i - 1] : 0);
        retryTimer.current = setTimeout(async () => {
          retryTimer.current = null;
          const data = await refreshBoard();
          if (alive.current && (!data || chartMissing(data, symbol))) step(i + 1);
        }, wait);
      };
      step(0);
    },
    [refreshBoard],
  );

  const onMoveCoin = useCallback(
    (symbol: string, delta: -1 | 1) => {
      const { groups: current, hidden } = latest.current;
      const next = moveCoin(current, symbol, delta);
      if (next === current) return;
      commit(next, hidden);
      const at = findCoin(next, symbol);
      if (at) {
        const group = next[at.group];
        announce(
          `${symbol} moved ${delta < 0 ? "earlier" : "later"} in ${group.name}, now ${at.index + 1} of ${group.coins.length}.`,
        );
      }
      focusNext.current = `${delta < 0 ? "move-earlier" : "move-later"}-${symbol}`;
    },
    [commit, announce],
  );

  const onMoveCoinToGroup = useCallback(
    (symbol: string, groupId: string) => {
      const { groups: current, hidden } = latest.current;
      const next = moveCoinToGroup(current, symbol, groupId);
      if (next === current) return;
      commit(next, hidden);
      announce(`${symbol} moved to ${next.find((g) => g.id === groupId)?.name ?? groupId}.`);
      focusNext.current = `move-to-group-${symbol}`;
    },
    [commit, announce],
  );

  const onRemoveCoin = useCallback(
    async (symbol: string) => {
      const { groups: current, removeCoin: remove } = latest.current;
      const at = findCoin(current, symbol);
      const holder = at ? current[at.group] : null;
      setActionError("");
      const id = ++requestId.current;
      let removed: unknown;
      try {
        removed = await remove(symbol);
      } catch (err) {
        if (alive.current && id === requestId.current) setActionError(`Could not remove ${symbol}: ${errorText(err)}`);
        return;
      }
      if (!alive.current) return;
      setDrillDownSymbol((open) => (open === symbol ? null : open));
      setZoomedUnlinked((prev) => {
        if (!prev.has(symbol)) return prev;
        const next = new Set(prev);
        next.delete(symbol);
        return next;
      });
      announce(removalMessage(symbol, holder ? holder.name : null, (removed as { affected_baskets?: string[] } | undefined)?.affected_baskets));
      if (holder && id === requestId.current) {
        focusNext.current = latest.current.regroup ? `regroup-group-heading-${holder.id}` : `group-heading-${holder.id}`;
      }
      setReloadToken((t) => t + 1);
      reload();
      await refreshBoard();
    },
    [announce, reload, refreshBoard],
  );

  const onAdded = useCallback(
    async (symbol: string) => {
      setActionError("");
      announce(`Added ${symbol}.`);
      setReloadToken((t) => t + 1);
      reload();
      const data = await refreshBoard();
      if (alive.current && data && chartMissing(data, symbol)) retryUntilCharted(symbol);
    },
    [announce, reload, refreshBoard, retryUntilCharted],
  );

  const onCreateGroup = useCallback(
    (name: string): { ok: true; id: string } | { ok: false; error: string } => {
      const { groups: current, hidden } = latest.current;
      const result = addGroup(current, name);
      if (!result.ok) return { ok: false, error: result.error };
      commit(result.groups, hidden);
      announce(`Group ${name.trim()} created.`);
      focusNext.current = latest.current.regroup ? `regroup-group-heading-${result.id}` : `group-heading-${result.id}`;
      return { ok: true, id: result.id };
    },
    [commit, announce],
  );

  const onRenameGroup = useCallback(
    (groupId: string, name: string): string | null => {
      const { groups: current, hidden } = latest.current;
      const result = renameGroup(current, groupId, name);
      if (!result.ok) return result.error;
      commit(result.groups, hidden);
      announce(`Group renamed to ${name.trim()}.`);
      return null;
    },
    [commit, announce],
  );

  const onMoveGroup = useCallback(
    (groupId: string, delta: -1 | 1) => {
      const { groups: current, hidden } = latest.current;
      const next = moveGroup(current, groupId, delta);
      if (next === current) return;
      commit(next, hidden);
      const index = next.findIndex((g) => g.id === groupId);
      announce(`Group ${next[index].name} moved ${delta < 0 ? "up" : "down"}, now ${index + 1} of ${next.length}.`);
      focusNext.current = `move-group-${delta < 0 ? "up" : "down"}-${groupId}`;
    },
    [commit, announce],
  );

  const onDeleteGroup = useCallback(
    (groupId: string) => {
      const { groups: current, hidden } = latest.current;
      const name = current.find((g) => g.id === groupId)?.name ?? groupId;
      const { groups: next, receiverId } = deleteGroup(current, groupId);
      if (receiverId === null) return;
      commit(next, hidden);
      const receiver = next.find((g) => g.id === receiverId)?.name ?? receiverId;
      announce(`Group ${name} deleted; its ${variant.nounPlural} moved to ${receiver}.`);
      focusNext.current = latest.current.regroup ? `regroup-group-heading-${receiverId}` : `group-heading-${receiverId}`;
    },
    [commit, announce, variant.nounPlural],
  );

  // AC-8: a one-shot sort rewrites the saved order. % change is the shown
  // timeframe's chip; a missing value is never read as 0 and goes last.
  const onSortGroup = useCallback(
    (groupId: string, key: SortKey) => {
      const { groups: current, panels: byCoin, hidden, timeframe: tf } = latest.current;
      const group = current.find((g) => g.id === groupId);
      if (!group) return;
      const values = new Map<string, number | null>(
        group.coins.map((c) => {
          const p = byCoin.get(c);
          return [c, key === "rsi" ? (p?.rsi?.value ?? null) : (p?.gain_by_timeframe?.[tf]?.pct ?? null)];
        }),
      );
      const next = sortGroup(current, groupId, key, values);
      if (next !== current) commit(next, hidden);
      if (key === "name") {
        announce(`${group.name} sorted by name, A to Z.`);
        return;
      }
      const missing = group.coins.filter((c) => {
        const v = values.get(c);
        return typeof v !== "number" || !Number.isFinite(v);
      }).length;
      const label = key === "rsi" ? "RSI" : `% change (${tf})`;
      announce(`${group.name} sorted by ${label}, high to low${missing ? `; ${missing} without a value placed last` : ""}.`);
    },
    [commit, announce],
  );

  const onToggleLine = useCallback(
    (symbol: string) => {
      const { groups: current, hidden } = latest.current;
      commit(current, toggleLine(hidden, symbol));
    },
    [commit],
  );

  const settled = boardSettled && status !== "loading";
  const isWeekly = (visibleBoard?.timeframe ?? timeframe) === "1w";
  const activeZoomedUnlinkedCount = useMemo(() => {
    if (!isWeekly || zoomedUnlinked.size === 0 || !visibleBoard) return 0;
    let count = 0;
    for (const coin of visibleBoard.coins) {
      if (coin.chart.available && zoomedUnlinked.has(coin.symbol)) count += 1;
    }
    return count;
  }, [isWeekly, zoomedUnlinked, visibleBoard]);
  const isNarrowed = isWeekly
    ? activeZoomedUnlinkedCount > 0
    : sharedRange !== null &&
      sharedDataExtent !== null &&
      (sharedRange.from !== sharedDataExtent.from || sharedRange.to !== sharedDataExtent.to);
  const isRecent180Active = Boolean(
    initialRange &&
      sharedRange &&
      sharedRange.from === initialRange.from &&
      sharedRange.to === initialRange.to,
  );
  const onFullHistory = useCallback(() => {
    changeSharedRange(null);
    setResetSignal((n) => n + 1);
    setZoomedUnlinked((prev) => (prev.size === 0 ? prev : new Set()));
  }, [changeSharedRange]);

  const openDrillDown = useCallback((symbol: string) => {
    guideStore?.setArmed(false);
    setRegroup(false);
    setDrillDownSymbol(symbol);
  }, [guideStore]);

  const closeDrillDown = useCallback(() => {
    setDrillDownSymbol((closing) => {
      if (closing) focusNext.current = `open-drilldown-${closing}`;
      return null;
    });
  }, []);

  const openRegroup = useCallback(() => {
    guideStore?.setArmed(false);
    setDrillDownSymbol(null);
    setRegroup(true);
  }, [guideStore]);

  const closeRegroup = useCallback(() => {
    setRegroup(false);
    focusNext.current = "regroup-toggle";
  }, []);

  const placeDisabled = Boolean(
    !markers || markers.loadError || !markers.collection || markers.collection.markers.length >= 128,
  );

  return (
    <section data-testid="screener-board" data-board-surface="comparison" aria-label="Screener board">
      <div className="screener-board__toolbar">
        <div role="group" aria-label="Board timeframe" data-testid="timeframe-toggle">
          {boardTimeframes.map((tf) => (
            <button
              key={tf}
              type="button"
              data-testid={`timeframe-button-${tf}`}
              aria-pressed={!unresolvedEntry.current && tf === timeframe}
              onClick={() => (unresolvedEntry.current || tf !== timeframe) && selectTimeframe(tf)}
            >
              {tf}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="board-button"
          data-testid="regroup-toggle"
          aria-pressed={regroup}
          onClick={() => (regroup ? closeRegroup() : openRegroup())}
        >
          {regroup ? "Done regrouping" : "Regroup"}
        </button>
        <button type="button" className="board-button" onClick={() => void refreshBoard()}>Refresh board</button>
        {timeframe === "1d" && initialRange && (
          <button
            type="button"
            className="board-button"
            aria-pressed={isRecent180Active}
            onClick={() => changeSharedRange(initialRange)}
          >
            Recent 180 days
          </button>
        )}
        <button
          type="button"
          className="board-button"
          data-testid="full-history-button"
          disabled={!isNarrowed}
          aria-pressed={!isNarrowed}
          onClick={onFullHistory}
        >
          Full history
        </button>
        {markers && (
          <div className="time-markers-split" role="group" aria-label="Time markers" data-testid="time-markers-control">
            <button
              type="button"
              className="board-button"
              data-testid="time-marker-place-toggle"
              aria-pressed={guideArmed}
              disabled={placeDisabled}
              onClick={(event) => {
                const next = !guideArmed;
                if (next) {
                  markers.clearMutationError();
                  setDrillDownSymbol(null);
                  setRegroup(false);
                  event.currentTarget.blur();
                }
                markers.guideStore.setArmed(next);
              }}
            >
              Place line
            </button>
            <button
              type="button"
              className="board-button"
              data-testid="time-markers-open"
              onClick={() => markers.openDialog()}
            >
              Time markers ({markers.collection?.markers.length ?? "…"})
            </button>
          </div>
        )}
      </div>

      <TimeMarkerArmedBar onPlaced={(ts) => announce(`Time marker placed at ${ts}.`)} />

      {/* T41 / S5b: status lines exist from the first render, so nothing shifts. */}
      <div className="board-status">
        {!regroup && (
          <>
            <p className="board-notice" data-testid="layout-notice" role="status">
              {notice}
            </p>
            {status === "failed" && (
              <button type="button" className="board-button" data-testid="layout-retry" onClick={retry}>
                Retry loading the layout
              </button>
            )}
            <p className="board-alert" data-testid="layout-save-error" role="alert">
              {saveError}
            </p>
          </>
        )}
        {markers?.loadError && (
          <span className="board-alert" data-testid="markers-load-error" role="alert">
            {markers.loadError.message}{" "}
            <button
              type="button"
              className="board-button"
              data-testid="markers-retry"
              disabled={markers.pending}
              onClick={() => void markers.retry()}
            >
              Retry markers
            </button>
          </span>
        )}
        {markers && !markers.open && markers.mutationError && (
          <p className="board-alert" data-testid="markers-mutation-error" role="alert">
            {markers.mutationError.message}
          </p>
        )}
        <p className="board-notice" data-testid="board-announcement-visible" role="status">
          {announcement}
        </p>
        <p className="visually-hidden" data-testid="board-announcer" aria-live="polite">
          {announcement}
        </p>
      </div>

      {error && <div data-testid="board-error">{error}</div>}

      {!settled ? (
        <div className="board-loading" data-testid="board-loading" aria-busy="true">
          Loading {variant.nounPlural} and layout
        </div>
      ) : (
        <>
          {board && board.coins.length === 0 && (
            <p className="board-empty" data-testid="board-empty">
              No {variant.nounPlural} on {variant.listName} yet. Choose Regroup to add your first {variant.noun}.
            </p>
          )}
          <p role="alert" className="board-alert">{!regroup ? actionError : ""}</p>
          {board && board.coins.length > 0 && (
            <div className="screener-board__grid" data-testid="screener-board-grid">
              {groups.map((group) => (
                <CoinGroup
                  key={group.id}
                  group={group}
                  panels={panels}
                  editable={editable}
                  initialRange={isWeekly ? null : initialRange}
                  sharedDataExtent={isWeekly ? null : sharedDataExtent}
                  navigationExtent={isWeekly ? null : navigationExtent}
                  onSelectTimeframe={selectTimeframe}
                  timeframe={board.timeframe}
                  range={isWeekly ? undefined : sharedRange}
                  onRangeChange={isWeekly ? undefined : changeSharedRange}
                  resetSignal={isWeekly ? resetSignal : undefined}
                  onLocalZoomChange={isWeekly ? handleLocalZoomChange : undefined}
                  onOpenDrillDown={openDrillDown}
                  onSortGroup={onSortGroup}
                />
              ))}
            </div>
          )}
          <SpaghettiChart
            timeframe={timeframe}
            fetchSpaghetti={fetchSpaghetti}
            hidden={hiddenLines}
            onToggle={editable ? onToggleLine : undefined}
            reloadToken={reloadToken}
          />
        </>
      )}

      {settled && visibleBoard && regroup && (
        <RegroupDialog
          groups={groups}
          groupOptions={groupOptions}
          coinCount={board?.coins.length ?? 0}
          editable={editable}
          status={status}
          notice={notice}
          saveError={saveError}
          actionError={actionError}
          onRetryLayout={retry}
          addCoin={addBoardCoin}
          onAdded={onAdded}
          onCreateGroup={onCreateGroup}
          onRenameGroup={onRenameGroup}
          onMoveGroup={onMoveGroup}
          onDeleteGroup={onDeleteGroup}
          onMoveCoin={onMoveCoin}
          onMoveCoinToGroup={onMoveCoinToGroup}
          onRemoveCoin={onRemoveCoin}
          onClose={closeRegroup}
        />
      )}

      {/* On-demand only (AC-7) — never rendered as part of the grid above. */}
      {drillDownSymbol && (
        <DrillDownView
          key={drillDownSymbol}
          symbol={drillDownSymbol}
          onClose={closeDrillDown}
          fetchChart={fetchChart}
        />
      )}
    </section>
  );
}
