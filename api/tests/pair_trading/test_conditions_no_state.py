"""Conditions carry no state name, no good or bad wording and no timeframe suggestion (Phase 08 Step B3; AC-18,
P08-5): checked on the schema (enums, string fields) and on a computed payload, with planted labels going red."""
from __future__ import annotations

from typing import Literal

import pytest
from pydantic import BaseModel

from api.analytics.pair_trading import screen
from api.analytics.pair_trading import conditions as cd
from api.models.pair_trading import conditions as models
from api.models.pair_trading.common import VALUE_STATES
from api.tests.pair_trading import no_verdict as nv
from api.tests.pair_trading import test_conditions_states as fx

# Step 0.4 list (beyond the gate's lists): words that must not appear in this phase's schema or payload.
STATE_WORDS = ("regime", "risk-on", "risk-off", "trending", "choppy", "favourable", "good", "bad", "strong", "weak",
               "fast", "slow", "recommended", "best timeframe")
ALLOWED_ENUMS = set(VALUE_STATES) | {"1m", "5m", "15m", "1h", "4h", "1d"} | {
    "ok", "stale", "unavailable", "not-approved", "not-collected-yet"}
# Every string field of the conditions models: ids, times, units or a series kind; `name` is CoinGecko's own
# category name (source_text). Common models (Sourced, Provenance, SourceStatus) are frozen and checked by nv.
STRING_FIELDS = {"start", "end", "bar_time", "universe_as_of", "generated_at", "coin_id", "category_id", "symbol",
                 "history_first", "history_last", "series_kind", "name", "interval", "tf"}
COMMON = {"Sourced", "Provenance", "SourceStatus", "ChartHealth"}


def _is_string(prop: dict) -> bool:
    if prop.get("type") == "string":
        return True
    return any(p.get("type") == "string" for p in prop.get("anyOf", []) or [])


def problems(model_list) -> list[str]:
    out = []
    for name, sch in nv.schemas_of(model_list).items():
        if any(name.startswith(c) for c in COMMON):
            continue
        for field, prop in (sch.get("properties") or {}).items():
            if w := nv.hits(field.replace("_", " "), STATE_WORDS) + nv.hits(field, STATE_WORDS):
                out.append(f"field {name}.{field}: {w}")
            if _is_string(prop) and field not in STRING_FIELDS:
                out.append(f"string field {name}.{field}")
        for v in nv._enum_values(sch):
            if v not in ALLOWED_ENUMS:
                out.append(f"enum value {v!r}")
    return out


MODELS = (models.ConditionsResponse, models.ConditionsMarketResponse, models.AggregatePricesResponse)


def test_schema_has_no_state_field_wording_field_or_extra_enum():
    assert problems(MODELS) == []
    assert nv.schema_problems(nv.schemas_of(MODELS)) == []


def test_planted_state_field_turns_red():
    class Planted(models.ConditionsResponse):
        regime: int = 0

    assert any("regime" in p for p in problems((Planted,)))


def test_planted_wording_field_turns_red():
    class Planted(models.ConditionsResponse):
        note: str = ""

    assert problems((Planted,)) == ["string field Planted.note"]


def test_planted_enum_turns_red():
    class Planted(models.ConditionsResponse):
        mode: Literal["risk-on", "risk-off"] = "risk-on"

    assert "enum value 'risk-on'" in problems((Planted,))


def _payload_hits(payload, path="$") -> list[str]:
    out = []
    if isinstance(payload, dict):
        for k, v in payload.items():
            out += _payload_hits(v, f"{path}.{k}")
    elif isinstance(payload, list):
        for i, v in enumerate(payload):
            out += _payload_hits(v, f"{path}[{i}]")
    elif isinstance(payload, str) and (w := nv.hits(payload, STATE_WORDS)):
        out.append(f"{path}: {w}")
    return out


@pytest.fixture
def computed(tmp_path, monkeypatch, isolated_cache):
    screen.clear_cache()
    fx.install(tmp_path, monkeypatch, registry=fx._reg())
    fx._write()
    yield cd.build_conditions("1h", fx.NOW, universe=fx._universe()).model_dump(mode="json")
    screen.clear_cache()


def test_computed_payload_has_no_state_word(computed):
    body = {k: v for k, v in computed.items() if k != "sources"}           # registry rows: checked by nv
    assert _payload_hits(body) == []


def test_planted_condition_name_in_the_payload_turns_red(computed):
    computed["co_movement"]["value"]["reason"] = "risk-off tape"
    assert _payload_hits(computed)
