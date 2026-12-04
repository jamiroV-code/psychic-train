"use client";

import { useMemo } from "react";
import { CoinPanel, type CoinPanelProps } from "@/components/screener/CoinPanel";
import { useVariant } from "@/components/screener/VariantProvider";
import type { ChartRange } from "@/lib/island-loader";
import { countText } from "@/lib/screener-variant";
import type { SortKey } from "@/lib/layout-state";
import type { LayoutGroup } from "@/lib/types/layout";
import type { CoinPanel as CoinPanelData, Timeframe } from "@/lib/types/screener";

export interface GroupOption {
  id: string;
  name: string;
}

type SharedChartProps = Pick<CoinPanelProps, "initialRange" | "sharedDataExtent" | "navigationExtent" | "resetSignal" | "onSelectTimeframe">;

export interface CoinGroupProps extends SharedChartProps {
  group: LayoutGroup;
  panels: ReadonlyMap<string, CoinPanelData>;
  editable: boolean;
  timeframe: Timeframe;
  // T44: the board's shared small-chart zoom, passed through untouched (undefined on unlinked 1w).
  range?: ChartRange | null;
  onRangeChange?: (range: ChartRange | null) => void;
  onLocalZoomChange?: (symbol: string, zoomed: boolean) => void;
  onOpenDrillDown: (symbol: string) => void;
  onSortGroup: (groupId: string, key: SortKey) => void;
}

const SORTS: readonly { key: SortKey; label: string; aria: string }[] = [
  { key: "name", label: "Name", aria: "name, A to Z" },
  { key: "change", label: "%", aria: "% change, high to low" },
  { key: "rsi", label: "RSI", aria: "RSI, high to low" },
];

interface CoinCellProps extends SharedChartProps {
  panel: CoinPanelData;
  timeframe: Timeframe;
  range?: ChartRange | null;
  onRangeChange?: (range: ChartRange | null) => void;
  onLocalZoomChange?: (symbol: string, zoomed: boolean) => void;
  onOpenDrillDown: (symbol: string) => void;
}

// Per-symbol local-zoom callback is memoised so a live tick that keeps this coin's
// data object (S11b structural sharing) leaves the memo CoinPanel alone.
function CoinCell({
  panel,
  timeframe,
  range,
  onRangeChange,
  onLocalZoomChange,
  onOpenDrillDown,
  ...chartProps
}: CoinCellProps) {
  const symbol = panel.symbol;
  const handleLocalZoom = useMemo(
    () => (onLocalZoomChange ? (zoomed: boolean) => onLocalZoomChange(symbol, zoomed) : undefined),
    [onLocalZoomChange, symbol],
  );
  return (
    <CoinPanel
      panel={panel}
      {...chartProps}
      onOpenDrillDown={onOpenDrillDown}
      timeframe={timeframe}
      range={range}
      onRangeChange={onRangeChange}
      onLocalZoomChange={handleLocalZoom}
    />
  );
}

/**
 * T41 / S5b: one layout group, a section labelled by its heading, with
 * always-visible compact sort controls and its coins in a grid.
 */
export function CoinGroup({
  group,
  panels,
  editable,
  timeframe,
  range,
  onRangeChange,
  onLocalZoomChange,
  onOpenDrillDown,
  onSortGroup,
  ...chartProps
}: CoinGroupProps) {
  const variant = useVariant();
  const headingId = `group-heading-${group.id}`;
  const off = (blocked: boolean) => (!editable || blocked ? "true" : undefined);
  const count = group.coins.length;

  return (
    <section aria-labelledby={headingId} className="coin-group" data-testid={`coin-group-${group.id}`}>
      <div className="coin-group__header">
        <h2 id={headingId} tabIndex={-1} className="coin-group__name" data-testid={headingId}>
          {group.name}
        </h2>
        <span className="coin-group__count" data-testid={`group-count-${group.id}`}>
          {countText(variant, count)}
        </span>
        <div className="coin-group__sort" role="group" aria-label={`Sort ${group.name}`}>
          {SORTS.map((s) => (
            <button
              key={s.key}
              type="button"
              className="board-button coin-group__sort-btn"
              data-testid={`sort-group-${s.key}-${group.id}`}
              aria-label={`Sort group ${group.name} by ${s.aria}`}
              aria-disabled={off(count < 2)}
              onClick={() => editable && count >= 2 && onSortGroup(group.id, s.key)}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {count === 0 ? (
        <p className="coin-group__empty" data-testid={`group-empty-${group.id}`}>
          No {variant.nounPlural} in this group yet.
        </p>
      ) : (
        <div className="coin-group__grid">
          {group.coins.map((symbol) => {
            const panel = panels.get(symbol);
            if (!panel) return null;
            return (
              <CoinCell
                key={symbol}
                {...chartProps}
                panel={panel}
                timeframe={timeframe}
                range={range}
                onRangeChange={onRangeChange}
                onLocalZoomChange={onLocalZoomChange}
                onOpenDrillDown={onOpenDrillDown}
              />
            );
          })}
        </div>
      )}
    </section>
  );
}
