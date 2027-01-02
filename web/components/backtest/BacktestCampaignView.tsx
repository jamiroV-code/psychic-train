"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { BacktestPicture } from "@/components/backtest/BacktestPicture";
import {
  BacktestApiError,
  cancelBacktestJob,
  fetchBacktestCampaign,
  fetchBacktestTrial,
  proveBacktestCampaign,
  runBacktestCampaign,
} from "@/lib/api/backtest";
import {
  explainCode,
  extractDecisionVerdict,
  extractNoteReports,
  formatCondition,
  formatDecimal,
  formatPercent,
  formatTryRole,
  formatTryState,
  formatUsd,
  SEALED_MESSAGE,
} from "@/lib/backtest-text";
import type {
  BacktestWorker,
  CampaignDetailResponse,
  CampaignRow,
  CampaignTry,
  TrialDetailResponse,
} from "@/lib/types/backtest";
import styles from "./Backtest.module.css";

const POLL_CAMPAIGN_MS = 10_000;

export interface BacktestCampaignViewProps {
  campaignId: string;
  worker: BacktestWorker | null;
  ledgerBroken: boolean;
  onCampaignUpdated?: (row: CampaignRow) => void;
  /** Optional test seams. */
  fetchCampaign?: typeof fetchBacktestCampaign;
  fetchTrial?: typeof fetchBacktestTrial;
  runCampaign?: typeof runBacktestCampaign;
  proveCampaign?: typeof proveBacktestCampaign;
  cancelJob?: typeof cancelBacktestJob;
  loadCharts?: () => Promise<typeof import("lightweight-charts")>;
}

function LockIcon() {
  return (
    <svg
      className={styles.lockIcon}
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <rect x="4" y="11" width="16" height="10" rx="2" />
      <path d="M8 11V7a4 4 0 0 1 8 0v4" />
    </svg>
  );
}

function errorTextFrom(err: unknown): { text: string; code: string | null } {
  if (err instanceof BacktestApiError) {
    return { text: explainCode(err.code, err.serverMessage), code: err.code };
  }
  return {
    text: err instanceof Error ? err.message : "The request could not be completed.",
    code: null,
  };
}

export function BacktestCampaignView({
  campaignId,
  worker,
  ledgerBroken,
  onCampaignUpdated,
  fetchCampaign = fetchBacktestCampaign,
  fetchTrial = fetchBacktestTrial,
  runCampaign = runBacktestCampaign,
  proveCampaign = proveBacktestCampaign,
  cancelJob = cancelBacktestJob,
  loadCharts,
}: BacktestCampaignViewProps) {
  const [detail, setDetail] = useState<CampaignDetailResponse | null>(null);
  const [loadError, setLoadError] = useState<{ text: string; code: string | null } | null>(null);
  const [actionError, setActionError] = useState<{ text: string; code: string | null } | null>(null);
  const [actionBusy, setActionBusy] = useState(false);

  const [retryConfirmSha, setRetryConfirmSha] = useState<string | null>(null);
  const [proveUnrunConfirm, setProveUnrunConfirm] = useState(false);

  const [selectedTrialId, setSelectedTrialId] = useState<string | null>(null);
  const [trialDetail, setTrialDetail] = useState<TrialDetailResponse | null>(null);
  const [trialLoading, setTrialLoading] = useState(false);
  const [trialError, setTrialError] = useState<{ text: string; code: string | null } | null>(null);

  const refreshCampaign = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const next = await fetchCampaign(campaignId, { signal });
        if (signal?.aborted) return;
        setDetail(next);
        setLoadError(null);
        onCampaignUpdated?.(next.campaign);
      } catch (err) {
        if (signal?.aborted) return;
        setLoadError(errorTextFrom(err));
      }
    },
    [campaignId, fetchCampaign, onCampaignUpdated],
  );

  // The desk gives every campaign its own view (`key`), so nothing of another one is left to clear.
  useEffect(() => {
    const controller = new AbortController();
    void refreshCampaign(controller.signal);
    return () => controller.abort();
  }, [refreshCampaign]);

  const anyWaitingOrRunning = useMemo(
    () => Boolean(detail?.tries.some((t) => t.state === "waiting" || t.state === "running")),
    [detail],
  );
  const shouldPoll = Boolean(detail && (detail.proving || anyWaitingOrRunning));

  // Poll `/campaigns/{id}` every 10 seconds ONLY while something waits or runs.
  useEffect(() => {
    if (!shouldPoll) return;
    const timer = setInterval(() => {
      void refreshCampaign();
    }, POLL_CAMPAIGN_MS);
    return () => clearInterval(timer);
  }, [shouldPoll, refreshCampaign]);

  // Completed, unsealed tries eligible for the picture
  const openCompletedTries = useMemo(
    () => (detail?.tries ?? []).filter((t) => t.state === "completed" && !t.sealed && Boolean(t.trial_id)),
    [detail],
  );

  // Auto-pick the first completed unsealed candidate (or first completed unsealed try)
  const activeTrialId = useMemo(() => {
    if (selectedTrialId && openCompletedTries.some((t) => t.trial_id === selectedTrialId)) {
      return selectedTrialId;
    }
    const candidate = openCompletedTries.find((t) => t.role === "candidate") ?? openCompletedTries[0];
    return candidate?.trial_id ?? null;
  }, [openCompletedTries, selectedTrialId]);

  useEffect(() => {
    if (!activeTrialId) {
      setTrialDetail(null);
      setTrialError(null);
      setTrialLoading(false);
      return;
    }
    const controller = new AbortController();
    setTrialLoading(true);
    setTrialError(null);
    void fetchTrial(activeTrialId, undefined, { signal: controller.signal })
      .then((got) => {
        if (controller.signal.aborted) return;
        setTrialDetail(got);
        setTrialLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setTrialDetail(null);
        setTrialError(errorTextFrom(err));
        setTrialLoading(false);
      });
    return () => controller.abort();
  }, [activeTrialId, fetchTrial]);

  // Which spec digests may be asked again (failed/cancelled/interrupted, not already completed or waiting/running)
  const repeatableShas = useMemo(() => {
    if (!detail || detail.campaign.decided || detail.proving) return new Set<string>();
    const blocked = new Set<string>();
    for (const t of detail.tries) {
      if (t.state === "completed" || t.state === "waiting" || t.state === "running") {
        blocked.add(t.spec_sha256);
      }
    }
    const allowed = new Set<string>();
    for (const t of detail.tries) {
      if (
        (t.state === "failed" || t.state === "cancelled" || t.state === "interrupted") &&
        !blocked.has(t.spec_sha256)
      ) {
        allowed.add(t.spec_sha256);
      }
    }
    return allowed;
  }, [detail]);

  const unrunTries = useMemo(
    () => (detail?.tries ?? []).filter((t) => t.state === "not_run"),
    [detail],
  );
  const unrunCountedTries = useMemo(
    () => unrunTries.filter((t) => t.role !== "robustness"),
    [unrunTries],
  );

  const workerReady = worker?.ready ?? false;
  const canRun = Boolean(
    detail &&
      workerReady &&
      !ledgerBroken &&
      !detail.campaign.decided &&
      !detail.proving &&
      unrunTries.length > 0 &&
      !actionBusy,
  );
  const canProve = Boolean(
    detail &&
      workerReady &&
      !ledgerBroken &&
      !detail.campaign.decided &&
      !detail.proving &&
      !anyWaitingOrRunning &&
      !actionBusy,
  );

  async function handleRunUnrun() {
    if (!detail) return;
    setActionBusy(true);
    setActionError(null);
    try {
      await runCampaign(detail.campaign.campaign_id, []);
      await refreshCampaign();
    } catch (err) {
      setActionError(errorTextFrom(err));
    } finally {
      setActionBusy(false);
    }
  }

  async function handleConfirmRetry(specSha: string) {
    if (!detail) return;
    setActionBusy(true);
    setActionError(null);
    try {
      await runCampaign(detail.campaign.campaign_id, [specSha]);
      setRetryConfirmSha(null);
      await refreshCampaign();
    } catch (err) {
      setActionError(errorTextFrom(err));
    } finally {
      setActionBusy(false);
    }
  }

  async function handleProve(alsoUnrun: boolean) {
    if (!detail) return;
    setActionBusy(true);
    setActionError(null);
    try {
      await proveCampaign(detail.campaign.campaign_id, alsoUnrun);
      setProveUnrunConfirm(false);
      await refreshCampaign();
    } catch (err) {
      setActionError(errorTextFrom(err));
    } finally {
      setActionBusy(false);
    }
  }

  async function handleCancel(jobId: string) {
    setActionBusy(true);
    setActionError(null);
    try {
      await cancelJob(jobId);
      await refreshCampaign();
    } catch (err) {
      setActionError(errorTextFrom(err));
    } finally {
      setActionBusy(false);
    }
  }

  if (loadError && !detail) {
    return (
      <section className={styles.section} data-testid="backtest-campaign-error">
        <Link href="/backtest" className={styles.backLink}>
          Back to all campaigns
        </Link>
        <div className={styles.alert} role="alert">
          <span>
            {loadError.text}{" "}
            {loadError.code && <code className={styles.stateCode}>{loadError.code}</code>}
          </span>
        </div>
      </section>
    );
  }

  if (!detail) {
    return (
      <section className={styles.section} data-testid="backtest-campaign-loading">
        <Link href="/backtest" className={styles.backLink}>
          Back to all campaigns
        </Link>
        <p className={styles.note}>Loading campaign…</p>
      </section>
    );
  }

  const decision = extractDecisionVerdict(detail.reports);
  const notes = extractNoteReports(detail.reports);
  const hasAnySealedTry = detail.tries.some((t) => t.sealed);
  const campaignPeriod = `${detail.campaign.period_start} to ${detail.campaign.period_end}`;

  // Track which repeatable sha already rendered its "Look again" button (render on newest matching row only)
  const newestRepeatableIndex = new Map<string, number>();
  detail.tries.forEach((t, idx) => {
    if (
      repeatableShas.has(t.spec_sha256) &&
      (t.state === "failed" || t.state === "cancelled" || t.state === "interrupted")
    ) {
      newestRepeatableIndex.set(t.spec_sha256, idx);
    }
  });

  function renderTryStatus(t: CampaignTry) {
    const label = formatTryState(t.state);
    const pillClass =
      t.state === "completed"
        ? `${styles.pill} ${styles.pillMet}`
        : t.state === "waiting" || t.state === "running"
          ? `${styles.pill} ${styles.pillWait}`
          : t.state === "not_run"
            ? styles.pill
            : `${styles.pill} ${styles.pillNotMet}`;
    return <span className={pillClass}>{label}</span>;
  }

  return (
    <div className={styles.mainSurface} data-testid="backtest-campaign-detail">
      <section className={styles.section} aria-labelledby="campaign-heading">
        <Link href="/backtest" className={styles.backLink} data-testid="backtest-back-link">
          Back to all campaigns
        </Link>
        <div className={styles.sectionHead}>
          <h2 id="campaign-heading" className={styles.sectionTitle}>
            {detail.campaign.name}
          </h2>
          <span
            className={`${styles.pill} ${detail.campaign.decided ? "" : styles.pillWait}`}
            data-testid="backtest-campaign-decided-pill"
          >
            {detail.campaign.decided ? "Decided (closed)" : detail.proving ? "Proof running" : "Not decided yet"}
          </span>
        </div>
        <p className={styles.note}>{detail.campaign.question}</p>
        {loadError && (
          <div className={styles.warnBox} role="status" data-testid="backtest-refresh-failed">
            <span>
              Could not refresh. What you see is from the last answer. {loadError.text}{" "}
              {loadError.code && <code className={styles.stateCode}>{loadError.code}</code>}
            </span>
          </div>
        )}
        <div className={styles.metaRow}>
          <span>Stage {detail.campaign.stage}</span>
          <span>Period: {campaignPeriod}</span>
          <span>Store cutoff: load #{detail.ingest_cutoff}</span>
          <span>
            Tries: {detail.campaign.looked} of {detail.campaign.tries} looked at
          </span>
          {detail.carried_looks > 0 && (
            <span>Carried looks from earlier campaigns: {detail.carried_looks} looks</span>
          )}
          {detail.human_prior_cutoff && (
            <span>Prior note cutoff: {detail.human_prior_cutoff} (earlier days can only reject)</span>
          )}
          {shouldPoll && <span role="status">Checking every 10 seconds while work runs.</span>}
        </div>
      </section>

      {/* 1. First: whether it was tested at all */}
      <section
        className={styles.section}
        aria-labelledby="tries-heading"
        data-testid="backtest-tries-section"
      >
        <h3 id="tries-heading" className={styles.sectionTitle}>
          What was tested
        </h3>
        <p className={styles.note}>
          Every registered try is listed below with its role and state. Registered tries that were
          never run say so.
        </p>

        <div className={styles.scroll} tabIndex={0} role="region" aria-label="Campaign tries">
          <table className={styles.table} data-testid="backtest-tries-table">
            <thead>
              <tr>
                <th scope="col">Try</th>
                <th scope="col">Role</th>
                <th scope="col">State</th>
                <th scope="col">Notes and action</th>
              </tr>
            </thead>
            <tbody>
              {detail.tries.map((t, idx) => {
                const showLookAgain =
                  workerReady &&
                  !ledgerBroken &&
                  newestRepeatableIndex.get(t.spec_sha256) === idx;
                const confirmingThis = retryConfirmSha === t.spec_sha256 && showLookAgain;
                const canStop =
                  (t.state === "waiting" || t.state === "running") && Boolean(t.job_id);

                return (
                  <tr
                    key={`${t.spec_sha256}-${t.trial_id ?? t.job_id ?? idx}`}
                    data-testid={`backtest-try-row-${idx}`}
                  >
                    <th scope="row">{t.name}</th>
                    <td>{formatTryRole(t.role)}</td>
                    <td>{renderTryStatus(t)}</td>
                    <td>
                      {t.sealed ? (
                        <span
                          className={styles.sealedInline}
                          data-testid={`backtest-try-sealed-${idx}`}
                        >
                          <LockIcon />
                          <span>Sealed — {SEALED_MESSAGE}</span>
                        </span>
                      ) : t.state === "not_run" ? (
                        <span className={styles.note}>Registered and never run yet.</span>
                      ) : t.error_code ? (
                        <div>
                          <span>{explainCode(t.error_code)}</span>{" "}
                          <code className={styles.stateCode}>{t.error_code}</code>
                        </div>
                      ) : t.state === "completed" ? (
                        <span className={styles.note}>Recorded in the ledger.</span>
                      ) : (
                        <span className={styles.note}>In progress.</span>
                      )}

                      {showLookAgain && !confirmingThis && (
                        <div className={styles.buttonRow} style={{ marginTop: "8px" }}>
                          <button
                            type="button"
                            className={`${styles.button} ${styles.buttonSmall}`}
                            disabled={actionBusy}
                            onClick={() => setRetryConfirmSha(t.spec_sha256)}
                            data-testid={`backtest-look-again-${idx}`}
                          >
                            Look again
                          </button>
                        </div>
                      )}

                      {confirmingThis && (
                        <div
                          className={styles.confirmBox}
                          role="region"
                          aria-label={`Confirm looking again for ${t.name}`}
                          data-testid={`backtest-look-again-confirm-${idx}`}
                          style={{ marginTop: "8px" }}
                        >
                          <span>
                            {t.trial_id
                              ? "Looking again costs one more look in the ledger, and every look is counted in the test."
                              : "This try stopped before looking. Confirm to ask for it again; once it looks, that look is counted in the ledger."}
                          </span>
                          <div className={styles.buttonRow}>
                            <button
                              type="button"
                              className={`${styles.button} ${styles.buttonPrimary} ${styles.buttonSmall}`}
                              disabled={actionBusy}
                              onClick={() => void handleConfirmRetry(t.spec_sha256)}
                              data-testid={`backtest-look-again-submit-${idx}`}
                            >
                              Confirm: look again
                            </button>
                            <button
                              type="button"
                              className={`${styles.button} ${styles.buttonSmall}`}
                              disabled={actionBusy}
                              onClick={() => setRetryConfirmSha(null)}
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      )}

                      {canStop && t.job_id && (
                        <div className={styles.buttonRow} style={{ marginTop: "8px" }}>
                          <button
                            type="button"
                            className={`${styles.button} ${styles.buttonSmall}`}
                            disabled={actionBusy}
                            onClick={() => void handleCancel(t.job_id!)}
                            data-testid={`backtest-cancel-job-${idx}`}
                          >
                            Stop job
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Run and Prove actions, with plain-English explanation before acting */}
      {!detail.campaign.decided && (
        <section
          className={styles.section}
          aria-labelledby="actions-heading"
          data-testid="backtest-actions"
        >
          <h3 id="actions-heading" className={styles.sectionTitle}>
            Actions
          </h3>

          {actionError && (
            <div className={styles.alert} role="alert" data-testid="backtest-action-error">
              <span>
                {actionError.text}{" "}
                {actionError.code && <code className={styles.stateCode}>{actionError.code}</code>}
              </span>
            </div>
          )}

          {detail.proof_refused && (
            <div className={styles.alert} role="alert" data-testid="backtest-proof-refused">
              <strong>Last proof request did not produce a report:</strong>
              <span>
                {explainCode(detail.proof_refused)}{" "}
                <code className={styles.stateCode}>{detail.proof_refused}</code>
              </span>
            </div>
          )}

          <div className={styles.actionsGrid}>
            <div className={styles.actionCard}>
              <h4 className={styles.subTitle}>Run</h4>
              <p className={styles.note} data-testid="backtest-run-description">
                Queues every registered try that has not been run yet. Each look is recorded in the
                ledger before any price is read.
              </p>
              <div className={styles.buttonRow}>
                <button
                  type="button"
                  className={`${styles.button} ${styles.buttonPrimary}`}
                  disabled={!canRun}
                  onClick={() => void handleRunUnrun()}
                  data-testid="backtest-run-button"
                >
                  Run unrun tries ({unrunTries.length})
                </button>
              </div>
              {!workerReady && (
                <p className={styles.note}>
                  Disabled: {explainCode(worker?.why_not ?? "worker-offline")}
                </p>
              )}
              {workerReady && unrunTries.length === 0 && (
                <p className={styles.note}>Every registered try has already been asked to run.</p>
              )}
            </div>

            <div className={styles.actionCard}>
              <h4 className={styles.subTitle}>Prove</h4>
              <p className={styles.note} data-testid="backtest-prove-description">
                Runs the proof test over every counted try in this campaign. A decision writes the
                verdict to the ledger, opens any sealed tries, and closes the campaign for ever.
              </p>
              <div className={styles.buttonRow}>
                <button
                  type="button"
                  className={`${styles.button} ${styles.buttonPrimary}`}
                  disabled={!canProve}
                  onClick={() => {
                    if (unrunCountedTries.length > 0) {
                      setProveUnrunConfirm(true);
                    } else {
                      void handleProve(false);
                    }
                  }}
                  data-testid="backtest-prove-button"
                >
                  {detail.proving ? "Proof running…" : "Prove campaign"}
                </button>
              </div>
              {!workerReady && (
                <p className={styles.note}>
                  Disabled: {explainCode(worker?.why_not ?? "worker-offline")}
                </p>
              )}
              {workerReady && anyWaitingOrRunning && (
                <p className={styles.note}>Wait until every queued or running try finishes first.</p>
              )}
            </div>
          </div>

          {proveUnrunConfirm && (
            <div
              className={styles.confirmBox}
              role="region"
              aria-label="Confirm proving with tries that were never run"
              data-testid="backtest-prove-unrun-confirm"
            >
              <strong>
                {unrunCountedTries.length} registered{" "}
                {unrunCountedTries.length === 1 ? "try was" : "tries were"} never run.
              </strong>
              <span>
                If you prove now, each unrun try counts as a lost look against the candidate, and
                this campaign is closed for ever.
              </span>
              <div className={styles.buttonRow}>
                <button
                  type="button"
                  className={`${styles.button} ${styles.buttonPrimary}`}
                  disabled={actionBusy}
                  onClick={() => void handleProve(true)}
                  data-testid="backtest-prove-unrun-submit"
                >
                  Confirm: count unrun tries as lost and close campaign
                </button>
                <button
                  type="button"
                  className={styles.button}
                  disabled={actionBusy}
                  onClick={() => setProveUnrunConfirm(false)}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </section>
      )}

      {/* Note reports when the proof returned no decision */}
      {notes.length > 0 && (
        <section className={styles.section} aria-labelledby="notes-heading" data-testid="backtest-notes-section">
          <h3 id="notes-heading" className={styles.sectionTitle}>
            Proof notes (no decision written)
          </h3>
          {notes.map(({ report, code }) => (
            <div key={report.report_id} className={styles.warnBox}>
              <span>
                {explainCode(code)}{" "}
                {code && <code className={styles.stateCode}>{code}</code>}
              </span>
              <span className={styles.note}>
                Recorded {report.created_utc.slice(0, 16).replace("T", " ")} UTC. Sealed tries remain
                closed until a decision is written.
              </span>
            </div>
          ))}
        </section>
      )}

      {/* 2. Then the decision, when there is one */}
      {decision && (
        <section
          className={styles.section}
          aria-labelledby="decision-heading"
          data-testid="backtest-decision-section"
        >
          <div className={styles.sectionHead}>
            <h3 id="decision-heading" className={styles.sectionTitle}>
              Decision — Grade {decision.verdict.grade}
            </h3>
            <span className={styles.note}>
              Tested period: {decision.verdict.first} to {decision.verdict.last} (
              {decision.verdict.before} days of history before)
            </span>
          </div>

          <div className={styles.metaRow}>
            <span>Counted tries: {decision.verdict.tries} tries</span>
            <span>Lost tries: {decision.verdict.lost} tries</span>
            <span>Carried from earlier campaigns: {decision.verdict.carried} looks</span>
            <span>
              Chance this test detects a true Sharpe of 1.0 above holding the same coins:{" "}
              {formatPercent(decision.verdict.finds_an_edge_of_1, 0)} ({decision.verdict.first} to{" "}
              {decision.verdict.last})
            </span>
          </div>

          {typeof decision.verdict.beside.false_yes_in_both_looks_together === "number" && (
            <p className={styles.note}>
              Two Grade 2 looks together carry a{" "}
              {formatPercent(decision.verdict.beside.false_yes_in_both_looks_together, 1)} chance of
              a false pass.
            </p>
          )}

          <p className={styles.note}>
            No grade means not shown, never shown to be bad. Every condition below must be met for
            the candidate to earn Grade {decision.verdict.grade}.
          </p>

          {decision.verdict.grades.map((grade) => {
            const metCount = grade.conditions.filter((c) => c.met).length;
            const totalCount = grade.conditions.length;
            const verdictPeriod = `${decision.verdict.first} to ${decision.verdict.last}`;

            return (
              <div
                key={`${grade.trial_id}-${grade.name}`}
                className={styles.candidateCard}
                data-testid={`backtest-candidate-grade-${grade.name}`}
              >
                <div className={styles.sectionHead}>
                  <h4 className={styles.subTitle}>{grade.name}</h4>
                  <span
                    className={`${styles.pill} ${grade.passed ? styles.pillMet : styles.pillNotMet}`}
                  >
                    {grade.passed
                      ? `All ${totalCount} of ${totalCount} conditions met — Grade ${decision.verdict.grade}`
                      : `${metCount} of ${totalCount} conditions met — No grade (not shown)`}
                  </span>
                </div>

                <div
                  className={styles.scroll}
                  tabIndex={0}
                  role="region"
                  aria-label={`Conditions for ${grade.name}`}
                >
                  <table className={styles.table}>
                    <thead>
                      <tr>
                        <th scope="col">Condition</th>
                        <th scope="col">Measured</th>
                        <th scope="col">Line</th>
                        <th scope="col">Result</th>
                      </tr>
                    </thead>
                    <tbody>
                      {grade.conditions.map((cond) => {
                        const formatted = formatCondition(cond, verdictPeriod);
                        return (
                          <tr
                            key={cond.code}
                            data-testid={`backtest-cond-${grade.name}-${cond.code}`}
                          >
                            <th scope="row">{formatted.title}</th>
                            <td>{formatted.measured}</td>
                            <td>{formatted.line}</td>
                            <td>
                              <span
                                className={`${styles.pill} ${formatted.met ? styles.pillMet : styles.pillNotMet}`}
                              >
                                {formatted.statusLabel}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })}

          {/* 3. What stands beside the verdict and never decides (D20), under that heading, folded */}
          <details className={styles.details} data-testid="backtest-beside-section">
            <summary className={styles.detailsSummary}>
              What stands beside the verdict and never decides
            </summary>
            <div className={styles.detailsBody}>
              <p className={styles.note}>
                These numbers describe the tested period ({decision.verdict.first} to{" "}
                {decision.verdict.last}) and never change the decision.
              </p>

              {typeof decision.verdict.beside.block === "number" && (
                <p className={styles.note}>
                  Circular block length: {decision.verdict.beside.block} days
                  {typeof decision.verdict.beside.line_90 === "number"
                    ? ` · 90% draw line: ${formatDecimal(decision.verdict.beside.line_90, 2)}`
                    : ""}
                  {typeof decision.verdict.beside.line_95 === "number"
                    ? ` · 95% draw line: ${formatDecimal(decision.verdict.beside.line_95, 2)}`
                    : ""}
                </p>
              )}

              {decision.verdict.grades.map((grade) => {
                const b = grade.beside ?? {};
                const period = `${decision.verdict.first} to ${decision.verdict.last}`;
                return (
                  <div key={`beside-${grade.trial_id}-${grade.name}`}>
                    <h4 className={styles.subTitle}>{grade.name}</h4>
                    <ul className={styles.besideList}>
                      {typeof b.result === "number" && (
                        <li>
                          <span className={styles.besideKey}>Net result ({period})</span>
                          <span className={styles.besideVal}>{formatUsd(b.result, true)}</span>
                        </li>
                      )}
                      {typeof b.yardstick === "number" && (
                        <li>
                          <span className={styles.besideKey}>
                            Slow mix — holding the same coins ({period})
                          </span>
                          <span className={styles.besideVal}>{formatUsd(b.yardstick, true)}</span>
                        </li>
                      )}
                      {typeof b.sharpe_a_year === "number" && (
                        <li>
                          <span className={styles.besideKey}>Sharpe per year ({period})</span>
                          <span className={styles.besideVal}>
                            {formatDecimal(b.sharpe_a_year, 2)} / year
                          </span>
                        </li>
                      )}
                      {typeof b.sharpe_beyond_the_yardstick === "number" && (
                        <li>
                          <span className={styles.besideKey}>
                            Sharpe above slow mix per year ({period})
                          </span>
                          <span className={styles.besideVal}>
                            {formatDecimal(b.sharpe_beyond_the_yardstick, 2)} / year
                          </span>
                        </li>
                      )}
                      {typeof b.expect === "number" && (
                        <li>
                          <span className={styles.besideKey}>
                            What to expect (shrunk Sharpe above slow mix, {period})
                          </span>
                          <span className={styles.besideVal}>
                            {formatDecimal(b.expect, 2)} / year
                          </span>
                        </li>
                      )}
                      {b.without_lots && (
                        <li>
                          <span className={styles.besideKey}>
                            Fixed-b cosine check without drawing lots ({period})
                          </span>
                          <span className={styles.besideVal}>
                            p = {formatPercent(b.without_lots.p, 1)} (t ={" "}
                            {formatDecimal(b.without_lots.distance, 2)})
                            {b.without_lots.borderline
                              ? " — Borderline (differs from main test; changes no verdict)"
                              : ""}
                          </span>
                        </li>
                      )}
                      {b.two_months && (
                        <li>
                          <span className={styles.besideKey}>
                            Two-month blocks ({b.two_months.blocks.length} blocks, {period})
                          </span>
                          <span className={styles.besideVal}>
                            Without best block: {formatUsd(b.two_months.without_the_best, true)}
                            {b.two_months.mean_of_a_block
                              ? ` · 90% block-mean interval: [${formatUsd(b.two_months.mean_of_a_block[0], true)}, ${formatUsd(b.two_months.mean_of_a_block[1], true)}]`
                              : ""}
                          </span>
                        </li>
                      )}
                      {typeof b.slope_against_holding === "number" && (
                        <li>
                          <span className={styles.besideKey}>
                            Slope against holding the same coins ({period})
                          </span>
                          <span className={styles.besideVal}>
                            {formatDecimal(b.slope_against_holding, 2)} (ratio)
                          </span>
                        </li>
                      )}
                      {typeof b.n_eff === "number" && (
                        <li>
                          <span className={styles.besideKey}>
                            Shown-only reference counts ({period})
                          </span>
                          <span className={styles.besideVal}>
                            Effective tries: {formatDecimal(b.n_eff, 1)}
                            {typeof b.n_raw === "number" ? ` of ${b.n_raw} raw` : ""}
                            {typeof b.dsr === "number" ? ` · DSR: ${formatPercent(b.dsr, 1)}` : ""}
                            {typeof b.pbo === "number" ? ` · PBO: ${formatPercent(b.pbo, 1)}` : ""}
                          </span>
                        </li>
                      )}
                      {b.its_parts && (
                        <li>
                          <span className={styles.besideKey}>
                            Combination beside its best single part ({period})
                          </span>
                          <span className={styles.besideVal}>
                            {b.its_parts.best ? `Best part: ${b.its_parts.best}` : "No completed part"}
                            {b.its_parts.parts_without_a_result > 0
                              ? ` (${b.its_parts.parts_without_a_result} part missing)`
                              : b.its_parts.better_than_the_best === true
                                ? " — Ahead of best single part"
                                : b.its_parts.better_than_the_best === false
                                  ? " — Behind best single part"
                                  : ""}
                          </span>
                        </li>
                      )}
                    </ul>
                  </div>
                );
              })}
            </div>
          </details>
        </section>
      )}

      {/* 4. Then the picture */}
      <section
        className={styles.section}
        aria-labelledby="picture-heading"
        data-testid="backtest-picture-section"
      >
        <div className={styles.sectionHead}>
          <h3 id="picture-heading" className={styles.sectionTitle}>
            Picture
          </h3>
          {openCompletedTries.length > 1 && (
            <div className={styles.trialTabs} role="tablist" aria-label="Choose completed try">
              {openCompletedTries.map((t) => (
                <button
                  key={t.trial_id!}
                  type="button"
                  role="tab"
                  aria-selected={activeTrialId === t.trial_id}
                  className={`${styles.button} ${styles.buttonSmall} ${
                    activeTrialId === t.trial_id ? styles.trialTabActive : ""
                  }`}
                  onClick={() => setSelectedTrialId(t.trial_id!)}
                >
                  {t.name}
                </button>
              ))}
            </div>
          )}
        </div>

        {trialLoading && <p className={styles.note}>Loading daily dollar series…</p>}

        {trialError && (
          <div className={styles.alert} role="alert">
            <span>
              {trialError.text}{" "}
              {trialError.code && <code className={styles.stateCode}>{trialError.code}</code>}
            </span>
          </div>
        )}

        {!trialLoading && !trialError && trialDetail && (
          <BacktestPicture
            trial={trialDetail}
            fallbackHealth={detail.chart_health}
            loadCharts={loadCharts}
          />
        )}

        {!trialLoading && !trialError && !trialDetail && (
          hasAnySealedTry && openCompletedTries.length === 0 ? (
            <div className={styles.sealedBox} data-testid="backtest-picture-sealed">
              <LockIcon />
              <p className={styles.note}>{SEALED_MESSAGE}</p>
            </div>
          ) : (
            <p className={styles.note}>
              No completed unsealed try yet. The daily net dollar chart appears once a try finishes.
            </p>
          )
        )}
      </section>
    </div>
  );
}
