/**
 * Typed client for `/api/war-room/*` (Step F, F-3 PR 3).
 * Types mirror `api/models/war_room.py` exactly.
 */

import type { ChartHealth } from "@/lib/types/screener";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export type FlowSeriesName = "etf_flows" | "treasury_bills";

export interface PriceSourceInfo {
  available: boolean;
  exchange: string | null;
  source_id: string | null;
  instrument: string | null;
  dataset_id: string | null;
  source_kind: "lake" | "cache" | "page_analytics" | null;
  ohlc_group_1d: string | null;
  ohlc_group_1w: string | null;
  display_from_date: string | null;
  first_date: string | null;
  last_date: string | null;
  is_fallback: boolean;
  note: string | null;
  unavailable_reason: string | null;
  chart_health: ChartHealth;
}

export interface CycleDefinition {
  id: string;
  label: string;
  anchor_date: string;
  start_date: string;
  start_value_usd: number | null;
  end_date: string | null;
  end_value_usd: number | null;
  dates_verified: boolean;
  open_ended: boolean;
  note: string | null;
}

export interface CyclesMeta {
  heading: string;
  cycles: CycleDefinition[];
}

export interface ContextSeriesOption {
  id: string;
  label: string;
  data_source: "catalog" | "war_room_flows" | "unavailable";
  series_id: string | null;
  companion_series_id: string | null;
  companion_transform: string | null;
  flow_series: FlowSeriesName | null;
  window_reported_days: number | null;
  dataset_id: string;
  unit: string;
  available: boolean;
  mutable_warning: boolean;
  badge: string | null;
  note: string | null;
  unavailable_reason: string | null;
  link_path: string | null;
  provisional_days_count: number | null;
  latest_issuers_reported_count: number | null;
  latest_is_provisional: boolean | null;
  chart_health: ChartHealth;
}

export interface ReadOnlyMarker {
  id: string;
  timestamp: string;
  label: string;
}

export interface WarRoomConfigResponse {
  generated_at: string;
  question: string;
  price_source: PriceSourceInfo;
  cycles_meta: CyclesMeta;
  context_series: ContextSeriesOption[];
  user_markers: ReadOnlyMarker[];
  problems: Record<string, string>;
  chart_health: ChartHealth;
}

export interface CyclePoint {
  date: string;
  day_offset: number;
  close: number | null;
  multiple: number | null;
}

export interface CycleCurve extends Omit<CycleDefinition, "note"> {
  available: boolean;
  unavailable_reason: string | null;
  start_close: number | null;
  observed_days: number;
  gap_count: number;
  points: CyclePoint[];
}

export interface WarRoomCyclesResponse {
  generated_at: string;
  heading: string;
  price_source: PriceSourceInfo;
  cycles: CycleCurve[];
  chart_health: ChartHealth;
}

export interface FlowSumPoint {
  date: string;
  timestamp_ms: number;
  daily_value: number | null;
  sum_value: number | null;
  reported_days: number;
  gap: boolean;
  issuers_reported_count: number | null;
  is_provisional: boolean | null;
  window_has_provisional: boolean | null;
  quality_flag: string | null;
}

export interface WarRoomFlowsResponse {
  generated_at: string;
  series: FlowSeriesName;
  series_id: string;
  dataset_id: string;
  label: string;
  unit: string;
  window_reported_days: number;
  available: boolean;
  unavailable_reason: string | null;
  badge: string | null;
  note: string | null;
  provisional_days_count: number;
  has_backfill: boolean;
  points: FlowSumPoint[];
  chart_health: ChartHealth;
}

export interface WarRoomFetchOptions {
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
}

export class WarRoomApiError extends Error {
  readonly name = "WarRoomApiError";
  constructor(message: string, readonly status: number, readonly code: string) {
    super(message);
  }
}

function isAbortError(err: unknown): boolean {
  return typeof err === "object" && err !== null && "name" in err && (err as { name?: unknown }).name === "AbortError";
}

async function getJson<T>(path: string, options: WarRoomFetchOptions = {}): Promise<T> {
  const fetcher = options.fetchImpl ?? fetch;
  let res: Response;
  try {
    res = await fetcher(`${API_BASE_URL}${path}`, { method: "GET", cache: "no-store", signal: options.signal });
  } catch (err) {
    if (isAbortError(err)) throw err;
    throw new WarRoomApiError("War room service could not be reached.", 0, "network-error");
  }
  if (!res.ok) {
    let code = "request-failed";
    let message = `War room request failed (${res.status}).`;
    try {
      const detail = ((await res.json()) as { detail?: unknown })?.detail;
      if (detail && typeof detail === "object" && !Array.isArray(detail)) {
        const d = detail as { code?: unknown; message?: unknown };
        if (typeof d.code === "string") code = d.code;
        if (typeof d.message === "string") message = d.message;
      } else if (typeof detail === "string") {
        message = detail;
      }
    } catch {
      // Preserve HTTP status when body is not JSON.
    }
    throw new WarRoomApiError(message, res.status, code);
  }
  return (await res.json()) as T;
}

export function fetchWarRoomConfig(options?: WarRoomFetchOptions): Promise<WarRoomConfigResponse> {
  return getJson<WarRoomConfigResponse>("/api/war-room/config", options);
}

export function fetchWarRoomCycles(options?: WarRoomFetchOptions): Promise<WarRoomCyclesResponse> {
  return getJson<WarRoomCyclesResponse>("/api/war-room/cycles", options);
}

export function fetchWarRoomFlows(
  series: FlowSeriesName,
  window: number,
  options?: WarRoomFetchOptions,
): Promise<WarRoomFlowsResponse> {
  return getJson<WarRoomFlowsResponse>(`/api/war-room/flows?${new URLSearchParams({ series, window: String(window) })}`, options);
}
