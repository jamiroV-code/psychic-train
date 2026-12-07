"""Private append-only SQLite events. Reads never create or repair a store.

SQLite transactions serialize decisions across processes. Hash links detect
accidental edits; they are not authentication against an administrator.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat

from api.data import cache


class HistoryError(RuntimeError):
    pass


class RevisionConflict(ValueError):
    pass


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def digest(value) -> str:
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def database_path() -> Path:
    if os.environ.get('SCREENER_DATA_ROOT') or not cache._same_path(cache.CACHE_ROOT, cache.DEFAULT_CACHE_ROOT):
        base = cache.data_root() / 'direction'
    else:
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / '.local' / 'share')) / 'my_site' / 'direction'
    path = Path(os.environ.get('SCREENER_DIRECTION_DB_PATH', base / 'history.sqlite3')).absolute()
    # Configuration is trusted, but cannot accidentally place private readings
    # in either served source checkout or the shared market-data cache.
    protected = (Path(__file__).resolve().parents[2], Path(os.path.abspath(cache.cache_root())))
    for root in protected:
        if path.is_relative_to(root):
            raise HistoryError('Private direction history must be outside source and market cache')
    for node in (path, *path.parents):
        try:
            info = node.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise HistoryError('Direction history path crosses a link or junction')
        if node == path and (not stat.S_ISREG(info.st_mode) or info.st_nlink > 1):
            raise HistoryError('Direction history must be a private regular file')
    return path


def _schema(db, create=False):
    version = db.execute('PRAGMA user_version').fetchone()[0]
    tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchone()
    if version == 0 and not tables and create:
        db.execute('CREATE TABLE events (seq INTEGER PRIMARY KEY, created_utc TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL, previous TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)')
        db.execute("CREATE TRIGGER immutable_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'append-only history'); END")
        db.execute("CREATE TRIGGER immutable_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'append-only history'); END")
        db.execute('PRAGMA user_version = 1')
        return True
    elif version != 1:
        raise HistoryError('Unknown direction history schema; preserve the original file')


def _events(db):
    # Schema validation precedes this read; an empty/truncated file is not a
    # cold start. Only an absent store or a valid empty event table is empty.
    result = []
    previous = 'empty'
    for sequence, created, kind, raw, stored_previous, stored_hash in db.execute('SELECT seq, created_utc, kind, payload, previous, digest FROM events ORDER BY seq'):
        try:
            if len(raw) > 1_000_000 or len(result) >= 100_000:
                raise ValueError('History exceeds supported inspection size')
            payload = json.loads(raw)
            record = dict(seq=sequence, created_utc=created, kind=kind, payload=payload, previous=stored_previous)
            if sequence != len(result) + 1 or stored_previous != previous or digest(record) != stored_hash:
                raise ValueError('Direction history integrity check failed')
            if kind not in {'configure', 'confirm', 'reject', 'revoke', 'refresh'} or not isinstance(payload, dict):
                raise ValueError('Invalid direction history record')
            datetime.fromisoformat(created.replace('Z', '+00:00'))
            record['revision'] = stored_hash
            result.append(record)
            previous = stored_hash
        except (ValueError, TypeError, KeyError) as exc:
            raise HistoryError('Direction history unreadable; preserve it for manual recovery') from exc
    return result


def read_events() -> list[dict]:
    path = database_path()
    if not path.exists():
        return []
    try:
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2)) as db:
            db.execute('PRAGMA query_only = ON')
            _schema(db)
            return _events(db)
    except (sqlite3.Error, OSError) as exc:
        raise HistoryError('Direction history cannot be read; no decisions are allowed') from exc


@contextmanager
def transaction(expected_revision: str):
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    database_path()
    newly_created = not path.exists()
    db = None
    try:
        db = sqlite3.connect(path, timeout=2, isolation_level=None)
        db.execute('PRAGMA synchronous = FULL')
        db.execute('BEGIN IMMEDIATE')
        if _schema(db, create=newly_created):
            # Preserve a valid empty schema even if the first decision fails.
            # Never reinterpret an existing truncated file as a new history.
            db.execute('COMMIT')
            db.execute('BEGIN IMMEDIATE')
        events = _events(db)
        current = events[-1]['revision'] if events else 'empty'
        if expected_revision != current:
            raise RevisionConflict('The model changed in another view. Reload before deciding.')
        yield db, events
        db.execute('COMMIT')
    except sqlite3.Error as exc:
        raise HistoryError('Direction history operation failed; preserve the store and reload') from exc
    finally:
        if db is not None:
            if db.in_transaction:
                db.rollback()
            db.close()


def append(db, events: list[dict], kind: str, payload: dict) -> str:
    record = dict(seq=len(events) + 1, created_utc=utc_now(), kind=kind,
                  payload=payload, previous=events[-1]['revision'] if events else 'empty')
    revision = digest(record)
    encoded = canonical(payload)
    if len(encoded) > 1_000_000:
        raise ValueError('Direction event too large')
    db.execute('INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)',
               (record['seq'], record['created_utc'], kind, encoded, record['previous'], revision))
    return revision
