import { dayKey, formatDay, formatTimeZone } from "@/lib/brussels-time";
import type { LiveStatus } from "@/lib/live-poll";
import { offReason, stripModel, stripTime, type DomainStripContext, type StripModel } from "@/lib/refresh-strip";
import type { EquitiesStatus } from "@/lib/types/equities";

/** Source-aware worker cadence; all times come from the authoritative server. */

export const EQUITIES_STRIP_HELP =
  "The keyless primary perpetual source refreshes every 15 minutes, including weekends. " +
  "Cash-market secondary data and reconstructed reference rates refresh only when their own source is due; " +
  "a cash closure is not a perpetual-market closure. Page checked uses the server clock; " +
  "this page re-checks every minute while visible. Overdue means more than 5 minutes past the expected refresh.";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

const EQUITIES_REASONS: Record<string, string> = {
  "missing-key": "the keyed secondary source is not configured; the primary does not require a key",
};

export interface EquitiesStripModel extends StripModel {
  lastBar: string | null;
}

function instant(value: string | null | undefined): number | null {
  if (!value) return null;
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? ms : null;
}

/** `Mon 12 Oct 22:30 CEST`, always with its Brussels weekday and date. */
export function refreshTime(ms: number | null): string {
  if (ms === null) return "n/a";
  const date = new Date(ms);
  const weekday = WEEKDAYS[(((dayKey(date) + 4) % 7) + 7) % 7];
  return `${weekday} ${formatDay(date)} ${formatTimeZone(date)}`;
}

export function equitiesOffReason(reason: string | null): string {
  const mapped = reason ? EQUITIES_REASONS[reason] : undefined;
  return mapped ?? offReason(reason);
}

export function equitiesStripModel(status: LiveStatus, nowMs: number | null, ctx?: DomainStripContext): EquitiesStripModel {
  const base = stripModel(status, nowMs, ctx);
  const model: EquitiesStripModel = { ...base, help: EQUITIES_STRIP_HELP, lastBar: null, notes: [] };
  const last = status.lastGood;
  if (!last) return model;

  const s = last.status as EquitiesStatus;
  const next = instant(s.next_tick_at);
  const ref = nowMs ?? last.serverMs;
  model.lastBar = s.last_bar_date ? `Cached daily date ${s.last_bar_date}; chart intervals and source health are shown per ticker` : null;
  if (base.off) {
    model.off =
      `Automatic source refresh is off (${equitiesOffReason(s.disabled_reason)}). ` +
      "This page still re-checks every minute.";
  }
  if (base.first) model.first = `Server has not finished its first refresh. Next expected refresh ${refreshTime(next)}`;
  if (base.next) model.next = `Next expected refresh ${refreshTime(next)}`;
  if ((s.last_tick_failed ?? 0) > 0) {
    model.notes.push(`${s.last_tick_failed} tickers did not refresh in that run`);
  }
  if (s.backoff_seconds > 0) {
    model.notes.push(`Refreshes are failing; retrying about ${stripTime(next, ref)}`);
  }
  return model;
}
