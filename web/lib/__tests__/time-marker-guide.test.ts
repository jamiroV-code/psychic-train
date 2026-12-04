import { describe, expect, it, vi } from "vitest";
import { createTimeMarkerGuideStore } from "@/lib/time-marker-guide";

describe("TimeMarkerGuideStore", () => {
  it("starts disarmed with null cursor and notifies subscribers on arm, cursor, and disarm", () => {
    const store = createTimeMarkerGuideStore();
    expect(store.getState()).toEqual({ armed: false, cursorMs: null });

    const seen: { armed: boolean; cursorMs: number | null }[] = [];
    const unsubscribe = store.subscribe((state) => seen.push(state));

    store.setArmed(true);
    expect(store.getState()).toEqual({ armed: true, cursorMs: null });

    const ts = Date.parse("2026-11-27T12:00:00.250Z");
    store.setCursor(ts);
    expect(store.getState()).toEqual({ armed: true, cursorMs: ts });

    // Identical cursor is a no-op (no redundant emit).
    store.setCursor(ts);
    expect(seen).toHaveLength(2);

    // Non-finite cursor normalizes to null.
    store.setCursor(Number.NaN);
    expect(store.getState()).toEqual({ armed: true, cursorMs: null });

    // Disarming clears cursorMs too.
    store.setCursor(ts);
    store.setArmed(false);
    expect(store.getState()).toEqual({ armed: false, cursorMs: null });

    unsubscribe();
    store.setArmed(true);
    expect(seen).toHaveLength(5);
  });

  it("never touches secure-context-only Web APIs", () => {
    const randomUUID = vi.fn();
    vi.stubGlobal("crypto", { randomUUID });
    try {
      const store = createTimeMarkerGuideStore();
      store.setArmed(true);
      store.setCursor(Date.parse("2026-11-27T12:00:00Z"));
      store.setArmed(false);
      expect(randomUUID).not.toHaveBeenCalled();
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
