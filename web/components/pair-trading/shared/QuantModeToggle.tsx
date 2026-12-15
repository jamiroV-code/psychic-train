"use client";

// Quant Mode pill (UI spec 4.3; UI-45). `aria-pressed` states the mode. On mount it applies the stored choice (a client
// navigation into the section, where the layout's boot script does not run again); on unmount it removes the
// attribute, so no other route is affected. The `q` key toggles it through the section keymap (SectionKeys).
//
// The FreshnessStrip's lines fold behind the count button here, which opens them again (the strip itself is untouched;
// the schema-drift alert is never folded). In Quant Mode it keeps only its bar line. Otherwise only its two fixed
// lines that explain the clock (zone and help) fold, so the shell rows stay one line high (4.1, PT-UI-2a); the bar
// and the alert items stay in view.
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import {
  applyStoredQuantMode, clearQuantMode, quantModeOn, setQuantMode, subscribeQuantMode,
} from "@/lib/pair-trading/quant-mode";

export function useQuantMode(): boolean {
  return useSyncExternalStore(subscribeQuantMode, quantModeOn, () => false);
}

/** Lines of the section's FreshnessStrip that fold: every line but the bar in Quant Mode, the zone and help lines
 *  otherwise (the bar and every alert role always stay). */
const FOLDED_QUANT = ".freshness-strip__items .freshness-strip__item, .freshness-strip__zone, .freshness-strip__help";
const FOLDED_NORMAL = ".freshness-strip__zone, .freshness-strip__help";

function FoldedCount({ section, quant }: { section: HTMLElement | null; quant: boolean }) {
  const [count, setCount] = useState(0);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const strip = section?.querySelector<HTMLElement>("[data-testid='freshness-strip']");
    if (!strip) return;
    const read = () => setCount(strip.querySelectorAll(quant ? FOLDED_QUANT : FOLDED_NORMAL).length);
    read();
    const mo = new MutationObserver(read);
    mo.observe(strip, { childList: true, subtree: true });
    return () => mo.disconnect();
  }, [section, quant]);
  useEffect(() => {
    if (!section) return;
    if (open) section.dataset.qmStrip = "open";
    else delete section.dataset.qmStrip;
  }, [open, section]);
  if (!count) return null;
  return (
    <button type="button" className="pt-qm-fold" aria-expanded={open} data-testid="pt-qm-fold"
            onClick={() => setOpen((v) => !v)}>
      {open ? "Fewer freshness lines" : `Freshness lines (${count})`}
    </button>
  );
}

export function QuantModeToggle() {
  const on = useQuantMode();
  const [section, setSection] = useState<HTMLElement | null>(null);
  const anchor = useCallback((el: HTMLElement | null) => setSection(el?.closest<HTMLElement>(".pt-section") ?? null), []);
  useEffect(() => {
    applyStoredQuantMode();
    return clearQuantMode;
  }, []);
  return (
    <span className="pt-qm" ref={anchor}>
      <button type="button" className="pt-qm-pill" aria-pressed={on} data-testid="pt-quant-mode"
              onClick={() => setQuantMode(!on)}>
        Quant mode
      </button>
      <FoldedCount section={section} quant={on} />
    </span>
  );
}
