import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SEQUENCE_MS, SINGLE_KEYS_KEY, createKeymap, keyLabel, singleKeysBlocked } from "@/lib/pair-trading/keymap";

function press(key: string, target: EventTarget = document.body, init: KeyboardEventInit = {}): KeyboardEvent {
  const e = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...init });
  Object.defineProperty(e, "target", { value: target });
  return e;
}

describe("keymap (UI-8, UI spec 8.7)", () => {
  let clock = 0;
  beforeEach(() => {
    localStorage.clear();
    document.body.innerHTML = "";
    clock = 0;
  });
  afterEach(() => localStorage.clear());

  it("runs a single key and prevents its default", () => {
    const km = createKeymap(() => clock);
    const run = vi.fn();
    km.register({ keys: "x", label: "Swap legs", run });
    const e = press("x");
    expect(km.handle(e)).toBe(true);
    expect(run).toHaveBeenCalledTimes(1);
    expect(e.defaultPrevented).toBe(true);
  });

  it("an unregistered key passes through", () => {
    const km = createKeymap(() => clock);
    km.register({ keys: "x", label: "Swap legs", run: vi.fn() });
    const e = press("j");
    expect(km.handle(e)).toBe(false);
    expect(e.defaultPrevented).toBe(false);
  });

  it("a sequence runs within the time limit and not after it", () => {
    const km = createKeymap(() => clock);
    const s = vi.fn();
    km.register({ keys: "g s", label: "Screen", run: s });
    km.handle(press("g"));
    clock += SEQUENCE_MS - 1;
    expect(km.handle(press("s"))).toBe(true);
    expect(s).toHaveBeenCalledTimes(1);
    km.handle(press("g"));
    clock += SEQUENCE_MS + 1;
    km.handle(press("s"));
    expect(s).toHaveBeenCalledTimes(1);
  });

  it("single keys are off in a text field and in a dialog; buttons and checkboxes do not block", () => {
    document.body.innerHTML = `<input id="t" type="text"><textarea id="a"></textarea><input id="c" type="checkbox">
      <div role="dialog"><button id="d">x</button></div><button id="b">b</button><div contenteditable="true" id="e"></div>`;
    const km = createKeymap(() => clock);
    const run = vi.fn();
    km.register({ keys: "q", label: "Quant Mode", run });
    for (const id of ["t", "a", "d", "e"]) {
      expect(singleKeysBlocked(document.getElementById(id))).toBe(true);
      expect(km.handle(press("q", document.getElementById(id)!))).toBe(false);
    }
    for (const id of ["c", "b"]) expect(km.handle(press("q", document.getElementById(id)!))).toBe(true);
    expect(run).toHaveBeenCalledTimes(2);
  });

  it("Ctrl/Cmd+K works in a text field; plain K does not run it", () => {
    document.body.innerHTML = `<input id="t" type="search">`;
    const km = createKeymap(() => clock);
    const run = vi.fn();
    km.register({ keys: "mod+k", label: "Jump to", run });
    expect(km.handle(press("k"))).toBe(false);
    expect(km.handle(press("k", document.getElementById("t")!, { ctrlKey: true }))).toBe(true);
    expect(km.handle(press("K", document.body, { metaKey: true }))).toBe(true);
    expect(run).toHaveBeenCalledTimes(2);
  });

  it("the switch turns single keys off, is remembered per device, and leaves Ctrl/Cmd+K on", () => {
    const km = createKeymap(() => clock);
    const q = vi.fn();
    const k = vi.fn();
    km.register({ keys: "q", label: "Quant Mode", run: q });
    km.register({ keys: "mod+k", label: "Jump to", run: k });
    km.setSingleKeys(false);
    expect(localStorage.getItem(SINGLE_KEYS_KEY)).toBe("false");
    expect(km.handle(press("q"))).toBe(false);
    expect(km.handle(press("k", document.body, { ctrlKey: true }))).toBe(true);
    const again = createKeymap(() => clock);
    expect(again.singleKeysOn()).toBe(false);
    expect(q).not.toHaveBeenCalled();
  });

  it("a binding that does not apply passes the key on; unregister removes it from the list", () => {
    const km = createKeymap(() => clock);
    const off = km.register({ keys: "l", label: "Set the focused row as long", run: () => false });
    expect(km.handle(press("l"))).toBe(false);
    expect(km.bindings().map((b) => b.keys)).toEqual(["l"]);
    off();
    expect(km.bindings()).toEqual([]);
  });

  it("? opens with Shift held", () => {
    const km = createKeymap(() => clock);
    const run = vi.fn();
    km.register({ keys: "?", label: "Key list", run });
    expect(km.handle(press("?", document.body, { shiftKey: true }))).toBe(true);
    expect(run).toHaveBeenCalled();
  });

  it("labels Ctrl+K and ⌘K", () => {
    expect(keyLabel("mod+k", false)).toBe("Ctrl+K");
    expect(keyLabel("mod+k", true)).toBe("⌘K");
    expect(keyLabel("g s", true)).toBe("g s");
  });
});
