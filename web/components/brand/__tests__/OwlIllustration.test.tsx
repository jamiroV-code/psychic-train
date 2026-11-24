import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from "vitest";
import { OwlIllustration } from "@/components/brand/OwlIllustration";

type Motion = {
  finish: () => void;
  finished: Promise<void>;
  cancel: Mock<() => void>;
};

const originalAnimate = Object.getOwnPropertyDescriptor(Element.prototype, "animate");
let motions: Motion[];
let preference: EventTarget & { matches: boolean };
let offscreen: boolean;
let animate: Mock<(keyframes: Keyframe[], options: KeyframeAnimationOptions) => Animation>;

beforeEach(() => {
  motions = [];
  offscreen = false;
  preference = Object.assign(new EventTarget(), { matches: false });
  vi.stubGlobal("matchMedia", vi.fn(() => preference));
  // Exercise the event-based visibility path even without IntersectionObserver.
  vi.stubGlobal("IntersectionObserver", undefined);
  const getComputedStyle = window.getComputedStyle.bind(window);
  vi.spyOn(window, "getComputedStyle").mockImplementation((element, pseudo) => {
    const style = getComputedStyle(element, pseudo);
    // JSDOM leaves the initial opacity empty; keep the full style API for a11y.
    if (!style.opacity) style.opacity = "1";
    return style;
  });
  vi.spyOn(SVGSVGElement.prototype, "getBoundingClientRect").mockImplementation(() => ({
    width: 240, height: 240, x: 0, y: offscreen ? -241 : 0,
    top: offscreen ? -241 : 0, bottom: offscreen ? -1 : 240, left: 0, right: 240,
    toJSON: () => ({}),
  }));
  animate = vi.fn<(keyframes: Keyframe[], options: KeyframeAnimationOptions) => Animation>(() => {
    const { promise: finished, resolve: finish, reject } = Promise.withResolvers<void>();
    const motion = { finish, finished, cancel: vi.fn(() => reject(new DOMException("Cancelled", "AbortError"))) };
    motions.push(motion);
    return motion as unknown as Animation;
  });
  Object.defineProperty(Element.prototype, "animate", { configurable: true, writable: true, value: animate });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  if (originalAnimate) Object.defineProperty(Element.prototype, "animate", originalAnimate);
  else Reflect.deleteProperty(Element.prototype, "animate");
});

function play() {
  fireEvent.click(screen.getByRole("button", { name: "Play owl animation" }));
}

describe("opt-in owl motion", () => {
  it("starts only on demand and restores controls after completion", async () => {
    render(<OwlIllustration />);
    expect(animate).not.toHaveBeenCalled();
    play();
    expect(screen.getByRole("button", { name: "Stop owl animation" })).toBeEnabled();
    await act(async () => { motions.forEach((motion) => motion.finish()); });
    expect(motions.every((motion) => motion.cancel.mock.calls.length === 1)).toBe(true);
    expect(screen.getByRole("button", { name: "Stop owl animation" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Play owl animation" })).toBeEnabled();
  });

  it("cancels the old run on replay and ignores its already-queued completion", async () => {
    render(<OwlIllustration />);
    play();
    await act(async () => {
      motions.forEach((motion) => motion.finish());
      fireEvent.click(screen.getByRole("button", { name: "Replay owl animation" }));
    });
    expect(motions).toHaveLength(4);
    expect(motions[0].cancel).toHaveBeenCalledTimes(1);
    expect(motions[1].cancel).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Stop owl animation" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Stop owl animation" }));
    expect(motions[2].cancel).toHaveBeenCalledTimes(1);
    expect(motions[3].cancel).toHaveBeenCalledTimes(1);
  });

  it.each(["offscreen", "hidden", "reduced"])("cancels immediately when %s", (reason) => {
    render(<OwlIllustration />);
    play();
    act(() => {
      if (reason === "offscreen") {
        offscreen = true;
        window.dispatchEvent(new Event("scroll"));
      } else if (reason === "hidden") {
        vi.spyOn(document, "hidden", "get").mockReturnValue(true);
        document.dispatchEvent(new Event("visibilitychange"));
      } else {
        preference.matches = true;
        preference.dispatchEvent(new Event("change"));
      }
    });
    expect(motions.every((motion) => motion.cancel.mock.calls.length === 1)).toBe(true);
    expect(screen.getByRole("button", { name: "Stop owl animation" })).toBeDisabled();
  });

  it("keeps reduced-motion users at rest and cancels active effects on unmount", () => {
    preference.matches = true;
    const first = render(<OwlIllustration />);
    expect(screen.getByRole("button", { name: "Play owl animation" })).toBeDisabled();
    expect(animate).not.toHaveBeenCalled();
    first.unmount();
    preference.matches = false;
    const second = render(<OwlIllustration />);
    play();
    second.unmount();
    expect(motions.every((motion) => motion.cancel.mock.calls.length === 1)).toBe(true);
  });
});
