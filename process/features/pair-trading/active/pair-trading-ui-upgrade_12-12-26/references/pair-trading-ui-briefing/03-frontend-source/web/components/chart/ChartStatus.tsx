"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FocusEvent } from "react";
import { useLiveClock } from "@/components/screener/LiveProvider";
import { chartHealthDetails, chartStatusDetails } from "@/lib/chart-freshness";
import type { ChartHealth, ChartSeries, Timeframe } from "@/lib/types/screener";

export interface ChartStatusProps {
  chart?: ChartSeries;
  timeframe?: Timeframe;
  health?: ChartHealth | null;
  source?: string | null;
  asOf?: string | null;
  fetchedAt?: string | null;
  reason?: string | null;
  serverTime?: string | null;
  testId?: string;
}

const VIEWPORT_INSET_PX = 8;
const POPOVER_GAP_PX = 4;
const FALLBACK_WIDTH_PX = 290;
const FALLBACK_HEIGHT_PX = 120;

/** Native details provides keyboard/touch disclosure; JS clamps fixed popover inside viewport. */
export function ChartStatus({
  chart,
  timeframe,
  health,
  source,
  asOf,
  fetchedAt,
  reason,
  serverTime,
  testId = "chart-status",
}: ChartStatusProps) {
  const nowMs = useLiveClock();
  const detailsRef = useRef<HTMLDetailsElement>(null);
  const summaryRef = useRef<HTMLElement>(null);
  const detailRef = useRef<HTMLDivElement>(null);

  const [isOpen, setIsOpen] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);

  const active = isOpen || hovered || focused;

  const updatePosition = useCallback(() => {
    const summaryEl = summaryRef.current;
    const detailEl = detailRef.current;
    if (!summaryEl || !detailEl || typeof window === "undefined") return;

    const vw = window.innerWidth || 1024;
    const vh = window.innerHeight || 768;
    const sRect = summaryEl.getBoundingClientRect();
    const dRect = detailEl.getBoundingClientRect();

    const maxAvailW = Math.max(0, vw - VIEWPORT_INSET_PX * 2);
    const width = dRect.width > 0 ? Math.min(dRect.width, maxAvailW) : Math.min(FALLBACK_WIDTH_PX, maxAvailW);
    const height = dRect.height > 0 ? dRect.height : FALLBACK_HEIGHT_PX;

    const rawLeft = sRect.left + sRect.width / 2 - width / 2;
    const maxLeft = Math.max(VIEWPORT_INSET_PX, vw - width - VIEWPORT_INSET_PX);
    const left = Math.round(Math.min(Math.max(VIEWPORT_INSET_PX, rawLeft), maxLeft));

    let rawTop = sRect.bottom + POPOVER_GAP_PX;
    if (rawTop + height > vh - VIEWPORT_INSET_PX && sRect.top - POPOVER_GAP_PX - height >= VIEWPORT_INSET_PX) {
      rawTop = sRect.top - POPOVER_GAP_PX - height;
    }
    const maxTop = Math.max(VIEWPORT_INSET_PX, vh - height - VIEWPORT_INSET_PX);
    const top = Math.round(Math.min(Math.max(VIEWPORT_INSET_PX, rawTop), maxTop));

    detailEl.style.top = `${top}px`;
    detailEl.style.left = `${left}px`;
    setPos((prev) => (prev && prev.top === top && prev.left === left ? prev : { top, left }));
  }, []);

  useLayoutEffect(() => {
    if (!active) return;
    updatePosition();
    if (typeof requestAnimationFrame === "undefined") return;
    const raf = requestAnimationFrame(() => updatePosition());
    return () => cancelAnimationFrame(raf);
  }, [active, updatePosition]);

  useEffect(() => {
    if (!active || typeof window === "undefined") return;
    const onMove = () => updatePosition();
    window.addEventListener("resize", onMove);
    window.addEventListener("scroll", onMove, true);
    return () => {
      window.removeEventListener("resize", onMove);
      window.removeEventListener("scroll", onMove, true);
    };
  }, [active, updatePosition]);

  const state = chart
    ? chart.health?.state ?? (chart.available ? "warning" : "unavailable")
    : health?.state ?? "unavailable";
  const details = chart
    ? chartStatusDetails(chart, timeframe, nowMs)
    : chartHealthDetails(health, { source, asOf, fetchedAt, reason, serverTime }, nowMs);

  function handleBlurCapture(e: FocusEvent<HTMLDetailsElement>) {
    const next = e.relatedTarget as Node | null;
    if (!e.currentTarget.contains(next)) {
      setFocused(false);
    }
  }

  return (
    <details
      ref={detailsRef}
      className={`chart-status chart-status--${state}`}
      data-testid={testId}
      onToggle={() => {
        const openNow = detailsRef.current?.open ?? false;
        setIsOpen(openNow);
        if (openNow) updatePosition();
      }}
      onMouseEnter={() => {
        setHovered(true);
        updatePosition();
      }}
      onMouseLeave={() => setHovered(false)}
      onFocusCapture={() => {
        setFocused(true);
        updatePosition();
      }}
      onBlurCapture={handleBlurCapture}
    >
      <summary ref={summaryRef} aria-label={`Data ${state}: ${details}`} title={details}>
        <span className="chart-status__dot" aria-hidden="true" />
        <span className="visually-hidden">Data {state}</span>
      </summary>
      <div
        ref={detailRef}
        className="chart-status__detail"
        role="note"
        style={pos ? { top: `${pos.top}px`, left: `${pos.left}px` } : undefined}
      >
        {details}
      </div>
    </details>
  );
}
