"""Bounded HTTP and strict scalar/date decoding for the private HTF collector."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import math

import httpx


class SourceError(ValueError):
    pass


def utc_stamp(value=None):
    value = datetime.now(timezone.utc) if value is None else value
    if value.tzinfo is None:
        raise SourceError('An explicit UTC-aware collection time is required')
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def iso_day(value):
    if not isinstance(value, str) or len(value) != 10:
        raise SourceError('Invalid ISO source day')
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise SourceError('Invalid ISO source day') from exc
    if parsed.isoformat() != value:
        raise SourceError('Noncanonical source day')
    return value


def number(value, *, positive=False, nonnegative=False):
    if isinstance(value, bool) or value is None or not isinstance(value, (str, int, float)):
        raise SourceError('Expected a finite numeric source value')
    try:
        result = float(Decimal(str(value)))
    except (InvalidOperation, ValueError, OverflowError) as exc:
        raise SourceError('Invalid numeric source value') from exc
    if not math.isfinite(result) or (positive and result <= 0) or (nonnegative and result < 0):
        raise SourceError('Source value outside its valid numeric domain')
    return result


def request(client, url, *, params=None, provider, now=None):
    """No retries or redirects. Keep a bounded exact payload for private audit."""
    try:
        with client.stream('GET', url, params=params) as response:
            if response.status_code == 429:
                raise SourceError(provider + ' throttled; stop collection without retry')
            if response.status_code != 200:
                raise SourceError(provider + ' HTTP ' + str(response.status_code))
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body) + len(chunk) > 8 * 1024 * 1024:
                    raise SourceError(provider + ' response exceeds the bounded payload limit')
                body.extend(chunk)
            raw = dict(provider=provider, url=str(response.request.url), retrieved_at=utc_stamp(now),
                       headers={k: v for k, v in response.headers.items() if k.lower() in
                                {'content-type', 'etag', 'last-modified', 'ratelimit-limit',
                                 'ratelimit-remaining', 'x-ratelimit-limit', 'x-ratelimit-remaining'}},
                       body=bytes(body))
            return bytes(body), raw
    except httpx.HTTPError as exc:
        raise SourceError(provider + ' request failed; previous generation retained') from exc


def request_json(client, url, **kwargs):
    body, raw = request(client, url, **kwargs)
    try:
        value = json.loads(body, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
    except (ValueError, UnicodeError) as exc:
        raise SourceError('Invalid provider JSON') from exc
    return value, raw
