"use client";

// One epoch bus per page (UI spec 6.3; Bundle B D-B-2). Components read it through `useEpochSync()`; nothing here
// is React state, so a cursor moving over an island renders nothing.
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { createEpochSync, type EpochSync, type FrameScheduler } from "@/components/pair-trading/shared/epoch-sync";

const EpochSyncContext = createContext<EpochSync | null>(null);

export function EpochSyncProvider({ children, frames }: { children: ReactNode; frames?: FrameScheduler }) {
  const [bus] = useState(() => createEpochSync({}, frames));
  useEffect(() => () => bus.dispose(), [bus]);
  return <EpochSyncContext.Provider value={bus}>{children}</EpochSyncContext.Provider>;
}

/** The page's bus, or null outside an `EpochSyncProvider`. */
export function useEpochSync(): EpochSync | null {
  return useContext(EpochSyncContext);
}

/** An island handle with the cursor half of the contract (6.3). */
export type CursorHandle = (() => void) & { setCursor?: (ms: number | null) => void };

/** Subscribe an island handle to the bus's cursor; returns the unsubscribe. */
export function subscribeCursor(bus: EpochSync | null, handle: { current: CursorHandle | null }): () => void {
  if (!bus) return () => undefined;
  let last: number | null | undefined;
  return bus.subscribe((s) => {
    if (s.cursorMs === last) return;
    last = s.cursorMs;
    handle.current?.setCursor?.(s.cursorMs);
  });
}
