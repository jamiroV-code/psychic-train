/**
 * Typed shapes for `/api/backtest` (Step 6 PR 5 & PR 6).
 * Mirrors `api/models/backtest.py` and `api/analytics/backtest/grades.py`.
 */

import type { ChartHealth } from "@/lib/types/screener";

export type TryState =
  | "not_run"
  | "waiting"
  | "running"
  | "completed"
  | "failed"
  | "cancelled"
  | "interrupted";

export type TryRole = "candidate" | "registered" | "explains" | "robustness" | "look";

export interface BacktestWorker {
  ready: boolean;
  why_not: string | null;
  last_seen_utc: string | null;
}

export interface BacktestLedgerState {
  state: "ok" | "broken" | "empty";
  campaigns: number;
  looks: number;
  sign: string | null;
}

export interface CampaignRow {
  campaign_id: string;
  name: string;
  question: string;
  stage: number;
  created_utc: string;
  period_start: string;
  period_end: string;
  tries: number;
  looked: number;
  decided: boolean;
}

export interface BacktestDeskResponse {
  worker: BacktestWorker;
  ledger: BacktestLedgerState;
  campaigns: CampaignRow[];
  chart_health: ChartHealth;
}

export interface CampaignTry {
  name: string;
  role: string;
  spec_sha256: string;
  state: TryState;
  error_code: string | null;
  trial_id: string | null;
  job_id: string | null;
  sealed: boolean;
}

export interface VerdictCondition {
  code: string;
  met: boolean;
  numbers: Record<string, unknown>;
}

export interface WithoutLotsBeside {
  distance: number;
  p: number;
  borderline: boolean;
}

export interface TwoMonthsBeside {
  blocks: number[];
  without_the_best: number;
  mean_of_a_block?: [number, number];
}

export interface ItsPartsBeside {
  best: string | null;
  parts_without_a_result: number;
  better_than_the_best: boolean | null;
}

export interface GradeBeside {
  result?: number;
  yardstick?: number;
  sharpe_a_year?: number;
  sharpe_beyond_the_yardstick?: number;
  without_lots?: WithoutLotsBeside;
  two_months?: TwoMonthsBeside;
  slope_against_holding?: number | null;
  expect?: number;
  n_raw?: number;
  n_eff?: number | null;
  dsr?: number | null;
  pbo?: number | null;
  its_parts?: ItsPartsBeside;
  [key: string]: unknown;
}

export interface CandidateGrade {
  trial_id: string;
  name: string;
  passed: boolean;
  conditions: VerdictCondition[];
  beside: GradeBeside;
}

export interface DecisionVerdict {
  grade: number;
  question: string;
  first: string;
  last: string;
  before: number;
  tries: number;
  lost: number;
  carried: number;
  finds_an_edge_of_1: number;
  grades: CandidateGrade[];
  beside: Record<string, unknown>;
}

export interface NoteReportResults {
  no_answer: string;
  [key: string]: unknown;
}

export interface ReportRow {
  report_id: string;
  kind: "decision" | "note";
  created_utc: string;
  method: Record<string, unknown>;
  results: Record<string, unknown>;
}

export interface CampaignDetailResponse {
  campaign: CampaignRow;
  ingest_cutoff: number;
  human_prior_cutoff: string | null;
  carried_from: string | null;
  carried_looks: number;
  tries: CampaignTry[];
  reports: ReportRow[];
  proving: boolean;
  proof_refused: string | null;
  chart_health: ChartHealth;
}

export interface TrialSeries {
  first_day: string;
  start: number;
  daily: number[];
}

export interface TrialDetailResponse {
  trial_id: string;
  campaign_id: string;
  name: string;
  role: string;
  state: TryState;
  error_code: string | null;
  sealed: boolean;
  runs: string[];
  numbers: Record<string, unknown> | null;
  spec: Record<string, unknown>;
  series: Record<string, TrialSeries>;
  chart_health: ChartHealth;
}

export interface AskedJobsResponse {
  jobs: string[];
}
