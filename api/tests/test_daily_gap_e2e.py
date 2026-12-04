"""Subprocess path isolation proofs; execution belongs to the integrated gate."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import pytest
from api.tests.comparison_fixture import PATHS


def child(code, environment):
    paths = {key: str(Path(environment["SCREENER_CACHE_ROOT"]) / name) for key, name in PATHS.items()}
    return subprocess.run([sys.executable, "-c", code], env={**os.environ, **paths, **environment}, capture_output=True, text=True)


def test_shared_manifest_paths_and_epoch():
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        code = "from api.tests.comparison_fixture import configure,EPOCH; import json,os; paths=configure(); print(json.dumps({'paths':paths,'epoch':EPOCH,'worker':os.environ['SCREENER_REFRESH_WORKER'],'fallbacks':os.environ['SCREENER_FALLBACK_PROVIDERS'],'key':os.environ['LSE_API_KEY']}))"
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0", "SCREENER_REFRESH_WORKER": "1", "SCREENER_FALLBACK_PROVIDERS": "gate", "LSE_API_KEY": "must-be-overridden"})
        assert result.returncode == 0, result.stderr
        payload = json.loads(result.stdout)
        assert payload["epoch"] == "2026-11-27T17:30:00.000Z"
        assert all(Path(path).parent == Path(directory) for path in payload["paths"].values())
        assert not (Path(directory) / "chart-markers.json").exists()
        assert payload["worker"] == "0" and payload["fallbacks"] == "" and payload["key"] == ""


def test_shared_root_rejected_without_touching_sentinel(tmp_path):
    sentinel = tmp_path / "owner.json"
    sentinel.write_bytes(b"owner authority")
    result = child("from api.tests.comparison_fixture import configure; configure()", {"SCREENER_CACHE_ROOT": str(tmp_path), "COMPARISON_E2E": "1", "D18_E2E": "0"})
    assert result.returncode != 0
    assert sentinel.read_bytes() == b"owner authority"


def test_modes_fail_closed():
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        result = child("from api.tests.comparison_fixture import configure; configure()", {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "1"})
        assert result.returncode != 0
        assert "mutually exclusive" in result.stderr


def test_provider_constructor_and_http_denied_before_app_import():
    with tempfile.TemporaryDirectory(prefix="d18-e2e-") as directory:
        code = """
from api.tests.comparison_fixture import configure
configure()
from api.tests.comparison_guard import install
install()
import ccxt, httpx, requests, socket
sock = socket.socket()
actions = (
    lambda: ccxt.hyperliquid(),
    lambda: httpx.get('https://example.invalid'),
    lambda: requests.Session().send(requests.Request('GET','https://example.invalid').prepare()),
    lambda: sock.connect(('192.0.2.1',443)),
    lambda: sock.connect_ex(('192.0.2.1',443)),
    lambda: sock.sendto(b'fixture',('192.0.2.1',443)),
    lambda: socket.getaddrinfo('example.invalid',443),
)
for action in actions:
    try:
        action()
    except RuntimeError as error:
        assert 'offline proof blocked' in str(error)
    else:
        raise AssertionError('provider escaped guard')
import sys
assert 'api.main' not in sys.modules
sock.close()
install()
assert 'api.main' not in sys.modules
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "0", "D18_E2E": "1"})
        assert result.returncode == 0, result.stderr
        attempts = [json.loads(line)["attempt"] for line in (Path(directory) / "attempts.jsonl").read_text().splitlines()]
        assert attempts == ["exchange-construction", "http-provider-request", "requests-provider-send", "outbound-socket", "outbound-socket-connect-ex", "outbound-datagram", "outbound-dns"]
        assert not (Path(directory) / "synthetic-calls.jsonl").exists()


def test_real_sdk_boundary_publishes_native_five_interval_generation():
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        code = """
from api.tests.comparison_fixture import configure,EPOCH,root
configure()
from api.tests.comparison_sdk import factory
fixture = factory()
assert not (root() / 'synthetic-calls.jsonl').exists()
from api.tests.comparison_guard import install
install(fixture)
from api.data import equities_hyperliquid as native
import pandas as pd
result = native.refresh_ticker('NVDA', now=pd.Timestamp(EPOCH))
assert result['status'] == 'ok', result
meta, frames = native.capture('NVDA')
assert set(frames) == {'15m','1h','4h','1d','1w'}
assert meta['market_id'] == '200000'
assert meta['instrument']['kind'] == 'perpetual'
assert meta['instrument']['clock'] == 'continuous'
assert all(frame.close.iloc[-1] == 220 for frame in frames.values())
assert all(len(frame) == 120 for frame in frames.values())
assert any(timestamp.dayofweek >= 5 for timestamp in frames['1d'].timestamp)
from api.main import app
from api.data import equities_refresh, lse_adapter
lse_adapter._now = lambda: pd.Timestamp(EPOCH)
import asyncio, httpx
async def drive_app():
    # Direct ASGI transport invokes the actual app without opening an HTTP
    # client exception: Client.send and every network transport remain denied.
    async with httpx.ASGITransport(app=app) as transport:
        async def request(method,path,body=None):
            response = await transport.handle_async_request(httpx.Request(method,'http://fixture' + path,json=body))
            await response.aread()
            return response
        calls = (root() / 'synthetic-calls.jsonl').read_bytes()
        board = await request('GET','/api/equities/NVDA/chart?timeframe=4h')
        assert board.status_code == 200
        assert board.json()['chart']['price'][-1]['close'] == 220
        assert (root() / 'synthetic-calls.jsonl').read_bytes() == calls
        added = await request('POST','/api/equities',{'symbol':'NVDA'})
        assert added.status_code == 200, added.text
        assert equities_refresh.wait_until_idle(5)
        refreshed = await request('POST','/api/equities/refresh')
        assert refreshed.status_code == 202 and refreshed.json()['accepted']
        assert equities_refresh.wait_until_idle(5)
        board = await request('GET','/api/equities/board?timeframe=4h')
        assert board.status_code == 200
        assert board.json()['coins'][0]['chart']['source_info']['clock'] == 'continuous'
        assert board.json()['coins'][0]['chart']['price'][-1]['close'] == 220
asyncio.run(drive_app())
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0"})
        assert result.returncode == 0, result.stderr
        attempts = Path(directory) / "attempts.jsonl"
        assert not attempts.exists() or attempts.read_bytes() == b""
        calls = [json.loads(line) for line in (Path(directory) / "synthetic-calls.jsonl").read_text().splitlines()]
        candle_requests = [call["request"]["req"] for call in calls if call.get("request", {}).get("type") == "candleSnapshot"]
        assert {request["interval"] for request in candle_requests} == {"15m", "1h", "4h", "1d", "1w"}
        assert {request["coin"] for request in candle_requests} == {"xyz:NVDA"}
        assert len(candle_requests) == 15
        assert sum(call.get("attempt") == "fixture-construction" for call in calls) == 1


def test_d18_targeted_repair_restore_preserves_other_interval_and_markers():
    with tempfile.TemporaryDirectory(prefix="d18-e2e-") as directory:
        code = """
from api.tests.daily_gap_e2e import seed
from api.tests.comparison_fixture import root
seed('seed')
from api.data import cache
import pandas as pd
target = root()
other = cache.read_ohlcv('BTC', '4h').copy()
marker = target / 'chart-markers.json'
marker.write_bytes(b'irreplaceable marker authority')
complete = pd.read_parquet(target / 'complete.parquet')
layout = target / 'layout.json'
layout.write_bytes(b'irreplaceable layout authority')
complete_bytes = (target / 'complete.parquet').read_bytes()
assert len(cache.read_ohlcv('BTC', '1d')) == len(complete) - 3
seed('repair')
pd.testing.assert_frame_equal(cache.read_ohlcv('BTC', '1d'), complete)
seed('restore')
expected = complete.drop(index=[100,101,300]).reset_index(drop=True)
pd.testing.assert_frame_equal(cache.read_ohlcv('BTC', '1d'), expected)
pd.testing.assert_frame_equal(cache.read_ohlcv('BTC', '4h'), other)
assert marker.read_bytes() == b'irreplaceable marker authority'
assert layout.read_bytes() == b'irreplaceable layout authority'
assert (target / 'complete.parquet').read_bytes() == complete_bytes
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "0", "D18_E2E": "1"})
        assert result.returncode == 0, result.stderr


def test_undeclared_synthetic_constructor_is_forbidden_not_counted_as_fixture():
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        code = """
from api.tests.comparison_fixture import configure
configure()
from api.tests.comparison_sdk import factory
fixture = factory()
from api.tests.comparison_guard import install
install(fixture)
import ccxt
try:
    ccxt.hyperliquid()
except RuntimeError:
    pass
else:
    raise AssertionError('undeclared fixture client accepted')
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0"})
        assert result.returncode == 0, result.stderr
        assert not (Path(directory) / "synthetic-calls.jsonl").exists()
        assert json.loads((Path(directory) / "attempts.jsonl").read_text()) == {"attempt": "undeclared-fixture-construction"}


def test_comparison_composes_legacy_and_crowded_data_restores_without_marker_reset():
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        code = """
from api.tests.comparison_fixture import configure,manifest_path,root,EPOCH
configure()
from api.tests.comparison_e2e import seed
seed()
import json
from api.data import cache
from api.data.chart_markers import create_chart_marker
from api.models.chart_markers import ChartMarkerCreate
from api.tests.comparison_scenarios import activate,advance,transition
manifest = json.loads(manifest_path().read_text())
assert manifest['epoch'] == EPOCH
assert manifest['btc_signals'] and manifest['regime'] and manifest['equities']
assert len(manifest['scenarios']['crowded30']['coins']) == 30
assert len(manifest['scenarios']['crowded30']['equities']) == 30
from api.data import fred_adapter
assert not cache.read_liquidity_series(fred_adapter.TGA).empty
assert not cache.read_liquidity_series(fred_adapter.TGA_WEDNESDAY).empty
from api.analytics import equities_board
for ticker in manifest['scenarios']['crowded30']['equities']:
    chart = equities_board.build_chart_view(ticker,'4h',now=EPOCH).chart
    assert chart.available and len(chart.price) == 120
for symbol in manifest['scenarios']['crowded30']['coins']:
    assert len(cache.read_ohlcv(symbol,'4h')) == 120
assert (root() / 'attempts.jsonl').read_bytes() == b''
create_chart_marker(ChartMarkerCreate(revision=0,wall_time='2026-11-27T17:30:00',zone='UTC'))
marker = root() / 'chart-markers.json'
authority = marker.read_bytes()
layout = root() / 'layout.json'
layout.write_bytes(b'layout authority')
from api.data import equities_hyperliquid as native
native_metadata = root() / native.GENERATION / 'NVDA' / 'ticker.json'
native_authority = native_metadata.read_bytes()
before = cache.read_ohlcv('BTC','4h')
before_metadata = cache.ohlcv_meta_path('BTC','4h').read_bytes()
assert cache.read_fetched_at('BTC','4h') == __import__('pandas').Timestamp(EPOCH)
advance('BTC','4h')
after = cache.read_ohlcv('BTC','4h')
import pandas as pd
assert after.timestamp.iloc[-1] - before.timestamp.iloc[-1] == pd.Timedelta(hours=4)
assert after.close.iloc[-1] == before.close.iloc[-1] + 7
activate('crowded30')
assert len(json.loads((root() / 'watchlist.json').read_text())['coins']) == 30
transition('secondary')
transition('primary')
transition('secondary')
assert not native_metadata.exists()
activate('baseline')
pd.testing.assert_frame_equal(cache.read_ohlcv('BTC','4h'),before)
assert cache.ohlcv_meta_path('BTC','4h').read_bytes() == before_metadata
assert marker.read_bytes() == authority
assert layout.read_bytes() == b'layout authority'
assert native_metadata.read_bytes() == native_authority
assert json.loads(manifest_path().read_text())['scenario_as_of'] == EPOCH
try:
    seed()
except RuntimeError:
    pass
else:
    raise AssertionError('destructive reseed accepted')
assert marker.read_bytes() == authority
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0"})
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", ["chart-markers.json", "layout.json"])
def test_baseline_rejects_authority_files_even_when_manifest_declares_them(name):
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        code = f"""
from api.tests.comparison_fixture import configure,root,write_manifest
configure()
from api.tests.comparison_guard import install
install()
target = root()
authority = target / {name!r}
authority.write_bytes(b'authority')
(target / 'snapshot').write_bytes(b'not authority')
write_manifest({{
    'scenarios':{{'baseline':{{'watchlist':{{'coins':[]}},'equities':{{'tickers':[]}}}}}},
    'scenario_files':{{{name!r}:'snapshot'}},
}})
from api.tests.comparison_scenarios import activate
try:
    activate('baseline')
except RuntimeError:
    pass
else:
    raise AssertionError('authority accepted as scenario data')
assert authority.read_bytes() == b'authority'
assert not (target / 'clock.json').exists()
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0"})
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("comparison,d18", [("0", "0"), ("", "")])
def test_unselected_fixture_mode_fails_closed(comparison, d18):
    with tempfile.TemporaryDirectory(prefix="d18-e2e-") as directory:
        result = child("from api.tests.comparison_fixture import configure; configure()", {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": comparison, "D18_E2E": d18})
        assert result.returncode != 0
        assert "exactly one" in result.stderr


def test_declared_paths_reject_escape_before_any_fixture_write(tmp_path):
    authority = tmp_path / "markers.json"
    authority.write_bytes(b"outside authority")
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        result = child("from api.tests.comparison_fixture import configure; configure()", {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0", "SCREENER_CHART_MARKERS_PATH": str(authority)})
        assert result.returncode != 0
        assert "inconsistent isolated path" in result.stderr
        assert authority.read_bytes() == b"outside authority"
        assert list(Path(directory).iterdir()) == []


def test_d18_server_rejects_comparison_root_before_importing_application():
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        code = """
from api.tests.daily_gap_e2e import serve
import sys
try:
    serve()
except RuntimeError as error:
    assert 'D18' in str(error)
else:
    raise AssertionError('D18 accepted comparison root')
assert 'api.main' not in sys.modules
assert 'uvicorn' not in sys.modules
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0"})
        assert result.returncode == 0, result.stderr


def test_declared_crypto_factory_keeps_real_adds_unknowns_and_refresh_offline():
    with tempfile.TemporaryDirectory(prefix="comparison-e2e-") as directory:
        code = """
from api.tests.comparison_fixture import configure,root,EPOCH
configure()
from api.tests.comparison_sdk import factory
fixture = factory(include_crypto=True)
from api.tests.comparison_guard import install
install(fixture)
from api.main import app
from api.data import ccxt_adapter, lse_adapter, equities_refresh
import asyncio, httpx, pandas as pd, json
ccxt_adapter._now = lse_adapter._now = lambda: pd.Timestamp(EPOCH)
ccxt_adapter._host_time = lambda: pd.Timestamp(EPOCH).timestamp()
async def drive():
    async with httpx.ASGITransport(app=app) as transport:
        async def request(method,path,body=None):
            response = await transport.handle_async_request(httpx.Request(method,'http://fixture' + path,json=body))
            await response.aread()
            return response
        for symbol in ('BTC','FILL1'):
            assert (await request('POST','/api/watchlist',{'symbol':symbol})).status_code == 200
        board = await request('GET','/api/screener/board?timeframe=4h')
        assert board.status_code == 200, board.text
        panels = {panel['symbol']:panel for panel in board.json()['coins']}
        assert panels['BTC']['chart']['price']
        assert not panels['FILL1']['chart']['available']
        for symbol in ('SYND','FILL1'):
            assert (await request('POST','/api/equities',{'symbol':symbol})).status_code == 200
            assert equities_refresh.wait_until_idle(5)
        assert (await request('POST','/api/equities/refresh')).status_code == 202
        assert equities_refresh.wait_until_idle(5)
        equity_board = await request('GET','/api/equities/board?timeframe=4h')
        assert equity_board.status_code == 200
        assert [panel['symbol'] for panel in equity_board.json()['coins']] == ['SYND','FILL1']
        assert all(not panel['chart']['available'] for panel in equity_board.json()['coins'])
asyncio.run(drive())
assert (root() / 'attempts.jsonl').read_bytes() == b''
calls = [json.loads(line) for line in (root() / 'synthetic-calls.jsonl').read_text().splitlines()]
candles = [call['request']['req']['coin'] for call in calls if call.get('request',{}).get('type') == 'candleSnapshot']
assert 'BTC' in candles
assert not {'FILL1','xyz:FILL1','xyz:SYND'}.intersection(candles)
"""
        result = child(code, {"SCREENER_CACHE_ROOT": directory, "COMPARISON_E2E": "1", "D18_E2E": "0", "LSE_API_KEY": "must-be-overridden"})
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("module", ["api.scripts.seed_e2e_cache", "api.scripts.seed_e2e_equities"])
def test_direct_seeder_cli_requires_selected_guarded_mode(module, tmp_path):
    sentinel = tmp_path / "owner.json"
    sentinel.write_bytes(b"owner authority")
    result = child(f"import runpy; runpy.run_module({module!r},run_name='__main__')", {"SCREENER_CACHE_ROOT": str(tmp_path), "COMPARISON_E2E": "0", "D18_E2E": "0"})
    assert result.returncode != 0
    assert "exactly one" in result.stderr
    assert sentinel.read_bytes() == b"owner authority"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["owner.json"]
