"""From a file to a campaign in the ledger (Step 6 plan, D11): every description that will be tried, and the one that must prove itself, before
anybody has seen a result."""
from __future__ import annotations

from datetime import date
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from api.analytics.backtest import costs, margin, spec as specs
from api.data import trial_ledger


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Try(_Part):
    name: str = Field(min_length=1, max_length=120)
    role: Literal["candidate", "registered", "explains", "robustness"]
    spec: dict[str, Any]


class CampaignFile(_Part):
    name: str = Field(min_length=1, max_length=120)
    hypothesis: str = Field(min_length=1, max_length=2000)
    stage: Literal[1, 2]
    human_prior_cutoff: date | None
    carried_from: str | None
    tries: list[Try] = Field(min_length=1, max_length=200)


def may_be_tried(spec: specs.AnySpec) -> None:
    """Everything it would pay was measured."""
    if not costs.measured(spec.kind):
        raise specs.SpecError("prior-not-measured", "the spreads it would pay on older days are still a guess")


def read(raw: str | bytes) -> dict[str, Any]:
    """What `trial_ledger.register` takes. All descriptions are about the same load of the store, and all that count about the same days. What only
    tries the sturdiness may look at a part of them: a second exchange that began later stands here from the first day, and its days cannot be moved."""
    try:
        file = CampaignFile.model_validate_json(raw)
    except ValidationError as e:
        raise specs.SpecError("campaign-invalid", "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:3])) from e
    found, tiers = [], margin.TierBook.load()
    for one in file.tries:
        spec = specs.parse(json.dumps(one.spec))
        may_be_tried(spec)
        if one.role != "robustness" and spec.sizing.mode != "fixed_notional":
            raise specs.SpecError("fixed-size-required", f"{one.name}: the proof asks one fixed size for the whole period")
        specs.check(spec, tiers.highest)                             # what can be known now must not cost a look later
        found.append((spec, trial_ledger.Registered(specs.text(spec), one.role, one.name)))
    same = {(s.period.start, s.period.end, s.ingest_cutoff) for s, r in found if r.role != "robustness"}
    if len(same) != 1 or any(s.ingest_cutoff != cutoff or s.period.start < start or s.period.end > end for start, end, cutoff in same for s, _ in found):
        raise specs.SpecError("campaign-mismatch", "every try has the same period and the same ingest_cutoff")
    start, end, cutoff = same.pop()
    return {"name": file.name, "hypothesis": file.hypothesis, "stage": file.stage, "human_prior_cutoff": file.human_prior_cutoff, "carried_from": file.carried_from,
            "period": (start, end), "ingest_cutoff": cutoff, "specs": [r for _, r in found]}
