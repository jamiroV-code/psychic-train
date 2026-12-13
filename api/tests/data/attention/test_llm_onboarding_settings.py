"""LLM onboarding settings (FR-2, AC-13 settings half)."""
from __future__ import annotations

import copy
import json

import pytest

from api.data.attention import llm_onboarding_settings as s
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _net(monkeypatch):
    deny_network(monkeypatch)


def _doc() -> dict:
    return json.loads(s.SETTINGS_PATH.read_text(encoding="utf-8"))


def test_committed_file_is_valid():
    st = s.load()
    assert st.mode in s.MODES
    assert [p.model for p in st.enabled_providers] == ["@cf/qwen/qwen3.8-27b", "@cf/openai/gpt-oss-120b"]
    qwen = st.providers[0]
    assert (qwen.max_tokens, qwen.neurons_per_m_in, qwen.neurons_per_m_out) == (10000, 40909, 290909)
    assert st.daily_neuron_cap == 9000 and st.request_timeout_seconds == 240
    assert st.correspondence["infrastructure"] == "infrastructure" and st.correspondence["real-world-assets"] == "rwa"
    assert st.cloudflare.over_limit_codes == (4006,) and st.cloudflare.withdrawn_codes == (5028,)
    assert not any("openrouter" in p.base_url for p in st.providers)


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(mode="on"),
    lambda d: d.update(extra=1),
    lambda d: d.pop("daily_call_budget"),
    lambda d: d.update(daily_neuron_cap=10000),
    lambda d: d.update(max_coins_per_day=True),
    lambda d: d["providers"][0].update(kind="openrouter"),
    lambda d: d["providers"][0].update(structured="tools"),
    lambda d: d["providers"][0].update(base_url="http://x"),
    lambda d: d["providers"][0].update(neurons_per_m_out=0),
    lambda d: d["providers"][1].update(name="cloudflare-qwen"),
    lambda d: d["correspondence"].update({"no-such": "ai"}),
    lambda d: d["correspondence"].update({"defi": "nope"}),
    lambda d: d["cloudflare"].update(over_limit_codes=["x"]),
    lambda d: d.update(quiet_delivery="8am"),
])
def test_invalid_settings_refused(mutate):
    d = _doc()
    mutate(d)
    with pytest.raises(ValueError):
        s.validate(d)


def test_invalid_file_behaves_as_off(tmp_path):
    bad = copy.deepcopy(_doc())
    bad["mode"] = "live"
    bad["unknown"] = 1
    p = tmp_path / "x.json"
    p.write_text(json.dumps(bad), encoding="utf-8")
    st, reason = s.safe_load(p)
    assert st.mode == "off" and "unknown keys" in reason
    p.write_text("{", encoding="utf-8")
    st, reason = s.safe_load(p)
    assert st.mode == "off" and reason


def test_settings_independent_of_coin_onboarding_switch():
    assert s.MODES == ("off", "shadow", "live")
    assert "mode" in _doc() and s.SETTINGS_PATH.name == "llm_onboarding.json"


# --- optional slice A keys (WP2 step 15, AC-A9, AC-A14) -----------------------------------------------------------

def test_old_file_without_the_new_keys_validates_with_code_defaults():
    d = _doc()
    assert "wikimedia_hourly_cap" not in d and "pass_fallback_time" not in d
    st = s.validate(d)
    assert st.wikimedia_hourly_cap == 300
    assert st.pass_fallback_time == "09:00"


def test_new_keys_are_accepted_when_present_and_validated():
    d = copy.deepcopy(_doc())
    d["wikimedia_hourly_cap"] = 180
    d["pass_fallback_time"] = "09:30"
    st = s.validate(d)
    assert st.wikimedia_hourly_cap == 180
    assert st.pass_fallback_time == "09:30"


def test_required_key_set_is_still_exact():
    d_missing = copy.deepcopy(_doc())
    d_missing.pop("quiet_delivery")
    with pytest.raises(ValueError, match="missing keys"):
        s.validate(d_missing)
    d_extra = copy.deepcopy(_doc())
    d_extra["unexpected_key"] = True
    with pytest.raises(ValueError, match="unknown keys"):
        s.validate(d_extra)


def test_trends_hold_days_kept_but_unused():
    assert "trends_hold_days" in s.KEYS
    st = s.load()
    assert isinstance(st.trends_hold_days, int) and st.trends_hold_days >= 1


@pytest.mark.parametrize("bad", ["07:50", "07:49", "00:00", "9:00", "25:00", "bad", 900, None])
def test_pass_fallback_time_must_be_hh_mm_and_after_0750(bad):
    d = copy.deepcopy(_doc())
    d["pass_fallback_time"] = bad
    with pytest.raises(ValueError, match="pass_fallback_time"):
        s.validate(d)
    d_ok = copy.deepcopy(_doc())
    d_ok["pass_fallback_time"] = "07:51"
    assert s.validate(d_ok).pass_fallback_time == "07:51"


@pytest.mark.parametrize("bad", [0, -1, True, "300", 1.5, None])
def test_wikimedia_hourly_cap_is_positive_int(bad):
    d = copy.deepcopy(_doc())
    d["wikimedia_hourly_cap"] = bad
    with pytest.raises(ValueError, match="wikimedia_hourly_cap"):
        s.validate(d)

