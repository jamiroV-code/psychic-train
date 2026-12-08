"""Value envelope invariants (REF section 4): each has a passing and a failing case."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from api.models.pair_trading.common import (BarInterval, Coverage, Provenance, SourceStatus, Sourced,
                                            ValueState)

PROV = Provenance(source_id="binance-usdm", source_label="Binance USD-M", observed_at="2026-11-16T00:00:00Z",
                  fetched_at="2026-11-16T00:05:00Z")


def test_ok_state_with_value_and_dated_provenance_is_accepted():
    s = Sourced[float](value=1.5, state="ok", prov=PROV)
    assert s.value == 1.5 and s.prov.source_id == "binance-usdm"


def test_ok_state_without_value_is_rejected():
    with pytest.raises(ValidationError, match="ok"):
        Sourced[float](value=None, state="ok", prov=PROV)


@pytest.mark.parametrize("prov", [None, Provenance(source_id="x", source_label="X", observed_at=None,
                                                   fetched_at=None)])
def test_ok_state_without_dated_provenance_is_rejected(prov):
    with pytest.raises(ValidationError):
        Sourced[float](value=1.0, state="ok", prov=prov)


def test_identity_unverified_with_a_value_is_rejected():
    with pytest.raises(ValidationError, match="identity-unverified"):
        Sourced[float](value=3.0, state="identity-unverified")
    assert Sourced[float](value=None, state="identity-unverified").value is None


@pytest.mark.parametrize("state", ["missing", "not-covered", "no-market-data-source", "source-not-approved",
                                   "unavailable-input", "not-enough-history", "not-collected-yet",
                                   "anchor-not-covered", "conversion-unavailable"])
def test_a_bare_zero_cannot_stand_in_for_a_missing_value(state):
    with pytest.raises(ValidationError):
        Sourced[float](value=0, state=state)
    assert Sourced[float](value=None, state=state).state == state


def test_stale_and_source_unavailable_may_carry_last_good_value():
    assert Sourced[float](value=2.0, state="stale", prov=PROV).value == 2.0
    s = Sourced[float](value=2.0, state="source-unavailable", prov=PROV, unavailable_since="2026-11-16T01:00:00Z")
    assert s.unavailable_since == "2026-11-16T01:00:00Z"


def test_source_unavailable_value_needs_unavailable_since():
    with pytest.raises(ValidationError, match="unavailable_since"):
        Sourced[float](value=2.0, state="source-unavailable", prov=PROV)


def test_unknown_state_is_rejected():
    with pytest.raises(ValidationError):
        Sourced[float](value=None, state="unknown")


def test_value_state_bar_interval_and_status_literals_are_the_ref_lists():
    assert set(ValueState.__args__) == {
        "ok", "stale", "source-unavailable", "identity-unverified", "no-market-data-source", "not-covered",
        "missing", "unavailable-input", "not-enough-history", "not-collected-yet", "anchor-not-covered",
        "conversion-unavailable", "source-not-approved"}
    assert BarInterval.__args__ == ("1m", "5m", "15m", "1h", "4h", "1d")
    with pytest.raises(ValidationError):
        SourceStatus(source_id="a", label="A", family="bars", state="fine", last_success_at=None,
                     unavailable_since=None, covered=0, total=1)


def test_counts_have_no_default():
    with pytest.raises(ValidationError):
        Coverage(shown=1, hidden=0, total=1)
    with pytest.raises(ValidationError):
        SourceStatus(source_id="a", label="A", family="bars", state="ok", last_success_at=None,
                     unavailable_since=None, total=1)


def test_source_status_reason_is_optional_and_defaults_to_none():
    """CR-P06-REASON: one closed code or None; older callers that pass no reason keep working."""
    s = SourceStatus(source_id="a", label="A", family="bars", state="ok", last_success_at=None,
                     unavailable_since=None, covered=0, total=1)
    assert s.reason is None
    assert SourceStatus(source_id="a", label="A", family="bars", state="ok", last_success_at=None,
                        unavailable_since=None, covered=0, total=1, reason="archive_flagged").reason == "archive_flagged"
