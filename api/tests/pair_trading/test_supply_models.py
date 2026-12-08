"""Phase 06 Stage 2a supply models (S2-A2): validators that keep a measure honest and flags tied to a basis."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from api.models.pair_trading.common import Provenance, Sourced
from api.models.pair_trading.supply import (KIND_CODES, MeasureInputs, UnlockEvent, UnlockRevision,
                                            SupplyCoverageResponse, SupplyRevisionsResponse, SupplyUnlocksResponse)

PROV = Provenance(source_id="coingecko-supply", source_label="CoinGecko markets", observed_at="2026-12-01T10:00:00Z",
                  fetched_at="2026-12-01T10:05:00Z", unit="percent")
MISSING = Sourced[float](value=None, state="unavailable-input", reason="no archived supply snapshot")


def _event(**kw) -> UnlockEvent:
    base = dict(id="qzx:team", coin_id="qzx", event_id="team", kind="one-off", kind_text="one-off",
                date="2026-12-01", date_precision="day", end=None, tokens="10", tokens_per_year=None,
                tokens_derivation="stated", recipient_label="Team", source_url="https://docs.q.test/a",
                source_published_on=None, checked_at="2026-11-20", schedule_recorded_on="2026-11-27",
                reconstructed_from=None, treasury_transfer=None, relocked=None, flag_basis=None,
                flag_source_url=None, pct_circulating=MISSING, pct_max_supply=MISSING, usd_value=MISSING,
                usd_vs_average_daily_volume=MISSING, inputs=MeasureInputs())
    base.update(kw)
    return UnlockEvent(**base)


def test_a_measure_without_value_needs_no_input_facts():
    assert _event().pct_circulating.state == "unavailable-input"


def test_ok_supply_measure_needs_its_supply_date():
    ok = Sourced[float](value=2.5, state="ok", prov=PROV)
    with pytest.raises(ValidationError, match="supply_date"):
        _event(pct_circulating=ok)
    assert _event(pct_circulating=ok, inputs=MeasureInputs(supply_date="2026-12-01")).pct_circulating.value == 2.5


def test_ok_dollar_measures_need_price_and_window_facts():
    ok = Sourced[float](value=1.0, state="ok", prov=PROV)
    with pytest.raises(ValidationError, match="price"):
        _event(usd_value=ok)
    with pytest.raises(ValidationError, match="window"):
        _event(usd_vs_average_daily_volume=ok,
               inputs=MeasureInputs(price_usd=1.0, price_date="2026-12-01", venue="Binance"))
    e = _event(usd_value=ok, usd_vs_average_daily_volume=ok,
               inputs=MeasureInputs(price_usd=1.0, price_date="2026-12-01", venue="Binance",
                                    window_start="2026-10-31", window_end="2026-11-30", days_used=30))
    assert e.inputs.days_used == 30


def test_flags_are_none_unless_a_basis_with_its_link_is_given():
    with pytest.raises(ValidationError, match="flag"):
        _event(treasury_transfer=True)
    with pytest.raises(ValidationError, match="flag"):
        _event(relocked=False, flag_basis="project-statement")
    e = _event(treasury_transfer=True, flag_basis="project-statement", flag_source_url="https://q.test/blog")
    assert e.treasury_transfer is True and e.relocked is None


def test_kind_text_is_a_closed_code_never_free_text():
    """CR-P06-KINDCODE: the document's own wording is not exposed; `kind_text` is one of four codes."""
    assert KIND_CODES == ("one-off", "step-change", "continuous-emission", "as-published")
    with pytest.raises(ValidationError):
        _event(kind=None, kind_text="released gradually")
    assert _event(kind=None, kind_text="as-published").kind_text == "as-published"
    with pytest.raises(ValidationError, match="as-published"):
        _event(kind=None, kind_text="one-off")


def test_revision_needs_the_side_its_change_names():
    with pytest.raises(ValidationError):
        UnlockRevision(id="q:a", event_id="a", change="moved", first_seen_on="2026-11-28",
                       earlier_on="2026-11-27", earlier=None, later=None, later_checked_at=None, gap_days=0)


def test_every_response_carries_sources_generated_at_and_chart_health():
    for m in (SupplyUnlocksResponse, SupplyRevisionsResponse, SupplyCoverageResponse):
        assert {"sources", "generated_at", "chart_health"} <= set(m.model_fields), m.__name__
        assert m.model_fields["chart_health"].default is None
        assert not any(w in f for f in m.model_fields for w in ("threshold", "countdown", "expected"))
