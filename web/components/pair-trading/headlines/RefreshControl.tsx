"use client";

import { BlockFailed } from "@/components/pair-trading/shared/BlockState";

/** Refresh interval (AC-10): 60-900 s, default 300 s, kept in localStorage (never the URL). Shows the last
 *  successful poll ("Updated") and the last collection ("Collected") separately, and a failed poll. */
export const REFRESH_CHOICES_S = [60, 120, 300, 600, 900] as const;
export const REFRESH_KEY = "pt-headlines-refresh-s";
export const DEFAULT_REFRESH_S = 300;

export function readRefreshS(): number {
  if (typeof window === "undefined") return DEFAULT_REFRESH_S;
  const v = Number(window.localStorage.getItem(REFRESH_KEY));
  return (REFRESH_CHOICES_S as readonly number[]).includes(v) ? v : DEFAULT_REFRESH_S;
}

/** ISO-8601 -> "YYYY-MM-DD HH:MM[:SS] UTC". */
export function utc(iso: string, seconds = false): string {
  return `${new Date(iso).toISOString().slice(0, seconds ? 19 : 16).replace("T", " ")} UTC`;
}

export interface RefreshControlProps {
  seconds: number;
  onChange: (s: number) => void;
  updatedAt: string | null;
  collectedAt: string | null;
  /** The last failed poll (phrased by `BlockFailed`); the list shown stays the last one that loaded. */
  error: Error | null;
  failedAt: string | null;
  onRetry?: () => void;
}

export function RefreshControl({ seconds, onChange, updatedAt, collectedAt, error, failedAt, onRetry }: RefreshControlProps) {
  return (
    <div className="pt-headlines-refresh pt-meta">
      <label>
        Refresh every{" "}
        <select data-testid="pt-headlines-interval" value={seconds}
                onChange={(e) => onChange(Number(e.target.value))}>
          {REFRESH_CHOICES_S.map((s) => (
            <option key={s} value={s}>{s < 60 ? `${s} s` : `${s / 60} min`}</option>
          ))}
        </select>
      </label>
      <span data-testid="pt-headlines-updated">Updated {updatedAt ? utc(updatedAt, true) : "not yet"}</span>
      <span data-testid="pt-headlines-collected">Collected {collectedAt ? utc(collectedAt) : "not yet"}</span>
      {error && (
        <BlockFailed block="Headlines" error={error} at={failedAt ?? Date.now()} onRetry={onRetry}
                     shownLoadedAt={updatedAt} testId="pt-headlines-error" />
      )}
    </div>
  );
}
