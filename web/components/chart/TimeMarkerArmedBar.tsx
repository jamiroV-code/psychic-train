"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useOptionalChartMarkers } from "@/components/chart/ChartMarkersProvider";
import { formatDateTimeZone } from "@/lib/brussels-time";
import type { TimeMarkerGuideState } from "@/lib/time-marker-guide";

const WALL_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?$/;
const INTERACTIVE_SELECTOR =
  "input, textarea, select, button, a[href], summary, [contenteditable], [role='button'], [role='link'], [role='menuitem'], [role='tab']";

export interface TimeMarkerArmedBarProps {
  onPlaced?: (brusselsTime: string) => void;
}

/**
 * Sticky slim armed bar subscribing to guideStore only while placement mode is active.
 * Owns the capture-phase Enter/Escape listener strictly while armed.
 */
export function TimeMarkerArmedBar({ onPlaced }: TimeMarkerArmedBarProps) {
  const markers = useOptionalChartMarkers();
  const guideStore = markers?.guideStore ?? null;
  const [guide, setGuide] = useState<TimeMarkerGuideState>(() =>
    guideStore ? guideStore.getState() : { armed: false, cursorMs: null },
  );
  const barRef = useRef<HTMLDivElement>(null);
  const inFlightRef = useRef(false);
  const prevArmedRef = useRef(false);

  useEffect(() => {
    if (!guideStore) return;
    setGuide(guideStore.getState());
    return guideStore.subscribe((next) => setGuide(next));
  }, [guideStore]);

  useEffect(() => {
    if (guide.armed && !prevArmedRef.current) {
      barRef.current?.focus({ preventScroll: true });
    }
    prevArmedRef.current = guide.armed;
  }, [guide.armed]);

  const commit = useCallback(async () => {
    if (!markers || !guideStore) return;
    if (markers.pending || inFlightRef.current) return;
    const { armed, cursorMs } = guideStore.getState();
    if (!armed || cursorMs === null || !Number.isFinite(cursorMs)) return;
    const roundedMs = Math.round(cursorMs);
    const wallTime = new Date(roundedMs).toISOString().slice(0, 23);
    if (!WALL_RE.test(wallTime)) return;
    inFlightRef.current = true;
    try {
      const saved = await markers.create({ zone: "UTC", wall_time: wallTime });
      if (saved === true) {
        onPlaced?.(formatDateTimeZone(new Date(roundedMs)));
        guideStore.setArmed(false);
      }
    } finally {
      inFlightRef.current = false;
    }
  }, [markers, guideStore, onPlaced]);

  useEffect(() => {
    if (!guide.armed || !guideStore) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (
        event.repeat ||
        event.isComposing ||
        event.ctrlKey ||
        event.metaKey ||
        event.altKey ||
        event.shiftKey
      ) {
        return;
      }
      if (document.querySelector("dialog[open]")) return;
      if (event.target instanceof Element && event.target.closest(INTERACTIVE_SELECTOR)) return;

      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        guideStore.setArmed(false);
      } else if (event.key === "Enter") {
        event.preventDefault();
        event.stopPropagation();
        void commit();
      }
    };
    document.addEventListener("keydown", onKeyDown, true);
    return () => {
      document.removeEventListener("keydown", onKeyDown, true);
    };
  }, [guide.armed, guideStore, commit]);

  if (!markers || !guideStore || !guide.armed) return null;

  const hasCursor = guide.cursorMs !== null && Number.isFinite(guide.cursorMs);
  const readout = hasCursor
    ? formatDateTimeZone(new Date(guide.cursorMs as number))
    : "Move across a chart to position line";

  return (
    <div
      ref={barRef}
      tabIndex={-1}
      className="time-marker-armed-bar"
      data-testid="time-marker-armed-bar"
      role="region"
      aria-label="Interactive time marker placement"
    >
      <span className="time-marker-armed-bar__readout" data-testid="time-marker-guide-readout">
        {readout}
      </span>
      <span className="time-marker-armed-bar__hint">Press Enter to save, Escape to cancel</span>
      <div className="time-marker-armed-bar__actions">
        <button
          type="button"
          className="board-button"
          data-testid="time-marker-commit"
          disabled={!hasCursor || markers.pending}
          onClick={() => void commit()}
        >
          Place
        </button>
        <button
          type="button"
          className="board-button"
          data-testid="time-marker-cancel"
          onClick={() => guideStore.setArmed(false)}
        >
          Cancel
        </button>
      </div>
    </div>
  );
}
