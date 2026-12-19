import { useEffect } from "react";

export const ASK_AGAIN_MS = 4_000;

/** The API answers with the last figures while it computes newer ones (`refreshing`): asks once more per such answer. */
export function useAskAgain(data: { refreshing?: boolean } | null, again: () => void): void {
  useEffect(() => {
    if (!data?.refreshing) return;
    const t = setTimeout(again, ASK_AGAIN_MS);
    return () => clearTimeout(t);
  }, [data, again]);
}
