import { notifyMutation } from "@/lib/api/freshness";
import type { DirectionConfig, DirectionHistory, DirectionReading, DirectionSnapshot } from "@/lib/types/direction";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}/api/direction${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store", signal: AbortSignal.timeout(30_000),
  });
  if (!response.ok) {
    let detail = "";
    try { const error = await response.json(); if (typeof error.detail === "string") detail = error.detail; } catch { /* HTTP status remains authoritative. */ }
    throw new Error(detail || `Direction request failed (${response.status})`);
  }
  if (body !== undefined) {
    notifyMutation(response.headers);
  }
  return response.json() as Promise<T>;
}
export function fetchDirection() { return request<DirectionSnapshot>(""); }
export function fetchDirectionHistory(before?: number) { return request<DirectionHistory>(`/history${before ? `?before=${before}` : ""}`); }
export function configureDirection(revision: string, config: DirectionConfig) { return request("/config", { expected_revision: revision, config }); }
export function recordDirectionRefresh(revision: string) { return request("/refresh", { expected_revision: revision }); }
export function decideDirectionInput(revision: string, inputId: string, token: string, action: "confirm" | "reject" | "revoke", reading: DirectionReading | null) {
  return request(`/inputs/${encodeURIComponent(inputId)}/reading`, { expected_revision: revision, source_token: token, action, reading });
}
