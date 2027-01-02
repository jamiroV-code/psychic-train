"""`/backtest`: does this rule hold after costs, and after counting every try? What is sealed comes without a number."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from api.models.screener import ChartHealth

State = Literal["not_run", "waiting", "running", "completed", "failed", "cancelled", "interrupted"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Worker(Strict):
    """`ready`: what is asked now will be done. `why_not`: `research_worker_off` (its switch) or `research_worker_offline` (silent for a minute)."""
    ready: bool
    why_not: str | None
    last_seen_utc: str | None


class LedgerState(Strict):
    """`sign` changes with every row; the same one goes out with the daily message."""
    state: Literal["ok", "broken", "empty"]
    campaigns: int
    looks: int
    sign: str | None


class CampaignRow(Strict):
    campaign_id: str
    name: str
    question: str
    stage: int
    created_utc: str
    period_start: str
    period_end: str
    tries: int
    looked: int
    decided: bool


class Desk(Strict):
    worker: Worker
    ledger: LedgerState
    campaigns: list[CampaignRow]
    chart_health: ChartHealth


class Try(Strict):
    """One look; or a job that has not looked yet, or was refused before it could (then without a trial, and it may be asked again); or a registered
    description that nobody has run. `sealed`: it only explains, and opens with the decision."""
    name: str
    role: str
    spec_sha256: str
    state: State
    error_code: str | None = None
    trial_id: str | None = None
    job_id: str | None = None
    sealed: bool = False


class ReportRow(Strict):
    report_id: str
    kind: Literal["decision", "note"]
    created_utc: str
    method: dict[str, Any]
    results: dict[str, Any]


class CampaignDetail(Strict):
    campaign: CampaignRow
    ingest_cutoff: int
    human_prior_cutoff: str | None
    carried_from: str | None
    carried_looks: int
    tries: list[Try]
    reports: list[ReportRow]
    proving: bool
    proof_refused: str | None                                        # why the last time the proof was asked gave neither a decision nor a note
    chart_health: ChartHealth


class TrialSeries(Strict):
    """What every day brought, in dollars after all costs."""
    first_day: str
    start: float
    daily: list[float]


class TrialDetail(Strict):
    trial_id: str
    campaign_id: str
    name: str
    role: str
    state: State
    error_code: str | None
    sealed: bool
    runs: list[str]                                                  # the names `series` may ask for
    numbers: dict[str, Any] | None
    spec: dict[str, Any]
    series: dict[str, TrialSeries]
    chart_health: ChartHealth


class RunAsk(Strict):
    """`again`: descriptions whose look failed, was stopped or was lost, and that may cost one more look."""
    again: list[str] = Field(default_factory=list, max_length=200)


class ProveAsk(Strict):
    """`also_unrun`: decide although registered tries were never run. Each then counts as a lost one, and the campaign is closed for ever."""
    also_unrun: bool = False


class NewCampaign(Strict):
    campaign_id: str


class Asked(Strict):
    """The jobs that were added; what was done already, or waits, is not asked again."""
    jobs: list[str] = Field(default_factory=list)
