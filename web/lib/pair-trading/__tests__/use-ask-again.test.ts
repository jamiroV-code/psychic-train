import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ASK_AGAIN_MS, useAskAgain } from "@/lib/pair-trading/use-ask-again";

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

it("asks again after each answer that is being refreshed, and stops at the current one", () => {
  const again = vi.fn();
  const { rerender } = renderHook(({ d }) => useAskAgain(d, again), { initialProps: { d: { refreshing: true } } });
  vi.advanceTimersByTime(ASK_AGAIN_MS * 3);
  expect(again).toHaveBeenCalledTimes(1);
  rerender({ d: { refreshing: true } });
  vi.advanceTimersByTime(ASK_AGAIN_MS);
  expect(again).toHaveBeenCalledTimes(1);                     // the second wait in a row is twice as long
  vi.advanceTimersByTime(ASK_AGAIN_MS);
  expect(again).toHaveBeenCalledTimes(2);
  rerender({ d: { refreshing: false } });
  vi.advanceTimersByTime(ASK_AGAIN_MS * 3);
  expect(again).toHaveBeenCalledTimes(2);
});

it("tries again after a failed request that left the old answer on screen", () => {
  const again = vi.fn();
  const d = { refreshing: true };
  const { rerender } = renderHook(({ e }) => useAskAgain(d, again, e), { initialProps: { e: null as Error | null } });
  vi.advanceTimersByTime(ASK_AGAIN_MS);
  rerender({ e: new Error("timeout") });
  vi.advanceTimersByTime(ASK_AGAIN_MS * 2);
  expect(again).toHaveBeenCalledTimes(2);
});

it("asks nothing after the block is gone", () => {
  const again = vi.fn();
  const { unmount } = renderHook(() => useAskAgain({ refreshing: true }, again));
  unmount();
  vi.advanceTimersByTime(ASK_AGAIN_MS);
  expect(again).not.toHaveBeenCalled();
});
