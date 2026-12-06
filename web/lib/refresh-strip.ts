import { dayKey, formatDay, formatTimeZone, offsetLabel, zoneAbbr } from "@/lib/brussels-time";
import { formatAge } from "@/lib/chart-freshness";
import type { FreshnessState, LiveStatus } from "@/lib/live-poll";
import type { DomainFreshnessSummary } from "@/lib/types/freshness";

/**
 * T43 / S11b + RFC-004: the words of the freshness strip, kept pure so every
 * state is tested here. All times are Brussels time from the server's own
 * clock; nothing here reads the browser clock.
 */

/** Overdue means more than this past the scheduled refresh (covers a running tick). */
export const OVERDUE_GRACE_SECONDS = 300;

export const STRIP_CHECKING = "Checking the server...";
export const STRIP_HELP =
  "Page checked is the last time this page got an answer from the server, by the server's clock; " +
  "it re-checks every minute while this tab is visible. Overdue means more than 5 min past the scheduled refresh time.";

export type StripState = "waiting" | "normal" | "overdue" | "failed";

export interface StripModel {
  state: StripState;
  checking: string | null;
  off: string | null;
  first: string | null;
  refreshed: string | null;
  next: string | null;
  checked: string | null;
  overdue: string | null;
  failed: string | null;
  notes: string[];
  zone: string | null;
  help: string;
}

export type BannerKind =
  | "waiting"
  | "ok"
  | "refreshing"
  | "bootstrapping"
  | "supervisor_stopped"
  | "degraded"
  | "unreachable";

export interface RetryControlModel {
  visible: boolean;
  disabled: boolean;
  label: string;
  note: string | null;
}

export interface SummaryBannerModel {
  kind: BannerKind;
  text: string | null;
  clock: string | null;
  alerts: string[];
  schemaDriftAlert: string | null;
  retry: RetryControlModel;
}

const REASONS: Record<string, string> = {
  "SCREENER_REFRESH_WORKER=0": "switched off by SCREENER_REFRESH_WORKER=0",
  "not-started": "not running",
  "not-running": "not running",
  "start-failed": "failed to start",
};

const ACTION_LABELS: Record<string, string> = {
  "set-api-key": "Action required: set API key",
  "refresh-credentials": "Action required: refresh credentials",
  "inspect-schema-drift": "Action required: inspect schema drift",
  "check-proxy": "Action required: check proxy route",
  "takeover-guard-left": "Action required: clear takeover guard",
};

export function offReason(reason: string | null): string {
  if (!reason) return "not running";
  return REASONS[reason] ?? reason;
}

function instant(value: string | null | undefined): number | null {
  if (!value) return null;
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? ms : null;
}

/** `14:15 CEST`, with a `DD MMM ` prefix when its Brussels day is not the reference day. */
export function stripTime(ms: number | null, refMs: number | null): string {
  if (ms === null) return "n/a";
  const date = new Date(ms);
  const text = formatTimeZone(date);
  if (refMs !== null && dayKey(date) !== dayKey(new Date(refMs))) return `${formatDay(date)} ${text}`;
  return text;
}

/** Running, past its first refresh, and the server clock strictly beyond `next_tick_at` plus the grace. */
export function isOverdue(status: LiveStatus, nowMs: number | null): boolean {
  const s = status.lastGood?.status;
  if (!s || !s.running || !s.last_tick_finished || nowMs === null) return false;
  const next = instant(s.next_tick_at);
  return next !== null && nowMs > next + OVERDUE_GRACE_SECONDS * 1000;
}

export function stripModel(status: LiveStatus, nowMs: number | null): StripModel {
  const last = status.lastGood;
  const model: StripModel = {
    state: "waiting",
    checking: null,
    off: null,
    first: null,
    refreshed: null,
    next: null,
    checked: null,
    overdue: null,
    failed: null,
    notes: [],
    zone: null,
    help: STRIP_HELP,
  };

  const ref = nowMs ?? last?.serverMs ?? null;
  const time = (ms: number | null) => stripTime(ms, ref);

  if (ref !== null) {
    const at = new Date(ref);
    model.zone = `Times are Brussels time, ${zoneAbbr(at)} (${offsetLabel(at)}).`;
  }

  if (last) {
    const s = last.status;
    const finished = instant(s.last_tick_finished);
    const next = instant(s.next_tick_at);
    if (!s.running) {
      model.off = `Automatic server refresh is off (${offReason(s.disabled_reason)}). This page still re-checks every minute.`;
    } else if (finished === null) {
      model.first = `Server has not finished its first refresh. Next refresh ${time(next)}`;
    } else {
      model.next = `Next refresh ${time(next)}`;
    }
    if (finished !== null) {
      const age = nowMs !== null ? ` (${formatAge((nowMs - finished) / 1000)} ago)` : "";
      model.refreshed = `Server refreshed ${time(finished)}${age}`;
    }
    if (s.last_tick_failed > 0) {
      model.notes.push(`${s.last_tick_failed} pairs did not refresh in that run`);
    }
    if (s.backoff_seconds > 0) {
      const retry = next ?? (last.serverMs !== null ? last.serverMs + s.backoff_seconds * 1000 : null);
      model.notes.push(`Refreshes are failing; retrying about ${time(retry)}`);
    }
    model.checked = `Page checked ${time(last.serverMs)}`;
    if (isOverdue(status, nowMs)) model.overdue = `Refresh overdue: expected ${time(next)}`;
  }

  if (status.phase === "failed") {
    model.failed = `Could not check the server. Last answer from the server: ${last ? time(last.serverMs) : "n/a"}.`;
  }

  if (status.phase === "waiting" && !last) model.checking = STRIP_CHECKING;

  model.state =
    status.phase === "failed" ? "failed" : model.overdue ? "overdue" : status.phase === "waiting" ? "waiting" : "normal";
  return model;
}

function buildRetryControl(
  domain: string | undefined,
  dom: DomainFreshnessSummary | undefined,
  supervisorAlive: boolean,
  disabledReason: string | null,
  refMs: number | null,
  retrying: boolean,
): RetryControlModel {
  if (!domain || !dom) {
    return { visible: false, disabled: true, label: "Retry refresh", note: null };
  }
  if (retrying) {
    return { visible: true, disabled: true, label: "Refreshing…", note: null };
  }
  if (dom.status === "turned_off_manual" || dom.status === "turned_off_cascade") {
    return {
      visible: true,
      disabled: true,
      label: "Turned off",
      note: dom.turned_off_reason ?? dom.retry_blocked_reason ?? "Turned off by creator",
    };
  }
  if (dom.retry_blocked_reason === "observe-only") {
    return {
      visible: true,
      disabled: true,
      label: "Observe-only",
      note: "Observe-only (managed by external collector)",
    };
  }
  const unlockText = dom.budget_unlock_utc
    ? `Unlock ${stripTime(instant(dom.budget_unlock_utc), refMs)}`
    : null;
  if (dom.action_required) {
    const actionText =
      ACTION_LABELS[dom.action_required] ?? `Action required: ${dom.action_required.replaceAll("-", " ")}`;
    return {
      visible: true,
      disabled: true,
      label: "Retry unavailable",
      note: unlockText ? `${actionText} (${unlockText})` : actionText,
    };
  }
  if (dom.retry_blocked_reason === "budget_locked" || unlockText) {
    return {
      visible: true,
      disabled: true,
      label: "Budget locked",
      note: unlockText ? `Rate-limit window locked until ${stripTime(instant(dom.budget_unlock_utc), refMs)}` : "Rate-limit window locked",
    };
  }
  if (!supervisorAlive || dom.retry_blocked_reason === "supervisor_stopped") {
    return {
      visible: true,
      disabled: true,
      label: "Retry unavailable",
      note:
        disabledReason === "SCREENER_REFRESH_WORKER=0"
          ? "Manual retry unavailable while worker is switched off"
          : "Manual retry unavailable while supervisor is stopped",
    };
  }
  if (!dom.retry_allowed) {
    const note =
      dom.retry_cooldown_seconds > 0
        ? `Cooldown active (${dom.retry_cooldown_seconds}s)`
        : dom.retry_blocked_reason
          ? `Retry blocked (${dom.retry_blocked_reason.replaceAll("_", " ").replaceAll("-", " ")})`
          : "Retry unavailable";
    return {
      visible: true,
      disabled: true,
      label: dom.retry_cooldown_seconds > 0 ? `Retry (${dom.retry_cooldown_seconds}s)` : "Retry unavailable",
      note,
    };
  }
  return { visible: true, disabled: false, label: "Retry refresh", note: null };
}

/**
 * Pure banner/retry model derived from `GET /api/freshness/summary` for `<FreshnessStrip />`.
 */
export function summaryBannerModel(
  state: FreshnessState,
  domain: string | undefined,
  nowMs: number | null,
  retrying = false,
): SummaryBannerModel {
  const ref = nowMs ?? state.serverMs;
  const clock = ref !== null ? `Brussels ${stripTime(ref, ref)}` : null;
  const summary = state.summary;
  const dom = domain && summary ? summary.domains[domain] : undefined;
  const alerts = dom?.alerts ? [...dom.alerts] : [];
  const hasSchemaDrift =
    dom?.action_required === "inspect-schema-drift" ||
    alerts.some((a) => a.includes("schema_drift") || a.includes("unit_mismatch"));
  const schemaDriftAlert = hasSchemaDrift
    ? "Schema drift quarantined — prior valid data preserved"
    : null;

  const retry = buildRetryControl(
    domain,
    dom,
    summary?.supervisor_alive ?? false,
    summary?.supervisor.disabled_reason ?? null,
    ref,
    retrying,
  );

  if (state.phase === "failed") {
    return {
      kind: "unreachable",
      text: "API server unreachable (retrying…)",
      clock,
      alerts,
      schemaDriftAlert,
      retry,
    };
  }

  if (!summary) {
    return {
      kind: "waiting",
      text: null,
      clock,
      alerts,
      schemaDriftAlert,
      retry,
    };
  }

  const domainInFlight =
    Boolean(dom?.datasets.some((id) => summary.in_flight_datasets.includes(id))) ||
    (domain === undefined && summary.in_flight);

  if (retrying || summary.global_banner === "refreshing" || summary.in_flight || domainInFlight) {
    return {
      kind: "refreshing",
      text: "Refreshing…",
      clock,
      alerts,
      schemaDriftAlert,
      retry,
    };
  }

  if (
    summary.global_banner === "supervisor_stopped" &&
    summary.supervisor.disabled_reason !== "SCREENER_REFRESH_WORKER=0"
  ) {
    return {
      kind: "supervisor_stopped",
      text: "Supervisor stopped",
      clock,
      alerts,
      schemaDriftAlert,
      retry,
    };
  }

  if (summary.global_banner === "bootstrapping" || dom?.status === "bootstrapping") {
    return {
      kind: "bootstrapping",
      text: "Bootstrapping…",
      clock,
      alerts,
      schemaDriftAlert,
      retry,
    };
  }

  if (
    summary.global_banner === "upstream_degraded" ||
    dom?.status === "warning" ||
    dom?.status === "unavailable"
  ) {
    return {
      kind: "degraded",
      text: "Upstream provider degraded",
      clock,
      alerts,
      schemaDriftAlert,
      retry,
    };
  }

  return {
    kind: "ok",
    text: null,
    clock,
    alerts,
    schemaDriftAlert,
    retry,
  };
}

/**
 * What the polite announcer says on a change of state, or null to leave it
 * as it is (a poll that changes nothing announces nothing).
 */
export function announcement(prev: StripState | null, next: StripState): string | null {
  if (prev === null || prev === next) return null;
  if (next === "failed") return "Could not check the server";
  if (next === "overdue") return "Refresh is overdue";
  if (next === "normal" && prev === "failed") return "The server answered again";
  if (next === "normal" && prev === "overdue") return "Refresh is no longer overdue";
  return null;
}
