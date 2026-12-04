"""Cache-only presentation and one HTF catalogue binding; no acquisitions."""
from datetime import datetime, timedelta, timezone

from api.analytics.chart_health import chart_health_for_status
from api.data import htf_store
from api.data.direction_store import digest

SOURCE_ID = 'justowling_htf_bottom_evidence'


def _now(cut=None):
    return datetime.now(timezone.utc) if cut is None else cut


def current_status(evidence, cut=None):
    cut = _now(cut)
    result = dict(evidence)
    if result['score'] is not None:
        expired = result.get('fresh_until') and cut >= datetime.fromisoformat(result['fresh_until'].replace('Z','+00:00'))
        old = datetime.fromisoformat(result['data_day']).date() < cut.date()-timedelta(days=2)
        if expired or old:
            result['status'] = 'stale'
            result['reason'] = 'Retained evidence has passed its declared crypto/publication freshness boundary; manual refresh required'
    return result


def snapshot(cut=None):
    cut = _now(cut)
    root = htf_store.private_root()
    generation = htf_store.read_generation(root)
    if generation is None:
        reason = 'No retained Bitcoin Context generation. Run the explicit private refresh command; page reads never collect providers.'
        return dict(status='unavailable', reason=reason,
                    evidence=None, history=[], comparison=None, last_valid=None, collected_at=None,
                    chart_health=chart_health_for_status('unavailable', source='htf_evidence', reason=reason, dataset_id='htf_evidence').model_dump())
    evidence = current_status(htf_store._evidence(htf_store._artifact(root,'evidence',generation)),cut)
    history = htf_store._artifact(root,'history',generation)
    if not isinstance(history,list):
        raise htf_store.StoreError('Unreadable Bitcoin Context history; preserve its original generation')
    last = next((r for r in reversed(history) if r.get('status') == 'ok' and r.get('score') is not None),None)
    comparison = htf_store._comparison(htf_store._artifact(root, 'comparison', generation)) if 'comparison' in generation else None
    collected_at = generation.get('collected_at')
    return dict(status=evidence['status'], reason=evidence['reason'], evidence=evidence,
                history=history,comparison=comparison,last_valid=last,collected_at=collected_at,
                chart_health=chart_health_for_status(
                    evidence['status'],
                    source=evidence.get('source_id') or 'htf_evidence',
                    as_of=evidence.get('data_day'),
                    fetched_at=collected_at,
                    reason=evidence.get('reason'),
                    dataset_id='htf_evidence',
                ).model_dump())


def direction_observation(cut=None):
    try:
        evidence = htf_store.read_evidence()
        evidence = current_status(evidence,cut) if evidence else None
        reason = evidence['reason'] if evidence else 'No retained Bitcoin Context evidence; collection is explicit, never on page reads'
    except (htf_store.StoreError, OSError, ValueError, TypeError, KeyError):
        evidence, reason = None, 'Private Bitcoin Context evidence is unreadable; preserve the original store'
    status = evidence['status'] if evidence else 'unavailable'
    identity = {'method':evidence['method_hash'],'evidence':evidence['semantic_digest'],'status':status} if evidence else {'state':'unavailable'}
    # D34 currently binds definitions, not merely observation tokens. Including
    # meaningful dated evidence here prevents a new day/correction carrying an
    # old owner-confirmed reading; unchanged transport cannot invalidate it.
    result = dict(id=SOURCE_ID,label='Bitcoin Context · HTF bottom evidence',period='1d',
        period_label='HTF evidence · daily UTC sample',lanes=['htf'],unit='score',
        transform='Independent 16-factor 0–100 evidence; not probability. 150d LTH/oracle valuation; OFR, reported ETF proxies. Details: /bitcoin-context',
        value=evidence['score'] if evidence else None,data_day=evidence['data_day'] if evidence else None,
        source='Coin Metrics / Bitview / OFR / BGeometrics · qualified independent method',
        source_version=digest(identity),status=status,staleness_limit_days=2,reason=reason)
    result['token'] = digest(result)
    return result
