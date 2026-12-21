"""Step 9: Sources panel helper row for `dex_volume_ctx`."""

from __future__ import annotations

from datetime import date

import pytest

from api.analytics.attention import sources as src
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, set_toggle


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


TODAY = date(2026, 12, 16)


def test_dex_volume_ctx_helper_row_is_off_while_switch_is_off(isolated_cache, tmp_path, monkeypatch):
    approve_rows(tmp_path, monkeypatch, [])
    set_toggle(tmp_path, monkeypatch, [])
    resp = src.build_sources(TODAY)
    ids = [r.id for r in resp.sources]
    # Pin move (P2 step 2): append P2 keyed helper rows.
    # Pin move (v4 switch 20-12-26): rows are sorted, scored first; every P1/P2 row is still listed once.
    assert {"perp_oi", "dex_activity", "telegram_channels", "news_gov", "dex_volume_ctx",
            "github_dev_ev", "youtube_channels", "farcaster", "tiktok_rotated"} <= set(ids)
    assert len(ids) == len(set(ids))
    row = next(r for r in resp.sources if r.id == "dex_volume_ctx")
    assert row.kind == "helper"
    assert row.weight is None
    assert row.state == "switched-off"  # P3 AC-16 panel states (pin move)
    assert row.label == "DefiLlama DEX volume (context)"
