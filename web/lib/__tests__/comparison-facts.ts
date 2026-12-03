import type { ChartSeries, ScreenerBoardResponse, SpaghettiLine } from "@/lib/types/screener";

export const SOURCE_FACTS: Pick<ChartSeries, "source" | "source_info" | "health" | "rsi_reason"> = {
  source: null,
  source_info: { kind: "unknown", asset_class: "unknown", clock: "unknown", market_id: null, supported_timeframes: null, cash_calendar: null, cache_generation: null },
  health: { state: "warning", reasons: [] },
  rsi_reason: null,
};
export const BOARD_FACTS: Pick<ScreenerBoardResponse, "available_timeframes" | "cash_sessions"> = { available_timeframes: [], cash_sessions: {} };
export const LINE_FACTS: Pick<SpaghettiLine, "source" | "source_info" | "health" | "fetched_at" | "is_partial" | "server_time"> = {
  ...SOURCE_FACTS, fetched_at: null, is_partial: null, server_time: null,
};
