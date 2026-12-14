// Section keymap (UI spec 8.7). A registry: each slice registers the keys whose action it ships, so no key does
// nothing (PT-UI-1 PLAN D-P1-2), and the key list shows only registered keys.
//
// Rules: single-key shortcuts (no Ctrl, Cmd or Alt) are off while a text field or a dialog has focus, and they can be
// turned off on the key list's "Single-key shortcuts" switch, remembered per device (SC 2.1.4). A sequence ("g s")
// is two single keys pressed within SEQUENCE_MS.

export const SINGLE_KEYS_KEY = "pt.singleKeys";
export const SEQUENCE_MS = 1000;

export interface KeyBinding {
  /** "x", "?", "g s" (a sequence) or "mod+k" (Ctrl on Windows and Linux, Cmd on macOS). */
  keys: string;
  /** What the key does, as the key list prints it. */
  label: string;
  /** Called when the key matches. Return false when the key does not apply here (it then passes through). */
  run: (e: KeyboardEvent) => boolean | void;
}

export interface Keymap {
  register: (b: KeyBinding) => () => void;
  bindings: () => readonly KeyBinding[];
  /** Handle one keydown; true when a binding took it (the event is then prevented). */
  handle: (e: KeyboardEvent) => boolean;
  singleKeysOn: () => boolean;
  setSingleKeys: (on: boolean) => void;
  subscribe: (listener: () => void) => () => void;
}

const EDITABLE = "input, textarea, select, [contenteditable=''], [contenteditable='true']";
const DIALOG = "[role='dialog'], [role='alertdialog'], dialog";

/** True when focus sits in a text field or a dialog, where single keys must type or stay inside. */
export function singleKeysBlocked(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  const editable = target.closest(EDITABLE);
  const textInput = editable instanceof HTMLInputElement
    ? !["checkbox", "radio", "button", "submit", "reset", "range", "color"].includes(editable.type) : editable !== null;
  return textInput || target.closest(DIALOG) !== null;
}

function isSingle(keys: string): boolean {
  return !keys.startsWith("mod+");
}

function readSingleKeys(): boolean {
  try {
    return localStorage.getItem(SINGLE_KEYS_KEY) !== "false";
  } catch {
    return true;
  }
}

export function createKeymap(now: () => number = () => Date.now()): Keymap {
  // Replaced on every change, so `bindings()` is a stable snapshot for useSyncExternalStore.
  let list: readonly KeyBinding[] = [];
  const listeners = new Set<() => void>();
  let single = readSingleKeys();
  let pending: { key: string; at: number } | null = null;
  const notify = () => listeners.forEach((l) => l());

  const tryRun = (keys: string, e: KeyboardEvent) => {
    for (const b of list) if (b.keys === keys && b.run(e) !== false) return true;
    return false;
  };

  return {
    register(b) {
      list = [...list, b];
      notify();
      return () => {
        list = list.filter((x) => x !== b);
        notify();
      };
    },
    bindings: () => list,
    singleKeysOn: () => single,
    setSingleKeys(on) {
      single = on;
      try {
        localStorage.setItem(SINGLE_KEYS_KEY, on ? "true" : "false");
      } catch {
        // Kept for this page when browser storage is unavailable.
      }
      notify();
    },
    subscribe(l) {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    handle(e) {
      if (e.defaultPrevented || e.isComposing) return false;
      const key = e.key.length === 1 ? e.key.toLowerCase() : e.key;
      if ((e.ctrlKey || e.metaKey) && !e.altKey) {
        const took = tryRun(`mod+${key}`, e);
        if (took) e.preventDefault();
        return took;
      }
      if (e.ctrlKey || e.metaKey || e.altKey || !single || singleKeysBlocked(e.target)) {
        pending = null;
        return false;
      }
      const shown = e.key === "?" ? "?" : key;
      if (pending && now() - pending.at <= SEQUENCE_MS) {
        const seq = `${pending.key} ${shown}`;
        pending = null;
        if (tryRun(seq, e)) {
          e.preventDefault();
          return true;
        }
      }
      pending = null;
      if (list.some((b) => isSingle(b.keys) && b.keys.startsWith(`${shown} `))) {
        pending = { key: shown, at: now() };
        e.preventDefault();
        return true;
      }
      const took = tryRun(shown, e);
      if (took) e.preventDefault();
      return took;
    },
  };
}

/** "mod+k" as the device writes it: "Ctrl+K", or "⌘K" on macOS. */
export function keyLabel(keys: string, mac: boolean): string {
  if (!keys.startsWith("mod+")) return keys;
  const k = keys.slice(4).toUpperCase();
  return mac ? `⌘${k}` : `Ctrl+${k}`;
}
