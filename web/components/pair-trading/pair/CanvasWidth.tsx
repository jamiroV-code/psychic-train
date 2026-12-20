"use client";

// Canvas width on the Pair workbench (UI spec 7.7, 6.13; owner decision QU-2; UI-31, UI-50): the committed share is
// `pt_split` (40 to 80, or `full`); without it, the device default from `localStorage`, else 68 (72 in Quant Mode).
// Three presets (⅔, ½, full canvas) by click or `[` / `]`. Never called "split": that names the fixed-amount split `wl`.
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useSyncExternalStore } from "react";
import { useKeyBinding } from "@/components/pair-trading/shared/SectionKeys";
import { useQuantMode } from "@/components/pair-trading/shared/QuantModeToggle";
import { SPLIT_MAX, SPLIT_MIN, parseViewParams, writeViewParams, type Split } from "@/lib/pair-trading/view-params";

export const CANVAS_WIDTH_KEY = "pt-canvas-width";
export const DEFAULT_SHARE = 68;
export const QUANT_SHARE = 72;
export const PRESETS: readonly { value: Split; label: string; name: string }[] = [
  { value: 67, label: "⅔", name: "two thirds" }, { value: 50, label: "½", name: "half" },
  { value: "full", label: "full", name: "full canvas" },
];

/** A stored device default, or null when absent or out of range. */
export function storedShare(raw: string | null): Split | null {
  if (raw === "full") return "full";
  const v = raw !== null && /^\d{2}$/.test(raw) ? Number(raw) : NaN;
  return v >= SPLIT_MIN && v <= SPLIT_MAX ? v : null;
}

/** The preset after (`]`) or before (`[`) the current share; a share between presets steps to the nearest one. */
export function stepPreset(current: Split, dir: 1 | -1): Split {
  const at = PRESETS.findIndex((p) => p.value === current);
  if (at >= 0) return PRESETS[(at + dir + PRESETS.length) % PRESETS.length].value;
  const n = current === "full" ? 100 : current;
  const order = [...PRESETS].sort((a, b) => (a.value === "full" ? 100 : a.value) - (b.value === "full" ? 100 : b.value));
  const next = dir === 1 ? order.find((p) => (p.value === "full" ? 100 : p.value) > n) : [...order].reverse()
    .find((p) => (p.value === "full" ? 100 : p.value) < n);
  return (next ?? (dir === 1 ? order[0] : order[order.length - 1])).value;
}

const subscribeStorage = (cb: () => void) => {
  window.addEventListener("storage", cb);
  return () => window.removeEventListener("storage", cb);
};

/** The committed canvas share and its writer (URL key and device default). */
export function useCanvasWidth(): [Split, (v: Split) => void] {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const quant = useQuantMode();
  const stored = useSyncExternalStore(subscribeStorage, () => window.localStorage.getItem(CANVAS_WIDTH_KEY), () => null);
  const value = parseViewParams(params).split ?? storedShare(stored) ?? (quant ? QUANT_SHARE : DEFAULT_SHARE);
  const set = useCallback((v: Split) => {
    window.localStorage.setItem(CANVAS_WIDTH_KEY, String(v));
    const q = new URLSearchParams(params.toString());
    const { notes: _notes, ...view } = parseViewParams(q);
    const qs = writeViewParams(q, { ...view, split: v }).toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }, [params, router, pathname]);
  return [value, set];
}

export function CanvasWidthPresets({ value, onPick }: { value: Split; onPick: (v: Split) => void }) {
  useKeyBinding({ keys: "]", label: "Canvas width: next preset", run: () => onPick(stepPreset(value, 1)) });
  useKeyBinding({ keys: "[", label: "Canvas width: previous preset", run: () => onPick(stepPreset(value, -1)) });
  return (
    <span className="pt-canvas-width">
      {/* The words sit beside the buttons, centred on them, not inside the button group's frame. */}
      <span className="pt-muted" aria-hidden="true">Canvas width</span>
      <span role="group" aria-label="Canvas width" className="pt-seg" data-testid="pt-canvas-width">
        {PRESETS.map((p) => (
          <button key={p.label} type="button" aria-pressed={value === p.value} aria-label={`Canvas width: ${p.name}`}
                  data-testid={`pt-canvas-width-${p.value}`} onClick={() => onPick(p.value)}>{p.label}</button>
        ))}
      </span>
    </span>
  );
}
