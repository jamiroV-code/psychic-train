import type {
  FreshnessRetryRequest,
  FreshnessRetryResponse,
  FreshnessSummaryResponse,
  SystemStatusResponse,
} from "@/lib/types/freshness";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const DEFAULT_TIMEOUT_MS = 10_000;

export interface MutationSignal {
  revision: number | null;
  inFlight: boolean | null;
}

type MutationListener = (signal: MutationSignal) => void;
const mutationListeners = new Set<MutationListener>();

export function subscribeMutation(listener: MutationListener): () => void {
  mutationListeners.add(listener);
  return () => {
    mutationListeners.delete(listener);
  };
}

export function parseFreshnessHeaders(headers?: Headers | null): MutationSignal {
  if (!headers || typeof headers.get !== "function") {
    return { revision: null, inFlight: null };
  }
  const rawRev = headers.get("x-freshness-revision");
  const parsedRev = rawRev !== null && /^\d+$/.test(rawRev.trim()) ? Number.parseInt(rawRev.trim(), 10) : null;
  const rawInFlight = headers.get("x-freshness-in-flight")?.trim().toLowerCase() ?? null;
  const inFlight = rawInFlight === "true" ? true : rawInFlight === "false" ? false : null;
  return {
    revision: parsedRev !== null && Number.isFinite(parsedRev) ? parsedRev : null,
    inFlight,
  };
}

export function notifyMutation(headers?: Headers | null): void {
  const signal = parseFreshnessHeaders(headers);
  for (const listener of [...mutationListeners]) {
    listener(signal);
  }
}

export interface FreshnessRetryDetail {
  reason?: string;
  dataset_id?: string;
  action_required?: string | null;
  budget_unlock_utc?: string | null;
  cooldown_until_utc?: string | null;
  unlock_at_utc?: string | null;
  retry_after_seconds?: number | null;
  disabled_reason?: string | null;
  provider?: string | null;
}

export class FreshnessRetryError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail: FreshnessRetryDetail,
  ) {
    super(message);
    this.name = "FreshnessRetryError";
  }
}

export async function fetchFreshnessSummary(signal?: AbortSignal): Promise<FreshnessSummaryResponse> {
  const res = await fetch(`${API_BASE_URL}/api/freshness/summary`, {
    signal,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Freshness summary request failed: /api/freshness/summary -> ${res.status}`);
  }
  return (await res.json()) as FreshnessSummaryResponse;
}

export async function retryFreshness(body: FreshnessRetryRequest): Promise<FreshnessRetryResponse> {
  const res = await fetch(`${API_BASE_URL}/api/freshness/retry`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
    signal: AbortSignal.timeout(DEFAULT_TIMEOUT_MS),
  });
  if (!res.ok) {
    let detail: FreshnessRetryDetail = {};
    try {
      const payload = (await res.json()) as { detail?: unknown };
      if (payload.detail && typeof payload.detail === "object" && !Array.isArray(payload.detail)) {
        detail = payload.detail as FreshnessRetryDetail;
      } else if (typeof payload.detail === "string") {
        detail = { reason: payload.detail };
      }
    } catch {
      // Preserve HTTP status when body is not JSON.
    }
    throw new FreshnessRetryError(
      detail.reason ? `Retry blocked (${res.status}): ${detail.reason}` : `Retry failed (${res.status})`,
      res.status,
      detail,
    );
  }
  notifyMutation(res.headers);
  return (await res.json()) as FreshnessRetryResponse;
}

export async function fetchSystemStatus(signal?: AbortSignal): Promise<SystemStatusResponse> {
  const res = await fetch(`${API_BASE_URL}/api/system/status`, {
    signal,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`System status request failed: /api/system/status -> ${res.status}`);
  }
  return (await res.json()) as SystemStatusResponse;
}
