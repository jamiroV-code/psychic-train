import { notifyMutation } from "@/lib/api/freshness";
import type {
  ChartMarkerCollection,
  ChartMarkerCreate,
  ChartMarkerFieldError,
  ChartMarkerTimeChoice,
} from "@/lib/types/chart-markers";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const TIMEOUT_MS = 10_000;
const PATH = "/api/chart-markers";

export class ChartMarkerApiError extends Error {
  readonly name = "ChartMarkerApiError";

  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly current?: ChartMarkerCollection,
    readonly choices?: ChartMarkerTimeChoice[],
    readonly fields?: ChartMarkerFieldError[],
  ) {
    super(message);
  }
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

async function request(path: string, init?: RequestInit): Promise<ChartMarkerCollection> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      cache: "no-store",
      signal: controller.signal,
    });
  } catch (error) {
    const timeout = error instanceof Error && error.name === "TimeoutError";
    throw new ChartMarkerApiError(
      timeout ? `API request timed out after ${TIMEOUT_MS}ms.` : "Marker service could not be reached.",
      0,
      timeout ? "timeout" : "network-error",
    );
  } finally {
    clearTimeout(timer);
  }
  if (!response.ok) {
    let payload: unknown;
    try { payload = await response.json(); } catch { payload = undefined; }
    const detail = record(payload) ? payload.detail : undefined;
    if (Array.isArray(detail)) {
      const fields = detail.filter(record) as ChartMarkerFieldError[];
      const message = fields.map((field) => typeof field.msg === "string" ? field.msg : "Invalid field").join("; ");
      throw new ChartMarkerApiError(message || "Invalid marker input.", response.status, "validation-error", undefined, undefined, fields);
    }
    if (record(detail)) {
      throw new ChartMarkerApiError(
        typeof detail.message === "string" ? detail.message : `Marker request failed (${response.status}).`,
        response.status,
        typeof detail.code === "string" ? detail.code : "request-failed",
        record(detail.current) ? detail.current as unknown as ChartMarkerCollection : undefined,
        Array.isArray(detail.choices) ? detail.choices as ChartMarkerTimeChoice[] : undefined,
      );
    }
    throw new ChartMarkerApiError(
      typeof detail === "string" ? detail : `Marker request failed (${response.status}).`,
      response.status,
      "request-failed",
    );
  }
  try {
    const data = await response.json() as ChartMarkerCollection;
    if (init?.method && init.method.toUpperCase() !== "GET") {
      notifyMutation(response.headers);
    }
    return data;
  } catch {
    throw new ChartMarkerApiError("Marker service returned invalid JSON.", response.status, "invalid-response");
  }
}

export function getChartMarkers(): Promise<ChartMarkerCollection> {
  return request(PATH);
}

export function createChartMarker(input: ChartMarkerCreate): Promise<ChartMarkerCollection> {
  return request(PATH, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function removeChartMarker(id: string, revision: number): Promise<ChartMarkerCollection> {
  return request(`${PATH}/${encodeURIComponent(id)}?revision=${encodeURIComponent(String(revision))}`, { method: "DELETE" });
}

