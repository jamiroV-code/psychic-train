import { scriptString } from "@/lib/script-string";

export type Palette = "paper" | "dusk";

export const PALETTE_STORAGE_KEY = "justowling.palette";

/** Runs in the document head, before the shell can paint. */
export const PALETTE_BOOT_SCRIPT = `(()=>{let p="paper";try{const saved=localStorage.getItem(${scriptString(PALETTE_STORAGE_KEY)});if(saved==="paper"||saved==="dusk")p=saved}catch{}document.documentElement.dataset.palette=p})()`;

export function readPalette(): Palette {
  return document.documentElement.dataset.palette === "dusk" ? "dusk" : "paper";
}

/** Calls `onChange` whenever `<html data-palette>` changes; returns the unsubscribe (for `useSyncExternalStore`). */
export function subscribePalette(onChange: () => void): () => void {
  const mo = new MutationObserver(onChange);
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-palette"] });
  return () => mo.disconnect();
}

export function applyPalette(palette: Palette): void {
  document.documentElement.dataset.palette = palette;
  try {
    localStorage.setItem(PALETTE_STORAGE_KEY, palette);
  } catch {
    // The current session still works when browser storage is unavailable.
  }
}
