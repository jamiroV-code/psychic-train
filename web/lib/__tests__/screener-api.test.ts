import { afterEach, describe, expect, it, vi } from "vitest";
import { createScreenerClient, fetchChartView, fetchScreenerBoard } from "@/lib/api/screener";

afterEach(() => { vi.unstubAllGlobals(); });
describe("board request resolution boundary", () => {
  it("omits unresolved equity interval but preserves explicit unsupported requests", async () => {
    const urls: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      urls.push(url);
      return new Response(JSON.stringify({ timeframe: url.includes("timeframe=4h") ? "4h" : "1d", coins: [], available_timeframes: ["1d", "1w"], cash_sessions: {} }), { status: 200 });
    }));
    const client = createScreenerClient("/api/equities");
    await client.fetchBoard();
    await client.fetchBoard("4h");
    expect(new URL(urls[0]).search).toBe("");
    expect(new URL(urls[1]).searchParams.get("timeframe")).toBe("4h");
    expect(new URL(urls[1]).searchParams.has("requested_timeframe")).toBe(false);
    await fetchScreenerBoard();
    expect(new URL(urls[2]).searchParams.get("timeframe")).toBe("4h");
  });
  it("encodes chart symbols as one path segment and never hides HTTP failure", async () => {
    const fetch = vi.fn(async (_url: string) => new Response("unavailable", { status: 503 }));
    vi.stubGlobal("fetch", fetch);
    await expect(fetchChartView("A/B", "1h")).rejects.toThrow(/503/);
    expect(new URL(fetch.mock.calls[0][0]).pathname).toBe("/api/screener/A%2FB/chart");
    expect(new URL(fetch.mock.calls[0][0]).search).toBe("?timeframe=1h");
  });
  it("distinguishes timeout from malformed successful payloads", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new DOMException("expired", "TimeoutError"); }));
    await expect(fetchChartView("BTC", "4h")).rejects.toThrow(/timed out after 10000ms/);
    vi.stubGlobal("fetch", vi.fn(async () => new Response("{", { status: 200 })));
    await expect(fetchChartView("BTC", "4h")).rejects.toBeInstanceOf(SyntaxError);
  });
});
