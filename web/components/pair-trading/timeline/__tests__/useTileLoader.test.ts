// Tiled loading and the detail cache (frozen 10.3; TT-14, D1b-6).
import { describe, expect, it } from "vitest";
import { StrictMode } from "react";
import { act, renderHook, waitFor } from "@testing-library/react";
import { DetailCache, MISSING_PHRASE } from "@/components/pair-trading/timeline/detail-cache";
import { tilesCovering, useTileLoader, type Tile } from "@/components/pair-trading/timeline/useTileLoader";
import type { Win } from "@/components/pair-trading/timeline/layout";

const D = 86_400_000;
const RANGE: Win = { from: 0, to: 365 * D };

function harness(start: Win, strict = false) {
  const calls: { tile: Tile; signal: AbortSignal; resolve: (v: string) => void; reject: (e: Error) => void }[] = [];
  const loaded: string[] = [];
  const hook = renderHook(({ win, dataKey }) => useTileLoader<string>({
    window: win, range: RANGE, dataKey, enabled: true,
    load: (tile, signal) => {
      const { promise, resolve, reject } = Promise.withResolvers<string>();
      calls.push({ tile, signal, resolve, reject });
      return promise;
    },
    onLoad: (tile, v) => loaded.push(`${tile.index}:${v}`),
  }), { initialProps: { win: start, dataKey: "g1" }, ...(strict ? { wrapper: StrictMode } : {}) });
  return { calls, loaded, hook };
}

const idx = (calls: { tile: Tile }[]) => calls.map((c) => c.tile.index).sort((a, b) => a - b);

describe("tiles", () => {
  it("covers a span with aligned tiles of the window's width", () => {
    expect(tilesCovering(15 * D, 45 * D, RANGE, 30 * D).map((t) => t.index)).toEqual([0, 1]);
    expect(tilesCovering(-40 * D, 10 * D, RANGE, 30 * D).map((t) => t.index)).toEqual([0]);
  });
});

describe("useTileLoader (TT-14)", () => {
  it("loads the visible window ± one width; panning inside makes no request; leaving asks only adjacent tiles", async () => {
    const { calls, loaded, hook } = harness({ from: 60 * D, to: 90 * D });
    expect(idx(calls)).toEqual([1, 2, 3]);
    await act(async () => { calls.forEach((c) => c.resolve("ok")); });
    expect(loaded).toHaveLength(3);
    hook.rerender({ win: { from: 70 * D, to: 100 * D }, dataKey: "g1" });
    expect(calls).toHaveLength(3);
    hook.rerender({ win: { from: 85 * D, to: 115 * D }, dataKey: "g1" });
    expect(idx(calls.slice(3))).toEqual([4]);
  });

  it("a remount that keeps the hook's state (StrictMode, 19-12-26) asks again for what its cleanup aborted", async () => {
    const { calls, loaded } = harness({ from: 60 * D, to: 90 * D }, true);
    const live = calls.filter((c) => !c.signal.aborted);
    expect(idx(live)).toEqual([1, 2, 3]);     // before the fix every request was aborted and none asked again
    await act(async () => { live.forEach((c) => c.resolve("ok")); });
    expect(loaded).toHaveLength(3);
  });

  it("aborts a superseded request", () => {
    const { calls, hook } = harness({ from: 60 * D, to: 90 * D });
    hook.rerender({ win: { from: 300 * D, to: 330 * D }, dataKey: "g1" });
    expect(calls.slice(0, 3).every((c) => c.signal.aborted)).toBe(true);
    expect(calls.slice(3).some((c) => c.signal.aborted)).toBe(false);
  });

  it("a zoom asks for its own tier's tiles", () => {
    const { calls, hook } = harness({ from: 60 * D, to: 90 * D });
    hook.rerender({ win: { from: 70 * D, to: 80 * D }, dataKey: "g1" });
    expect(calls.slice(3).every((c) => c.tile.tier === 10 * D)).toBe(true);
    expect(calls.length).toBeGreaterThan(3);
  });

  it("an error keeps the loaded data and returns a dated note", async () => {
    const { calls, loaded, hook } = harness({ from: 60 * D, to: 90 * D });
    await act(async () => {
      calls[0].resolve("ok");
      calls[1].reject(new Error("API request failed"));
    });
    await waitFor(() => expect(hook.result.current?.message).toBe("API request failed"));
    expect(typeof hook.result.current?.at).toBe("number");
    expect(loaded).toEqual(["1:ok"]);
  });

  it("new data drops every tile and aborts what is in flight", () => {
    const { calls, hook } = harness({ from: 60 * D, to: 90 * D });
    hook.rerender({ win: { from: 60 * D, to: 90 * D }, dataKey: "g2" });
    expect(calls.slice(0, 3).every((c) => c.signal.aborted)).toBe(true);
    expect(idx(calls.slice(3))).toEqual([1, 2, 3]);
  });
});

describe("DetailCache", () => {
  it("evicts the least recently used past its size", () => {
    const c = new DetailCache<number>(3);
    ["a", "b", "c"].forEach((k, i) => c.set(k, i));
    expect(c.get("a")).toBe(0);
    c.set("d", 3);
    expect(c.get("b")).toBeUndefined();
    expect(c.size).toBe(3);
    expect(c.unknown(["a", "b", "c", "d"])).toEqual(["b"]);
  });

  it("holds 2,000 details by default and remembers ids the index no longer has", () => {
    const c = new DetailCache<number>();
    for (let i = 0; i < 2_500; i++) c.set(`e${i}`, i);
    expect(c.size).toBe(2_000);
    expect(c.get("e499")).toBeUndefined();
    c.markMissing(["e2499", "gone"]);
    expect(c.isMissing("gone") && c.isMissing("e2499")).toBe(true);
    expect(c.unknown(["gone", "e2400", "new"])).toEqual(["new"]);
    expect(MISSING_PHRASE).toBe("no longer in the index");
  });
});
