"""Step R R1, A10: every seeded incident gives its expected verdict; for the partial incidents that is the sub-source row.

The corpus lives in `api/tests/fixtures/reliability_incidents/<id>/incident.json`. Payloads carry no key, no account
address and no IP address: the repository is public.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from api.data import supervisor_adapters
from api.data.reliability import audit
from api.scripts import snapshot_chain_growth, snapshot_narrative

CORPUS = Path(__file__).resolve().parents[2] / "fixtures" / "reliability_incidents"
INCIDENTS = sorted(p.name for p in CORPUS.iterdir() if (p / "incident.json").is_file())
REQUIRED = {
    "gdelt-timespan", "l2beat-partial", "narrative-proxies-partial", "gbp-gbx-100x", "challenge-page",
    "fred-unit-change", "normal-forming-tail", "normal-crash",
}


def _load(incident_id: str) -> dict:
    return json.loads((CORPUS / incident_id / "incident.json").read_text(encoding="utf-8"))


def _frame(incident_id: str, name: str, time_column: str) -> pd.DataFrame | None:
    path = CORPUS / incident_id / name
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df[time_column] = pd.to_datetime(df[time_column], utc=True)
    return df


def test_corpus_holds_every_named_incident():
    assert REQUIRED <= set(INCIDENTS)


@pytest.mark.parametrize("incident_id", INCIDENTS)
def test_corpus_payloads_are_public_safe(incident_id):
    text = "".join(p.read_text(encoding="utf-8") for p in (CORPUS / incident_id).iterdir() if p.is_file())
    assert not re.search(r"\b0x[0-9a-fA-F]{40}\b", text), "account address"
    assert not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", text), "IP address"
    assert not re.search(r"(?i)(api[_-]?key|secret|token)\s*[=:]", text), "key"


@pytest.mark.parametrize("incident_id", [i for i in INCIDENTS if _load(i)["kind"] == "audit"])
def test_audit_incident_gives_its_verdict(incident_id):
    spec = _load(incident_id)
    tc = spec["time_column"]
    batch = _frame(incident_id, "batch.csv", tc)
    if batch is None:
        batch = pd.DataFrame(columns=[tc, "value"])
    payload = spec.get("payload")
    ctx = audit.AuditContext(
        **spec["context"],
        time_column=tc,
        history=_frame(incident_id, "history.csv", tc),
        payload_head=(CORPUS / incident_id / payload).read_text(encoding="utf-8")[:4096] if payload else None,
    )
    v = audit.audit_batch(spec["dataset_id"], batch, ctx)
    exp = spec["expected"]
    assert v.verdict == exp["verdict"], spec["description"]
    assert set(exp["reasons_include"]) <= set(v.reasons)
    assert len(v.accepted) == exp["written_rows"]


@pytest.mark.parametrize("incident_id", [i for i in INCIDENTS if _load(i)["kind"] == "subsources"])
def test_partial_incident_gives_its_subsource_rows(incident_id):
    spec = _load(incident_id)
    if spec["handler"] == "narrative":
        rows = supervisor_adapters.narrative_subsource_rows(
            [snapshot_narrative.SourceSummary(**s) for s in spec["summaries"]]
        )
    else:
        rows = supervisor_adapters.onchain_subsource_rows(
            [snapshot_chain_growth.SeriesSummary(**s) for s in spec["summaries"]]
        )
    got = {r["subsource_id"]: [r["status"], r["reason"]] for r in rows}
    assert got == spec["expected_rows"], spec["description"]
