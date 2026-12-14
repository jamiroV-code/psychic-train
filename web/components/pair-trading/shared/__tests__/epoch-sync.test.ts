import { describe, expect, it, vi } from "vitest";
import { createEpochSync, type FrameScheduler } from "@/components/pair-trading/shared/epoch-sync";

function fakeFrames() {
  const queue = new Map<number, () => void>();
  let id = 0;
  const frames: FrameScheduler = {
    request: (cb) => { queue.set(++id, cb); return id; },
    cancel: (n) => { queue.delete(n); },
  };
  const tick = () => { const cbs = [...queue.values()]; queue.clear(); cbs.forEach((cb) => cb()); };
  return { frames, tick, pending: () => queue.size };
}

describe("createEpochSync (UI-7, UI spec 6.3)", () => {
  it("delivers every change of one frame together, in the next frame", () => {
    const f = fakeFrames();
    const bus = createEpochSync({}, f.frames);
    const seen = vi.fn();
    bus.subscribe(seen);
    bus.set({ cursorMs: 1_000 });
    bus.set({ cursorMs: 2_000, anchorMs: 500 });
    expect(seen).not.toHaveBeenCalled();
    expect(f.pending()).toBe(1);
    f.tick();
    expect(seen).toHaveBeenCalledTimes(1);
    expect(seen).toHaveBeenCalledWith({ rangeMs: null, cursorMs: 2_000, anchorMs: 500, asofMs: null });
  });

  it("takes integer UTC milliseconds only", () => {
    const bus = createEpochSync({}, fakeFrames().frames);
    expect(() => bus.set({ cursorMs: 1.5 })).toThrow(RangeError);
    expect(() => bus.set({ asofMs: Number.NaN })).toThrow(RangeError);
    expect(() => bus.set({ rangeMs: [0, 1e20] })).toThrow(RangeError);
    expect(() => createEpochSync({ anchorMs: 0.1 })).toThrow(RangeError);
    bus.set({ cursorMs: null, rangeMs: [Date.UTC(2026, 0, 1), Date.UTC(2026, 11, 1)] });
    expect(bus.get().rangeMs).toEqual([Date.UTC(2026, 0, 1), Date.UTC(2026, 11, 1)]);
  });

  it("an unsubscribed listener hears nothing; dispose cancels the pending frame", () => {
    const f = fakeFrames();
    const bus = createEpochSync({}, f.frames);
    const a = vi.fn();
    const off = bus.subscribe(a);
    off();
    bus.set({ cursorMs: 1 });
    expect(f.pending()).toBe(0);
    const b = vi.fn();
    bus.subscribe(b);
    bus.set({ cursorMs: 2 });
    bus.dispose();
    f.tick();
    expect(a).not.toHaveBeenCalled();
    expect(b).not.toHaveBeenCalled();
  });

  it("uses requestAnimationFrame by default", () => {
    const raf = vi.spyOn(window, "requestAnimationFrame").mockImplementation(() => 7);
    const bus = createEpochSync();
    bus.subscribe(() => {});
    bus.set({ cursorMs: 3 });
    expect(raf).toHaveBeenCalledTimes(1);
    raf.mockRestore();
  });
});
