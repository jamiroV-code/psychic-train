/**
 * Typed HTTP client for `/api/backtest` (Step 6 PR 6).
 * Sends `Content-Type: application/json` on every POST as required by `api/write_guard.py`.
 */

import type {
  AskedJobsResponse,
  BacktestDeskResponse,
  CampaignDetailResponse,
  TrialDetailResponse,
} from "@/lib/types/backtest";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export const DEFAULT_TRIAL_SERIES = [
  "taker-1x",
  "taker-1x/perps",
  "taker-1x/spot",
  "slow-mix",
  "slow-mix/perps",
  "slow-mix/spot",
] as const;

export class BacktestApiError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly serverMessage: string | null;

  constructor(status: number, code: string | null, serverMessage: string | null) {
    super(serverMessage || code || `Request failed (${status})`);
    this.name = "BacktestApiError";
    this.status = status;
    this.code = code;
    this.serverMessage = serverMessage;
  }
}

export interface BacktestFetchOptions {
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
}

async function parseApiError(res: Response): Promise<BacktestApiError> {
  let code: string | null = null;
  let message: string | null = null;
  try {
    const raw = (await res.json()) as {
      detail?: { code?: unknown; message?: unknown } | string;
      code?: unknown;
      message?: unknown;
    };
    const body = raw?.detail && typeof raw.detail === "object" ? raw.detail : raw;
    if (typeof body?.code === "string") code = body.code;
    if (typeof body?.message === "string") message = body.message;
    if (!message && typeof raw?.detail === "string") message = raw.detail;
  } catch {
    // Non-JSON response body
  }
  return new BacktestApiError(res.status, code, message);
}

async function requestJson<T>(
  path: string,
  init: RequestInit,
  options: BacktestFetchOptions = {},
): Promise<T> {
  const fetcher = options.fetchImpl ?? fetch;
  const response = await fetcher(`${API_BASE_URL}/api/backtest${path}`, {
    cache: "no-store",
    ...init,
    signal: options.signal ?? init.signal,
  });
  if (!response.ok) {
    throw await parseApiError(response);
  }
  return (await response.json()) as T;
}

export function fetchBacktestDesk(options?: BacktestFetchOptions): Promise<BacktestDeskResponse> {
  return requestJson<BacktestDeskResponse>("", { method: "GET" }, options);
}

export function fetchBacktestCampaign(
  campaignId: string,
  options?: BacktestFetchOptions,
): Promise<CampaignDetailResponse> {
  return requestJson<CampaignDetailResponse>(
    `/campaigns/${encodeURIComponent(campaignId)}`,
    { method: "GET" },
    options,
  );
}

export function fetchBacktestTrial(
  trialId: string,
  series: readonly string[] = DEFAULT_TRIAL_SERIES,
  options?: BacktestFetchOptions,
): Promise<TrialDetailResponse> {
  const params = new URLSearchParams();
  for (const name of series.slice(0, 8)) {
    params.append("series", name);
  }
  const qs = params.toString();
  return requestJson<TrialDetailResponse>(
    `/trials/${encodeURIComponent(trialId)}${qs ? `?${qs}` : ""}`,
    { method: "GET" },
    options,
  );
}

export function runBacktestCampaign(
  campaignId: string,
  again: readonly string[] = [],
  options?: BacktestFetchOptions,
): Promise<AskedJobsResponse> {
  return requestJson<AskedJobsResponse>(
    `/campaigns/${encodeURIComponent(campaignId)}/run`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ again: [...again] }),
    },
    options,
  );
}

export function proveBacktestCampaign(
  campaignId: string,
  alsoUnrun = false,
  options?: BacktestFetchOptions,
): Promise<AskedJobsResponse> {
  return requestJson<AskedJobsResponse>(
    `/campaigns/${encodeURIComponent(campaignId)}/prove`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ also_unrun: alsoUnrun }),
    },
    options,
  );
}

export function cancelBacktestJob(
  jobId: string,
  options?: BacktestFetchOptions,
): Promise<AskedJobsResponse> {
  return requestJson<AskedJobsResponse>(
    `/jobs/${encodeURIComponent(jobId)}/cancel`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    },
    options,
  );
}
