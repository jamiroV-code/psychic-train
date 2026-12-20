// The getJson pattern of lib/api/pairs.ts (base URL fallback, 10 s timeout, keeps the API's `detail` text),
// copied rather than imported so the /pairs client stays untouched.
//
// Errors are typed (UI spec 5.3): `PairTradingFetchError` carries its `kind`, path, status, detail and time limit, so
// a view phrases the failure from `kind` and keeps the technical text in its "Technical details" disclosure. Its
// `message` keeps the text of before (PLAN D-P1-4), which the Timeline still prints until Timetable Slice 3.
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

/** An API path as a full URL, for a link the browser opens itself (a download): a bare path would go to the website
 *  and read "page not found" (20-12-26, the Timeline's export links). */
export const apiUrl = (path: string) => `${API_BASE_URL}${path}`;

// 30 s (20-12-26, live with 60 coins and ~2,500 events: the matrix, coverage and section answers passed 10 s under
// load and the blocks gave up while the server was still answering). A server that is down fails at once anyway.
export const DEFAULT_TIMEOUT_MS = 30_000;

/** A cold answer is computed from the bar store and can take longer than the default limit; the block counts the
 *  seconds meanwhile. */
export const COMPUTED_TIMEOUT_MS = 30_000;

export type FetchErrorKind = "timeout" | "http" | "network";

export class PairTradingFetchError extends Error {
  readonly kind: FetchErrorKind;
  readonly path: string;
  /** HTTP status of an "http" failure; null otherwise. */
  readonly status: number | null;
  /** The API's `detail` text of an "http" failure, or the network error's text; null when there is none. */
  readonly detail: string | null;
  readonly timeoutMs: number;

  constructor(init: { kind: FetchErrorKind; path: string; status?: number | null; detail?: string | null; timeoutMs: number },
              message: string) {
    super(message);
    this.name = "PairTradingFetchError";
    this.kind = init.kind;
    this.path = init.path;
    this.status = init.status ?? null;
    this.detail = init.detail ?? null;
    this.timeoutMs = init.timeoutMs;
  }
}

export interface GetJsonOptions {
  /** Per-call time limit; default 10 s. */
  timeoutMs?: number;
  /** Aborts the request (a superseded one); the error then has the name "AbortError" and is not a fetch error. */
  signal?: AbortSignal;
}

/** The caller's signal and the time limit, either one aborting the request. */
function withTimeout(signal: AbortSignal | undefined, timeoutMs: number): AbortSignal {
  const timeout = AbortSignal.timeout(timeoutMs);
  if (!signal) return timeout;
  const both = new AbortController();
  const stop = (s: AbortSignal) => both.abort(s.reason);
  if (signal.aborted) stop(signal);
  signal.addEventListener("abort", () => stop(signal), { once: true });
  timeout.addEventListener("abort", () => stop(timeout), { once: true });
  return both.signal;
}

/** GET a JSON body. The second argument is the caller's abort signal (as the Timeline client passes it) or the
 *  options `{timeoutMs?, signal?}` (PLAN D-P1-5). Throws `PairTradingFetchError` on a timeout, an HTTP error, an
 *  unreadable body or a network failure; a caller's abort is rethrown as it is. */
export async function getJson<T>(path: string, options?: AbortSignal | GetJsonOptions): Promise<T> {
  const { signal, timeoutMs = DEFAULT_TIMEOUT_MS } = options instanceof AbortSignal ? { signal: options } : options ?? {};
  let status: number | null = null;
  try {
    const res = await fetch(`${API_BASE_URL}${path}`, { signal: withTimeout(signal, timeoutMs) });
    status = res.status;
    if (!res.ok) {
      let detail: string | null = null;
      try {
        const body = (await res.json()) as { detail?: unknown };
        if (typeof body.detail === "string") detail = body.detail;
        // A coded refusal ({code, message}) keeps its code, so a view can phrase it (e.g. cohort_too_large).
        else if (body.detail && typeof body.detail === "object" && typeof (body.detail as { code?: unknown }).code === "string") {
          detail = (body.detail as { code: string }).code;
        }
      } catch {
        // Body was not JSON: keep the status code alone.
      }
      throw new PairTradingFetchError({ kind: "http", path, status: res.status, detail, timeoutMs },
        `API request failed: ${path} -> ${res.status}${detail ? `: ${detail}` : ""}`);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof PairTradingFetchError) throw err;
    // DOMException is not an Error subclass in every runtime, so the abort reasons are told apart by name.
    const name = typeof err === "object" && err !== null && "name" in err ? err.name : undefined;
    if (name === "TimeoutError") {
      throw new PairTradingFetchError({ kind: "timeout", path, status, timeoutMs },
        `API request timed out after ${timeoutMs}ms: ${path}`);
    }
    if (signal?.aborted || name === "AbortError") throw err;
    // A network failure before any answer, or an answer whose body could not be read. The message stays the
    // underlying error's own text, as before (D-P1-4).
    const text = err instanceof Error ? err.message : String(err);
    throw new PairTradingFetchError({ kind: status === null ? "network" : "http", path, status, detail: text, timeoutMs },
      text);
  }
}
