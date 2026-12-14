"use client";

// Loading, slow and failed states of one block (UI spec 5.3; UI-55). Plain words from the error's `kind`, never its
// message: the path, status and detail sit in a closed "Technical details" disclosure. Cells and rows never repeat a
// failure; they show the short "not loaded" mark and the block's note explains it.
import { useEffect, useRef, type ReactNode } from "react";
import { PairTradingFetchError } from "@/lib/api/pair-trading/client";
import { formatUtc } from "@/lib/pair-trading/time";

/** After this long a loading block says so, counting the seconds. */
export const SLOW_AFTER_MS = 3000;

/** A caught value as an Error, so a block keeps the typed error for its note. */
export function toError(err: unknown): Error {
  return err instanceof Error ? err : new Error(String(err));
}

/** The server's own plain words of a refused request (HTTP 422 with a `detail`: "There is no completed 1d bar since
 *  the anchor yet."), shown as the block's note; null for every other failure, which reads its `kind` instead. */
export function serverWords(err: unknown): string | null {
  return err instanceof PairTradingFetchError && err.kind === "http" && err.status === 422 && err.detail ? err.detail : null;
}

/** The reason of a failure in plain words, from the error's kind. */
export function failureReason(error: unknown): string {
  if (error instanceof PairTradingFetchError) {
    if (error.kind === "timeout") return `the server did not answer within ${Math.round(error.timeoutMs / 1000)} s`;
    if (error.kind === "http") return "the server answered with an error";
    return "the server could not be reached";
  }
  return "the request failed";
}

/** "Trading activity did not load: the server did not answer within 10 s." */
export function failureSentence(block: string, error: unknown): string {
  return `${block} did not load: ${failureReason(error)}.`;
}

/** The technical text of a failure, for the closed disclosure only. */
export function technicalDetails(error: unknown): [string, string][] {
  if (error instanceof PairTradingFetchError) {
    return [
      ["Request", error.path],
      ["Kind", error.kind],
      ["Status", error.status === null ? "none" : String(error.status)],
      ["Detail", error.detail ?? "none"],
      ["Time limit", `${error.timeoutMs / 1000} s`],
    ];
  }
  return [["Detail", error instanceof Error ? error.message : String(error)]];
}

const toMs = (at: number | string) => (typeof at === "number" ? at : Date.parse(at));

export interface BlockFailedProps {
  /** The block's name as a sentence starts: "Trading activity", "The coin list". */
  block: string;
  error: unknown;
  /** When the request failed (ms or ISO-8601). */
  at: number | string;
  onRetry?: () => void;
  /** When the data still shown under the note was loaded (ms or ISO-8601); null when nothing is shown. */
  shownLoadedAt?: number | string | null;
  testId?: string;
}

/** A refused request's note: the server's own words (`serverWords`) with the UTC time, and the date of the data still
 *  shown under it. A refusal is not retried (the same request is refused again), so it has no Retry. */
export function BlockRefused({ words, at, shownLoadedAt = null, testId }: {
  words: string; at: number | string; shownLoadedAt?: number | string | null; testId?: string;
}) {
  return (
    <p role="status" className="pt-meta" data-testid={testId}>
      {words} <span className="pt-muted">({formatUtc(toMs(at))})</span>
      {shownLoadedAt !== null && <> Showing the data loaded at {formatUtc(toMs(shownLoadedAt))}.</>}
    </p>
  );
}

/** One failure note per block: the reason in plain words with the UTC time, Retry and the closed details. */
export function BlockFailed({ block, error, at, onRetry, shownLoadedAt = null, testId }: BlockFailedProps) {
  return (
    <div role="status" className="pt-block-failed" data-testid={testId} data-kind={
      error instanceof PairTradingFetchError ? error.kind : "other"}>
      <p className="pt-block-failed__note">
        {failureSentence(block, error)} <span className="pt-muted">({formatUtc(toMs(at))})</span>
        {shownLoadedAt !== null && (
          <> Showing the data loaded at {formatUtc(toMs(shownLoadedAt))}.</>
        )}
        {onRetry && (
          <>
            {" "}
            <button type="button" className="pt-block-failed__retry" onClick={onRetry}>Retry</button>
          </>
        )}
      </p>
      <details className="pt-block-failed__details">
        <summary>Technical details</summary>
        <dl>
          {technicalDetails(error).map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd data-source-text="">{v}</dd>
            </div>
          ))}
        </dl>
      </details>
    </div>
  );
}

/** The block's skeleton at once; after 3 s its head reads "Still loading, N s" (written by `textContent`, so the
 *  counter causes no render), announced once in a polite live region. */
export function BlockLoading({ block, rows = 3, testId }: { block: string; rows?: number; testId?: string }) {
  const counter = useRef<HTMLSpanElement | null>(null);
  const live = useRef<HTMLSpanElement | null>(null);
  useEffect(() => {
    const start = Date.now();
    let announced = false;
    const tick = () => {
      const ms = Date.now() - start;
      if (ms < SLOW_AFTER_MS) return;
      if (counter.current) counter.current.textContent = `Still loading, ${Math.floor(ms / 1000)} s`;
      if (!announced && live.current) {
        live.current.textContent = `${block} is still loading.`;
        announced = true;
      }
    };
    const id = window.setInterval(tick, 250);
    return () => window.clearInterval(id);
  }, [block]);
  return (
    <div className="pt-block-loading" data-testid={testId} aria-busy="true">
      <span className="pt-block-loading__head">
        <span className="visually-hidden">Loading {block.charAt(0).toLowerCase() + block.slice(1)}</span>
        <span ref={counter} className="pt-meta" data-testid={testId ? `${testId}-slow` : undefined} />
      </span>
      <span ref={live} role="status" aria-live="polite" className="visually-hidden" />
      {Array.from({ length: rows }, (_, i) => <span key={i} className="pt-skeleton-line" aria-hidden="true" />)}
    </div>
  );
}

/** A cell or row whose block failed: the short mark on the 4 px hatch; the block's note explains it. */
export function NotLoaded({ testId }: { testId?: string }) {
  return <span className="pt-not-loaded" data-testid={testId}>not loaded</span>;
}

export interface BlockStateProps {
  block: string;
  loading: boolean;
  error: unknown;
  failedAt: number | string | null;
  /** True when data is shown (the last good data stays under a failure note). */
  hasData: boolean;
  loadedAt?: number | string | null;
  onRetry?: () => void;
  rows?: number;
  testId: string;
  children?: ReactNode;
}

/** A block's states in one place: skeleton while nothing is shown, the failure note above the last good data. */
export function BlockState({ block, loading, error, failedAt, hasData, loadedAt = null, onRetry, rows, testId,
                             children }: BlockStateProps) {
  const failed = error !== null && error !== undefined;
  return (
    <>
      {failed && (
        <BlockFailed block={block} error={error} at={failedAt ?? Date.now()} onRetry={onRetry}
                     shownLoadedAt={hasData ? loadedAt : null} testId={`${testId}-failed`} />
      )}
      {!hasData && !failed && loading && <BlockLoading block={block} rows={rows} testId={`${testId}-loading`} />}
      {hasData && children}
    </>
  );
}
