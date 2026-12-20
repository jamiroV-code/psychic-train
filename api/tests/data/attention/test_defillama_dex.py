"""Step 7: DefiLlama DEX volume context store (`dex_volume_ctx`) tests (C-7, C-8, AC-6, AC-18)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

import httpx
import pytest

from api.analytics.attention import discovery
from api.data import dataset_registry as dr, freshness_supervisor
from api.data.attention import defillama, registry, source_halt, store, web_evidence
from api.tests.network_guard import deny_network
from api.tests.p1b_support import FakeClock, approve_rows


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _seed_map(isolated_cache, mapping: dict) -> None:
    p = defillama.map_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(mapping), encoding="utf-8")


def _toggles(tmp_path, enabled: bool):
    p = tmp_path / "toggles.json"
    p.write_text(json.dumps({"attention_dex_volume_ctx": enabled}), encoding="utf-8")
    return p


def _ts(day: date) -> int:
    return int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())


def test_protocol_and_chain_paths_and_closed_days_only(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import defillama_dex

    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    _seed_map(
        isolated_cache,
        {
            "UNI": {"kind": "protocol", "name": "uniswap"},
            "SOL": {"kind": "chain", "name": "Solana"},
        },
    )
    today = date(2026, 12, 16)
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        seen.append(url)
        return httpx.Response(
            200,
            json={
                "totalDataChart": [
                    [_ts(date(2026, 12, 14)), 123456.7],
                    [_ts(date(2026, 12, 15)), 234567.8],
                    [_ts(date(2026, 12, 16)), 999999.9],  # open day: must be dropped
                ]
            },
        )

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = defillama_dex.collect_for_symbols(
            ["UNI", "SOL"],
            client=client,
            today=today,
            now=clock.utc(),
            toggles_path=_toggles(tmp_path, True),
            clock=clock,
            sleep=clock.sleep,
        )

    assert res.stopped == "none"
    assert res.written == 4
    assert any("/summary/dexs/uniswap?dataType=dailyVolume" in u for u in seen)
    assert any("/overview/dexs/Solana?dataType=dailyVolume" in u for u in seen)

    for sym in ("UNI", "SOL"):
        pts = dict(store.read_points("dex_volume_ctx", sym))
        assert set(pts) == {date(2026, 12, 14), date(2026, 12, 15)}
        assert date(2026, 12, 16) not in pts
        rows = web_evidence.read_rows("dex_volume_ctx", sym)
        assert all(r.method == "defillama-dex-volume" for r in rows.values())
        assert rows[date(2026, 12, 14)].backfilled is True
        assert rows[date(2026, 12, 15)].backfilled is False
        assert set(registry.clean_rows("dex_volume_ctx", sym)) == {date(2026, 12, 15)}


def test_http_402_stops_run_with_no_retry(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import defillama_dex

    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    _seed_map(
        isolated_cache,
        {
            "UNI": {"kind": "protocol", "name": "uniswap"},
            "SOL": {"kind": "chain", "name": "Solana"},
        },
    )
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(402)

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = defillama_dex.collect_for_symbols(
            ["UNI", "SOL"],
            client=client,
            today=date(2026, 12, 16),
            now=clock.utc(),
            toggles_path=_toggles(tmp_path, True),
            clock=clock,
            sleep=clock.sleep,
        )

    assert res.stopped == "http-402"
    assert len(seen) == 1
    halted, reason = source_halt.is_halted(defillama_dex.HALT_SOURCE, clock.utc())
    assert halted is True and reason == "http-402"


def test_http_4xx_skips_only_that_coin(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import defillama_dex

    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    _seed_map(
        isolated_cache,
        {
            "BAD": {"kind": "protocol", "name": "missing-proto"},
            "SOL": {"kind": "chain", "name": "Solana"},
        },
    )

    def handler(req: httpx.Request) -> httpx.Response:
        if "missing-proto" in str(req.url):
            return httpx.Response(404)
        return httpx.Response(200, json={"totalDataChart": [[_ts(date(2026, 12, 15)), 50000.0]]})

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = defillama_dex.collect_for_symbols(
            ["BAD", "SOL"],
            client=client,
            today=date(2026, 12, 16),
            now=clock.utc(),
            toggles_path=_toggles(tmp_path, True),
            clock=clock,
            sleep=clock.sleep,
        )

    assert res.stopped == "none"
    assert res.written == 1
    assert store.read_points("dex_volume_ctx", "BAD") == []
    assert len(store.read_points("dex_volume_ctx", "SOL")) == 1


def test_http_5xx_without_stored_points_is_no_dex_data_but_with_points_is_an_error(isolated_cache, tmp_path, monkeypatch):
    """DefiLlama answers 500 for a chain with no DEX volume (CosmosHub, Litecoin, live 20-12-26)."""
    from api.data.attention import defillama_dex

    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    _seed_map(isolated_cache, {"ATOM": {"kind": "chain", "name": "CosmosHub"},
                               "SOL": {"kind": "chain", "name": "Solana"}})
    web_evidence.commit_points("dex_volume_ctx", "SOL", [(date(2026, 12, 10), 5.0, True, "defillama", {})],
                               now=datetime(2026, 12, 11, 1, tzinfo=timezone.utc), method="defillama-dex-volume",
                               positive=True)

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="Internal server error")

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = defillama_dex.collect_for_symbols(
            ["ATOM", "SOL"], client=client, today=date(2026, 12, 16), now=clock.utc(),
            toggles_path=_toggles(tmp_path, True), clock=clock, sleep=clock.sleep,
        )
    assert (res.errors, res.skipped) == (1, 1)
    assert res.samples == (("SOL", "fetch-failed: HTTP 500"),)


@pytest.mark.parametrize("code", [418, 429], ids=["http-418", "http-429"])
def test_418_or_429_halts_run(isolated_cache, tmp_path, monkeypatch, code):
    from api.data.attention import defillama_dex

    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    _seed_map(isolated_cache, {"UNI": {"kind": "protocol", "name": "uniswap"}})

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(code))) as client:
        res = defillama_dex.collect_for_symbols(
            ["UNI"],
            client=client,
            today=date(2026, 12, 16),
            now=clock.utc(),
            toggles_path=_toggles(tmp_path, True),
            clock=clock,
            sleep=clock.sleep,
        )
    assert res.stopped == f"http-{code}"
    halted, _ = source_halt.is_halted(defillama_dex.HALT_SOURCE, clock.utc())
    assert halted is True


def test_switch_off_makes_zero_requests(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import defillama_dex

    approve_rows(tmp_path, monkeypatch, ["defillama-dex-volume"])
    _seed_map(isolated_cache, {"UNI": {"kind": "protocol", "name": "uniswap"}})
    seen: list[str] = []

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        res = defillama_dex.collect_for_symbols(
            ["UNI"],
            client=client,
            today=date(2026, 12, 16),
            now=clock.utc(),
            toggles_path=_toggles(tmp_path, False),
            clock=clock,
            sleep=clock.sleep,
        )
    assert seen == []
    assert res.written == 0


def test_pending_source_row_makes_zero_requests_even_when_switch_on(isolated_cache, tmp_path, monkeypatch):
    from api.data.attention import defillama_dex

    approve_rows(tmp_path, monkeypatch, [])
    _seed_map(isolated_cache, {"UNI": {"kind": "protocol", "name": "uniswap"}})
    seen: list[str] = []

    clock = FakeClock(datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc).timestamp())
    with httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(str(r.url)), httpx.Response(200))[1])) as client:
        res = defillama_dex.collect_for_symbols(
            ["UNI"],
            client=client,
            today=date(2026, 12, 16),
            now=clock.utc(),
            toggles_path=_toggles(tmp_path, True),
            clock=clock,
            sleep=clock.sleep,
        )
    assert seen == []
    assert res.written == 0


def test_store_spec_dataset_spec_and_no_weight_table():
    assert registry.is_evidence_required("dex_volume_ctx") is True
    assert registry.is_probe_exempt("dex_volume_ctx") is True
    spec = dr.REGISTRY.get("attention_dex_volume_ctx")
    assert spec is not None
    assert spec.enabled is False
    assert spec.handler_id == ""
    assert spec.recovery_mode == "observe_only"
    assert spec.budget_key == "api.llama.fi"
    sup = freshness_supervisor.FreshnessSupervisor()
    assert "attention_dex_volume_ctx" not in sup._handlers

    cfg = discovery.load_config()
    assert "dex_volume_ctx" not in (cfg.get("source_weights") or {})
    assert "dex_volume_ctx" not in registry.FETCHERS
    assert "dex_volume_ctx" not in registry.SOURCE_IMPLS
