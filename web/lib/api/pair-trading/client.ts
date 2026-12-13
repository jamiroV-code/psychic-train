// The getJson pattern of lib/api/pairs.ts (base URL fallback, 10 s timeout, keeps the API's `detail` text),
// copied rather than imported so the /pairs client stays untouched.
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

const DEFAULT_TIMEOUT_MS = 10_000;

/** The caller's signal and the 10 s timeout, either one aborting the request. */
function withTimeout(signal: AbortSignal | undefined): AbortSignal {
  const timeout = AbortSignal.timeout(DEFAULT_TIMEOUT_MS);
  if (!signal) return timeout;
  const both = new AbortController();
  const stop = (s: AbortSignal) => both.abort(s.reason);
  if (signal.aborted) stop(signal);
  signal.addEventListener("abort", () => stop(signal), { once: true });
  timeout.addEventListener("abort", () => stop(timeout), { once: true });
  return both.signal;
}

/** GET a JSON body. `signal` aborts the request (a superseded one); the error then has the name "AbortError". */
export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  try {
    const res = await fetch(`${API_BASE_URL}${path}`, {
      signal: withTimeout(signal),
    });
    if (!res.ok) {
      let detail = "";
      try {
        const body = (await res.json()) as { detail?: unknown };
        if (typeof body.detail === "string") detail = `: ${body.detail}`;
      } catch {
        // Body was not JSON: keep the status code alone.
      }
      throw new Error(`API request failed: ${path} -> ${res.status}${detail}`);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof Error && err.name === "TimeoutError") {
      throw new Error(`API request timed out after ${DEFAULT_TIMEOUT_MS}ms: ${path}`);
    }
    throw err;
  }
}
