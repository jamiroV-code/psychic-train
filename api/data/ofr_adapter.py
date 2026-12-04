"""Official published OFR FSI aggregate; extra holiday dates are retained."""
import csv
from io import StringIO
from datetime import datetime, timezone

from api.data.htf_transport import SourceError, iso_day, number, request, utc_stamp
from api.models.htf import HtfSeries

URL = 'https://www.financialresearch.gov/financial-stress-index/data/fsi.csv'


def parse(body, *, observed_at):
    text = body.decode('utf-8-sig') if isinstance(body, bytes) else body
    reader = csv.DictReader(StringIO(text))
    if not reader.fieldnames or 'Date' not in reader.fieldnames or 'OFR FSI' not in reader.fieldnames:
        raise SourceError('OFR aggregate CSV header changed')
    result = HtfSeries('Office of Financial Research', 'OFR-FSI-aggregate-v1', 'index', metadata={
        'metric': 'OFR FSI', 'origin': '2000-01-03', 'release': 'documented two business day lag; revisable',
        'url': 'https://www.financialresearch.gov/financial-stress-index/',
        'license': 'Published federal aggregate; third-party underlying inputs not redistributed'})
    for row in reader:
        day = iso_day(row['Date'])
        if day in result.values:
            raise SourceError('Duplicate OFR observation')
        try:
            value = number(row['OFR FSI'])
        except SourceError as exc:
            value = None
            result.issues[day] = str(exc)
        result.values[day] = value
        result.first_seen[day] = utc_stamp(observed_at)
    if not result.values:
        raise SourceError('OFR CSV is empty')
    return result


def fetch(client, *, now=None):
    body, raw = request(client, URL, provider='OFR', now=now)
    return parse(body, observed_at=datetime.fromisoformat(raw['retrieved_at'].replace('Z', '+00:00'))), raw
