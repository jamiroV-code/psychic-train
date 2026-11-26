"""Offline registry and closed-daily suggestion contracts."""
import datetime as dt
from dataclasses import FrozenInstanceError, replace
import sys
from types import ModuleType

import pandas as pd
import pytest

from api.analytics.perp import registry, series
from api.data import cache, ccxt_adapter
from api.data.perp import daily_store

DAY = dt.date(2026, 1, 10)
REF = registry.SeriesRef('BTC', 'Binance', 'premium')
OTHER = registry.SeriesRef('BTC', 'Binance', 'open_interest')


def model(**changes):
    return replace(registry.ModelSpec('sample', 'Sample', 'v1', (REF,),
                   ('quiet', 'active'), 3, 2, lambda frame: 'active'), **changes)


def test_immutable_and_exact_allowlist():
    assert registry.MODEL_INPUT_ALLOWLIST == frozenset(
        registry.SeriesRef('BTC', venue, sid) for venue, sid in series.SERIES_REGISTRY)
    with pytest.raises(FrozenInstanceError):
        model().id = 'changed'
    with pytest.raises(FrozenInstanceError):
        REF.symbol = 'ETH'


@pytest.mark.parametrize('changes', [
    {'id': '../bad'}, {'id': ''}, {'name': ''}, {'version': ''},
    {'inputs': ()}, {'inputs': [REF]}, {'inputs': (REF, REF)},
    {'inputs': (registry.SeriesRef('ETH', 'Binance', 'premium'),)},
    {'inputs': (registry.SeriesRef('BTC', 'Binance', 'liquidations'),)},
    {'inputs': (registry.SeriesRef('BTC', 'unknown', 'premium'),)},
    {'signal_range': ('one',)}, {'signal_range': ('one', 'one')},
    {'signal_range': ('', 'active')}, {'signal_range': ['quiet', 'active']},
    {'min_history_days': 0}, {'min_history_days': True},
    {'staleness_limit_days': -1}, {'staleness_limit_days': 1.5}, {'calculate': None},
])
def test_invalid_models_refused(changes):
    with pytest.raises(registry.RegistryError):
        registry.validate_model(model(**changes))


@pytest.mark.parametrize('label', ['80%', 'confidence high', 'probability low',
                                   'short', 'leverage', '$100000', 'price 100000', '100000 USD',
                                   'probabilities high', 'edge', '2x', 'target', 'stop', 'stop-loss'])
def test_claim_ranges_refused(label):
    with pytest.raises(registry.RegistryError):
        registry.validate_model(model(signal_range=('quiet', label)))


def install(monkeypatch, name, models):
    module = ModuleType(name)
    module.MODELS = models
    monkeypatch.setitem(sys.modules, name, module)
    return module


def test_loading_empty_aliases_distinct_duplicates_and_env_changes(monkeypatch):
    monkeypatch.delenv('SCREENER_PERP_MODEL_MODULES', raising=False)
    assert registry.load_models() == ()
    first = install(monkeypatch, 'registry_test_first', (model(),))
    monkeypatch.setitem(sys.modules, 'registry_test_alias', first)
    monkeypatch.setenv('SCREENER_PERP_MODEL_MODULES', 'registry_test_first,registry_test_alias')
    loaded = registry.load_models()
    assert len(loaded) == 1 and loaded[0].module == 'registry_test_first'
    assert loaded[0].inputs == (REF,)
    install(monkeypatch, 'registry_test_second', (model(id='second'),))
    monkeypatch.setenv('SCREENER_PERP_MODEL_MODULES', 'registry_test_second')
    assert [item.id for item in registry.load_models()] == ['second']
    install(monkeypatch, 'registry_test_duplicate', (model(),))
    monkeypatch.setenv('SCREENER_PERP_MODEL_MODULES', 'registry_test_first,registry_test_duplicate')
    with pytest.raises(registry.RegistryError):
        registry.load_models()
    assert first.MODELS[0].module == ''


@pytest.mark.parametrize('models', [None, [], (object(),), (model(), model())])
def test_bad_module_contract(monkeypatch, models):
    install(monkeypatch, 'registry_test_bad', models)
    monkeypatch.setenv('SCREENER_PERP_MODEL_MODULES', 'registry_test_bad')
    with pytest.raises(registry.RegistryError):
        registry.load_models()


def frame(monkeypatch, rows, dates=None):
    dates = dates or [DAY - dt.timedelta(days=len(rows) - i - 1) for i in range(len(rows))]
    data = pd.DataFrame(rows, index=pd.to_datetime(dates, utc=True),
                        columns=pd.MultiIndex.from_tuples([(REF.venue, REF.series_id),
                                                          (OTHER.venue, OTHER.series_id)]))
    monkeypatch.setattr(series, 'closed_daily_frame', lambda symbol, refs, end: data)
    return data


@pytest.mark.parametrize('rows,history,stale,reason', [
    ([[1, None], [2, None]], 3, 2, 'missing-input'),
    ([[1, None], [None, 2]], 3, 2, 'missing-input'),
    ([[1, 1], [None, None], [None, None]], 5, 1, 'stale-input'),
    ([[1, 1], [2, 2]], 3, 2, 'insufficient-history'),
    ([[1, 1], [None, 2], [3, 3]], 3, 2, 'missing-input'),
    ([[1, 1], [float('inf'), 2], [3, 3]], 3, 2, 'missing-input'),
])
def test_reason_precedence(monkeypatch, rows, history, stale, reason):
    frame(monkeypatch, rows)
    def forbidden(data):
        pytest.fail('refused inputs must not calculate')
    result = registry.suggest(model(inputs=(REF, OTHER), min_history_days=history,
                                    staleness_limit_days=stale, calculate=forbidden), DAY)
    assert result.reading is None and result.reason == reason


def test_calendar_hole_not_just_row_count(monkeypatch):
    frame(monkeypatch, [[1, 1], [3, 3]], [DAY - dt.timedelta(days=2), DAY])
    result = registry.suggest(model(inputs=(REF, OTHER)), DAY)
    assert result.reason == 'missing-input'


@pytest.mark.parametrize('output', ['unknown', None, [], 1])
def test_invalid_calculation_output(monkeypatch, output):
    frame(monkeypatch, [[1, 1], [2, 2], [3, 3]])
    result = registry.suggest(model(inputs=(REF, OTHER), calculate=lambda data: output), DAY)
    assert result == registry.Suggestion(None, DAY, 'output-outside-range')


def test_calculation_exception_fails_closed(monkeypatch):
    frame(monkeypatch, [[1, 1], [2, 2], [3, 3]])
    def broken(data):
        raise RuntimeError('not a signal')
    with pytest.raises(registry.RegistryError):
        registry.suggest(model(inputs=(REF, OTHER), calculate=broken), DAY)


def test_temp_store_trailing_identity_arithmetic_and_replay(monkeypatch, tmp_path):
    monkeypatch.setenv('SCREENER_PERP_ROOT', str(tmp_path / 'perp'))
    now = dt.datetime(2026, 1, 12, 12, tzinfo=dt.timezone.utc)
    monkeypatch.setattr(series, 'utc_now', lambda: now)
    for ref, multiplier in [(REF, 1), (OTHER, 10)]:
        rows = [(DAY + dt.timedelta(days=i), str((i + 3) * multiplier), 1)
                for i in range(-2, 2)]
        result = daily_store.append_daily(ref.venue, 'BTC', ref.series_id, rows, now)
        assert result.written == 4
    seen = []
    def calculate(data):
        seen.append(data.copy())
        assert list(data.columns) == [('Binance', 'premium'), ('Binance', 'open_interest')]
        return 'active' if data.iloc[:, 0].sum() == 6 else 'quiet'
    spec = model(inputs=(REF, OTHER), calculate=calculate)
    assert registry.suggest(spec, DAY) == registry.Suggestion('active', DAY, None)
    assert list(seen[-1].index.date) == [DAY - dt.timedelta(days=2), DAY - dt.timedelta(days=1), DAY]
    default = registry.suggest(spec)
    assert default.data_day == DAY + dt.timedelta(days=1)
    assert seen[-1].index[-1].date() == now.date() - dt.timedelta(days=1)
    assert len(seen[-1]) == 3
    with pytest.raises((ValueError, registry.RegistryError)):
        registry.suggest(spec, now.date())


def test_replay_reads_once_and_uses_each_cutoff(monkeypatch):
    data = frame(monkeypatch, [[1, 1], [2, 2], [3, 3]])
    calls = []
    def read(symbol, refs, end):
        calls.append((symbol, refs, end))
        return data
    monkeypatch.setattr(series, 'closed_daily_frame', read)
    spec = model(inputs=(REF, OTHER), min_history_days=1, staleness_limit_days=0,
                 calculate=lambda trailing: 'active' if trailing.iloc[-1, 0] == 3 else 'quiet')
    results = registry.replay_suggestions(spec, DAY - dt.timedelta(days=2), DAY + dt.timedelta(days=1))
    assert len(calls) == 1
    assert [(item.reading, item.reason) for item in results] == [
        ('quiet', None), ('quiet', None), ('active', None), (None, 'stale-input')]
    assert results[-1].data_day == DAY


def test_aliases_with_same_source_deduplicate(monkeypatch, tmp_path):
    first = install(monkeypatch, 'registry_source_first', (model(),))
    alias = install(monkeypatch, 'registry_source_alias', (model(),))
    first.__file__ = str(tmp_path / 'same.py')
    alias.__file__ = first.__file__
    monkeypatch.setenv('SCREENER_PERP_MODEL_MODULES', 'registry_source_first,registry_source_alias')
    assert len(registry.load_models()) == 1


@pytest.mark.parametrize('configured', ['../bad', 'registry_nonexistent_module', 'one,,two'])
def test_invalid_module_configuration(monkeypatch, configured):
    monkeypatch.setenv('SCREENER_PERP_MODEL_MODULES', configured)
    with pytest.raises(registry.RegistryError):
        registry.load_models()


def test_newest_finite_same_day_without_carry(monkeypatch):
    frame(monkeypatch, [[1, 10], [2, 20], [3, 30], [4, float('inf')]])
    seen = []
    def calculate(data):
        seen.append(data)
        return 'active'
    result = registry.suggest(model(inputs=(REF, OTHER), calculate=calculate), DAY)
    assert result == registry.Suggestion('active', DAY - dt.timedelta(days=1), None)
    assert seen[0].iloc[-1].tolist() == [3, 30]
    assert len(seen[0]) == 3


def test_forming_price_bar_cannot_change_closed_model_suggestion(monkeypatch):
    now = dt.datetime(2026, 1, 12, 12, tzinfo=dt.timezone.utc)
    monkeypatch.setattr(series, "utc_now", lambda: now)
    def forbidden_exchange():
        raise AssertionError("model suggestion reached a provider")
    monkeypatch.setattr(ccxt_adapter, "_exchange", forbidden_exchange)
    rows = [
        {"timestamp": pd.Timestamp(dt.datetime(2026, 1, day, tzinfo=dt.timezone.utc)),
         "open": close, "high": close + 1, "low": close / 2, "close": close,
         "volume": 1, "source": "fixture-cache"}
        for day, close in ((9, 1), (10, 2), (11, 3), (12, 999))
    ]
    seen = []
    def calculate(frame):
        seen.append(frame.copy())
        return "active" if frame[("CCXT", "price")].sum() == 6 else "quiet"
    spec = model(inputs=(registry.SeriesRef("BTC", "CCXT", "price"),), calculate=calculate)
    cache.write_ohlcv("BTC", "1d", pd.DataFrame(rows), fetched_at=pd.Timestamp(now))
    with_forming = registry.suggest(spec)
    assert with_forming == registry.Suggestion("active", dt.date(2026, 1, 11), None)
    assert seen[-1].index[-1].date() == dt.date(2026, 1, 11)
    cache.write_ohlcv("BTC", "1d", pd.DataFrame(rows[:-1]), fetched_at=pd.Timestamp(now))
    assert registry.suggest(spec) == with_forming
