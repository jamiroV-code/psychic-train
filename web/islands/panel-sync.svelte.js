import { visibleRangeAttribute } from "../lib/regime-chart-sync";
import { clampRange, pan, zoomAt as zoomRange } from "../lib/chart-viewport";

/**
 * Shared state for synchronized analytical panels.
 *
 * The panels are interleaved with React-owned chrome (header, meta, notices,
 * drill-down), so each plot is mounted as its own island. An island boundary
 * must never bisect coupled state, so the coupling lives here instead: one
 * store, created once by React and handed to every panel mount. The panels
 * do not talk to each other at all — they read the same range and the same
 * hover index, so "sync" is just shared state rather than a fan-out.
 *
 * A shared reactive store needs no registration fan-out or echo guards.
 * Existing chart families retain their range behavior; Perp's additive
 * viewport methods clamp to the real daily grid.
 *
 * The range is kept in LOGICAL grid indices, not dates, because that is the
 * existing observable contract: every panel is fed the same grid, so index i
 * means the same date everywhere, and panels starting on different dates still
 * line up. `data-visible-range` is written through the very same
 * `visibleRangeAttribute` the lightweight-charts path uses, so the attribute
 * an end-to-end test reads is byte-identical between the two implementations.
 */
export function createHoverSync({ gridDates = [], onHover } = {}) {
  const lastIndex = Math.max(0, gridDates.length - 1);
  const state = $state({ hoverIndex: null });

  function setHover(index) {
    let next = null;
    if (index !== null && index !== undefined && gridDates.length > 0 && Number.isFinite(index)) {
      next = Math.min(lastIndex, Math.max(0, Math.round(index)));
    }
    if (state.hoverIndex === next) return;
    state.hoverIndex = next;
    onHover?.(next);
  }

  return { state, setHover };
}

export function createPanelSync({ gridDates, gridTimes, initialRange, hoverSync = null, onHover, onRangeChange }) {
  const lastIndex = Math.max(0, gridDates.length - 1);
  const extent = { from: 0, to: lastIndex, minSpan: Math.min(2, lastIndex) };

  const localState = $state({
    from: initialRange ? initialRange.from : 0,
    to: initialRange ? initialRange.to : lastIndex,
    hoverIndex: null,
  });

  const state = hoverSync
    ? {
        get from() {
          return localState.from;
        },
        set from(value) {
          localState.from = value;
        },
        get to() {
          return localState.to;
        },
        set to(value) {
          localState.to = value;
        },
        get hoverIndex() {
          return hoverSync.state.hoverIndex;
        },
        set hoverIndex(value) {
          hoverSync.setHover(value);
        },
      }
    : localState;

  /** Panel host elements that carry `data-visible-range`. */
  const elements = new Map();

  function markAll() {
    const attr = visibleRangeAttribute(gridTimes, { from: state.from, to: state.to });
    for (const el of elements.values()) el.setAttribute("data-visible-range", attr);
  }

  function setRange(from, to) {
    // Never invert, and never zoom past a couple of bars.
    if (!(Number.isFinite(from) && Number.isFinite(to)) || to - from < 2) return;
    state.from = from;
    state.to = to;
    markAll();
    onRangeChange?.({ from, to });
  }

  function applyRange(next) {
    if (next.from === state.from && next.to === state.to) return;
    state.from = next.from;
    state.to = next.to;
    markAll();
    onRangeChange?.(next);
  }

  function setWindow(from, to) {
    if (!Number.isFinite(from) || !Number.isFinite(to) || to < from) return;
    applyRange(clampRange({ from, to }, extent));
  }

  return {
    state,

    setWindow,

    panBy(fraction) {
      if (!Number.isFinite(fraction)) return;
      applyRange(pan({ from: state.from, to: state.to }, fraction, extent));
    },

    zoomBy(fraction, factor) {
      if (!Number.isFinite(fraction) || !Number.isFinite(factor) || factor <= 0) return;
      applyRange(zoomRange({ from: state.from, to: state.to }, fraction, factor, extent));
    },

    reset() {
      applyRange({ from: 0, to: lastIndex });
    },

    registerElement(id, el) {
      elements.set(id, el);
      el.setAttribute("data-visible-range", visibleRangeAttribute(gridTimes, { from: state.from, to: state.to }));
      return () => elements.delete(id);
    },

    /**
     * Wheel zoom, anchored on the pointer so the date under the cursor stays
     * put — the behaviour lightweight-charts gave for free.
     * `fraction` is the pointer's position across the plot area, 0..1.
     */
    zoomAt(fraction, deltaY) {
      const span = state.to - state.from;
      const factor = deltaY < 0 ? 0.8 : 1.25;
      const nextSpan = span * factor;
      if (nextSpan < 2) return;
      const anchor = state.from + span * fraction;
      setRange(anchor - nextSpan * fraction, anchor + nextSpan * (1 - fraction));
    },

    setHover(index) {
      if (hoverSync) {
        hoverSync.setHover(index);
        return;
      }
      if (localState.hoverIndex === index) return;
      localState.hoverIndex = index;
      onHover?.(index);
    },

    /** The grid indices currently in view, clamped to the real grid. */
    visibleBounds() {
      return {
        lo: Math.max(0, Math.floor(state.from)),
        hi: Math.min(lastIndex, Math.ceil(state.to)),
      };
    },
  };
}
