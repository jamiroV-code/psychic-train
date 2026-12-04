export interface TimeMarkerGuideState {
  armed: boolean;
  cursorMs: number | null;
}

export type TimeMarkerGuideListener = (state: TimeMarkerGuideState) => void;

export interface TimeMarkerGuideStore {
  getState(): TimeMarkerGuideState;
  setArmed(armed: boolean): void;
  setCursor(cursorMs: number | null): void;
  subscribe(listener: TimeMarkerGuideListener): () => void;
}

/**
 * External epoch-ms pub-sub for interactive time-marker placement.
 * Avoids 60Hz React tree re-renders and uses zero secure-context APIs.
 */
export function createTimeMarkerGuideStore(): TimeMarkerGuideStore {
  let state: TimeMarkerGuideState = { armed: false, cursorMs: null };
  const listeners = new Set<TimeMarkerGuideListener>();

  const emit = () => {
    for (const listener of listeners) {
      listener(state);
    }
  };

  return {
    getState: () => state,
    setArmed(armed: boolean) {
      const nextCursor = armed ? state.cursorMs : null;
      if (state.armed === armed && state.cursorMs === nextCursor) return;
      state = { armed, cursorMs: nextCursor };
      emit();
    },
    setCursor(cursorMs: number | null) {
      const normalized = cursorMs !== null && Number.isFinite(cursorMs) ? cursorMs : null;
      if (state.cursorMs === normalized) return;
      state = { ...state, cursorMs: normalized };
      emit();
    },
    subscribe(listener: TimeMarkerGuideListener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}
