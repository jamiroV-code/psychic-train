"""Individually bound, version-consistent Bitview day1 metrics."""
from datetime import date, datetime, timedelta, timezone
import time

from api.data.htf_transport import SourceError, iso_day, number, request_json, utc_stamp
from api.models.htf import HtfSeries

BASE = 'https://bitview.space'
EPOCH = date(2009, 1, 1)
METRICS = {
    'mvrv': 'Multiple', 'puell_multiple': 'Multiple',
    'supply_in_loss_share': 'Percent', 'lth_supply_in_loss_share': 'Percent',
    'reserve_risk': 'Float', 'realized_loss_cumulative': 'Dollars',
    'realized_cap': 'Dollars', 'subsidy_cumulative': 'Bitcoin',
    'fees_cumulative': 'Bitcoin', 'difficulty': 'Difficulty',
}


def parse(identifier, payload, *, observed_at, start, end):
    if identifier not in METRICS and identifier != 'first_height':
        raise SourceError('Unapproved Bitview metric')
    if not isinstance(payload, dict) or payload.get('index') != 'day1':
        raise SourceError('Bitview response is not a day1 series')
    a, b, version = (payload.get(k) for k in ('start', 'end', 'version'))
    if any(type(v) is not int or v < 0 for v in (a, b, version)) or b < a:
        raise SourceError('Invalid Bitview positional range/version')
    values = payload.get('data')
    if not isinstance(values, list) or b - a != len(values):
        raise SourceError('Bitview positional range does not match its data')
    if identifier in METRICS and payload.get('type') != METRICS[identifier]:
        raise SourceError('Bitview metric unit/type changed')
    lo, hi = (date.fromisoformat(iso_day(v)) - EPOCH for v in (start, end))
    if a < lo.days or b > hi.days:
        raise SourceError('Bitview data escaped its requested exclusive-end interval')
    result = HtfSeries('Bitview', str(version), payload.get('type', 'height'), metadata={
        'metric': identifier, 'index': 'day1', 'epoch': '2009-01-01',
        'cohort': 'LTH >=150 days' if identifier == 'lth_supply_in_loss_share' else 'provider-native',
        'valuation': 'creation-block chain-estimated/oracle price; qualified pre-2015 legacy seed',
        'puell': 'rolling block-window subsidy value, excluding fees',
        'license': 'CC BY 4.0 insofar as provider holds rights; legacy third-party rights unproven',
        'url': 'https://bitview.space/', 'license_url': 'https://creativecommons.org/licenses/by/4.0/'})
    for i, raw in enumerate(values):
        day = (EPOCH + timedelta(days=a+i)).isoformat()
        try:
            value = None if raw is None else number(raw, nonnegative=True)
            if value is not None and identifier in ('mvrv', 'puell_multiple', 'reserve_risk', 'realized_cap', 'difficulty') and value <= 0:
                raise SourceError('Bitview positive metric is nonpositive')
            if value is not None and identifier.endswith('loss_share') and value > 100:
                raise SourceError('Bitview percent exceeds 100')
            if identifier == 'first_height' and value is not None and value != int(value):
                raise SourceError('Bitview block boundary is not an integer')
        except SourceError as exc:
            value = None
            result.issues[day] = str(exc)
        result.values[day] = value
        result.first_seen[day] = utc_stamp(observed_at)
    return result


def finalized_days(boundaries, sync, *, before):
    if not isinstance(sync, dict) or any(type(sync.get(k)) is not int or sync[k] < 0 for k in ('computed_height', 'tip_height', 'indexed_height')):
        raise SourceError('Bitview synchronization proof is malformed')
    if sync['computed_height'] > sync['indexed_height'] or sync['indexed_height'] > sync['tip_height']:
        raise SourceError('Bitview synchronization heights are inconsistent')
    valid, invalid = [], {}
    for day, height in sorted(boundaries.values.items()):
        if day >= before:
            continue
        nxt = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        following = boundaries.values.get(nxt)
        if height is None or following is None or following <= height:
            invalid[day] = 'Bitview day boundaries are absent or do not advance'
        elif following - 1 > sync['computed_height'] or sync['tip_height'] - (following - 1) < 6:
            invalid[day] = 'Final block is uncomputed or lacks six-block depth'
        else:
            valid.append(day)
    return valid, invalid


def fetch(client, start, end, *, now=None, pause=time.sleep):
    """End is exclusive. Metadata/finality and metric versions are checked anew."""
    fixed_now = now
    now = now or datetime.now(timezone.utc)
    iso_day(start); iso_day(end)
    raw, series = [], {}
    def get(path, params=None):
        pause(1)
        payload, receipt = request_json(client, BASE + path, params=params, provider='Bitview', now=fixed_now)
        raw.append(receipt)
        return payload
    span = (date.fromisoformat(end) - date.fromisoformat(start)).days
    if not 0 < span <= 10000:
        raise SourceError('Bitview explicit range must be between 1 and 10000 days')
    for identifier in METRICS:
        payload = get('/api/series/' + identifier + '/day1', {'start': start, 'end': end, 'limit': span})
        series[identifier] = parse(identifier, payload, observed_at=datetime.fromisoformat(raw[-1]['retrieved_at'].replace('Z', '+00:00')), start=start, end=end)
    last = (date.fromisoformat(end) - timedelta(days=1)).isoformat()
    for identifier, original in series.items():
        probe = get('/api/series/' + identifier + '/day1', {'start': last, 'end': end, 'limit': 1})
        if not isinstance(probe, dict) or str(probe.get('version')) != original.version:
            raise SourceError('Bitview computation changed during collection; preserve the old generation')
    boundary_end = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
    boundaries = parse('first_height', get('/api/series/first_height/day1', {
        'start': start, 'end': boundary_end, 'limit': span+1}), observed_at=datetime.fromisoformat(raw[-1]['retrieved_at'].replace('Z', '+00:00')), start=start, end=boundary_end)
    sync = get('/api/server/sync')
    valid, invalid = finalized_days(boundaries, sync, before=min(end, now.date().isoformat()))
    for item in series.values():
        for day, reason in invalid.items():
            if day in item.values:
                item.issues[day] = reason
    halvings = {}
    for height in range(210000, sync['computed_height'] + 1, 210000):
        payload = get('/api/series/timestamp/height', {'start': height, 'end': height+1, 'limit': 1})
        if payload.get('index') != 'height' or payload.get('start') != height or payload.get('end') != height+1 or len(payload.get('data', [])) != 1:
            raise SourceError('Halving timestamp is not bound to its actual block')
        stamp = number(payload['data'][0], positive=True)
        halvings[str(height)] = datetime.fromtimestamp(stamp, timezone.utc).isoformat().replace('+00:00', 'Z')
    return series, max(valid) if valid else None, halvings, raw, {'sync': sync, 'boundaries_version': boundaries.version}
