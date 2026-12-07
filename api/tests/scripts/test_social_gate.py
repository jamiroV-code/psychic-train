"""The Reddit/X owner switch reuses the `mysite_collector` creator pause: off by default, keys never turn it on."""
from __future__ import annotations

import json

from api.scripts import social_gate


def test_off_by_default_even_with_keys(tmp_path, monkeypatch):
    for k in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "X_BEARER_TOKEN"):
        monkeypatch.setenv(k, "dummy-not-a-secret")
    monkeypatch.setenv("ATTENTION_X_LIVE", "1")
    enabled, _ = social_gate.social_enabled(toggles_path=tmp_path / "absent.json", disabled_env="")
    assert enabled is False


def test_owner_toggle_enables_and_env_pause_wins(tmp_path):
    toggles = tmp_path / "system_toggles.json"
    toggles.write_text(json.dumps({"mysite_collector": True}), encoding="utf-8")
    assert social_gate.social_enabled(toggles_path=toggles, disabled_env="")[0] is True
    assert social_gate.social_enabled(toggles_path=toggles, disabled_env="mysite_collector")[0] is False


def test_main_exit_codes(isolated_cache, capsys, monkeypatch):
    monkeypatch.delenv("SCREENER_DISABLED_SYSTEMS", raising=False)
    from api.data import dataset_registry
    assert social_gate.main() == social_gate.DISABLED_EXIT
    assert "disabled by owner" in capsys.readouterr().out
    path = dataset_registry.default_toggles_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"mysite_collector": {"enabled": True}}), encoding="utf-8")
    assert social_gate.main() == 0
