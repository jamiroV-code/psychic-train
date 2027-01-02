"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { BacktestCampaignView } from "@/components/backtest/BacktestCampaignView";
import { ChartStatus } from "@/components/chart/ChartStatus";
import {
  BacktestApiError,
  cancelBacktestJob,
  fetchBacktestCampaign,
  fetchBacktestDesk,
  fetchBacktestTrial,
  proveBacktestCampaign,
  runBacktestCampaign,
} from "@/lib/api/backtest";
import {
  EMPTY_CAMPAIGNS_COPY,
  explainCode,
  formatLedgerState,
  sortCampaignsNewestFirst,
} from "@/lib/backtest-text";
import type { BacktestDeskResponse, CampaignRow } from "@/lib/types/backtest";
import styles from "./Backtest.module.css";

export interface BacktestDeskProps {
  /** Optional test seams for injecting recorded API answers without network calls. */
  fetchDesk?: typeof fetchBacktestDesk;
  fetchCampaign?: typeof fetchBacktestCampaign;
  fetchTrial?: typeof fetchBacktestTrial;
  runCampaign?: typeof runBacktestCampaign;
  proveCampaign?: typeof proveBacktestCampaign;
  cancelJob?: typeof cancelBacktestJob;
  loadCharts?: () => Promise<typeof import("lightweight-charts")>;
}

/**
 * `/backtest` main desk view:
 * 1. One line of state (ledger integrity, counts, sign, worker readiness).
 * 2. Campaigns newest first (H14: no result numbers, no sorting/filtering by test numbers),
 *    or the selected campaign addressed via `?campaign=...`.
 * 3. Empty state with two plain-English sentences and zero create form.
 * The desk itself is fetched once and never polled.
 */
export function BacktestDesk({
  fetchDesk = fetchBacktestDesk,
  fetchCampaign = fetchBacktestCampaign,
  fetchTrial = fetchBacktestTrial,
  runCampaign = runBacktestCampaign,
  proveCampaign = proveBacktestCampaign,
  cancelJob = cancelBacktestJob,
  loadCharts,
}: BacktestDeskProps) {
  const searchParams = useSearchParams();
  const campaignId = searchParams.get("campaign")?.trim() || null;

  const [desk, setDesk] = useState<BacktestDeskResponse | null>(null);
  const [deskError, setDeskError] = useState<{ text: string; code: string | null } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void fetchDesk({ signal: controller.signal })
      .then((got) => {
        if (controller.signal.aborted) return;
        setDesk(got);
        setDeskError(null);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        if (err instanceof BacktestApiError) {
          setDeskError({ text: explainCode(err.code, err.serverMessage), code: err.code });
        } else {
          setDeskError({
            text: err instanceof Error ? err.message : "Could not load the backtest desk.",
            code: null,
          });
        }
      });
    return () => controller.abort();
  }, [fetchDesk]);

  const handleCampaignUpdated = useCallback((updated: CampaignRow) => {
    setDesk((prev) => {
      if (!prev) return prev;
      const found = prev.campaigns.some((c) => c.campaign_id === updated.campaign_id);
      if (!found) return prev;
      return {
        ...prev,
        campaigns: prev.campaigns.map((c) => (c.campaign_id === updated.campaign_id ? updated : c)),
      };
    });
  }, []);

  const orderedCampaigns = useMemo(
    () => (desk ? sortCampaignsNewestFirst(desk.campaigns) : []),
    [desk],
  );

  const ledgerBroken = desk?.ledger.state === "broken";

  return (
    <div data-testid="backtest-page" className={styles.mainSurface}>
      {/* 1. One line of state */}
      <section
        aria-label="Ledger and worker state"
        className={`${styles.stateLine} ${ledgerBroken ? styles.stateLineBroken : ""}`}
        data-testid="backtest-state-line"
      >
        <ChartStatus
          testId="backtest-status"
          health={desk?.chart_health ?? null}
          source="trial_ledger"
          asOf={desk?.worker.last_seen_utc ?? null}
        />

        {deskError ? (
          <span role="alert" data-testid="backtest-desk-error">
            {deskError.text}{" "}
            {deskError.code && <code className={styles.stateCode}>{deskError.code}</code>}
          </span>
        ) : !desk ? (
          <span>Loading ledger state…</span>
        ) : (
          <>
            <span
              className={`${styles.stateItem} ${styles.stateStrong}`}
              role={ledgerBroken ? "alert" : undefined}
              data-testid="backtest-ledger-state"
            >
              {formatLedgerState(desk.ledger.state)}
            </span>
            <span className={styles.stateSep} aria-hidden="true">
              ·
            </span>
            <span className={styles.stateItem} data-testid="backtest-ledger-counts">
              {desk.ledger.campaigns} {desk.ledger.campaigns === 1 ? "campaign" : "campaigns"},{" "}
              {desk.ledger.looks} {desk.ledger.looks === 1 ? "look" : "looks"}
            </span>
            <span className={styles.stateSep} aria-hidden="true">
              ·
            </span>
            <span className={styles.stateItem} data-testid="backtest-ledger-sign">
              Sign:{" "}
              {desk.ledger.sign ? (
                <code className={styles.stateCode}>{desk.ledger.sign}</code>
              ) : (
                "none yet"
              )}
            </span>
            <span className={styles.stateSep} aria-hidden="true">
              ·
            </span>
            <span className={styles.stateItem} data-testid="backtest-worker-state">
              {desk.worker.ready ? (
                "Ready to run"
              ) : (
                <>
                  <span>
                    Cannot run now: {explainCode(desk.worker.why_not ?? "worker-offline")}
                  </span>
                  {desk.worker.why_not && (
                    <code className={styles.stateCode}>{desk.worker.why_not}</code>
                  )}
                </>
              )}
            </span>
          </>
        )}
      </section>

      {/* Main surface measured by layout budget */}
      <div className={styles.mainSurface} data-testid="backtest-main-surface">
        {campaignId ? (
          <BacktestCampaignView
            key={campaignId}
            campaignId={campaignId}
            worker={desk?.worker ?? null}
            ledgerBroken={ledgerBroken}
            onCampaignUpdated={handleCampaignUpdated}
            fetchCampaign={fetchCampaign}
            fetchTrial={fetchTrial}
            runCampaign={runCampaign}
            proveCampaign={proveCampaign}
            cancelJob={cancelJob}
            loadCharts={loadCharts}
          />
        ) : desk && orderedCampaigns.length === 0 ? (
          <section
            className={styles.emptyBox}
            aria-labelledby="empty-campaigns-heading"
            data-testid="backtest-empty"
          >
            <h2 id="empty-campaigns-heading" className={styles.sectionTitle}>
              No campaigns yet
            </h2>
            <p>{EMPTY_CAMPAIGNS_COPY[0]}</p>
            <p>{EMPTY_CAMPAIGNS_COPY[1]}</p>
          </section>
        ) : desk ? (
          <section
            className={styles.section}
            aria-labelledby="campaigns-list-heading"
            data-testid="backtest-campaigns-section"
          >
            <div className={styles.sectionHead}>
              <h2 id="campaigns-list-heading" className={styles.sectionTitle}>
                Campaigns
              </h2>
              <span className={styles.note}>Newest first</span>
            </div>

            <div className={styles.scroll} tabIndex={0} role="region" aria-label="Campaigns">
              <table className={styles.table} data-testid="backtest-campaigns-list">
                <thead>
                  <tr>
                    <th scope="col">Name</th>
                    <th scope="col">Question</th>
                    <th scope="col">Period</th>
                    <th scope="col" className={styles.numCell}>
                      Tries
                    </th>
                    <th scope="col" className={styles.numCell}>
                      Looked at
                    </th>
                    <th scope="col">Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {orderedCampaigns.map((c) => (
                    <tr key={c.campaign_id} data-testid={`backtest-campaign-row-${c.campaign_id}`}>
                      <th scope="row">
                        <Link
                          href={`/backtest?campaign=${encodeURIComponent(c.campaign_id)}`}
                          className={styles.campaignLink}
                        >
                          {c.name}
                        </Link>
                      </th>
                      <td>{c.question}</td>
                      <td className={styles.numCell}>
                        {c.period_start} to {c.period_end}
                      </td>
                      <td className={styles.numCell}>{c.tries} tries</td>
                      <td className={styles.numCell}>
                        {c.looked} of {c.tries}
                      </td>
                      <td>
                        <span
                          className={`${styles.pill} ${c.decided ? "" : styles.pillWait}`}
                        >
                          {c.decided ? "Decided" : "Not decided"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ) : !deskError ? (
          <section className={styles.section} data-testid="backtest-desk-loading">
            <p className={styles.note}>Loading campaigns…</p>
          </section>
        ) : null}
      </div>
    </div>
  );
}
