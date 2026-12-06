"""Fixed research-only core-13 history, separate from the primary HTF evidence.

Revised normalized components retain the primary engine's gaps and warmups. This
comparison is neither as-published history nor a calibrated performance backtest;
it never supplies a Direction reading. No acquisition or persistence occurs here.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone
import math
from typing import Literal, TypedDict

from api.analytics.htf_evidence import CRYPTO, DEFINITIONS, ETF_ORIGIN, MANIFEST, ORIGIN, _finite, instant
from api.data.direction_store import digest
from api.models.htf import HtfDataset, HtfEvidence


class ComparisonFactor(TypedDict):
    id: str
    label: str
    weight: float


class ComparisonPriceSource(TypedDict):
    provider: str
    unit: Literal['USD']
    description: str


class ComparisonPoint(TypedDict):
    data_day: str
    score: float | None
    status: Literal['ok', 'unavailable']
    reason: str | None
    btc_price_usd: float | None
    missing_factors: list[str]
    primary_missing_factors: list[str]


class ComparisonDefinition(TypedDict):
    schema: Literal[1]
    profile: Literal['core-13']
    label: str
    expected_weight: float
    availability_basis: Literal['modeled_lag']
    method_hash: str
    included_factors: list[ComparisonFactor]
    excluded_factors: list[ComparisonFactor]
    price_source: ComparisonPriceSource


class ComparisonHistory(ComparisonDefinition):
    rows: list[ComparisonPoint]


EXPECTED_WEIGHT = 7.71
EXCLUDED = frozenset(('financial_stress_ofr', 'etf_flow_proxy', 'etf_flow_price_proxy'))
INCLUDED = tuple(row for row in DEFINITIONS if row[0] not in EXCLUDED)
_ORIGIN_DAY = ORIGIN.date().isoformat()
_PRICE_DESCRIPTION = 'Retained Coin Metrics PriceUSD fixing at 00:00 UTC on day D+1, labelled day D; not venue OHLC.'


def comparison_definition(dataset: HtfDataset) -> ComparisonDefinition:
    """Bind computation definitions, not observations, transport or audit state.

    All required crypto methods and actual halving definitions are bound once for
    the whole fixed profile. OFR/ETF source changes cannot alter its method hash.
    HtfSeries metadata is method metadata; request receipts belong to audit.
    """
    included = [dict(id=identifier, label=label, weight=weight)
                for identifier, label, weight, *_ in INCLUDED]
    excluded = [dict(id=identifier, label=label, weight=weight)
                for identifier, label, weight, *_ in DEFINITIONS if identifier in EXCLUDED]
    sources = []
    for identifier in CRYPTO:
        source = dataset.series.get(identifier)
        sources.append(dict(id=identifier, method=None if source is None else dict(
            provider=source.provider, version=source.version, unit=source.unit, metadata=source.metadata)))
    price = dataset.series.get('price')
    price_source = dict(provider=price.provider if price is not None else 'Coin Metrics Community',
                        unit='USD', description=_PRICE_DESCRIPTION)
    method = dict(
        algorithm='justowling-htf-core-13-comparison-v1', schema=1,
        profile='core-13', availability_basis='modeled_lag', expected_weight=EXPECTED_WEIGHT,
        score='50*(1+sum(weight*normalized_value)/7.71);all-13-required',
        manifest=MANIFEST, included_weights=[(factor['id'], factor['weight']) for factor in included],
        sources=sources, actual_halvings={height: instant(stamp).isoformat()
                                        for height, stamp in dataset.halvings.items()},
        price_source=price_source,
    )
    return dict(schema=1, profile='core-13', label='Core-13 · fixed research comparison',
                expected_weight=EXPECTED_WEIGHT, availability_basis='modeled_lag',
                method_hash=digest(method), included_factors=included, excluded_factors=excluded,
                price_source=price_source)


def _day(value, *, field):
    if not isinstance(value, str):
        raise ValueError(f'Comparison {field} must be a UTC calendar day')
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f'Comparison {field} must be a UTC calendar day') from exc
    if parsed.isoformat() != value:
        raise ValueError(f'Comparison {field} must be an ISO UTC calendar day')
    return parsed


def _valid_component(component, weight):
    return (component.get('status') == 'ok'
            and _finite(component.get('weight')) and component['weight'] == weight
            and _finite(component.get('value')) and -1 <= component['value'] <= 1)


def _point(dataset, evidence, finalized):
    if evidence.get('availability_basis') != 'modeled_lag':
        raise ValueError('Comparison requires modeled_lag evidence, not as-received history')
    day = _day(evidence.get('data_day'), field='data_day')
    if day.isoformat() < _ORIGIN_DAY:
        raise ValueError('Comparison history cannot precede the primary price origin')
    evaluated = evidence.get('evaluated_at')
    if not isinstance(evaluated, str):
        raise ValueError('Comparison evidence requires an evaluated_at UTC instant')
    try:
        stamp = datetime.fromisoformat(evaluated.replace('Z', '+00:00'))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError('Evaluation cut has no UTC offset')
        cut = stamp.astimezone(timezone.utc)
    except (TypeError, ValueError) as exc:
        raise ValueError('Comparison evidence requires an evaluated_at UTC instant') from exc
    components = {}
    for component in evidence['components']:
        components.setdefault(component['id'], []).append(component)
    missing, primary_missing, weighted = [], [], []
    for identifier, _, weight, *_ in DEFINITIONS:
        matches = components.get(identifier, [])
        component = matches[0] if len(matches) == 1 else None
        valid = component is not None and _valid_component(component, weight)
        if identifier not in EXCLUDED:
            if component is not None and component.get('availability_basis') != 'modeled_lag':
                raise ValueError('Comparison requires modeled_lag normalized components')
            if valid:
                weighted.append(weight * component['value'])
            else:
                missing.append(identifier)
        # A pre-launch ETF factor is genuinely inapplicable, not missing. Every
        # other absent/invalid primary component remains visible diagnostically.
        inapplicable = identifier.startswith('etf_') and day.isoformat() < ETF_ORIGIN
        if not valid and not inapplicable:
            primary_missing.append(identifier)
    closed_at = datetime.combine(day + timedelta(days=1), time(), timezone.utc)
    modeled_at = closed_at + timedelta(hours=12, minutes=30)
    reason = None
    if cut < closed_at:
        reason = 'Crypto data day is not closed at the evaluation cut'
    elif cut < modeled_at:
        reason = 'Historical score availability is modeled at D+1 12:30 UTC'
    elif finalized is None or day > finalized:
        reason = 'Crypto day lacks advancing-boundary/computed six-block finality proof'
    elif missing:
        reason = 'All 13 fixed core factors are required; missing or invalid factors are not zero-filled or reweighted'
    score = None if reason is not None else 50 * (1 + math.fsum(weighted) / EXPECTED_WEIGHT)
    source = dataset.series.get('price')
    price = source.values.get(day.isoformat()) if source is not None else None
    if (cut < closed_at or source is None or day.isoformat() in source.issues
            or not _finite(price) or price <= 0):
        price = None
    return dict(data_day=day.isoformat(), score=score, status='ok' if score is not None else 'unavailable',
                reason=reason, btc_price_usd=float(price) if price is not None else None,
                missing_factors=missing, primary_missing_factors=primary_missing)


def build_comparison(dataset: HtfDataset, revised_rows: Iterable[HtfEvidence], *,
                     previous: ComparisonHistory | None = None) -> ComparisonHistory:
    """Replace a revised tail, retaining only a compatible strictly earlier prefix.

    A method change requires an origin replay, never the splicing of different
    methods. ``previous`` must already have passed the store's validation. Empty
    revisions are rejected rather than materializing a misleading empty fallback.
    """
    definition = comparison_definition(dataset)
    finalized = (_day(dataset.finalized_through, field='finalized_through')
                 if dataset.finalized_through is not None else None)
    rows = [_point(dataset, evidence, finalized) for evidence in revised_rows]
    if not rows:
        raise ValueError('Comparison requires at least one revised history row')
    rows.sort(key=lambda row: row['data_day'])
    if any(left['data_day'] == right['data_day'] for left, right in zip(rows, rows[1:])):
        raise ValueError('Comparison revised history contains duplicate data days')
    first = rows[0]['data_day']
    prefix = []
    if previous is not None:
        if previous['method_hash'] != definition['method_hash']:
            if first != _ORIGIN_DAY:
                raise ValueError('Comparison method changed; a full origin replay is required before merging a revised tail')
        else:
            prefix = [row for row in previous['rows'] if row['data_day'] < first]
    return dict(**definition, rows=prefix + rows)
