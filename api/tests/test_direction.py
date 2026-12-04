"""Consumer-visible direction behavior, using only disposable real stores."""
from copy import deepcopy
from datetime import datetime, timezone
import sqlite3
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pandas as pd
import pytest

from api.analytics import direction, direction_sources
from api.data import cache, direction_store
from api.models.direction import ConfigureRequest, DirectionConfig, InputDecision, RevisionRequest
from api.routers.direction import router

TODAY = pd.Timestamp('2026-11-25', tz='UTC')


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, 'CACHE_ROOT', tmp_path / 'market')
    monkeypatch.setenv('SCREENER_DIRECTION_DB_PATH', str(tmp_path / 'private' / 'history.sqlite3'))
    monkeypatch.setenv('SCREENER_HTF_ROOT', str(tmp_path / 'private-htf'))
    monkeypatch.setattr(direction_sources, 'utc_today', lambda: TODAY)
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
    monkeypatch.setattr(direction, 'datetime', Clock)
    stamps = pd.date_range(pd.Timestamp('2020-01-01', tz='UTC'), TODAY, freq='D')
    closes = pd.Series([100 + i / 10 for i in range(len(stamps))])
    bars = pd.DataFrame({'timestamp': stamps, 'open': closes, 'high': closes + 1, 'low': closes - 1,
                         'close': closes, 'volume': 100.0, 'source': 'disposable-fixture'})
    for symbol, factor in [('BTC', 1), ('ETH', 0.04)]:
        frame = bars.copy()
        for field in ('open', 'high', 'low', 'close'):
            frame[field] *= factor
        cache.write_ohlcv(symbol, '1d', frame, fetched_at=TODAY)
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        yield client, bars


def config():
    return {'name': 'Disposable explicit rules', 'inputs': [
        {'id': lane, 'source_id': source, 'lane': lane, 'contribute': True, 'weight': 1.0,
         'suggestion': {'lower': -0.5, 'upper': 0.5, 'higher_is_positive': True}}
        for lane, source in [('cycle', 'btc.1m.change'), ('htf', 'btc.1m.sma12'),
                             ('mtf', 'btc.1w.change'), ('ltf', 'btc.1d.change')]],
        'boundaries': {lane: 0.25 for lane in direction.LANES},
        'cycle_influence': {lane: 0.5 for lane in ('htf', 'mtf', 'ltf')}}


def save(client, rules=None, revision='empty'):
    response = client.post('/api/direction/config', json={'expected_revision': revision, 'config': rules or config()})
    assert response.status_code == 200, response.text
    return response.json()['revision']


def decide(client, lane, reading, action='confirm', snapshot=None):
    snapshot = snapshot or client.get('/api/direction').json()
    item = next(i for i in snapshot['inputs'] if i['id'] == lane)
    return client.post(f'/api/direction/inputs/{lane}/reading', json={
        'expected_revision': snapshot['revision'], 'source_token': item['source']['token'],
        'action': action, 'reading': reading})


def confirmed(client):
    save(client)
    for lane, reading in [('cycle', 1), ('htf', 0), ('mtf', -1), ('ltf', 0)]:
        assert decide(client, lane, reading).status_code == 200
    return client.get('/api/direction').json()


def test_cold_start_reads_real_sources_without_creating_history(world):
    client, _ = world
    response = client.get('/api/direction')
    assert response.status_code == 200
    data = response.json()
    assert data['revision'] == 'empty' and data['config'] is None
    assert all(l['reading'] is None and l['status'] == 'unconfigured' for l in data['lanes'].values())
    sources = {s['id']: s for s in data['catalogue']}
    assert sources['btc.1d.close']['data_day'] == '2026-11-24'
    assert sources['btc.1w.close']['data_day'] == '2026-11-22'
    assert sources['btc.1m.close']['data_day'] == '2026-10-31'
    assert sources['ethbtc.1w.ratio']['value'] == pytest.approx(0.04)
    assert sources['liqtide.1m.net_liquidity']['value'] is None
    assert not direction_store.database_path().exists()


def test_archived_metrics_missing_from_a_closed_window_are_unavailable_not_errors(world):
    client, _ = world
    cache.write_liqtide_raw('2026-10-31', {'metrics': {
        'net_liquidity': {'series': [['2026-10-28', 1234.0]]},
        'btc_dom': {'series': [['2024-10-01', 50.0]]},
    }})
    response = client.get('/api/direction')
    assert response.status_code == 200
    sources = {s['id']: s for s in response.json()['catalogue']}
    assert sources['liqtide.1m.net_liquidity']['value'] == 1234.0
    assert sources['liqtide.1m.net_liquidity']['data_day'] == '2026-10-28'
    assert sources['liqtide.1w.btc_dom']['value'] is None
    assert sources['liqtide.1w.btc_dom']['status'] == 'unavailable'
    assert sources['liqtide.1m.dollar']['value'] is None


def test_missing_days_suppress_the_period_and_indicators_cannot_bridge_it(world):
    client, bars = world
    cache.write_ohlcv('BTC', '1d', bars[bars.timestamp != pd.Timestamp('2026-11-18', tz='UTC')])
    sources = {s['id']: s for s in client.get('/api/direction').json()['catalogue']}
    assert sources['btc.1w.close']['data_day'] == '2026-11-15'
    assert sources['btc.1w.close']['status'] == 'unavailable'
    # The last completed week lacks a day. It is never presented as a full bar.
    assert sources['btc.1m.close']['data_day'] == '2026-10-31'
    cache.write_ohlcv('BTC', '1d', bars[bars.timestamp != pd.Timestamp('2026-10-18', tz='UTC')])
    sources = {s['id']: s for s in client.get('/api/direction').json()['catalogue']}
    assert sources['btc.1m.close']['data_day'] == '2026-09-30'
    assert sources['btc.1d.rsi14']['value'] is not None


def test_explicit_confirmations_drive_cycle_context_without_perp_feedback(world):
    client, _ = world
    data = confirmed(client)
    assert {l: r['reading'] for l, r in data['lanes'].items()} == {'cycle': 1, 'htf': 1, 'mtf': -1, 'ltf': 1}
    original = deepcopy(data)
    assert decide(client, 'cycle', -1).status_code == 200
    changed = client.get('/api/direction').json()
    assert {l: r['reading'] for l, r in changed['lanes'].items()} == {'cycle': -1, 'htf': -1, 'mtf': -1, 'ltf': -1}
    assert changed['lanes']['mtf']['balance'] == -1
    assert changed['inputs'][1]['confirmed'] == original['inputs'][1]['confirmed']
    assert changed['lanes']['htf']['cycle_context']['confirmation_ids'] != original['lanes']['htf']['cycle_context']['confirmation_ids']
    historical = client.get('/api/direction/history').json()['entries']
    assert historical[1]['snapshot']['lanes']['htf']['reading'] == 1


def test_pending_observation_rejection_and_restart_do_not_accept_anything(world):
    client, bars = world
    original = confirmed(client)
    changed = bars.copy()
    changed.loc[changed.timestamp == pd.Timestamp('2026-11-24', tz='UTC'), 'close'] *= 1.1
    cache.write_ohlcv('BTC', '1d', changed)
    current = client.get('/api/direction').json()
    item = next(i for i in current['inputs'] if i['id'] == 'ltf')
    assert item['pending'] is True and item['suggestion_reading'] == 1
    assert item['confirmed']['reading'] == 0
    assert current['lanes']['ltf']['reading'] == original['lanes']['ltf']['reading']
    assert decide(client, 'ltf', None, 'reject').status_code == 200
    reloaded = client.get('/api/direction').json()
    item = next(i for i in reloaded['inputs'] if i['id'] == 'ltf')
    assert item['rejected_quiet'] and not item['pending'] and item['confirmed']['reading'] == 0
    assert decide(client, 'ltf', -1).status_code == 200
    assert client.get('/api/direction').json()['lanes']['ltf']['reading'] == -1


def test_missing_enabled_input_is_not_renormalized_and_zero_cycle_is_explicit(world):
    client, _ = world
    rules = config()
    rules['inputs'].append({**deepcopy(rules['inputs'][-1]), 'id': 'second', 'source_id': 'btc.1d.close'})
    rules['cycle_influence']['ltf'] = 0.0
    save(client, rules)
    assert decide(client, 'ltf', 1).status_code == 200
    result = client.get('/api/direction').json()['lanes']['ltf']
    assert result['reading'] is None and result['status'] == 'insufficient'
    assert decide(client, 'second', 1).status_code == 200
    result = client.get('/api/direction').json()['lanes']['ltf']
    assert result['reading'] == 1 and result['cycle_context'] is None
    assert client.get('/api/direction').json()['lanes']['cycle']['reading'] is None


def test_rule_version_changes_preserve_history_but_unbind_changed_input(world):
    client, _ = world
    old = confirmed(client)
    rules = config()
    rules['inputs'][-1]['suggestion']['upper'] = 2.0
    save(client, rules, old['revision'])
    current = client.get('/api/direction').json()
    assert current['config_version'] != old['config_version']
    assert current['inputs'][-1]['confirmed'] is None
    assert current['lanes']['ltf']['reading'] is None
    assert current['prior_readings']['ltf']['result']['reading'] == 1
    assert current['prior_readings']['ltf']['config_version'] == old['config_version']
    entries = client.get('/api/direction/history?limit=1').json()
    older = client.get(f"/api/direction/history?before={entries['next_before']}&limit=1").json()['entries'][0]
    assert older['config_version'] == old['config_version'] and older['snapshot']['lanes']['ltf']['reading'] == 1


def test_stale_inputs_and_unresolved_cycle_never_become_neutral(world, monkeypatch):
    client, _ = world
    confirmed(client)
    assert decide(client, 'cycle', 0).status_code == 200
    current = client.get('/api/direction').json()
    assert current['lanes']['cycle']['reading'] is None and current['lanes']['cycle']['status'] == 'conflicted'
    assert current['lanes']['htf']['reading'] is None and current['lanes']['htf']['status'] == 'cycle-unavailable'
    state = direction._state(direction_store.read_events())
    stale = direction.evaluate(state, direction_sources.build_catalogue(), now=datetime(2027, 1, 14, tzinfo=timezone.utc))
    assert next(i for i in stale['inputs'] if i['id'] == 'ltf')['status'] == 'stale'
    assert stale['lanes']['ltf']['reading'] is None
    monkeypatch.setattr(direction_sources, 'utc_today', lambda: TODAY + pd.Timedelta(days=50))
    source = next(i for i in client.get('/api/direction').json()['inputs'] if i['id'] == 'ltf')
    assert source['source']['status'] == 'unavailable'
    assert decide(client, 'ltf', 1).status_code == 422


def test_revision_and_source_revision_conflicts_do_not_append(world):
    client, bars = world
    data = confirmed(client)
    assert decide(client, 'ltf', 1).status_code == 200
    assert decide(client, 'ltf', -1, snapshot=data).status_code == 409
    current = client.get('/api/direction').json()
    bars.loc[bars.timestamp == pd.Timestamp('2026-11-24', tz='UTC'), 'close'] *= 1.05
    cache.write_ohlcv('BTC', '1d', bars)
    assert decide(client, 'ltf', 1, snapshot=current).status_code == 409
    assert client.get('/api/direction').json()['revision'] == current['revision']


def test_history_append_only_corruption_and_private_path_refusal(world, monkeypatch, tmp_path):
    client, _ = world
    confirmed(client)
    path = direction_store.database_path()
    with sqlite3.connect(path) as db:
        with pytest.raises(sqlite3.IntegrityError, match='append-only'):
            db.execute('DELETE FROM events')
        db.execute('DROP TRIGGER immutable_update')
        db.execute("UPDATE events SET payload='{}' WHERE seq=1")
    before = path.read_bytes()
    assert client.get('/api/direction').status_code == 503
    assert client.post('/api/direction/refresh', json={'expected_revision': 'empty'}).status_code == 503
    assert path.read_bytes() == before
    monkeypatch.setenv('SCREENER_DIRECTION_DB_PATH', str(cache.CACHE_ROOT / 'private.sqlite3'))
    assert client.get('/api/direction').status_code == 503
    monkeypatch.setenv('SCREENER_DIRECTION_DB_PATH', str(tmp_path / 'truncated.sqlite3'))
    (tmp_path / 'truncated.sqlite3').write_bytes(b'')
    assert client.get('/api/direction').status_code == 503


def test_two_writers_cannot_overwrite_the_same_revision(world):
    client, _ = world
    save(client)
    request = ConfigureRequest(expected_revision=client.get('/api/direction').json()['revision'], config=DirectionConfig.model_validate({**config(), 'name': 'Concurrent model'}))
    def write():
        try:
            return direction.mutate('configure', request)['appended']
        except direction_store.RevisionConflict:
            return 'conflict'
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: write(), range(2)))
    assert sorted(map(str, results)) == ['True', 'conflict']


@pytest.mark.parametrize('patch', [
    {'cycle_influence': {'htf': 0.5}}, {'boundaries': {'cycle': 0.0, 'htf': .2, 'mtf': .2, 'ltf': .2}},
])
def test_invalid_config_is_not_a_hidden_default(world, patch):
    client, _ = world
    assert client.post('/api/direction/config', json={'expected_revision': 'empty', 'config': {**config(), **patch}}).status_code == 422
    assert client.get('/api/direction').json()['config'] is None


def test_query_content_type_and_boolean_reading_are_rejected(world):
    client, _ = world
    assert client.get('/api/direction?unlisted=1').status_code == 422
    assert client.post('/api/direction/config', content='{}').status_code == 415
    save(client)
    assert decide(client, 'ltf', True).status_code == 422
