"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { FreshnessStrip } from "@/components/screener/FreshnessStrip";
import { useLiveData } from "@/components/screener/LiveProvider";
import { FreshnessRetryError, fetchSystemStatus, retryFreshness } from "@/lib/api/freshness";
import { formatDateTimeZone } from "@/lib/brussels-time";
import type { SystemDatasetStatus, SystemStatusResponse } from "@/lib/types/freshness";

export interface SystemStatusViewProps {
  fetchStatus?: () => Promise<SystemStatusResponse>;
  triggerRetry?: (datasetId: string) => Promise<unknown>;
}

function fmtMoment(iso: string | null | undefined): string {
  if (!iso) return "n/a";
  const ms = Date.parse(iso);
  return Number.isFinite(ms) ? formatDateTimeZone(new Date(ms)) : iso;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const LOST_WINDOW_MS = 7 * 86_400_000;
const LOST_SHOWN = 6;

/** `2026-12-24T04:10:00Z` -> `24 Dec 04:10` (UTC). */
function fmtSlot(ms: number): string {
  const d = new Date(ms);
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${hh}:${mm}`;
}

/** Gaps a forward-only feed recorded in the 7 days before the server time, oldest first. */
function recentGaps(gaps: string[], serverTime: string): number[] {
  const now = Date.parse(serverTime);
  if (!Number.isFinite(now)) return [];
  return gaps
    .map((g) => Date.parse(g))
    .filter((ms) => Number.isFinite(ms) && ms <= now && now - ms <= LOST_WINDOW_MS)
    .sort((a, b) => a - b);
}

/** Data day, plus the UTC time of the last bar when it is not midnight (the slot time of an intraday feed). */
function fmtDataDay(ds: SystemDatasetStatus): string {
  if (!ds.data_day) return "n/a";
  const m = /T(\d{2}):(\d{2}):(\d{2})/.exec(ds.last_bar_utc ?? "");
  if (!m || (m[1] === "00" && m[2] === "00" && m[3] === "00")) return ds.data_day;
  return `${ds.data_day} ${m[1]}:${m[2]} UTC`;
}

function fmtBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function datasetBadgeClass(status: SystemDatasetStatus["status"]): string {
  if (status === "unavailable") return "system-status__badge system-status__badge--alert";
  if (status === "warning" || status === "bootstrapping" || status === "turned_off_manual" || status === "turned_off_cascade") {
    return "system-status__badge system-status__badge--warn";
  }
  return "system-status__badge system-status__badge--ok";
}

function statusLabel(status: string): string {
  if (status === "turned_off_manual") return "turned off (creator)";
  if (status === "turned_off_cascade") return "auto-paused (cascade)";
  return status;
}

function isRetryBlocked(ds: SystemDatasetStatus, supervisorRunning: boolean): string | null {
  if (ds.status === "turned_off_manual" || ds.status === "turned_off_cascade") {
    return ds.reason ?? "Turned off by creator";
  }
  if (ds.recovery_mode === "observe_only" || ds.domain === "pair_trading") {
    return "Observe-only dataset";
  }
  if (!supervisorRunning) {
    return "Supervisor stopped";
  }
  if (ds.action_required) {
    return `Action required: ${ds.action_required}`;
  }
  return null;
}

/**
 * `/system` live operations view (`AC15`): supervisor heartbeats, per-dataset
 * recovery state, circuit breakers, rolling provider budgets, schema-drift
 * quarantine log, and retention telemetry. Emits zero trading stance words.
 */
export function SystemStatusView({
  fetchStatus = fetchSystemStatus,
  triggerRetry = (datasetId) => retryFreshness({ dataset_id: datasetId }),
}: SystemStatusViewProps) {
  const { dataVersion } = useLiveData();
  const [data, setData] = useState<SystemStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [retryNote, setRetryNote] = useState<string | null>(null);
  const [domainFilter, setDomainFilter] = useState<string>("all");

  const fetchRef = useRef(fetchStatus);
  fetchRef.current = fetchStatus;
  const seqRef = useRef(0);

  const load = useCallback(async () => {
    const seq = ++seqRef.current;
    setLoading(true);
    try {
      const next = await fetchRef.current();
      if (seq !== seqRef.current) return;
      setData(next);
      setError(null);
    } catch (err) {
      if (seq !== seqRef.current) return;
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      if (seq === seqRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, dataVersion]);

  async function onDatasetRetry(datasetId: string) {
    if (retryingId) return;
    setRetryingId(datasetId);
    setRetryNote(null);
    try {
      await triggerRetry(datasetId);
      setRetryNote(`Queued refresh for ${datasetId}.`);
      await load();
    } catch (err) {
      if (err instanceof FreshnessRetryError) {
        setRetryNote(err.message);
      } else {
        setRetryNote(err instanceof Error ? err.message : "Retry failed");
      }
    } finally {
      setRetryingId(null);
    }
  }

  const domains = data
    ? ["all", ...Array.from(new Set(data.datasets.map((d) => d.domain))).sort()]
    : ["all"];
  const visibleDatasets = data
    ? domainFilter === "all"
      ? data.datasets
      : data.datasets.filter((d) => d.domain === domainFilter)
    : [];

  return (
    <main className="page-body system-status" data-testid="system-status-view">
      <header className="system-status__header">
        <div>
          <p className="eyebrow">Operations &amp; self-healing telemetry</p>
          <h1>System operations</h1>
          <p className="system-status__subtitle">
            Local supervisor heartbeats, dataset coverage, circuit breakers, provider budgets, and schema-drift quarantine.
          </p>
        </div>
        <div className="system-status__actions">
          <button
            type="button"
            className="board-button"
            data-testid="system-reload-btn"
            disabled={loading}
            onClick={() => void load()}
          >
            {loading ? "Loading…" : "Reload status"}
          </button>
        </div>
      </header>

      <FreshnessStrip />

      {error && (
        <div className="system-status__error" role="alert" data-testid="system-status-error">
          System status could not be loaded: {error}
        </div>
      )}

      {retryNote && (
        <p className="system-status__note" role="status" data-testid="system-retry-note">
          {retryNote}
        </p>
      )}

      {!data && !error && <p data-testid="system-status-loading">Loading system operations…</p>}

      {data && (
        <>
          <section className="system-status__section" aria-labelledby="system-summary-heading" data-testid="system-summary">
            <h2 id="system-summary-heading">Supervisor summary</h2>
            <dl className="system-status__facts">
              <div>
                <dt>Supervisor state</dt>
                <dd data-testid="system-supervisor-state">
                  {data.supervisor.running ? "Running" : "Stopped"} ({data.supervisor.state})
                  {data.supervisor.disabled_reason ? ` · ${data.supervisor.disabled_reason}` : ""}
                </dd>
              </div>
              <div>
                <dt>Freshness revision</dt>
                <dd data-testid="system-revision">r{data.freshness_revision}</dd>
              </div>
              <div>
                <dt>Bootstrapping</dt>
                <dd>{data.bootstrapping ? "Yes" : "No"}</dd>
              </div>
              <div>
                <dt>Last supervisor heartbeat</dt>
                <dd>{fmtMoment(data.supervisor.last_heartbeat_utc)}</dd>
              </div>
              <div>
                <dt>Last refresh</dt>
                <dd>{fmtMoment(data.supervisor.last_refresh_utc)}</dd>
              </div>
              <div>
                <dt>Next scheduled refresh</dt>
                <dd>{fmtMoment(data.supervisor.next_refresh_utc)}</dd>
              </div>
              <div>
                <dt>Auto-healed (24h)</dt>
                <dd data-testid="system-auto-healed">{data.auto_healed_count_24h}</dd>
              </div>
              <div>
                <dt>Server clock</dt>
                <dd>{fmtMoment(data.server_time)}</dd>
              </div>
            </dl>
          </section>

          <section className="system-status__section" aria-labelledby="system-heartbeats-heading" data-testid="system-heartbeats">
            <h2 id="system-heartbeats-heading">Worker heartbeats ({data.heartbeats.length})</h2>
            {data.heartbeats.length === 0 ? (
              <p className="system-status__empty">No worker heartbeats recorded yet.</p>
            ) : (
              <div className="table-scroll" tabIndex={0} role="region" aria-label="Worker heartbeats">
                <table className="system-status__table">
                  <thead>
                    <tr>
                      <th>Worker</th>
                      <th>PID</th>
                      <th>Revision</th>
                      <th>Bootstrapping</th>
                      <th>Active jobs</th>
                      <th>Last tick</th>
                      <th>Started</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.heartbeats.map((hb) => (
                      <tr key={hb.worker_name} data-testid={`system-heartbeat-${hb.worker_name}`}>
                        <td><strong>{hb.worker_name}</strong></td>
                        <td>{hb.pid}</td>
                        <td>{hb.revision}</td>
                        <td>{hb.bootstrapping ? "Yes" : "No"}</td>
                        <td>{hb.active_jobs.length ? hb.active_jobs.join(", ") : "idle"}</td>
                        <td>{fmtMoment(hb.last_tick_utc)}</td>
                        <td>{fmtMoment(hb.started_at_utc)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="system-status__section" aria-labelledby="system-datasets-heading" data-testid="system-datasets">
            <div className="system-status__section-head">
              <h2 id="system-datasets-heading">Datasets ({visibleDatasets.length})</h2>
              <label className="system-status__filter">
                Domain{" "}
                <select
                  value={domainFilter}
                  onChange={(e) => setDomainFilter(e.target.value)}
                  data-testid="system-domain-filter"
                >
                  {domains.map((dom) => (
                    <option key={dom} value={dom}>
                      {dom}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="table-scroll" tabIndex={0} role="region" aria-label="Registered datasets">
              <table className="system-status__table">
                <thead>
                  <tr>
                    <th>Dataset</th>
                    <th>Domain</th>
                    <th>Provider</th>
                    <th>Status</th>
                    <th>Data day</th>
                    <th>Recovery</th>
                    <th>Breaker</th>
                    <th>Failures</th>
                    <th>Healed (24h)</th>
                    <th>Last success</th>
                    <th>Next attempt</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleDatasets.map((ds) => {
                    const blocked = isRetryBlocked(ds, data.supervisor.running);
                    const lost = recentGaps(ds.permanent_gaps ?? [], data.server_time);
                    return (
                      <tr key={ds.dataset_id} data-testid={`system-dataset-${ds.dataset_id}`}>
                        <td>
                          <strong>{ds.display_name ? `${ds.display_name} (${ds.dataset_id})` : ds.dataset_id}</strong>
                          {ds.serves_sections && ds.serves_sections.length > 0 && (
                            <div className="system-status__sub">Sections: {ds.serves_sections.join(", ")}</div>
                          )}
                          {ds.reason && <div className="system-status__sub">{ds.reason}</div>}
                          {ds.upstream_dataset_id && (
                            <div className="system-status__sub">Upstream: {ds.upstream_dataset_id}</div>
                          )}
                          {ds.action_required && (
                            <div className="system-status__sub">Operator: {ds.action_required}</div>
                          )}
                          {lost.length > 0 && (
                            <div className="system-status__sub" data-testid={`system-lost-${ds.dataset_id}`}>
                              Lost (7 days): {lost.length} · {lost.slice(-LOST_SHOWN).map(fmtSlot).join(", ")}
                              {lost.length > LOST_SHOWN ? ", …" : ""}
                            </div>
                          )}
                        </td>
                        <td>{ds.domain}</td>
                        <td>{ds.provider}</td>
                        <td>
                          <span className={datasetBadgeClass(ds.status)}>{statusLabel(ds.status)}</span>
                        </td>
                        <td>{fmtDataDay(ds)}</td>
                        <td>{ds.recovery_mode}</td>
                        <td>{ds.breaker_state}</td>
                        <td>{ds.consecutive_failures}</td>
                        <td>{ds.auto_healed_count_24h}</td>
                        <td>{fmtMoment(ds.last_success_utc)}</td>
                        <td>{fmtMoment(ds.next_attempt_utc ?? ds.next_refresh_utc)}</td>
                        <td>
                          <button
                            type="button"
                            className="freshness-strip__retry"
                            data-testid={`system-retry-${ds.dataset_id}`}
                            disabled={blocked !== null || retryingId !== null}
                            title={blocked ?? `Retry ${ds.dataset_id}`}
                            onClick={() => void onDatasetRetry(ds.dataset_id)}
                          >
                            {retryingId === ds.dataset_id ? "Queuing…" : blocked ? "Blocked" : "Retry"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          <section className="system-status__section" aria-labelledby="system-workers-heading" data-testid="system-workers">
            <h2 id="system-workers-heading">Companion collectors &amp; feeders ({(data.workers ?? []).length})</h2>
            {(data.workers ?? []).length === 0 ? (
              <p className="system-status__empty">No companion workers registered.</p>
            ) : (
              <div className="table-scroll" tabIndex={0} role="region" aria-label="Companion workers">
                <table className="system-status__table">
                  <thead>
                    <tr>
                      <th>Worker</th>
                      <th>Group</th>
                      <th>Sections</th>
                      <th>State</th>
                      <th>Depends on</th>
                      <th>Reason</th>
                      <th>Last tick</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(data.workers ?? []).map((w) => (
                      <tr key={w.worker_id} data-testid={`system-worker-${w.worker_id}`}>
                        <td><strong>{w.display_name}</strong> ({w.worker_id})</td>
                        <td>{w.report_group}</td>
                        <td>{w.serves_sections.length ? w.serves_sections.join(", ") : "background"}</td>
                        <td>
                          <span
                            className={
                              w.enabled
                                ? "system-status__badge system-status__badge--ok"
                                : "system-status__badge system-status__badge--warn"
                            }
                          >
                            {w.enabled ? (w.running ? "running" : "active") : statusLabel(w.state)}
                          </span>
                        </td>
                        <td>{w.depends_on.length ? w.depends_on.join(", ") : "none"}</td>
                        <td>{w.reason ?? "none"}</td>
                        <td>{fmtMoment(w.last_tick_utc)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="system-status__section" aria-labelledby="system-breakers-heading" data-testid="system-breakers">
            <h2 id="system-breakers-heading">Circuit breakers ({data.circuit_breakers.length})</h2>
            {data.circuit_breakers.length === 0 ? (
              <p className="system-status__empty">No circuit breakers registered.</p>
            ) : (
              <div className="table-scroll" tabIndex={0} role="region" aria-label="Circuit breakers">
                <table className="system-status__table">
                  <thead>
                    <tr>
                      <th>Provider</th>
                      <th>State</th>
                      <th>Failures</th>
                      <th>Cooldown</th>
                      <th>Cooldown until</th>
                      <th>Last error</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.circuit_breakers.map((cb) => (
                      <tr key={cb.provider} data-testid={`system-breaker-${cb.provider}`}>
                        <td><strong>{cb.provider}</strong></td>
                        <td>
                          <span
                            className={
                              cb.state === "open"
                                ? "system-status__badge system-status__badge--alert"
                                : cb.state === "half_open"
                                  ? "system-status__badge system-status__badge--warn"
                                  : "system-status__badge system-status__badge--ok"
                            }
                          >
                            {cb.state}
                          </span>
                        </td>
                        <td>{cb.consecutive_failures} / {cb.failure_threshold}</td>
                        <td>{cb.cooldown_seconds}s</td>
                        <td>{fmtMoment(cb.cooldown_until_utc)}</td>
                        <td>{cb.last_error_code ?? "none"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="system-status__section" aria-labelledby="system-budgets-heading" data-testid="system-budgets">
            <h2 id="system-budgets-heading">Rolling budgets ({data.rolling_budgets.length})</h2>
            {data.rolling_budgets.length === 0 ? (
              <p className="system-status__empty">No active rolling provider budgets recorded.</p>
            ) : (
              <div className="table-scroll" tabIndex={0} role="region" aria-label="Rolling budgets">
                <table className="system-status__table">
                  <thead>
                    <tr>
                      <th>Budget</th>
                      <th>Usage</th>
                      <th>Remaining</th>
                      <th>Window</th>
                      <th>Unlock at</th>
                      <th>State</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.rolling_budgets.map((b) => (
                      <tr key={b.budget_key} data-testid={`system-budget-${b.budget_key}`}>
                        <td><strong>{b.budget_key}</strong></td>
                        <td>{b.used_units} / {b.max_units}</td>
                        <td>{b.remaining_units}</td>
                        <td>{b.window_seconds}s</td>
                        <td>{fmtMoment(b.unlock_at_utc)}</td>
                        <td>
                          <span className={b.locked ? "system-status__badge system-status__badge--warn" : "system-status__badge system-status__badge--ok"}>
                            {b.locked ? "locked" : "available"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="system-status__section" aria-labelledby="system-quarantine-heading" data-testid="system-quarantine">
            <h2 id="system-quarantine-heading">Schema-drift quarantine &amp; retention</h2>
            <dl className="system-status__facts" data-testid="system-retention">
              <div>
                <dt>Quarantined files</dt>
                <dd>{data.retention.quarantine_count} ({fmtBytes(data.retention.quarantine_bytes)})</dd>
              </div>
              <div>
                <dt>Log files</dt>
                <dd>{data.retention.log_files} ({fmtBytes(data.retention.log_bytes)})</dd>
              </div>
            </dl>
            {data.quarantine_log.length === 0 ? (
              <p className="system-status__empty">No schema-drift quarantine events recorded.</p>
            ) : (
              <div className="table-scroll" tabIndex={0} role="region" aria-label="Quarantine log">
                <table className="system-status__table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Dataset</th>
                      <th>Provider</th>
                      <th>Reason</th>
                      <th>Path</th>
                      <th>Created</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.quarantine_log.map((q) => (
                      <tr key={q.id} data-testid={`system-quarantine-row-${q.id}`}>
                        <td>{q.id}</td>
                        <td><strong>{q.dataset_id}</strong></td>
                        <td>{q.provider}</td>
                        <td>{q.reason}</td>
                        <td><code>{q.quarantine_path}</code></td>
                        <td>{fmtMoment(q.created_at_utc)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </main>
  );
}
