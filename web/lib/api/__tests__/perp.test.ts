import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  confirmPerpModel,
  fetchPerpModels,
  fetchPerpSeries,
} from "@/lib/api/perp";

interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (reason?: unknown) => void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("perp API GET deduplication and mutation invalidation", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("(a) deduplicates two concurrent GETs of the same path into one fetch", async () => {
    const first = deferred<Response>();
    fetchMock.mockReturnValueOnce(first.promise);

    const p1 = fetchPerpModels();
    const p2 = fetchPerpModels();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    first.resolve(jsonResponse({ history_status: "ok", torn_tail: false, models: [{ id: "m1" }] }));
    const [r1, r2] = await Promise.all([p1, p2]);
    expect(r1).toEqual(r2);
    expect(r1.models).toEqual([{ id: "m1" }]);
  });

  it("(b) invalidates an in-flight GET when a POST mutation runs so a subsequent GET fetches fresh data", async () => {
    const staleGet = deferred<Response>();
    const freshGet = deferred<Response>();
    fetchMock
      .mockReturnValueOnce(staleGet.promise)
      .mockResolvedValueOnce(jsonResponse({ appended: true }))
      .mockReturnValueOnce(freshGet.promise);

    const beforeMutation = fetchPerpModels();
    await confirmPerpModel("m1", { model_version: "1", data_day: "2026-11-26", reading: "mora" });
    const afterMutation = fetchPerpModels();

    expect(fetchMock).toHaveBeenCalledTimes(3);

    freshGet.resolve(jsonResponse({ history_status: "ok", torn_tail: false, models: [{ id: "m1", state: "confirmed" }] }));
    staleGet.resolve(jsonResponse({ history_status: "ok", torn_tail: false, models: [{ id: "m1", state: "pending" }] }));

    const [staleRes, freshRes] = await Promise.all([beforeMutation, afterMutation]);
    expect(staleRes.models).toEqual([{ id: "m1", state: "pending" }]);
    expect(freshRes.models).toEqual([{ id: "m1", state: "confirmed" }]);
  });

  it("(c) invalidates an in-flight GET even when the POST mutation fails", async () => {
    const staleGet = deferred<Response>();
    const freshGet = deferred<Response>();
    fetchMock
      .mockReturnValueOnce(staleGet.promise)
      .mockResolvedValueOnce(jsonResponse({ detail: "perp_suggestion_changed" }, 409))
      .mockReturnValueOnce(freshGet.promise);

    const beforeMutation = fetchPerpModels();
    await expect(
      confirmPerpModel("m1", { model_version: "1", data_day: "2026-11-26", reading: "mora" }),
    ).rejects.toThrow(/409/);
    const afterFailedMutation = fetchPerpModels();

    expect(fetchMock).toHaveBeenCalledTimes(3);

    staleGet.resolve(jsonResponse({ history_status: "ok", torn_tail: false, models: [{ id: "m1", version: "1" }] }));
    freshGet.resolve(jsonResponse({ history_status: "ok", torn_tail: false, models: [{ id: "m1", version: "2" }] }));

    const [staleRes, freshRes] = await Promise.all([beforeMutation, afterFailedMutation]);
    expect(staleRes.models).toEqual([{ id: "m1", version: "1" }]);
    expect(freshRes.models).toEqual([{ id: "m1", version: "2" }]);
  });

  it("(d) keeps different query strings as separate fetches", async () => {
    const btc = deferred<Response>();
    const eth = deferred<Response>();
    fetchMock.mockReturnValueOnce(btc.promise).mockReturnValueOnce(eth.promise);

    const pBtc = fetchPerpSeries("BTC");
    const pEth = fetchPerpSeries("ETH");
    expect(fetchMock).toHaveBeenCalledTimes(2);

    btc.resolve(jsonResponse({ symbol: "BTC", series: [] }));
    eth.resolve(jsonResponse({ symbol: "ETH", series: [] }));
    const [rBtc, rEth] = await Promise.all([pBtc, pEth]);
    expect(rBtc.symbol).toBe("BTC");
    expect(rEth.symbol).toBe("ETH");
  });
});
