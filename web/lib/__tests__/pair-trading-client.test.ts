import { afterEach, describe, expect, it, vi } from "vitest";
import { DEFAULT_TIMEOUT_MS, PairTradingFetchError, getJson } from "@/lib/api/pair-trading/client";

const fetchMock = vi.fn();
vi.stubGlobal("fetch", fetchMock);

/** A fetch that never answers until its signal aborts, as a hung server. */
function hang() {
  fetchMock.mockImplementation((_url: string, init: RequestInit) => {
    const { promise, reject } = Promise.withResolvers<Response>();
    init.signal?.addEventListener("abort", () => reject(init.signal?.reason));
    return promise;
  });
}

async function caught(p: Promise<unknown>): Promise<unknown> {
  try {
    await p;
  } catch (err) {
    return err;
  }
  throw new Error("expected a rejection");
}

describe("getJson typed errors (UI-55, D-P1-4, D-P1-5)", () => {
  afterEach(() => {
    fetchMock.mockReset();
    vi.useRealTimers();
  });

  it("returns the body", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ a: 1 }), { status: 200 }));
    expect(await getJson("/api/x")).toEqual({ a: 1 });
  });

  it("an HTTP error is kind http with its status and detail; the message keeps the text of before", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ detail: "no such pair" }), { status: 422 }));
    const err = await caught(getJson("/api/pair-trading/pair"));
    expect(err).toBeInstanceOf(PairTradingFetchError);
    expect(err).toMatchObject({ kind: "http", path: "/api/pair-trading/pair", status: 422, detail: "no such pair",
                                timeoutMs: DEFAULT_TIMEOUT_MS });
    expect((err as Error).message).toBe("API request failed: /api/pair-trading/pair -> 422: no such pair");
  });

  it("a coded refusal ({code, message}) keeps its code as the detail, so a view can phrase it", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ detail: { code: "cohort_too_large", message: "x" } }),
                                             { status: 422 }));
    const err = (await caught(getJson("/api/x"))) as PairTradingFetchError;
    expect(err).toMatchObject({ kind: "http", status: 422, detail: "cohort_too_large" });
    expect(err.message).toContain("cohort_too_large");
  });

  it("an HTTP error without a JSON body keeps the status alone", async () => {
    fetchMock.mockResolvedValue(new Response("oops", { status: 503 }));
    const err = (await caught(getJson("/api/x"))) as PairTradingFetchError;
    expect(err).toMatchObject({ kind: "http", status: 503, detail: null });
    expect(err.message).toBe("API request failed: /api/x -> 503");
  });

  it("the default time limit is still 10 s, and a timeout is kind timeout", async () => {
    vi.useFakeTimers();
    hang();
    const p = caught(getJson("/api/slow"));
    await vi.advanceTimersByTimeAsync(DEFAULT_TIMEOUT_MS - 1);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(1);
    const err = (await p) as PairTradingFetchError;
    expect(DEFAULT_TIMEOUT_MS).toBe(10_000);
    expect(err).toMatchObject({ kind: "timeout", path: "/api/slow", status: null, timeoutMs: 10_000 });
    expect(err.message).toBe("API request timed out after 10000ms: /api/slow");
  });

  it("takes a per-call time limit in the options form", async () => {
    vi.useFakeTimers();
    hang();
    const p = caught(getJson("/api/slow", { timeoutMs: 2000 }));
    await vi.advanceTimersByTimeAsync(2000);
    expect(await p).toMatchObject({ kind: "timeout", timeoutMs: 2000 });
  });

  it("a network failure is kind network and keeps the underlying text as its message", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const err = (await caught(getJson("/api/x"))) as PairTradingFetchError;
    expect(err).toMatchObject({ kind: "network", status: null, detail: "Failed to fetch" });
    expect(err.message).toBe("Failed to fetch");
  });

  it("a caller's abort, by signal or in the options, is rethrown as an AbortError, not a fetch error", async () => {
    for (const form of ["signal", "options"] as const) {
      hang();
      const ctl = new AbortController();
      const p = caught(getJson("/api/x", form === "signal" ? ctl.signal : { signal: ctl.signal }));
      ctl.abort();
      const err = await p;
      expect(err).not.toBeInstanceOf(PairTradingFetchError);
      expect((err as Error).name).toBe("AbortError");
    }
  });
});
