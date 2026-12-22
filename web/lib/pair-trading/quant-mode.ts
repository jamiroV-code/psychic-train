// Quant Mode (UI spec 4.3, owner decision QU-6): a device preference, not view state, so it never enters the URL.
// The section sets `data-quant-mode` on <html>; pair-trading.css keys every rule on it at >= 1024 px. The section
// removes the attribute when it unmounts, so no other route is affected. Quant Steps 3 and 4 move the switch into a
// site-wide provider and keep this attribute name, the storage key and the CSS.

export const QUANT_MODE_KEY = "pt.quantMode";
export const QUANT_MODE_ATTR = "data-quant-mode";

/** Runs at the top of the section layout, before the section paints: applies the stored choice. */
export const QUANT_MODE_BOOT_SCRIPT = `(()=>{let q="false";try{if(localStorage.getItem(${escapeUnsafeJson(QUANT_MODE_KEY)})==="true")q="true"}catch{}document.documentElement.setAttribute(${escapeUnsafeJson(QUANT_MODE_ATTR)},q)})()`;

function escapeUnsafeJson(value: string): string {
  const chars: Record<string, string> = { "<": "\\u003C", ">": "\\u003E", "/": "\\u002F", "\\": "\\u005C", "\u2028": "\\u2028", "\u2029": "\\u2029" };
  return JSON.stringify(value).replace(/[<>\\/\u2028\u2029]/g, (char) => chars[char] ?? char);
}

const listeners = new Set<() => void>();

export function readStoredQuantMode(): boolean {
  try {
    return localStorage.getItem(QUANT_MODE_KEY) === "true";
  } catch {
    return false;
  }
}

/** The mode now in force: the attribute on <html>. */
export function quantModeOn(): boolean {
  return typeof document !== "undefined" && document.documentElement.getAttribute(QUANT_MODE_ATTR) === "true";
}

/** Set the mode on <html>, remember it on this device and tell the subscribers. */
export function setQuantMode(on: boolean): void {
  document.documentElement.setAttribute(QUANT_MODE_ATTR, on ? "true" : "false");
  try {
    localStorage.setItem(QUANT_MODE_KEY, on ? "true" : "false");
  } catch {
    // The current page still switches when browser storage is unavailable.
  }
  listeners.forEach((l) => l());
}

/** Apply the stored choice (a client navigation into the section, where the boot script does not run again). */
export function applyStoredQuantMode(): void {
  document.documentElement.setAttribute(QUANT_MODE_ATTR, readStoredQuantMode() ? "true" : "false");
  listeners.forEach((l) => l());
}

/** Leaving the section: the attribute goes, the stored choice stays. */
export function clearQuantMode(): void {
  document.documentElement.removeAttribute(QUANT_MODE_ATTR);
  listeners.forEach((l) => l());
}

export function subscribeQuantMode(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
