import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { PairTradingFetchError } from "@/lib/api/pair-trading/client";
import { ASK_AGAIN_MAX_MS, ASK_AGAIN_MS, useAskAgain } from "@/lib/pair-trading/use-ask-again";

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

function setup() {
  const again = vi.fn();
  return { again, ask: renderHook(() => useAskAgain(again)).result.current };
}

it("asks once per stand-in answer, waits longer each time in a row, and stops at the current one", () => {
  const { again, ask } = setup();
  ask.answered("a", { refreshing: true });
  vi.advanceTimersByTime(ASK_AGAIN_MS * 3);
  expect(again).toHaveBeenCalledTimes(1);
  ask.answered("a", { refreshing: true });
  vi.advanceTimersByTime(ASK_AGAIN_MS);
  expect(again).toHaveBeenCalledTimes(1);
  vi.advanceTimersByTime(ASK_AGAIN_MS);
  expect(again).toHaveBeenCalledTimes(2);
  ask.answered("a", { refreshing: false });
  vi.advanceTimersByTime(ASK_AGAIN_MAX_MS * 2);
  expect(again).toHaveBeenCalledTimes(2);
});

it("tries a failed re-ask again, but never a refused one or another selection's", () => {
  const { again, ask } = setup();
  ask.answered("a", { refreshing: true });
  vi.advanceTimersByTime(ASK_AGAIN_MS);
  ask.failed("a", new Error("network"));
  vi.advanceTimersByTime(ASK_AGAIN_MS * 2);
  expect(again).toHaveBeenCalledTimes(2);
  ask.failed("b", new Error("network"));
  ask.failed("a", new PairTradingFetchError({ kind: "http", path: "/x", status: 422, timeoutMs: 1 }, "refused"));
  vi.advanceTimersByTime(ASK_AGAIN_MAX_MS * 2);
  expect(again).toHaveBeenCalledTimes(2);
});

it("asks nothing once the request effect is cleaned up", () => {
  const { again, ask } = setup();
  ask.answered("a", { refreshing: true });
  ask.stop();
  vi.advanceTimersByTime(ASK_AGAIN_MAX_MS * 2);
  expect(again).not.toHaveBeenCalled();
});
