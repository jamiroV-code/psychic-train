"use client";

// Wide tables on a phone or tablet (19-12-26: tables cut at the right edge with nothing saying more columns follow).
// Every sideways-scrolling box of the section (`.pt-table-scroll`, `.pt-pair-scroll`, `.pt-scroll-region`,
// `.pt-matrix-wrap`) gets `data-more` = "right", "left" or "both" while it holds more than it shows; the CSS draws a
// fading edge and a "more columns" note on that side. Set from the boxes' own sizes and scroll position, nothing else.
import { useEffect } from "react";

export const SCROLL_BOXES = ".pt-table-scroll, .pt-pair-scroll, .pt-scroll-region, .pt-matrix-wrap";

/** Which sides of a box hold more than it shows. */
export function moreSides(el: { scrollLeft: number; scrollWidth: number; clientWidth: number }): "" | "left" | "right" | "both" {
  const left = el.scrollLeft > 1;
  const right = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
  return left && right ? "both" : left ? "left" : right ? "right" : "";
}

function mark(el: HTMLElement) {
  const m = moreSides(el);
  if (m) el.dataset.more = m;
  else delete el.dataset.more;
}

export function ScrollHints() {
  useEffect(() => {
    const root = document.querySelector<HTMLElement>(".pt-section");
    if (!root || typeof ResizeObserver === "undefined") return;
    const seen = new WeakSet<HTMLElement>();
    const ro = new ResizeObserver((entries) => entries.forEach((e) => mark(e.target as HTMLElement)));
    const onScroll = (e: Event) => {
      const el = e.target as HTMLElement;
      if (el instanceof HTMLElement && el.matches(SCROLL_BOXES)) mark(el);
    };
    const scan = () => {
      for (const el of root.querySelectorAll<HTMLElement>(SCROLL_BOXES)) {
        if (!seen.has(el)) {
          seen.add(el);
          ro.observe(el);
          if (el.firstElementChild) ro.observe(el.firstElementChild);
        }
        mark(el);
      }
    };
    scan();
    let queued = 0;
    const later = () => { if (!queued) queued = requestAnimationFrame(() => { queued = 0; scan(); }); };
    const mo = new MutationObserver(later);
    mo.observe(root, { childList: true, subtree: true });
    root.addEventListener("scroll", onScroll, true);
    return () => {
      ro.disconnect();
      mo.disconnect();
      cancelAnimationFrame(queued);
      root.removeEventListener("scroll", onScroll, true);
    };
  }, []);
  return null;
}
