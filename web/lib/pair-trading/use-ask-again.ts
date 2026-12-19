import { useMemo, type Dispatch, type SetStateAction } from "react";
import { PairTradingFetchError } from "@/lib/api/pair-trading/client";

export const ASK_AGAIN_MS = 4_000;
export const ASK_AGAIN_MAX_MS = 30_000;

export interface AskAgain {
  /** Call with each answer of the request `key`. */
  answered: (key: string, data: { refreshing?: boolean }) => void;
  /** Call with each failure of the request `key`. */
  failed: (key: string, error: unknown) => void;
  /** Call in the request effect's cleanup. */
  stop: () => void;
}

const refused = (e: unknown) => e instanceof PairTradingFetchError && e.status !== null && e.status >= 400 && e.status < 500;

/**
 * The API answers with the last figures while it computes newer ones (`refreshing`): the block then asks the same
 * request once more, waiting twice as long each time in a row. The wait starts only when a request has ended, so it
 * never cuts off a running one. A failed re-ask is tried again the same way; a refused one (4xx) is not.
 */
export function useAskAgain(setAttempt: Dispatch<SetStateAction<number>>): AskAgain {
  return useMemo(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let waitingFor: string | null = null;            // the request whose shown answer is a stand-in
    let inARow = 0;
    const plan = () => {
      clearTimeout(timer);
      timer = setTimeout(() => setAttempt((n) => n + 1), Math.min(ASK_AGAIN_MS * 2 ** inARow, ASK_AGAIN_MAX_MS));
      inARow += 1;
    };
    return {
      answered: (key, data) => {
        if (!data.refreshing || waitingFor !== key) inARow = 0;
        waitingFor = data.refreshing ? key : null;
        if (data.refreshing) plan();
      },
      failed: (key, error) => {
        if (waitingFor === key && !refused(error)) plan();
      },
      stop: () => clearTimeout(timer),
    };
  }, [setAttempt]);
}
