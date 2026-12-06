from copy import deepcopy
from datetime import date, timedelta
import math
import re

import pytest

from api.analytics import htf_comparison as comparison
from api.analytics.htf_comparison import build_comparison, comparison_definition
from api.analytics.htf_evidence import CRYPTO, DEFINITIONS, EvidenceEngine, ETF_ORIGIN, ORIGIN
from api.models.htf import HtfDataset, HtfSeries
from api.tests.test_htf_evidence import DAY, world as evidence_world


@pytest.fixture
def dataset():
    sources = {identifier: HtfSeries(
        'Coin Metrics Community' if identifier == 'price' else 'Bitview',
        'PriceUSD-1d-next-midnight-v1' if identifier == 'price' else '1',
        'USD' if identifier == 'price' else 'test',
        metadata={'metric': 'PriceUSD' if identifier == 'price' else identifier, 'origin': '2010-07-18'},
    ) for identifier in CRYPTO}
    sources['price'].values = {'2026-11-23': 60000., '2026-11-24': 61000., DAY: 62000.}
    sources['ofr'] = HtfSeries('OFR', '1', 'index', {DAY: .1})
    sources['etf_flow_btc'] = HtfSeries('Reported ETF', '1', 'BTC', {DAY: 100.})
    return HtfDataset(sources, DAY, {'210000': '2012-11-28T15:24:38Z'})


def evidence(day=DAY, *, values=None, excluded_missing=False):
    """A full normalized-evidence contract for focused aggregation tests."""
    values = values or {}
    full = day >= ETF_ORIGIN
    denominator = 9.16 if full else 8.11
    components = []
    for identifier, label, weight, unit, description in DEFINITIONS:
        value = values.get(identifier, 0.)
        status, reason = 'ok', None
        if not full and identifier.startswith('etf_'):
            value, status, reason = None, 'not_applicable', 'Pre-launch'
        elif excluded_missing and identifier in comparison.EXCLUDED:
            value, status, reason = None, 'insufficient', 'Missing excluded observation'
        components.append(dict(
            id=identifier, label=label, weight=weight, value=value, raw_value=value,
            unit=unit, status=status, reason=reason, data_day=day, measurement_dates={},
            lag_days=0, description=description,
            contribution=weight * value / denominator if value is not None else None,
            availability_basis='modeled_lag',
        ))
    applicable = [component for component in components if component['status'] != 'not_applicable']
    ready = all(component['status'] == 'ok' for component in applicable)
    score = 50 * (1 + math.fsum(component['contribution'] for component in applicable)) if ready else None
    return dict(
        source_id='justowling_htf_bottom_evidence', algorithm='justowling-htf-bottom-evidence-v1',
        method_hash='primary-method', semantic_digest='primary-semantic', data_day=day,
        evaluated_at=f'{date.fromisoformat(day) + timedelta(days=1)}T12:30:00Z',
        availability_basis='modeled_lag', profile='full-16' if full else 'pre-ETF-14',
        status='ok' if ready else 'unavailable', reason=None if ready else 'Missing primary factors',
        score=score, expected_weight=denominator,
        available_weight=math.fsum(component['weight'] for component in applicable if component['status'] == 'ok'),
        components=components, fresh_until=None, provenance=[],
    )


def component(row, identifier):
    return next(item for item in row['components'] if item['id'] == identifier)


def test_weighted_normalized_values_use_fixed_denominator_not_primary_contributions(dataset):
    row = evidence(values={'mvrv': 1., 'puell': -1.})
    original = deepcopy(row)
    result = build_comparison(dataset, [row])
    point = result['rows'][0]
    assert point['score'] == pytest.approx(50 * (1 + (.93 - .70) / 7.71))
    assert point['score'] != pytest.approx(row['score'])
    assert point['status'] == 'ok' and point['reason'] is None
    assert point['btc_price_usd'] == 62000.
    assert point['missing_factors'] == point['primary_missing_factors'] == []
    assert result['profile'] == 'core-13' and result['expected_weight'] == 7.71
    assert len(result['included_factors']) == 13
    assert math.fsum(factor['weight'] for factor in result['included_factors']) == 7.71
    assert {factor['id'] for factor in result['excluded_factors']} == comparison.EXCLUDED
    assert row == original  # The primary result remains a separate, unmodified contract.


def test_genuine_zero_is_available_despite_excluded_primary_gaps(dataset):
    values = {identifier: -1. for identifier, *_ in comparison.INCLUDED}
    row = evidence(values=values, excluded_missing=True)
    point = build_comparison(dataset, [row])['rows'][0]
    assert row['score'] is None
    assert point['score'] == 0. and point['status'] == 'ok' and point['reason'] is None
    assert point['missing_factors'] == []
    assert set(point['primary_missing_factors']) == comparison.EXCLUDED


@pytest.mark.parametrize('failure', ['dropped', 'duplicate', 'not_applicable', 'nan', 'wrong_weight'])
def test_every_exact_included_factor_is_required_even_when_excluded_are_missing(dataset, failure):
    row = evidence(excluded_missing=True)
    target = component(row, 'mvrv')
    if failure == 'dropped':
        row['components'].remove(target)
    elif failure == 'duplicate':
        row['components'].append(deepcopy(target))
    elif failure in ('unavailable', 'not_applicable', 'invalid'):
        target['status'] = failure
    elif failure == 'wrong_weight':
        target['weight'] = .92
    else:
        target['value'] = {'null': None, 'nan': math.nan, 'infinite': math.inf,
                           'out_of_range': 1.01, 'boolean': True}[failure]
    point = build_comparison(dataset, [row])['rows'][0]
    assert point['score'] is None and point['status'] == 'unavailable'
    assert point['missing_factors'] == ['mvrv']
    assert 'mvrv' in point['primary_missing_factors']
    assert set(point['primary_missing_factors']) >= comparison.EXCLUDED
    assert point['btc_price_usd'] == 62000.


def test_primary_diagnostics_exclude_not_applicable_before_etf_launch(dataset):
    row = evidence('2023-12-29', excluded_missing=True)
    row['components'].remove(component(row, 'etf_flow_proxy'))
    point = build_comparison(dataset, [row])['rows'][0]
    assert point['score'] == 50. and point['missing_factors'] == []
    assert point['primary_missing_factors'] == ['financial_stress_ofr']


@pytest.mark.parametrize('basis_target', ['row', 'component'])
def test_as_received_basis_is_never_relabelled_modeled_history(dataset, basis_target):
    row = evidence()
    target = row if basis_target == 'row' else component(row, 'mvrv')
    target['availability_basis'] = 'first_seen'
    with pytest.raises(ValueError, match='modeled_lag'):
        build_comparison(dataset, [row])


@pytest.mark.parametrize('cut', [None, 'not-an-instant', '2026-11-26T12:30:00'])
def test_evaluation_cut_must_be_an_explicit_utc_instant(dataset, cut):
    row = evidence()
    row['evaluated_at'] = cut
    with pytest.raises(ValueError, match='evaluated_at UTC instant'):
        build_comparison(dataset, [row])


@pytest.mark.parametrize('cut,finalized,reason,price', [
    ('2026-11-25T23:59:59Z', DAY, 'not closed', None),
    ('2026-11-26T01:00:00Z', DAY, 'D\\+1 12:30 UTC', 62000.),
    ('2026-11-26T12:30:00Z', None, 'finality', 62000.),
    ('2026-11-26T12:30:00Z', '2026-11-24', 'finality', 62000.),
])
def test_closed_day_modeled_clock_and_global_finality_are_independent_of_components(dataset, cut, finalized, reason, price):
    row = evidence()
    row['evaluated_at'] = cut
    dataset.finalized_through = finalized
    point = build_comparison(dataset, [row])['rows'][0]
    assert point['score'] is None and point['status'] == 'unavailable'
    assert point['missing_factors'] == []
    assert point['btc_price_usd'] == price
    assert re.search(reason, point['reason'])


@pytest.mark.parametrize('hole', ['absent', 'zero', 'issue'])
def test_price_holes_are_null_never_previous_or_future_carried(dataset, hole):
    source = dataset.series['price']
    source.values['2026-11-26'] = 999999.
    if hole == 'absent':
        source.values.pop(DAY)
    elif hole == 'issue':
        source.issues[DAY] = 'Invalid fixing'
    else:
        source.values[DAY] = {'null': None, 'nan': math.nan, 'infinite': math.inf,
                              'zero': 0., 'negative': -1., 'boolean': True}[hole]
    point = build_comparison(dataset, [evidence()])['rows'][0]
    assert point['btc_price_usd'] is None




def test_definition_ignores_audit_observations_and_all_excluded_source_changes(dataset):
    before = comparison_definition(dataset)
    changed = deepcopy(dataset)
    changed.audit = {'retrieved_at': '2026-11-27T18:00:00Z', 'tip_height': 999999}
    changed.finalized_through = '2026-11-26'
    for source in changed.series.values():
        source.values[DAY] = 123456.
        source.first_seen[DAY] = '2026-11-27T18:00:00Z'
        source.issues[DAY] = 'A revised observation'
    changed.series['ofr'] = HtfSeries('Different OFR method', 'new', 'other', {DAY: 99.}, metadata={'new': True})
    changed.series.pop('etf_flow_btc')
    after = comparison_definition(changed)
    assert before == after and 'rows' not in before
    assert before['schema'] == 1 and before['availability_basis'] == 'modeled_lag'
    assert before['price_source']['provider'] == 'Coin Metrics Community'
    assert before['price_source']['unit'] == 'USD' and 'D+1' in before['price_source']['description']


def test_required_crypto_method_metadata_is_bound(dataset):
    before = comparison_definition(dataset)['method_hash']
    dataset.series['mvrv'].metadata['method_revision'] = 2
    assert comparison_definition(dataset)['method_hash'] != before


def test_base_manifest_and_actual_halving_definitions_are_bound(dataset, monkeypatch):
    before = comparison_definition(dataset)['method_hash']
    dataset.halvings['210000'] = '2012-11-29T15:24:38Z'
    assert comparison_definition(dataset)['method_hash'] != before
    dataset.halvings['210000'] = '2012-11-28T15:24:38Z'
    monkeypatch.setattr(comparison, 'MANIFEST', dict(comparison.MANIFEST, revision=999))
    assert comparison_definition(dataset)['method_hash'] != before


def test_correction_preserves_only_strict_prefix_and_replaces_complete_ordered_tail(dataset):
    previous = build_comparison(dataset, [evidence(day) for day in ('2026-11-23', '2026-11-24', DAY)])
    old = deepcopy(previous)
    dataset.series['price'].values['2026-11-24'] = 64000.
    corrected = evidence('2026-11-24', values={'mvrv': -.8})
    component(corrected, 'puell')['status'] = 'insufficient'
    # A shorter revised tail deliberately discards every old row at/after its start.
    result = build_comparison(dataset, [corrected], previous=previous)
    assert [row['data_day'] for row in result['rows']] == ['2026-11-23', '2026-11-24']
    assert result['rows'][0] == previous['rows'][0]
    assert result['rows'][1]['score'] is None and result['rows'][1]['missing_factors'] == ['puell']
    assert result['rows'][1]['btc_price_usd'] == 64000.
    assert result['method_hash'] == previous['method_hash'] and previous == old
    ordered = build_comparison(dataset, [evidence(), evidence('2026-11-24')], previous=previous)
    assert [row['data_day'] for row in ordered['rows']] == ['2026-11-23', '2026-11-24', DAY]


def test_method_change_requires_origin_replay_instead_of_mixed_prefix(dataset):
    origin = ORIGIN.date()
    days = [(origin + timedelta(days=offset)).isoformat() for offset in range(3)]
    rows = []
    for day in days:
        row = evidence(day)
        for item in row['components']:
            if item['id'] not in comparison.EXCLUDED:
                item.update(value=None, status='insufficient')
        rows.append(row)
    previous = build_comparison(dataset, rows[1:])
    dataset.series['mvrv'].version = '2'
    with pytest.raises(ValueError, match='full origin replay'):
        build_comparison(dataset, rows[1:], previous=previous)
    rebuilt = build_comparison(dataset, rows, previous=previous)
    assert rebuilt['method_hash'] != previous['method_hash']
    assert [row['data_day'] for row in rebuilt['rows']] == days
    assert all(row['score'] is None for row in rebuilt['rows'])


def test_duplicate_days_and_empty_revisions_are_not_silently_materialized(dataset):
    with pytest.raises(ValueError, match='duplicate data days'):
        build_comparison(dataset, [evidence(), evidence()])
    with pytest.raises(ValueError, match='at least one revised'):
        build_comparison(dataset, [])


def test_real_engine_normalized_components_retain_gap_and_warmup_unavailability(evidence_world):
    dataset, engine = evidence_world
    cut = '2026-11-26T12:30:00Z'
    current = engine.score(DAY, cut)
    expected = 50 * (1 + math.fsum(item['weight'] * item['value'] for item in current['components']
                                  if item['id'] not in comparison.EXCLUDED) / 7.71)
    point = build_comparison(dataset, [current])['rows'][0]
    assert point['score'] == pytest.approx(expected)
    assert point['btc_price_usd'] == dataset.series['price'].values[DAY]
    warmup = engine.score('2011-07-18', '2011-07-19T12:30:00Z')
    early = build_comparison(dataset, [warmup])['rows'][0]
    assert early['score'] is None and 'technical_structure' in early['missing_factors']
    assert early['btc_price_usd'] is not None
    broken = deepcopy(dataset)
    broken.series['price'].values.pop('2026-11-18')
    gap_engine = EvidenceEngine(broken, basis='modeled_lag', cut=cut, end_day=DAY)
    gap = build_comparison(broken, [gap_engine.score(DAY, cut)])['rows'][0]
    assert gap['score'] is None and 'technical_structure' in gap['missing_factors']
    assert gap['btc_price_usd'] == dataset.series['price'].values[DAY]
