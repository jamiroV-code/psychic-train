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


def test_committed_file_is_valid_and_off():
    st = s.load()
    assert st.mode == "off"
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
