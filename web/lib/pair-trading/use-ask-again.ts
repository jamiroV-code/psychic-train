import { useEffect, useRef } from "react";

export const ASK_AGAIN_MS = 4_000;
export const ASK_AGAIN_MAX_MS = 30_000;

/** The API answers with the last figures while it computes newer ones (`refreshing`): asks once more per such answer,
 *  waiting twice as long each time in a row (a long price sweep), and from the start again after a current answer. `failure` is the last
 *  request's error: a failed one is tried again the same way. */
export function useAskAgain(data: { refreshing?: boolean } | null, again: () => void, failure: unknown = null): void {
  const inARow = useRef(0);
  useEffect(() => {
    if (!data?.refreshing) {
      inARow.current = 0;
      return;
    }
    const t = setTimeout(() => {
      inARow.current += 1;
      again();
    }, Math.min(ASK_AGAIN_MS * 2 ** inARow.current, ASK_AGAIN_MAX_MS));
    return () => clearTimeout(t);
  }, [data, again, failure]);
}
