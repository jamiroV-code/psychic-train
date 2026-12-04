"""Private content-addressed generations; a single atomic pointer commits a run."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat

from api.data import cache
from api.data.direction_store import canonical, digest
from api.data.htf_transport import iso_day
from api.models.htf import HtfDataset, HtfSeries


class StoreError(ValueError):
    pass


_UNSET = object()
_HASH = re.compile(r'^[0-9a-f]{64}$')


def private_root(root=None):
    if os.environ.get('SCREENER_DATA_ROOT') or not cache._same_path(cache.CACHE_ROOT, cache.DEFAULT_CACHE_ROOT):
        base = cache.data_root() / 'htf'
    else:
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / '.local' / 'share')) / 'my_site' / 'htf'
    original = Path(root if root is not None else os.environ.get('SCREENER_HTF_ROOT', base)).absolute()
    path = Path(os.path.abspath(original))
    protected = [Path(__file__).resolve().parents[2], Path(os.path.abspath(cache.cache_root()))]
    if any(path.is_relative_to(p) or p.is_relative_to(path) for p in protected):
        raise StoreError('Private HTF storage must be outside source and market-cache roots')
    # Inspect the original traversal too: normalizing link/../ must not erase
    # evidence that the configured path crossed a symlink or junction.
    for node in (original, *original.parents, path, *path.parents):
        try:
            info = node.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise StoreError('Private HTF path crosses a link or junction')
        if not stat.S_ISDIR(info.st_mode):
            raise StoreError('Private HTF root must be a regular directory')
    return path


def _file(root, relative):
    path = root / relative
    for node in (path, *path.parents):
        if node == root:
            break
        try:
            info = node.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400 or (
                node == path and (not stat.S_ISREG(info.st_mode) or info.st_nlink > 1)):
            raise StoreError('HTF artifact is linked or not a regular private file')
    return path


def _json(path):
    try:
        if path.stat().st_size > 64 * 1024 * 1024:
            raise StoreError('HTF artifact exceeds its size bound')
        return json.loads(path.read_bytes(), parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
    except (OSError, ValueError, UnicodeError) as exc:
        raise StoreError('HTF artifact is unreadable; preserve the original store') from exc


def read_generation(root=None):
    root = private_root(root)
    pointer = _file(root, 'current.json')
    if not pointer.exists():
        return None
    result = _json(pointer)
    if not isinstance(result, dict) or result.get('schema') != 1 or any(not _HASH.fullmatch(str(result.get(k, ''))) for k in ('generation', 'dataset', 'evidence', 'history')):
        raise StoreError('Unknown or damaged HTF generation pointer')
    manifest = {k: v for k, v in result.items() if k != 'generation'}
    if digest(manifest) != result['generation']:
        raise StoreError('HTF generation pointer digest mismatch')
    return result


def _artifact(root, key, generation=None):
    root = private_root(root)
    generation = read_generation(root) if generation is None else generation
    if generation is None:
        return None
    if not isinstance(generation, dict) or not _HASH.fullmatch(str(generation.get(key, ''))):
        raise StoreError('Invalid immutable HTF artifact reference')
    path = _file(root, 'objects/' + generation[key] + '.json')
    value = _json(path)
    if digest(value) != generation[key]:
        raise StoreError('HTF immutable artifact digest mismatch')
    return value


def _evidence(value):
    if not isinstance(value, dict) or value.get('status') not in ('ok', 'stale', 'unavailable'):
        raise StoreError('Malformed HTF evidence status')
    score = value.get('score')
    if score is not None and (type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 100):
        raise StoreError('Malformed HTF evidence score')
    if (value['status'] == 'ok' and score is None) or (value['status'] == 'unavailable' and score is not None):
        raise StoreError('HTF score and availability disagree')
    if not isinstance(value.get('components'), list) or any(not _HASH.fullmatch(str(value.get(k, ''))) for k in ('method_hash', 'semantic_digest')):
        raise StoreError('Malformed HTF evidence structure')
    if value.get('data_day') is not None:
        iso_day(value['data_day'])
    return value


def read_evidence(root=None):
    result = _artifact(root, 'evidence')
    return None if result is None else _evidence(result)


def read_history(root=None):
    result = _artifact(root, 'history')
    if result is None:
        return []
    if not isinstance(result, list) or len(result) > 10000:
        raise StoreError('Malformed HTF history')
    days = [iso_day(r['data_day']) for r in result]
    if days != sorted(set(days)):
        raise StoreError('Ambiguous HTF history dates')
    for row in result:
        score = row.get('score')
        if row.get('status') not in ('ok', 'stale', 'unavailable') or (score is not None and (type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 100)):
            raise StoreError('Invalid HTF historical score')
    return result


def _comparison(value):
    if value is None:
        return None
    if (not isinstance(value, dict) or value.get('schema') != 1 or value.get('profile') != 'core-13'
            or value.get('availability_basis') != 'modeled_lag'
            or not _HASH.fullmatch(str(value.get('method_hash', '')))):
        raise StoreError('Malformed HTF comparison definition')
    if value.get('expected_weight') != 7.71 or not isinstance(value.get('label'), str):
        raise StoreError('Malformed HTF comparison membership')
    for key, count in (('included_factors', 13), ('excluded_factors', 3)):
        factors = value.get(key)
        if (not isinstance(factors, list) or len(factors) != count
                or any(not isinstance(factor, dict) or not isinstance(factor.get('id'), str)
                       or not isinstance(factor.get('label'), str)
                       or type(factor.get('weight')) not in (int, float)
                       or not math.isfinite(factor['weight']) or factor['weight'] <= 0 for factor in factors)):
            raise StoreError('Malformed HTF comparison factors')
    price_source = value.get('price_source')
    if (not isinstance(price_source, dict) or price_source.get('unit') != 'USD'
            or not isinstance(price_source.get('provider'), str)
            or not isinstance(price_source.get('description'), str)):
        raise StoreError('Malformed HTF comparison price provenance')
    rows = value.get('rows')
    if not isinstance(rows, list) or len(rows) > 10000:
        raise StoreError('Malformed HTF comparison history')
    days = []
    for row in rows:
        if not isinstance(row, dict):
            raise StoreError('Malformed HTF comparison point')
        days.append(iso_day(row.get('data_day')))
        score, price = row.get('score'), row.get('btc_price_usd')
        if (row.get('status') not in ('ok', 'unavailable')
                or (score is not None and (type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 100))
                or (row['status'] == 'ok') != (score is not None)
                or (price is not None and (type(price) not in (int, float) or not math.isfinite(price) or price <= 0))):
            raise StoreError('Invalid HTF comparison score or price')
        if any(not isinstance(row.get(key), list) or any(not isinstance(item, str) for item in row[key])
               for key in ('missing_factors', 'primary_missing_factors')):
            raise StoreError('Malformed HTF comparison missing-factor diagnostics')
    if days != sorted(set(days)):
        raise StoreError('Ambiguous HTF comparison dates')
    return value


def load_dataset(root=None, *, generation=None):
    raw = _artifact(root, 'dataset', generation)
    if raw is None:
        return None
    try:
        if not isinstance(raw, dict):
            raise ValueError('dataset')
        raw['series'] = {k: HtfSeries(**v) for k, v in raw['series'].items()}
        dataset = HtfDataset(**raw)
        if dataset.finalized_through is not None:
            iso_day(dataset.finalized_through)
        for series in dataset.series.values():
            for day, value in series.values.items():
                iso_day(day)
                if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
                    raise ValueError('numeric value')
            for timestamp in series.first_seen.values():
                if datetime.fromisoformat(timestamp.replace('Z', '+00:00')).tzinfo is None:
                    raise ValueError('first-seen time')
        return dataset
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise StoreError('Malformed private HTF dataset') from exc


def merge_series(old, incoming):
    """Same-version tail reconciliation. Missing returned positions stay absent."""
    if old is None:
        return incoming
    if (old.provider, old.version, old.unit, old.metadata) != (incoming.provider, incoming.version, incoming.unit, incoming.metadata):
        raise StoreError('Provider method changed; explicit full backfill/reconciliation is required')
    result = HtfSeries(old.provider, old.version, old.unit, dict(old.values), dict(old.first_seen), dict(old.issues), dict(old.metadata))
    for day, value in incoming.values.items():
        same = day in old.values and old.values[day] == value and old.issues.get(day) == incoming.issues.get(day)
        result.values[day] = value
        if not same:
            result.first_seen[day] = incoming.first_seen[day]
        if day in incoming.issues:
            result.issues[day] = incoming.issues[day]
        else:
            result.issues.pop(day, None)
    return result


def record_first_seen_audit(store, dataset: HtfDataset, *, observed_at_utc: datetime | str | None = None) -> dict[str, int]:
    """Record or update `first_seen_audit` rows for every series in `dataset`."""
    from api.data import staging_quarantine
    from api.data.supervisor_store import iso_z

    totals = {"inserted": 0, "revised": 0, "unchanged": 0}
    default_ts = iso_z(observed_at_utc) if observed_at_utc is not None else dataset.audit.get("collected_at") or iso_z()
    for key, series in sorted(dataset.series.items()):
        ds_id = f"htf_{re.sub(r'[^a-z0-9_]+', '_', key.lower()).strip('_')}"
        if not ds_id:
            continue
        by_ts: dict[str, dict[str, object]] = {}
        for day, val in series.values.items():
            seen_ts = series.first_seen.get(day) or default_ts
            by_ts.setdefault(seen_ts, {})[day] = val
        for seen_ts, obs in sorted(by_ts.items()):
            counts = staging_quarantine.record_first_seen_revisions(store, ds_id, obs, seen_ts)
            totals["inserted"] += counts["inserted"]
            totals["revised"] += counts["revised"]
            totals["unchanged"] += counts["unchanged"]
    return totals


def publish_generation(dataset, evidence, history, raw_snapshots=(), root=None, *, comparison=None, expected_generation=_UNSET, audit_store=None):
    root = private_root(root)
    _evidence(evidence)
    compact = [{k: row[k] for k in ('data_day', 'score', 'status', 'reason', 'profile', 'expected_weight', 'available_weight', 'availability_basis')} for row in history]
    _comparison(comparison)
    if comparison is not None and [r['data_day'] for r in comparison['rows']] != [r['data_day'] for r in compact]:
        raise StoreError('Primary and comparison histories must cover the same dated generation')
    parts = {'dataset': asdict(dataset), 'evidence': evidence, 'history': compact, 'comparison': comparison}
    encoded = {k: canonical(v).encode('utf-8') for k, v in parts.items()}
    if any(len(value) > 64 * 1024 * 1024 for value in encoded.values()):
        raise StoreError('HTF artifact exceeds its bounded storage size')
    root.mkdir(parents=True, exist_ok=True)
    for folder in ('objects', 'generations'):
        _file(root, folder + '/artifact.json').parent.mkdir(parents=True, exist_ok=True)
    lock = _file(root, 'writer.sqlite3')
    db = sqlite3.connect(lock, timeout=3, isolation_level=None)
    try:
        db.execute('BEGIN IMMEDIATE')
        current = read_generation(root)
        actual = current['generation'] if current else None
        if expected_generation is not _UNSET and actual != expected_generation:
            raise StoreError('HTF generation changed concurrently; preserve both runs and reload')
        refs = {}
        for key, body in encoded.items():
            identifier = hashlib.sha256(body).hexdigest()
            path = _file(root, 'objects/' + identifier + '.json')
            if not path.exists():
                cache._atomic_write_bytes(body, path)
            elif hashlib.sha256(path.read_bytes()).hexdigest() != identifier:
                raise StoreError('Existing immutable HTF object is corrupt')
            refs[key] = identifier
        raws = []
        for snapshot in raw_snapshots:
            item = dict(snapshot)
            body = item.pop('body')
            if not isinstance(body, bytes) or len(body) > 8 * 1024 * 1024:
                raise StoreError('Invalid raw HTF snapshot')
            identifier = hashlib.sha256(body).hexdigest()
            path = _file(root, 'objects/' + identifier + '.bin')
            if not path.exists():
                cache._atomic_write_bytes(body, path)
            raws.append({**item, 'body_sha256': identifier})
        manifest = {'schema': 1, **refs, 'raw': raws, 'collected_at': dataset.audit.get('collected_at')}
        generation = digest(manifest)
        pointer = {**manifest, 'generation': generation}
        archive = _file(root, 'generations/' + generation + '.json')
        if not archive.exists():
            cache._atomic_write_bytes(canonical(pointer).encode('utf-8'), archive)
        cache._atomic_write_bytes(canonical(pointer).encode('utf-8'), _file(root, 'current.json'))
        if audit_store is not None:
            record_first_seen_audit(audit_store, dataset)
        return generation
    except sqlite3.Error as exc:
        raise StoreError('HTF writer is busy or unavailable; active evidence is preserved') from exc
    finally:
        db.close()
