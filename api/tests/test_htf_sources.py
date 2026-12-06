from datetime import datetime, timezone, timedelta

import httpx
import pytest

from api.data import bitview_adapter as bv, coinmetrics_adapter as cm, htf_etf_adapter as etf, ofr_adapter
from api.data.htf_transport import SourceError, request_json
from api.models.htf import HtfSeries
from api.scripts.refresh_htf import reserve_etf_request

NOW = datetime(2026,11,26,17,tzinfo=timezone.utc)


def test_cm_fixing_day_current_exclusion_invalid_and_duplicate():
    rows = [{'asset':'btc','time':d+'T00:00:00.000000000Z','PriceUSD':v} for d,v in
            [('2026-11-24','59790.6555823933'),('2026-11-25','60267.6252996026'),('2026-11-26','1')]]
    parsed = cm.parse({'data':rows},observed_at=NOW)
    assert parsed.values == {'2026-11-24':59790.6555823933,'2026-11-25':60267.6252996026}
    assert parsed.metadata['fixing'].startswith('00:00 UTC on day D+1')
    with pytest.raises(SourceError,match='Duplicate'):
        cm.parse({'data':[rows[0],rows[0]]},observed_at=NOW)
    with pytest.raises(SourceError,match='midnight'):
        cm.parse({'data':[{**rows[0],'time':'2026-11-24T01:00:00Z'}]},observed_at=NOW)
    bad = cm.parse({'data':[{**rows[0],'PriceUSD':'NaN'}]},observed_at=NOW)
    assert bad.values['2026-11-24'] is None and '2026-11-24' in bad.issues


def test_bitview_positional_epoch_nulls_unit_and_percent_domain():
    p = dict(version=1,index='day1',type='Percent',start=563,end=565,data=[None,101])
    parsed = bv.parse('supply_in_loss_share',p,observed_at=NOW,start='2010-07-18',end='2010-07-20')
    assert parsed.values == {'2010-07-18':None,'2010-07-19':None}
    assert '2010-07-18' not in parsed.issues and '2010-07-19' in parsed.issues
    with pytest.raises(SourceError,match='unit/type'):
        bv.parse('mvrv',p,observed_at=NOW,start='2010-07-18',end='2010-07-20')
    with pytest.raises(SourceError,match='range'):
        bv.parse('supply_in_loss_share',{**p,'end':566},observed_at=NOW,start='2010-07-18',end='2010-07-20')


def test_finality_rejects_forward_resolved_empty_days_and_shallow_tip():
    bounds = HtfSeries('Bitview','1','height',{'2026-11-24':100,'2026-11-25':100,'2026-11-26':110})
    sync = dict(computed_height=115,indexed_height=115,tip_height=115)
    good,bad = bv.finalized_days(bounds,sync,before='2026-11-26')
    assert good == ['2026-11-25'] and '2026-11-24' in bad
    good,bad = bv.finalized_days(bounds,{**sync,'tip_height':114,'indexed_height':114,'computed_height':114},before='2026-11-26')
    assert good == [] and 'six-block' in bad['2026-11-25']


def test_reported_etf_scientific_strings_true_zero_absent_and_partial():
    payload = [{'d':'2026-11-24','unixTs':'1.7954784E9','etfFlow':'-3608.74268560'},
               {'d':'2026-11-23','etfFlow':'0'},{'d':'2026-11-20','etfFlow':'1,000'},
               {'d':'2026-11-19','etfFlow':'50','partial':True}]
    parsed = etf.parse(payload,observed_at=NOW)
    assert parsed.values['2026-11-24'] == pytest.approx(-3608.7426856)
    assert parsed.values['2026-11-23'] == 0 and '2026-11-18' not in parsed.values
    assert parsed.values['2026-11-20'] is None and parsed.values['2026-11-19'] is None
    assert len(parsed.issues) == 2
    with pytest.raises(SourceError,match='disagree'):
        etf.parse([{**payload[0],'unixTs':'1'}],observed_at=NOW)


def test_ofr_holiday_observation_is_not_discarded_or_inferred():
    parsed = ofr_adapter.parse('Date,OFR FSI\n2026-11-25,-0.5\n2026-11-26,2.25\n',observed_at=NOW)
    assert parsed.values == {'2026-11-25':-.5,'2026-11-26':2.25}
    assert '2026-11-24' not in parsed.values


def test_throttle_stops_without_retry_or_fallback():
    calls = []
    def handle(request):
        calls.append(str(request.url))
        return httpx.Response(429,request=request)
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(SourceError,match='throttled'):
            request_json(client,cm.URL,provider='test')
    assert len(calls) == 1


def test_shared_etf_budget_cannot_be_reset_by_another_run(tmp_path,monkeypatch):
    from api.data import cache
    monkeypatch.setattr(cache,'CACHE_ROOT',tmp_path/'market')
    budget = tmp_path/'private-budget'
    assert reserve_etf_request(NOW,budget)
    assert not reserve_etf_request(NOW+timedelta(hours=23),budget)
    assert reserve_etf_request(NOW+timedelta(hours=24),budget)
