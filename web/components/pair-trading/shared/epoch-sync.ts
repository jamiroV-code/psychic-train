// Epoch bus (UI spec 6.3, 9.1): one per page. It carries the shared range, cursor, anchor and "as known on" instant
// as integer UTC milliseconds, and hands changes to its subscribers in one animation frame. It is not React state:
// pointer-driven values never cause a render. The island half of the contract (`setCursor`, `onCursor`) joins in
// PT-UI-2.

export interface EpochState {
  /** [start, end] of the shared range, or null before a view sets it. */
  rangeMs: readonly [number, number] | null;
  cursorMs: number | null;
  anchorMs: number | null;
  asofMs: number | null;
}

export type EpochListener = (state: Readonly<EpochState>) => void;

export interface EpochSync {
  get: () => Readonly<EpochState>;
  /** Change some fields; subscribers hear once, in the next frame, however many sets came before it. */
  set: (change: Partial<EpochState>) => void;
  subscribe: (listener: EpochListener) => () => void;
  dispose: () => void;
}

export interface FrameScheduler {
  request: (cb: () => void) => number;
  cancel: (id: number) => void;
}

const RAF: FrameScheduler = {
  request: (cb) => requestAnimationFrame(cb),
  cancel: (id) => cancelAnimationFrame(id),
};

function checkMs(name: string, v: number | null): void {
  if (v !== null && !Number.isSafeInteger(v)) throw new RangeError(`${name} must be integer UTC milliseconds, got ${v}`);
}

export function createEpochSync(initial: Partial<EpochState> = {}, frames: FrameScheduler = RAF): EpochSync {
  const state: EpochState = { rangeMs: null, cursorMs: null, anchorMs: null, asofMs: null };
  const listeners = new Set<EpochListener>();
  let frame = 0;

  const flush = () => {
    frame = 0;
    const snapshot = { ...state };
    listeners.forEach((l) => l(snapshot));
  };

  const set = (change: Partial<EpochState>) => {
    if (change.rangeMs !== undefined && change.rangeMs !== null) {
      checkMs("rangeMs[0]", change.rangeMs[0]);
      checkMs("rangeMs[1]", change.rangeMs[1]);
    }
    if (change.cursorMs !== undefined) checkMs("cursorMs", change.cursorMs);
    if (change.anchorMs !== undefined) checkMs("anchorMs", change.anchorMs);
    if (change.asofMs !== undefined) checkMs("asofMs", change.asofMs);
    Object.assign(state, change);
    if (!frame && listeners.size) frame = frames.request(flush);
  };

  set(initial);
  return {
    get: () => ({ ...state }),
    set,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    dispose() {
      if (frame) frames.cancel(frame);
      frame = 0;
      listeners.clear();
    },
  };
}
