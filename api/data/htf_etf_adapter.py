"""BGeometrics free reported BTC-flow aggregate, not certified fund totals."""
from datetime import datetime, timezone

from api.data.htf_transport import SourceError, iso_day, number, request_json, utc_stamp
from api.models.htf import HtfSeries

URL = 'https://api.bitcoin-data.com/v1/etf-flow-btc'
QUALIFICATION = 'reported/revisable; fund completeness unverified'


def parse(payload, *, observed_at):
    if not isinstance(payload, list):
        raise SourceError('ETF response must be the reported daily aggregate array')
    result = HtfSeries('BGeometrics', 'etf-flow-btc-reported-v1', 'BTC', metadata={
        'metric': 'etf-flow-btc', 'origin': '2024-01-11', 'qualification': QUALIFICATION,
        'url': 'https://bgeometrics.com/', 'terms_url': 'https://bgeometrics.com/terms/',
        'definition': 'Signed reported net BTC flow; not actual investor cost basis or final all-fund cash flow'})
    for row in payload:
        if not isinstance(row, dict):
            raise SourceError('Malformed ETF row')
        day = iso_day(row.get('d'))
        if day < '2024-01-11' or day in result.values:
            raise SourceError('Duplicate or pre-launch ETF day')
        if row.get('unixTs') is not None:
            ts = number(row['unixTs'])
            if ts != int(ts) or datetime.fromtimestamp(ts, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S') != day + 'T00:00:00':
                raise SourceError('ETF timestamp and ISO day disagree')
        try:
            if any(row.get(k) not in (None, False, '', 0) for k in ('partial', 'error', 'delayed')) or row.get('complete') is False:
                raise SourceError('ETF provider marked partial/error/delayed data')
            if not isinstance(row.get('etfFlow'), str):
                raise SourceError('ETF BTC aggregate must use its documented numeric string field')
            value = number(row['etfFlow'])
        except SourceError as exc:
            value = None
            result.issues[day] = str(exc)
        result.values[day] = value
        result.first_seen[day] = utc_stamp(observed_at)
    return result


def fetch(client, start, end, *, now=None):
    iso_day(start); iso_day(end)
    payload, raw = request_json(client, URL, provider='BGeometrics ETF', now=now, params={
        'startday': max(start, '2024-01-11'), 'endday': end, 'page': 0, 'size': 1000})
    if isinstance(payload, list) and len(payload) >= 1000:
        raise SourceError('ETF bounded history may be truncated; use an explicit smaller range')
    result = parse(payload, observed_at=datetime.fromisoformat(raw['retrieved_at'].replace('Z', '+00:00')))
    if any(not start <= d <= end for d in result.values):
        raise SourceError('ETF response escaped the requested date interval')
    return result, raw
