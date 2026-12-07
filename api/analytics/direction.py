"""Deterministic owner-confirmed rules and immutable configuration history."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from api.analytics import direction_sources
from api.analytics.chart_health import chart_health_for_status
from api.data import direction_store as store
from api.models.direction import DirectionConfig

LANES = ('cycle', 'htf', 'mtf', 'ltf')


def _binding(item):
    return store.digest({key: item[key] for key in ('id', 'source_id', 'lane', 'suggestion')})


def _state(events):
    if not events:
        return {'config': None, 'config_version': None, 'confirmed': {}, 'rejected': {}}
    try:
        state = deepcopy(events[-1]['payload']['state'])
        if set(state) != {'config', 'config_version', 'confirmed', 'rejected'}:
            raise ValueError('Unexpected state fields')
        if state['config'] is not None:
            config = DirectionConfig.model_validate(state['config'])
            if store.digest(config.model_dump()) != state['config_version']:
                raise ValueError('Configuration digest mismatch')
        elif state['config_version'] is not None:
            raise ValueError('Unexpected configuration version')
        if not isinstance(state['confirmed'], dict) or not isinstance(state['rejected'], dict):
            raise ValueError('Invalid readings')
        return state
    except (KeyError, ValueError, TypeError) as exc:
        raise store.HistoryError('Direction history state unreadable; preserve the original') from exc


def _suggest(item, source):
    rule = item['suggestion']
    if rule is None or source['status'] != 'ok':
        return None
    value = source['value']
    reading = -1 if value < rule['lower'] else 1 if value > rule['upper'] else 0
    return reading if rule['higher_is_positive'] else -reading


def _input(item, state, catalogue, now):
    source = catalogue[item['source_id']]
    confirmed = state['confirmed'].get(item['id'])
    suggestion = _suggest(item, source)
    rejection = state['rejected'].get(item['id'])
    quiet = bool(rejection and rejection['source_token'] == source['token'] and rejection['reading'] == suggestion)
    reason = None
    status = 'confirmed'
    if confirmed is None:
        status, reason = 'unconfirmed', 'An explicit owner reading is required'
    elif confirmed['binding'] != _binding(item) or confirmed['source']['source_version'] != source['source_version']:
        status, reason = 'unconfirmed', 'Source or input rules changed; confirm this definition explicitly'
    elif source['status'] != 'ok':
        status, reason = source['status'], source['reason']
    elif (now.date() - datetime.fromisoformat(confirmed['source']['data_day']).date()).days > source['staleness_limit_days']:
        status, reason = 'stale', 'The accepted observation is stale; it is not replaced automatically'
    return {**item, 'source': source, 'confirmed': confirmed, 'status': status, 'reason': reason,
            'suggestion_reading': suggestion, 'rejected_quiet': quiet,
            'observation_changed': bool(confirmed and confirmed['source']['token'] != source['token']),
            'pending': bool(not quiet and suggestion is not None and (not confirmed or confirmed['reading'] != suggestion or confirmed['source']['token'] != source['token']))}


def evaluate(state, catalogue, now=None):
    now = datetime.now(timezone.utc) if now is None else now
    if state['config'] is None:
        return {'inputs': [], 'lanes': {lane: {'reading': None, 'status': 'unconfigured', 'reason': 'Configure source inputs and rules first', 'baseline': None, 'balance': None, 'data_day': None, 'cycle_context': None, 'contributions': []} for lane in LANES}}
    by_id = {s['id']: s for s in catalogue}
    inputs = []
    for item in state['config']['inputs']:
        if item['source_id'] not in by_id:
            raise store.HistoryError('A configured source definition no longer exists')
        inputs.append(_input(item, state, by_id, now))
    lanes = {}
    for lane in LANES:
        enabled = [i for i in inputs if i['lane'] == lane and i['contribute']]
        result = dict(reading=None, status='unconfigured', reason='No contributing inputs selected',
                      baseline=None, balance=None, data_day=None, cycle_context=None, contributions=[])
        lanes[lane] = result
        if not enabled:
            continue
        invalid = [i for i in enabled if i['status'] != 'confirmed']
        if invalid:
            result.update(status='stale' if any(i['status'] == 'stale' for i in invalid) else 'insufficient',
                          reason='; '.join(f"{i['source']['label']}: {i['reason']}" for i in invalid))
            continue
        total_weight = sum(i['weight'] for i in enabled)
        baseline = sum(i['confirmed']['reading'] * i['weight'] for i in enabled) / total_weight
        result['baseline'] = baseline
        result['contributions'] = [{'id': i['id'], 'source_id': i['source_id'], 'reading': i['confirmed']['reading'],
                                    'weight': i['weight'], 'weighted_term': i['confirmed']['reading'] * i['weight'] / total_weight,
                                    'confirmed_at_utc': i['confirmed']['confirmed_at_utc'], 'data_day': i['confirmed']['source']['data_day'],
                                    'confirmation_id': i['confirmed']['confirmation_id']} for i in enabled]
        dates = [i['confirmed']['source']['data_day'] for i in enabled]
        balance = baseline
        if lane != 'cycle':
            influence = state['config']['cycle_influence'][lane]
            if influence > 0:
                cycle = lanes['cycle']
                if cycle['reading'] is None:
                    result.update(status='cycle-unavailable', reason='This horizon requires resolved, current Cycle context')
                    continue
                balance = max(-1.0, min(1.0, baseline + cycle['reading'] * influence))
                result['cycle_context'] = {'reading': cycle['reading'], 'influence': influence,
                                           'confirmation_ids': [c['confirmation_id'] for c in cycle['contributions']],
                                           'config_version': state['config_version'], 'data_day': cycle['data_day']}
                dates.append(cycle['data_day'])
        boundary = state['config']['boundaries'][lane]
        reading = 1 if balance >= boundary else -1 if balance <= -boundary else 0
        result.update(balance=balance, data_day=min(dates), boundary=boundary)
        if lane == 'cycle' and reading == 0:
            result.update(status='conflicted', reason='Cycle balance is inside the unresolved band; no Neutral Cycle is invented')
        else:
            result.update(reading=reading, status='confirmed', reason=None)
    return {'inputs': inputs, 'lanes': lanes}


def snapshot():
    events = store.read_events()
    state = _state(events)
    catalogue = direction_sources.build_catalogue()
    prior = {}
    for event in reversed(events):
        for lane, result in event['payload']['snapshot']['lanes'].items():
            if lane not in prior and result['reading'] is not None:
                prior[lane] = {'recorded_at_utc': event['created_utc'],
                               'config_version': event['payload']['state']['config_version'], 'result': result}
        if len(prior) == len(LANES):
            break
    evaluated = evaluate(state, catalogue)
    generated = store.utc_now()
    cat_dates = [s['data_day'] for s in catalogue if s.get('data_day')]
    as_of_day = max(cat_dates) if cat_dates else None
    if state['config'] is None:
        ok_cnt = sum(1 for s in catalogue if s.get('status') == 'ok')
        if ok_cnt == 0:
            agg_status, agg_reason = 'unavailable', 'no-direction-sources'
        elif ok_cnt < len(catalogue):
            agg_status, agg_reason = 'warning', 'partial-direction-sources'
        else:
            agg_status, agg_reason = 'ok', None
    else:
        lane_statuses = [v['status'] for v in evaluated['lanes'].values()]
        if all(st in ('unconfigured', 'insufficient', 'cycle-unavailable') for st in lane_statuses):
            agg_status, agg_reason = 'unavailable', 'direction-lanes-unavailable'
        elif any(st in ('stale', 'insufficient', 'cycle-unavailable', 'conflicted') for st in lane_statuses):
            agg_status, agg_reason = 'warning', 'direction-lane-degraded'
        else:
            agg_status, agg_reason = 'ok', None
    return {'revision': events[-1]['revision'] if events else 'empty', 'history_status': 'ok' if events else 'empty',
            'generated_utc': generated, 'config': state['config'], 'config_version': state['config_version'],
            'catalogue': catalogue, **evaluated,
            'prior_readings': prior,
            'chart_health': chart_health_for_status(
                agg_status,
                source='direction_workbench',
                as_of=as_of_day,
                fetched_at=generated,
                reason=agg_reason,
                dataset_id='direction_workbench',
            ).model_dump()}


def _validate_config(config, catalogue):
    available = {s['id']: s for s in catalogue}
    for item in config['inputs']:
        source = available.get(item['source_id'])
        if source is None or item['lane'] not in source['lanes']:
            raise ValueError('Source is not available for the selected temporal lane')


def mutate(kind, request, input_id=None):
    # Source evidence is immutable in the appended decision. Do expensive cache
    # reads before the short history transaction, then compare both owner-state
    # revision and observed source token before accepting anything.
    catalogue = direction_sources.build_catalogue()
    with store.transaction(request.expected_revision) as (db, events):
        state = _state(events)
        detail = {}
        if kind == 'configure':
            config = request.config.model_dump()
            _validate_config(config, catalogue)
            if state['config'] == config:
                return {'revision': events[-1]['revision'] if events else 'empty', 'appended': False}
            previous = {i['id']: i for i in (state['config'] or {}).get('inputs', [])}
            ids = {i['id'] for i in config['inputs'] if i['id'] in previous and _binding(i) == _binding(previous[i['id']])}
            state['confirmed'] = {key: value for key, value in state['confirmed'].items() if key in ids}
            state['rejected'] = {key: value for key, value in state['rejected'].items() if key in ids}
            state['config'], state['config_version'] = config, store.digest(config)
        elif kind == 'refresh':
            pass  # Record the actual pending/source snapshot; never accept it.
        else:
            if state['config'] is None:
                raise ValueError('Configure the direction model before deciding')
            item = next((i for i in state['config']['inputs'] if i['id'] == input_id), None)
            if item is None:
                raise ValueError('Unknown direction input')
            source = next((s for s in catalogue if s['id'] == item['source_id']), None)
            if source is None or source['token'] != request.source_token:
                raise store.RevisionConflict('The source observation changed. Reload before deciding.')
            detail = {'input_id': input_id, 'source': source}
            if kind == 'revoke':
                state['confirmed'].pop(input_id, None)
                state['rejected'].pop(input_id, None)
            else:
                if source['status'] != 'ok':
                    raise ValueError('A stale or unavailable observation cannot be confirmed or rejected')
                if kind == 'confirm':
                    state['confirmed'][input_id] = {'reading': request.reading, 'source': source, 'binding': _binding(item),
                                                   'confirmed_at_utc': store.utc_now(),
                                                   'confirmation_id': store.digest([events[-1]['revision'] if events else 'empty', input_id, request.reading, source['token']])}
                    state['rejected'].pop(input_id, None)
                elif kind == 'reject':
                    reading = _suggest(item, source)
                    if reading is None:
                        raise ValueError('No current suggestion to reject')
                    state['rejected'][input_id] = {'source_token': source['token'], 'reading': reading}
                detail['reading'] = request.reading if kind == 'confirm' else _suggest(item, source)
        computed = evaluate(state, catalogue)
        revision = store.append(db, events, kind, {'state': state, 'detail': detail, 'snapshot': computed})
        return {'revision': revision, 'appended': True}


def history(before=None, limit=20):
    events = store.read_events()
    if before is not None:
        events = [event for event in events if event['seq'] < before]
    page = events[-limit:][::-1]
    return {'entries': [{'sequence': e['seq'], 'recorded_at_utc': e['created_utc'], 'event': e['kind'],
                         'revision': e['revision'], 'config': e['payload']['state']['config'],
                         'config_version': e['payload']['state']['config_version'],
                         'detail': e['payload']['detail'], 'snapshot': e['payload']['snapshot']} for e in page],
            'next_before': page[-1]['seq'] if len(events) > limit else None}
