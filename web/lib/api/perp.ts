import { notifyMutation } from "@/lib/api/freshness";
import type {
  PerpDecisionRequest, PerpHandoverResponse, PerpHistoryEntry, PerpMarkerRule,
  PerpMarkersResponse, PerpModelsResponse, PerpMutationResponse,
  PerpSeriesResponse, PerpSymbol, PerpVersionRequest,
} from "@/lib/types/perp";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const DEFAULT_TIMEOUT_MS = 10_000;
// Validating multi-year local archives can exceed the short control-request budget.
const HISTORY_TIMEOUT_MS = 30_000;

const inFlightGets = new Map<string, Promise<unknown>>();

async function requestJson<T>(path: string, init?: RequestInit, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  const isGet = !init?.method || init.method.toUpperCase() === "GET";
  if (isGet) {
    const existing = inFlightGets.get(path);
    if (existing) return existing as Promise<T>;
  } else {
    // Invalidate any pre-mutation in-flight GETs so post-mutation callers never receive stale data.
    inFlightGets.clear();
  }
  const run = (async (): Promise<T> => {
    try {
      const response = await fetch(`${API_BASE_URL}${path}`, {
        ...init,
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (!response.ok) throw new Error(`API request failed: ${path} -> ${response.status}`);
      if (init?.method && init.method.toUpperCase() !== "GET") {
        notifyMutation(response.headers);
      }
      return (await response.json()) as T;
    } catch (error) {
      if (error instanceof Error && error.name === "TimeoutError") {
        throw new Error(`API request timed out after ${timeoutMs}ms: ${path}`);
      }
      throw error;
    }
  })();
  if (!isGet) {
    return run.finally(() => {
      inFlightGets.clear();
    });
  }
  inFlightGets.set(path, run);
  return run.finally(() => {
    if (inFlightGets.get(path) === run) inFlightGets.delete(path);
  });
}

function dateParams(symbol: PerpSymbol, start?: string, end?: string): URLSearchParams {
  const params = new URLSearchParams({ symbol });
  if (start) params.set("start", start);
  if (end) params.set("end", end);
  return params;
}

export function fetchPerpSeries(symbol: PerpSymbol, start?: string, end?: string): Promise<PerpSeriesResponse> {
  return requestJson(`/api/perp/series?${dateParams(symbol, start, end)}`, undefined, HISTORY_TIMEOUT_MS);
}

export function fetchPerpMarkers(
  symbol: PerpSymbol, venue: string, seriesId: string, rule: PerpMarkerRule,
  start?: string, end?: string,
): Promise<PerpMarkersResponse> {
  const params = dateParams(symbol, start, end);
  params.set("venue", venue);
  params.set("series_id", seriesId);
  params.set("rule", rule);
  return requestJson(`/api/perp/markers?${params}`, undefined, HISTORY_TIMEOUT_MS);
}

export function fetchPerpModels(): Promise<PerpModelsResponse> {
  return requestJson("/api/perp/models");
}
export function fetchPerpHistory(): Promise<PerpHistoryEntry[]> {
  return requestJson("/api/perp/history");
}
export function fetchPerpHandover(): Promise<PerpHandoverResponse> {
  return requestJson("/api/perp/handover");
}

function postDecision(modelId: string, action: string, body: PerpVersionRequest): Promise<PerpMutationResponse> {
  return requestJson(`/api/perp/models/${encodeURIComponent(modelId)}/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function confirmPerpModel(modelId: string, body: PerpDecisionRequest): Promise<PerpMutationResponse> {
  return postDecision(modelId, "confirm", body);
}
export function rejectPerpModel(modelId: string, body: PerpDecisionRequest): Promise<PerpMutationResponse> {
  return postDecision(modelId, "reject", body);
}
export function approvePerpModel(modelId: string, body: PerpVersionRequest): Promise<PerpMutationResponse> {
  return postDecision(modelId, "approve", body);
}
export function withdrawPerpModel(modelId: string, body: PerpVersionRequest): Promise<PerpMutationResponse> {
  return postDecision(modelId, "withdraw", body);
}
