from copy import copy, deepcopy
from datetime import datetime, timezone
import math

import exchange_calendars as xc
import numpy as np
import pandas as pd
import pytest

from api.analytics.htf_evidence import EvidenceEngine, ORIGIN, closed_features, ema, normalized, score_dataset
from api.analytics import htf_view
from api.models.htf import HtfDataset, HtfSeries

CUT = '2026-11-26T17:00:00Z'
DAY = '2026-11-25'


@pytest.fixture(scope='module')
def world():
    days = pd.date_range(ORIGIN,DAY,freq='D').strftime('%Y-%m-%d')
    n = np.arange(len(days),dtype=float)
    def series(values,unit='test',origin='2010-07-18'):
        values = dict(zip(days,map(float,values))) if not isinstance(values,dict) else values
        return HtfSeries('Synthetic test','fixture-1',unit,values,{d:'2026-11-26T01:00:00Z' for d in values},metadata={'origin':origin})
    sources = {'price':series(100+n),'mvrv':series(1+n/10000),'puell_multiple':series(1+n/20000),
        'reserve_risk':series(.001+n/1e7),'supply_in_loss_share':series(50+20*np.sin(n/100)),
        'lth_supply_in_loss_share':series(40+20*np.sin(n/200)),
        'realized_loss_cumulative':series(1e6+n*1000),'realized_cap':series(1e9+n*1e6),
        'subsidy_cumulative':series(1e6+n*900),'fees_cumulative':series(1000+n*3),
        'difficulty':series(1e10+n*1e6)}
    sessions = xc.get_calendar('XNYS',start='2000-01-01',end='2026-12-15').sessions.strftime('%Y-%m-%d')
    ofr = [s for s in sessions if s <= '2026-11-24']
    sources['ofr'] = series({d:math.sin(i/80) for i,d in enumerate(ofr)},origin='2000-01-03')
    etf = [s for s in sessions if '2024-01-11' <= s <= '2026-11-24']
    sources['etf_flow_btc'] = series({d:1000. if i%2 else -500. for i,d in enumerate(etf)},unit='BTC',origin='2024-01-11')
    events = {str(h):datetime.fromtimestamp(t,timezone.utc).isoformat() for h,t in
              [(210000,1354116278),(420000,1468082773),(630000,1589225023),(840000,1713571767)]}
    dataset = HtfDataset(sources,DAY,events)
    return dataset,EvidenceEngine(dataset,basis='modeled_lag',cut=CUT,end_day=DAY)


def test_midrank_ties_extremes_and_expected_missing_positions():
    dates = pd.date_range(ORIGIN,periods=366)
    raw = pd.Series([1.]*365+[1.],index=dates)
    assert normalized(raw,ORIGIN).iloc[-1] == 0
    raw.iloc[-1] = 2
    assert normalized(raw,ORIGIN).iloc[-1] == 1
    assert normalized(raw,ORIGIN,lower=True).iloc[-1] == -1
    raw.iloc[0] = np.nan
    assert math.isnan(normalized(raw,ORIGIN).iloc[-1])
    sparse = pd.Series([np.nan]*1000+[1.]*365+[2.],index=pd.date_range(ORIGIN,periods=1366))
    assert math.isnan(normalized(sparse,ORIGIN).iloc[-1])


def test_ema_seed_and_gap_reset_are_not_old_state_carry():
    raw = pd.Series([1.,2.,3.,4.,np.nan,10.,20.,30.])
    result = ema(raw,3)
    assert result.iloc[2] == 2 and result.iloc[3] == 3 and result.iloc[-1] == 20
    assert result.iloc[4:7].isna().all()


@pytest.mark.parametrize('cadence,start,end,hole',[('weekly','2010-07-19','2010-10-31','2010-07-28'),('monthly','2010-08-01','2011-10-31','2010-09-15')])
def test_real_rsi_complete_periods_and_internal_gap_segments(cadence,start,end,hole):
    index = pd.date_range(start,end,freq='D')
    price = pd.Series(np.arange(len(index),dtype=float)+100,index=index)
    closes,rsi = closed_features(price,cadence)
    assert rsi.iloc[-1] == pytest.approx(100)
    price.loc[hole] = np.nan
    broken,bad_rsi = closed_features(price,cadence)
    assert broken.isna().any() and math.isnan(bad_rsi.iloc[-1])


def test_complete_synthetic_contract_has_finite_score_without_direction_claim(world):
    dataset,engine = world
    result = engine.score(DAY,CUT)
    assert result['status'] == 'ok' and 0 <= result['score'] <= 100
    assert all(c['status'] == 'ok' for c in result['components'])
    assert result['data_day'] == DAY and result['availability_basis'] == 'modeled_lag'
    assert htf_view.current_status(result,datetime(2026,11,28,tzinfo=timezone.utc))['status'] == 'stale'


def test_etf_signed_zero_price_denominator_and_fixed_window(world):
    _,base = world
    engine = copy(base)
    engine.inputs = dict(base.inputs)
    engine.price = pd.Series(100.,index=base.price.index)
    flow_index = base.inputs['etf_flow_btc'].index
    engine.inputs['etf_flow_btc'] = pd.Series(-1.,index=flow_index)
    flow,price,day,reason = engine.etf(DAY,datetime.fromisoformat(CUT.replace('Z','+00:00')))
    assert flow == pytest.approx(.7615941559557649) and price is None and reason is None
    engine.inputs['etf_flow_btc'] = pd.Series(0.,index=flow_index)
    assert engine.etf(DAY,datetime.fromisoformat(CUT.replace('Z','+00:00')))[:2] == (0.,None)
    engine.inputs['etf_flow_btc'] = pd.Series(1.,index=flow_index)
    assert engine.etf(DAY,datetime.fromisoformat(CUT.replace('Z','+00:00')))[1] == 0
    engine.inputs['etf_flow_btc'] = engine.inputs['etf_flow_btc'].drop(flow_index[-130])
    flow,price,_,_ = engine.etf(DAY,datetime.fromisoformat(CUT.replace('Z','+00:00')))
    assert flow is None and price == 0  # The price window is independently 126, not 136.
    engine.inputs['etf_flow_btc'] = engine.inputs['etf_flow_btc'].drop(flow_index[-50])
    assert engine.etf(DAY,datetime.fromisoformat(CUT.replace('Z','+00:00')))[0] is None


def test_ofr_extra_holiday_peak_and_missing_expected_session(world):
    dataset,_ = world
    changed = deepcopy(dataset)
    changed.series['ofr'].values['2026-07-03'] = 999.
    engine = EvidenceEngine(changed,basis='modeled_lag',cut=CUT,end_day=DAY)
    assert engine._stress_peak(pd.Timestamp('2026-11-24')) == 999
    changed.series['ofr'].values.pop('2026-07-06')
    missing = EvidenceEngine(changed,basis='modeled_lag',cut=CUT,end_day=DAY)
    assert math.isnan(missing._stress_peak(pd.Timestamp('2026-11-24')))


def test_publication_holidays_half_days_and_grace_direction(world):
    _,base = world
    assert base._modeled('etf_flow_btc','2026-11-25') == datetime(2026,11,27,18,1,tzinfo=timezone.utc)
    assert base._modeled('ofr','2026-11-24') == datetime(2026,11,30,tzinfo=timezone.utc)
    engine = copy(base)
    engine.dataset = copy(base.dataset)
    engine.dataset.series = dict(base.dataset.series)
    engine.reported_times = {}
    source = deepcopy(base.dataset.series['ofr'])
    source.values = {d:v for d,v in source.values.items() if d <= '2026-11-18'}
    engine.dataset.series['ofr'] = source
    selected,reason = engine.released_day('ofr',DAY,datetime(2026,11,26,12,30,tzinfo=timezone.utc))
    assert selected == '2026-11-18' and reason is None
    source.values.pop('2026-11-18')
    engine.reported_times = {}
    assert 'stale' in engine.released_day('ofr',DAY,datetime(2026,11,26,12,30,tzinfo=timezone.utc))[1]


def test_pre_etf_membership_differs_from_post_launch_warmup(world):
    _,engine = world
    old = engine.score('2023-12-29','2023-12-30T12:30:00Z')
    assert old['profile'] == 'pre-ETF-14' and old['expected_weight'] == 8.11
    assert all(c['status'] == 'not_applicable' for c in old['components'] if c['id'].startswith('etf_'))
    launched = engine.score('2024-01-11','2024-01-12T12:30:00Z')
    assert launched['profile'] == 'full-16' and launched['score'] is None
    assert all(c['status'] != 'not_applicable' for c in launched['components'] if c['id'].startswith('etf_'))


@pytest.mark.parametrize('key',['price','mvrv','puell_multiple','reserve_risk','supply_in_loss_share','lth_supply_in_loss_share','realized_loss_cumulative','realized_cap','subsidy_cumulative','fees_cumulative','difficulty'])
def test_each_required_crypto_input_invalidates_instead_of_reweighting(world,key):
    dataset,_ = world
    changed = deepcopy(dataset)
    changed.series[key].values[DAY] = None
    result = score_dataset(changed,data_day=DAY,cut=CUT,basis='modeled_lag')
    assert result['score'] is None and result['status'] == 'unavailable'
    assert result['available_weight'] < result['expected_weight']


def test_ath_equal_high_does_not_reset_age_and_origin_hole_is_not_skipped(world):
    dataset,_ = world
    changed = deepcopy(dataset)
    changed.series['price'].values.update({'2026-11-23':9000.,'2026-11-24':9000.,DAY:8000.})
    engine = EvidenceEngine(changed,basis='modeled_lag',cut=CUT,end_day=DAY)
    assert engine.raw['ath_age'].loc[DAY] == 2
    assert engine.raw['closing_drawdown'].loc[DAY] == pytest.approx(-1/9)
    changed.series['price'].values.pop('2010-07-18')
    missing = EvidenceEngine(changed,basis='modeled_lag',cut=CUT,end_day=DAY)
    assert math.isnan(missing.raw['ath_age'].loc[DAY]) and math.isnan(missing.raw['closing_drawdown'].loc[DAY])


def test_semantic_identity_ignores_transport_and_future_append_but_not_correction(world):
    dataset,engine = world
    original = engine.score(DAY,CUT)
    changed = deepcopy(dataset)
    changed.audit = {'different-tip':999999,'fetched_at':'2026-11-26T18:00:00Z'}
    changed.series['price'].values['2026-11-26'] = 999999.
    other = EvidenceEngine(changed,basis='modeled_lag',cut=CUT,end_day=DAY).score(DAY,CUT)
    assert original['semantic_digest'] == other['semantic_digest']
    changed.series['price'].values[DAY] += 1
    corrected = EvidenceEngine(changed,basis='modeled_lag',cut=CUT,end_day=DAY).score(DAY,CUT)
    assert original['semantic_digest'] != corrected['semantic_digest']


def test_unknown_first_seen_cannot_be_backdated_into_current_cut(world):
    dataset,_ = world
    result = score_dataset(dataset,data_day=DAY,cut='2026-11-26T00:30:00Z',basis='first_seen')
    assert result['score'] is None


def test_real_catalogue_htf_only_and_dated_correction_unbinds_without_new_decision(world,tmp_path,monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from api.data import cache, htf_store
    from api.analytics import direction
    from api.routers.direction import router as direction_router
    from api.routers.bitcoin_context import router as context_router
    dataset,engine = world
    monkeypatch.setattr(cache,'CACHE_ROOT',tmp_path/'market')
    monkeypatch.setenv('SCREENER_HTF_ROOT',str(tmp_path/'htf'))
    monkeypatch.setenv('SCREENER_DIRECTION_DB_PATH',str(tmp_path/'decisions'/'history.sqlite3'))
    # Pin "now" to the fixture's day (CUT 2026-11-26 17:00 UTC; audit at 18:00). The HTF observation turns `stale`
    # two days after its data day (htf_view, staleness_limit_days=2), so a wall clock past 2026-11-27 made this
    # test fail on dates alone (seen 2026-12-06: 422 on confirm).
    from api.analytics import direction_sources
    frozen = datetime(2026, 11, 26, 18, 30, tzinfo=timezone.utc)

    class _Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen if tz is not None else frozen.replace(tzinfo=None)

    for module in (htf_view, direction, direction_sources):
        monkeypatch.setattr(module, 'datetime', _Frozen)
    app = FastAPI()
    app.include_router(direction_router)
    app.include_router(context_router)
    with TestClient(app) as client:
        cold = client.get('/api/direction').json()
        assert cold['config'] is None
        source = next(s for s in cold['catalogue'] if s['id'] == 'justowling_htf_bottom_evidence')
        assert source['lanes'] == ['htf'] and source['status'] == 'unavailable'
        assert client.get('/api/bitcoin-context').json()['evidence'] is None
        assert not (tmp_path/'htf').exists()
        evidence = engine.score(DAY,CUT)
        htf_store.publish_generation(dataset,evidence,[evidence])
        rules = {'name':'Explicit disposable HTF rules','inputs':[{'id':'context','source_id':source['id'],'lane':'htf','contribute':True,'weight':1.,'suggestion':None}],
                 'boundaries':{l:.2 for l in ('cycle','htf','mtf','ltf')},'cycle_influence':{l:0. for l in ('htf','mtf','ltf')}}
        saved = client.post('/api/direction/config',json={'expected_revision':'empty','config':rules})
        assert saved.status_code == 200,saved.text
        before = client.get('/api/direction').json()
        response = client.post('/api/direction/inputs/context/reading',json={'expected_revision':before['revision'],
            'source_token':before['inputs'][0]['source']['token'],'action':'confirm','reading':1})
        assert response.status_code == 200,response.text
        accepted = client.get('/api/direction').json()
        assert accepted['lanes']['htf']['reading'] == 1
        dataset_audit = deepcopy(dataset)
        dataset_audit.audit['collected_at'] = '2026-11-26T18:00:00Z'
        htf_store.publish_generation(dataset_audit,evidence,[evidence])
        unchanged = client.get('/api/direction').json()
        assert unchanged['lanes']['htf']['reading'] == 1
        corrected = deepcopy(dataset)
        corrected.series['price'].values[DAY] += 1
        revised = score_dataset(corrected,data_day=DAY,cut=CUT,basis='modeled_lag')
        htf_store.publish_generation(corrected,revised,[revised])
        after = client.get('/api/direction').json()
        assert after['inputs'][0]['status'] == 'unconfirmed' and after['lanes']['htf']['reading'] is None
        assert after['revision'] == accepted['revision']
        assert after['inputs'][0]['confirmed']['source']['token'] == accepted['inputs'][0]['confirmed']['source']['token']
        wrong_lane = deepcopy(rules)
        wrong_lane['inputs'][0]['lane'] = 'cycle'
        assert client.post('/api/direction/config',json={'expected_revision':after['revision'],'config':wrong_lane}).status_code == 422
        assert client.get('/api/bitcoin-context?refresh=true').status_code == 422


def test_technical_structure_exposes_both_closed_period_dates(world):
    _,engine = world
    result = next(c for c in engine.score(DAY,CUT)['components'] if c['id'] == 'technical_structure')
    assert result['measurement_dates'] == {'weekly':'2026-11-22','monthly':'2026-10-31'}
    assert result['data_day'] == '2026-10-31' and result['lag_days'] == 25


@pytest.mark.parametrize('values,expected', [([1.,1.],100.),([0.,0.],50.),([-1.,-1.],0.),([1.,-1.],20.)])
def test_weighted_aggregate_boundaries_and_unequal_weights(values,expected):
    from api.analytics.htf_evidence import combine_factors
    components = [{'weight':w,'value':v,'status':'ok'} for w,v in zip([.2,.8],values)]
    assert combine_factors(components,1.) == pytest.approx(expected)
    components[-1]['status'] = 'unavailable'
    assert combine_factors(components,1.) is None
