"use client";

// Readout strip (frozen 3.10, UI spec 6.2; CR-UI-1). Its slots are written by `textContent` from the crosshair's
// frame, never by React (10.5): React renders the labels once and leaves the value spans empty. A slot with nothing
// to show reads its phrase, never a blank.
import { useMemo, useRef } from "react";

export interface ReadoutSlot {
  key: string;
  label: string | null;      // null: no visible label (the summary slot)
}

export interface Readout {
  register: (key: string, el: HTMLElement | null) => void;
  /** Write the given slots; `pointer` false marks the strip idle (lane slots hidden). */
  write: (values: Readonly<Record<string, string>>, pointer: boolean) => void;
}

export function useReadout(): Readout {
  const els = useRef(new Map<string, HTMLElement>());
  return useMemo<Readout>(() => ({
    register: (key, el) => {
      if (el) els.current.set(key, el);
      else els.current.delete(key);
    },
    write: (values, pointer) => {
      for (const [key, text] of Object.entries(values)) {
        const el = els.current.get(key);
        if (el && el.textContent !== text) el.textContent = text;
      }
      const strip = els.current.get("__strip");
      if (strip) strip.dataset.pointer = pointer ? "on" : "off";
    },
  }), []);
}

export function ReadoutStrip({ readout, slots, testId = "pt-readout-strip" }: {
  readout: Readout; slots: readonly ReadoutSlot[]; testId?: string;
}) {
  return (
    <div className="pt-readout-strip" data-testid={testId} data-pointer="off" ref={(el) => readout.register("__strip", el)}>
      {slots.map((s) => (
        <span key={s.key} className="pt-readout-strip__slot" data-slot-key={s.key}>
          {s.label && <span className="pt-readout-strip__label">{s.label}: </span>}
          <span className="pt-readout-strip__value" data-testid={`${testId}-${s.key}`} ref={(el) => readout.register(s.key, el)} />
        </span>
      ))}
    </div>
  );
}
