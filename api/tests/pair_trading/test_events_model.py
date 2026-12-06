"""EventRecord validators (REF 11.4)."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from api.models.pair_trading.common import Provenance, Sourced
from api.models.pair_trading.events import EventRecord

PROV = Provenance(source_id="defillama-emissions", source_label="DefiLlama emissions",
                  observed_at="2026-11-16T00:00:00Z", fetched_at="2026-11-16T00:00:00Z")


def _ev(**over):
    base = dict(id="e1", kind="unlock", coin_id="sui", date_precision="day", start="2026-12-01", end=None,
                announced_at=None, scheduled_for="2026-12-01", observed_at=None, size=None, size_measure=None,
                revision=None, prov=PROV)
    return EventRecord(**{**base, **over})


def test_day_event_without_end_is_accepted():
    assert _ev().end is None


@pytest.mark.parametrize("precision", ["month", "quarter"])
def test_month_or_quarter_precision_requires_end(precision):
    with pytest.raises(ValidationError, match="end"):
        _ev(date_precision=precision)
    assert _ev(date_precision=precision, end="2026-12-31").end == "2026-12-31"


def test_vote_requires_end():
    with pytest.raises(ValidationError, match="end"):
        _ev(kind="governance-vote", date_precision="instant", start="2026-12-01T00:00:00Z")
    assert _ev(kind="governance-vote", end="2026-12-05").kind == "governance-vote"


def test_size_requires_size_measure():
    size = Sourced[float](value=1000.0, state="ok", prov=PROV)
    with pytest.raises(ValidationError, match="size_measure"):
        _ev(size=size)
    assert _ev(size=size, size_measure="tokens").size.value == 1000.0


def test_market_wide_row_has_no_coin():
    assert _ev(kind="market-wide", coin_id=None).coin_id is None


def test_unknown_kind_is_rejected():
    with pytest.raises(ValidationError):
        _ev(kind="airdrop")
