"""Attention sources run by the PC refresh task leave `bootstrapping` once they store data (live check 19-12-26)."""
from __future__ import annotations

import json
from datetime import UTC, date, datetime

from api.data import dataset_registry, supervisor_adapters
from api.data.attention import store
from api.data.attention.types import SourceSeries
from api.data.supervisor_store import SupervisorStore
from api.tests.network_guard import deny_network

NOW = datetime(2026, 12, 20, 14, 0, tzinfo=UTC)


def _toggles(on: dict[str, bool]) -> None:
    p = dataset_registry.default_toggles_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(on), encoding="utf-8")


def _write(store_name: str, sym: str, days: list[date]) -> None:
    store.write_series(SourceSeries(store_name, sym, [(d, 1.0 + i) for i, d in enumerate(days)], "ok"),
                       today=date(2026, 12, 20))


def test_switched_on_sources_follow_their_newest_stored_day(isolated_cache, monkeypatch):
    deny_network(monkeypatch)
    _toggles({"attention_telegram_channels": True, "attention_dex_volume_ctx": True, "attention_news_gov": True})
    _write("telegram_channels", "BTC", [date(2026, 12, 18), date(2026, 12, 19)])
    _write("dex_volume_ctx", "SOL", [date(2026, 12, 10)])
    sup_store = SupervisorStore()

    assert supervisor_adapters.sync_attention_observed(sup_store, now_utc=NOW) is True
    tg = sup_store.get_dataset_state("attention_telegram_channels")
    assert (tg["status"], tg["reason"], tg["last_bar_utc"]) == ("current", None, "2026-12-19T00:00:00Z")
    dex = sup_store.get_dataset_state("attention_dex_volume_ctx")
    assert (dex["status"], dex["reason"]) == ("warning", "source_stale")
    news = sup_store.get_dataset_state("attention_news_gov")
    assert news["status"] == "bootstrapping"   # switched on, nothing stored yet
    assert sup_store.get_dataset_state("attention_perp_oi") is None   # switched off: left alone

    # A second pass with nothing new writes nothing.
    assert supervisor_adapters.sync_attention_observed(sup_store, now_utc=NOW) is False


def test_every_handlerless_attention_dataset_is_mapped():
    handlerless = {
        s.dataset_id for s in dataset_registry.REGISTRY.all()
        if s.domain == "attention" and s.recovery_mode == "observe_only" and not s.handler_id
    }
    assert handlerless == set(supervisor_adapters.ATTENTION_OBSERVED_STORES)
