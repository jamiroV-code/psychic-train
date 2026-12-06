"use client";

import { useEffect, useRef, useState } from "react";
import { useFreshnessState, useOptionalFreshnessPoller } from "@/components/freshness/FreshnessProvider";
import { useLiveClock, useLiveStatus } from "@/components/screener/LiveProvider";
import { FreshnessRetryError, retryFreshness } from "@/lib/api/freshness";
import { summaryToRefreshStatus, type LiveStatus } from "@/lib/live-poll";
import {
  announcement,
  stripModel,
  summaryBannerModel,
  type StripModel,
  type StripState,
} from "@/lib/refresh-strip";

/** A strip model may add the latest bar line (T50 / S9E, equities). */
export type FreshnessModel = (status: LiveStatus, nowMs: number | null) => StripModel & { lastBar?: string | null };

/**
 * T43 / S11b + RFC-004: unified top freshness strip across all 11 app pages + `/system`.
 *
 * When mounted under root `<FreshnessProvider>`, reflects both the global supervisor
 * banner (`"API server unreachable (retrying…)"`, `"Supervisor stopped"`,
 * `"Bootstrapping…"`, `"Refreshing…"`, `"Upstream provider degraded"`), live Brussels
 * clock, schema-drift alerts, and rate-limited domain retry controls.
 *
 * When mounted under an isolated unit-test `<LiveProvider fetchStatus={...}>`,
 * preserves pure `LiveStatus` rendering (`stripModel` / `equitiesStripModel`).
 */
export function FreshnessStrip({
  model: buildModel = stripModel,
  domain,
}: { model?: FreshnessModel; domain?: string } = {}) {
  const liveStatus = useLiveStatus();
  const nowMs = useLiveClock();
  const freshnessState = useFreshnessState();
  const freshnessPoller = useOptionalFreshnessPoller();

  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);

  const effectiveStatus: LiveStatus =
    freshnessState !== null && freshnessState.summary !== null
      ? {
          phase: freshnessState.phase,
          failures: freshnessState.failures,
          lastGood: {
            status: summaryToRefreshStatus(freshnessState.summary, domain ?? "screener"),
            serverMs: freshnessState.serverMs,
          },
        }
      : liveStatus;

  const model = buildModel(effectiveStatus, nowMs);
  const banner = freshnessState !== null ? summaryBannerModel(freshnessState, domain, nowMs, retrying) : null;

  const [announced, setAnnounced] = useState("");
  const prevState = useRef<StripState | null>(null);
  useEffect(() => {
    const message = announcement(prevState.current, model.state);
    prevState.current = model.state;
    if (message !== null) setAnnounced(message);
  }, [model.state]);

  async function onRetry() {
    if (!domain || retrying) return;
    setRetrying(true);
    setRetryError(null);
    try {
      await retryFreshness({ domain });
    } catch (err) {
      if (err instanceof FreshnessRetryError) {
        setRetryError(err.message);
      } else {
        setRetryError(err instanceof Error ? err.message : "Retry failed");
      }
      freshnessPoller?.checkNow();
    } finally {
      setRetrying(false);
    }
  }

  const stripClass = [
    "freshness-strip",
    banner?.kind === "unreachable" || banner?.kind === "supervisor_stopped"
      ? "freshness-strip--alert"
      : banner?.kind === "degraded" || banner?.kind === "bootstrapping"
        ? "freshness-strip--warn"
        : banner?.kind === "refreshing"
          ? "freshness-strip--refreshing"
          : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <section
      aria-label="Data freshness"
      data-testid="freshness-strip"
      data-domain={domain}
      data-banner-kind={banner?.kind}
      className={stripClass}
    >
      {banner && (banner.text || banner.clock || banner.retry.visible) && (
        <div className="freshness-strip__bar">
          {banner.text && (
            <span
              data-testid={`strip-banner-${banner.kind}`}
              className={`freshness-strip__badge ${
                banner.kind === "unreachable" || banner.kind === "supervisor_stopped"
                  ? "freshness-strip__badge--alert"
                  : banner.kind === "degraded" || banner.kind === "bootstrapping"
                    ? "freshness-strip__badge--warn"
                    : "freshness-strip__badge--ok"
              }`}
              role={banner.kind === "unreachable" || banner.kind === "supervisor_stopped" ? "alert" : "status"}
            >
              {banner.text}
            </span>
          )}
          {banner.clock && (
            <span className="freshness-strip__item" data-testid="strip-clock">
              {banner.clock}
            </span>
          )}
          {banner.retry.visible && (
            <button
              type="button"
              className="freshness-strip__retry"
              data-testid="strip-retry"
              disabled={banner.retry.disabled}
              onClick={() => void onRetry()}
            >
              {banner.retry.label}
            </button>
          )}
          {banner.retry.note && (
            <span className="freshness-strip__item" data-testid="strip-retry-note">
              {banner.retry.note}
            </span>
          )}
        </div>
      )}
      {banner?.schemaDriftAlert && (
        <p className="freshness-strip__failed" data-testid="strip-schema-drift" role="alert">
          {banner.schemaDriftAlert}
        </p>
      )}
      {retryError && (
        <p className="freshness-strip__failed" data-testid="strip-retry-error" role="status">
          {retryError}
        </p>
      )}
      {banner && banner.alerts.length > 0 && (
        <div className="freshness-strip__items" data-testid="strip-alerts">
          {banner.alerts.map((a) => (
            <span key={a} className="freshness-strip__item">
              {a.replaceAll("_", " ").replaceAll("-", " ")}
            </span>
          ))}
        </div>
      )}
      <div className="freshness-strip__items">
        {model.checking && <span className="freshness-strip__item">{model.checking}</span>}
        {model.off && <span className="freshness-strip__item">{model.off}</span>}
        {model.first && <span className="freshness-strip__item">{model.first}</span>}
        {model.lastBar && (
          <span className="freshness-strip__item" data-testid="strip-last-bar">
            {model.lastBar}
          </span>
        )}
        {model.refreshed && (
          <span className="freshness-strip__item" data-testid="strip-refreshed">
            {model.refreshed}
          </span>
        )}
        {model.next && (
          <span className="freshness-strip__item" data-testid="strip-next">
            {model.next}
          </span>
        )}
        {model.checked && (
          <span className="freshness-strip__item" data-testid="strip-checked">
            {model.checked}
          </span>
        )}
        {model.overdue && (
          <span className="freshness-strip__item freshness-strip__overdue" data-testid="strip-overdue">
            {model.overdue}
          </span>
        )}
        {model.notes.map((note) => (
          <span key={note} className="freshness-strip__item">
            {note}
          </span>
        ))}
      </div>
      {model.failed && (
        <p className="freshness-strip__failed" data-testid="strip-failed">
          {model.failed}
        </p>
      )}
      {model.zone && (
        <p className="freshness-strip__zone" data-testid="strip-zone">
          {model.zone}
        </p>
      )}
      <p className="freshness-strip__help" data-testid="strip-help">
        {model.help}
      </p>
      <div role="status" aria-live="polite" className="visually-hidden" data-testid="strip-announcer">
        {announced}
      </div>
    </section>
  );
}
