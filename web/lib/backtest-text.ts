/**
 * Plain-English labels, code explanations, and condition formatting for `/backtest`.
 * Every number carries its unit and period; no jargon words are emitted in copy.
 */

import type {
  CampaignRow,
  DecisionVerdict,
  ReportRow,
  TryState,
  VerdictCondition,
} from "@/lib/types/backtest";

export const SEALED_MESSAGE = "Opens when this campaign is decided.";

export const EMPTY_CAMPAIGNS_COPY = [
  "A campaign locks a strategy, its test period, and every version to be tried in the ledger before any result is seen, so every look is counted against luck and against holding the same coins.",
  "The first campaign comes about 20 January; campaigns are registered from a file, not created on this page.",
] as const;

const CODE_WORDS: Readonly<Record<string, string>> = {
  // Worker status
  research_worker_off: "The calculation program is switched off.",
  research_worker_offline: "The calculation program has been silent for more than a minute.",
  "worker-offline": "The calculation program is not available right now.",

  // Ledger & campaign rules
  "ledger-broken": "The ledger was changed or damaged. Nothing can be added until it is checked.",
  "ledger-moved": "A new try was added while the proof was running. Ask for the proof again.",
  "campaign-decided": "The decision is already written; this campaign is closed.",
  "still-running": "Wait until every try and the proof have finished.",
  "tries-never-run":
    "Some registered tries were never run. Run them first, or confirm that they count as lost.",
  "nothing-to-repeat":
    "Only a try that failed, was stopped, or was lost can be asked to run again.",
  "unknown-campaign": "There is no campaign with this address.",
  "unknown-trial": "This trial could not be found in the ledger.",
  "unknown-job": "This background job could not be found.",
  "job-has-ended": "This job has already ended.",
  "one-candidate-needed":
    "Name the strategy that must prove itself: one candidate, or strategy books.",
  "one-candidate-per-strategy": "Two versions of the same strategy cannot both be candidates.",
  "combination-after-the-look":
    "A combination must be registered together with each of its parts before any part is looked at.",
  "duplicate-spec": "The same strategy description appears twice in this campaign.",
  "unknown-role": "Every try needs a valid role and a non-empty name.",
  "question-needed": "A campaign needs both a name and a question.",
  "stage-or-cutoff-invalid":
    "The stage must be 1 or 2, and the store load cutoff must be above zero.",
  "period-empty": "The test period ends before it begins.",
  "unregistered-spec": "This strategy description is not registered in the campaign.",
  "duplicate-trial": "This try already has a completed result in the ledger.",
  "another-look-is-open": "Another run for this try is already open.",
  "unknown-look": "The look record for this run could not be found.",

  // Proof NotApplicable reasons
  "candidate-without-a-result": "The candidate try does not have a completed result yet.",
  "not-applicable-short-history":
    "The history is too short: at least 365 days before and 365 tested days are required.",
  "not-applicable-low-n":
    "This choice rests on yearly or quarterly inputs with too few separate cases to test.",
  "series-missing": "One or more required daily series are missing from the completed trial.",
  "series-do-not-fit": "The daily series do not match in start date or length.",
  "yardstick-not-possible":
    "The holding-the-same-coins comparison could not be calculated for this period.",
  "fixed-size-required": "The proof requires a fixed position size across the whole period.",
  "stage-2-has-its-own-grade": "Stage 2 campaigns use the Grade 2 live-period test, not Grade 1.",
  "stage-1-has-its-own-grade": "Stage 1 campaigns use the Grade 1 history test, not Grade 2.",
  "no-such-look": "Grade 2 allows only the 12-month first look and the 24-month second look.",
  "look-too-early": "Not enough days have passed after the lock date for this look yet.",
  "not-before-step-9": "Combining multiple strategies in one book is locked until Step 9.",
  "source-not-for-trading": "At least one data input is not approved for trading.",

  // Replay & data errors
  stopped: "Stopped at your request.",
  lease_lost: "The calculation program stopped or lost contact before finishing.",
  "lease-lost": "The calculation program stopped or lost contact before finishing.",
  "not-the-look-of-this-job": "The calculation lock did not match this job.",
  "funding-gap": "Funding rate data had a gap during the test period.",
  "execution-bars-gap": "Hourly price bars had a gap during the test period.",
  "no-causal-history": "No input data was known before any decision moment in this period.",
  "prior-not-measured": "Historical spreads for this strategy kind have not been measured yet.",
  "ingest-cutoff-required": "The store load cutoff is missing or newer than the store.",
  "ingest-cutoff-ahead": "The requested store load cutoff is newer than the store.",
  "needs-trial-ledger": "Real prices stay locked unless the try is registered in the ledger.",
  "no-hl-perp": "One or more coins have no Hyperliquid perpetual history for this period.",
  "series-not-in-lake": "A required price or signal series is missing from the research store.",
  "unknown-series": "A referenced data series could not be found in the research store.",
  "position-out-of-range": "A signal produced a position outside the allowed -1 to +1 range.",
  "clock-before-availability":
    "The decision time is earlier than when daily bars become known (00:01 UTC).",
  "gross-above-leverage": "Requested exposure is higher than the allowed leverage.",
  "leverage-exceeds-tier": "Requested leverage exceeds the exchange limit for one of the coins.",
  "cross-margin-unsupported": "Only isolated margin is supported.",
  "unsupported-source": "One of the data inputs is not supported for historical replay.",
  "missing-suggestion-rule": "One of the compass inputs has no rule set.",
  "campaign-invalid": "The campaign file is missing required fields or has an invalid setting.",
  "campaign-mismatch": "Every try in a campaign must share the same period and store cutoff.",
  "campaign-too-large": "The campaign file is larger than the 2 MB limit.",
  "validation-error": "One of the settings in the description is not valid.",
  "lake-maintenance": "The research store is busy right now. Try again in a minute.",
  lake_busy: "The research store is busy right now. Try again in a minute.",
  lake_unavailable: "The research store is currently unavailable.",
  answer_too_large: "The calculation output was too large to store.",
  "forbidden-origin": "This write request was blocked because the browser origin is not allowed.",
};

export function explainCode(code: string | null | undefined, fallbackMessage?: string | null): string {
  if (code && Object.hasOwn(CODE_WORDS, code)) {
    return CODE_WORDS[code];
  }
  if (fallbackMessage && fallbackMessage.trim() && fallbackMessage.trim() !== code) {
    return fallbackMessage.trim();
  }
  if (!code) {
    return "An unexpected problem stopped this step.";
  }
  const readable = code.replaceAll(/[-_]+/g, " ").trim();
  return `This step could not finish (${readable}).`;
}

export function formatLedgerState(state: "ok" | "broken" | "empty"): string {
  switch (state) {
    case "ok":
      return "Ledger whole";
    case "empty":
      return "Ledger empty";
    case "broken":
      return "Ledger broken — nothing can be added until checked";
  }
}

export function formatTryRole(role: string): string {
  switch (role) {
    case "candidate":
      return "Candidate";
    case "registered":
      return "Registered try";
    case "explains":
      return "Explanation";
    case "robustness":
      return "Sturdiness check";
    case "look":
      return "Live look";
    default:
      return role;
  }
}

export function formatTryState(state: TryState): string {
  switch (state) {
    case "not_run":
      return "Registered, never run";
    case "waiting":
      return "Waiting in queue";
    case "running":
      return "Running now";
    case "completed":
      return "Completed";
    case "failed":
      return "Failed";
    case "cancelled":
      return "Stopped";
    case "interrupted":
      return "Lost look";
  }
}

/**
 * Always newest first (H14: never sorted or filtered by any test number).
 */
export function sortCampaignsNewestFirst(campaigns: readonly CampaignRow[]): CampaignRow[] {
  return campaigns
    .map((campaign, idx) => ({ campaign, idx, ts: Date.parse(campaign.created_utc) }))
    .sort((a, b) => {
      const aOk = Number.isFinite(a.ts);
      const bOk = Number.isFinite(b.ts);
      if (aOk && bOk && b.ts !== a.ts) return b.ts - a.ts;
      return a.idx - b.idx;
    })
    .map((item) => item.campaign);
}

export function formatUsd(value: number, signed = false): string {
  if (!Number.isFinite(value)) return "—";
  const abs = Math.abs(value);
  const formatted = new Intl.NumberFormat("en-US", {
    minimumFractionDigits: abs < 1000 ? 2 : 0,
    maximumFractionDigits: abs < 1000 ? 2 : 0,
  }).format(abs);
  const sign = value < 0 ? "-" : signed && value > 0 ? "+" : "";
  return `${sign}$${formatted} USD`;
}

export function formatPercent(share: number, decimals = 1): string {
  if (!Number.isFinite(share)) return "—";
  return `${(share * 100).toFixed(decimals)}%`;
}

export function formatDecimal(value: number, decimals = 2): string {
  if (!Number.isFinite(value)) return "—";
  return value.toFixed(decimals);
}

function asNum(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function asStringArray(v: unknown): string[] | null {
  return Array.isArray(v) && v.every((item) => typeof item === "string") ? v : null;
}

export interface FormattedCondition {
  code: string;
  title: string;
  measured: string;
  line: string;
  met: boolean;
  statusLabel: "Met" | "Not met";
}

export function formatCondition(condition: VerdictCondition, periodLabel: string): FormattedCondition {
  const n = condition.numbers ?? {};
  const statusLabel: "Met" | "Not met" = condition.met ? "Met" : "Not met";

  switch (condition.code) {
    case "better-than-luck": {
      const p = asNum(n.p);
      const line = asNum(n.line);
      const distance = asNum(n.distance);
      const pText = p === null ? "—" : p < 0.001 ? "< 0.1%" : formatPercent(p, 1);
      const distText = distance === null ? "" : ` (t = ${formatDecimal(distance, 2)})`;
      return {
        code: condition.code,
        title: "Better than luck, after counting every try (vs holding the same coins)",
        measured: `Luck chance ${pText}${distText} over ${periodLabel}`,
        line: line === null ? "At most 10.0%" : `At most ${formatPercent(line, 1)}`,
        met: condition.met,
        statusLabel,
      };
    }
    case "earns-after-costs": {
      const net = asNum(n.net);
      const dear = asNum(n["net_at_1.5x_costs"]);
      return {
        code: condition.code,
        title: "Earns net of costs (at 1x and 1.5x costs)",
        measured: `${net === null ? "—" : formatUsd(net, true)} at 1x costs; ${dear === null ? "—" : formatUsd(dear, true)} at 1.5x costs (${periodLabel})`,
        line: "Both above $0 USD",
        met: condition.met,
        statusLabel,
      };
    }
    case "still-alive": {
      const lastYear = asNum(n.beyond_the_yardstick_in_the_last_year);
      return {
        code: condition.code,
        title: "Ahead of holding the same coins in the last 12 months",
        measured: `${lastYear === null ? "—" : formatUsd(lastYear, true)} over the last 365 days of ${periodLabel}`,
        line: "Above $0 USD",
        met: condition.met,
        statusLabel,
      };
    }
    case "no-hidden-crash": {
      const days = asNum(n.days);
      const daysLine = asNum(n.days_line);
      const blocks = asNum(n.five_days);
      const blocksLine = asNum(n.five_days_line);
      return {
        code: condition.code,
        title: "Does not fall harder than it rises (L-skewness)",
        measured: `Daily: ${days === null ? "—" : formatDecimal(days, 3)}; 5-day blocks: ${blocks === null ? "—" : formatDecimal(blocks, 3)} (${periodLabel})`,
        line: `Daily at least ${daysLine === null ? "—" : formatDecimal(daysLine, 3)}; 5-day blocks at least ${blocksLine === null ? "—" : formatDecimal(blocksLine, 3)}`,
        met: condition.met,
        statusLabel,
      };
    }
    case "never-closed-by-force": {
      const dates = asStringArray(n.at_2x_costs_on) ?? [];
      return {
        code: condition.code,
        title: "No forced liquidation at 2x costs",
        measured:
          dates.length === 0
            ? `0 forced liquidations (${periodLabel})`
            : `${dates.length} forced ${dates.length === 1 ? "liquidation" : "liquidations"} on ${dates.join(", ")} (${periodLabel})`,
        line: "0 forced liquidations",
        met: condition.met,
        statusLabel,
      };
    }
    case "source-for-trading": {
      const notAllowed = asStringArray(n.not_allowed);
      return {
        code: condition.code,
        title: "Every data source is approved for trading",
        measured:
          notAllowed === null
            ? `Input list missing from trial (${periodLabel})`
            : notAllowed.length === 0
              ? `0 unapproved sources (${periodLabel})`
              : `${notAllowed.length} unapproved: ${notAllowed.join(", ")} (${periodLabel})`,
        line: "0 unapproved sources",
        met: condition.met,
        statusLabel,
      };
    }
    case "has-a-result": {
      const why = typeof n.why === "string" ? n.why : null;
      return {
        code: condition.code,
        title: "Completed result recorded in the ledger",
        measured: why ? `No completed result — ${explainCode(why)}` : "No completed result recorded",
        line: "Completed result required",
        met: condition.met,
        statusLabel,
      };
    }
    default: {
      const pairs = Object.entries(n)
        .map(([k, v]) => `${k}: ${String(v)}`)
        .join(", ");
      return {
        code: condition.code,
        title: condition.code.replaceAll("-", " "),
        measured: pairs ? `${pairs} (${periodLabel})` : periodLabel,
        line: "Condition required",
        met: condition.met,
        statusLabel,
      };
    }
  }
}

export function extractDecisionVerdict(reports: readonly ReportRow[]): {
  report: ReportRow;
  verdict: DecisionVerdict;
} | null {
  for (let i = reports.length - 1; i >= 0; i--) {
    const report = reports[i];
    if (report.kind !== "decision") continue;
    const r = report.results as Partial<DecisionVerdict> | null;
    if (r && Array.isArray(r.grades)) {
      return {
        report,
        verdict: {
          grade: typeof r.grade === "number" ? r.grade : 1,
          question: typeof r.question === "string" ? r.question : "",
          first: typeof r.first === "string" ? r.first : "",
          last: typeof r.last === "string" ? r.last : "",
          before: typeof r.before === "number" ? r.before : 0,
          tries: typeof r.tries === "number" ? r.tries : 0,
          lost: typeof r.lost === "number" ? r.lost : 0,
          carried: typeof r.carried === "number" ? r.carried : 0,
          finds_an_edge_of_1: typeof r.finds_an_edge_of_1 === "number" ? r.finds_an_edge_of_1 : 0,
          grades: r.grades,
          beside: (r.beside && typeof r.beside === "object" ? r.beside : {}) as Record<string, unknown>,
        },
      };
    }
  }
  return null;
}

export function extractNoteReports(reports: readonly ReportRow[]): Array<{
  report: ReportRow;
  code: string | null;
}> {
  return reports
    .filter((r) => r.kind === "note")
    .map((report) => ({
      report,
      code: typeof report.results?.no_answer === "string" ? report.results.no_answer : null,
    }));
}
