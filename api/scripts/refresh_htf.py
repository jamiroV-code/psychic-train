"""Explicit private HTF acquisition/recompute. Never called from API reads.

Run from the repository root: uv run --project api python -m api.scripts.refresh_htf --help
No recurring task is created. Full source reconciliation is an explicit action.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import hashlib
import inspect
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from uuid import uuid4

import httpx

from api.analytics.htf_evidence import ORIGIN, score_dataset, score_history
from api.analytics.htf_comparison import build_comparison, comparison_definition
from api.data import bitview_adapter, cache, coinmetrics_adapter, htf_etf_adapter, htf_store, ofr_adapter
from api.data.direction_store import canonical, digest
from api.data.htf_transport import SourceError, iso_day
from api.models.htf import HtfDataset, HtfSeries

HTF_PROVIDER_STEPS: tuple[str, ...] = ("coinmetrics", "bitview", "ofr", "etf")
_PROVIDER_CHECKPOINT_FILE = "provider_checkpoint.json"


def reserve_etf_request(now, path=None, *, store=None):
    """One attempted model query per rolling 24h, shared across storage roots.

    Other consumers can exhaust the upstream shared budget first: 429 stops the
    run without any alternate host/key/retry. A reservation survives failures.
    """
    if path is None:
        active_store = _active_supervisor_store(store)
        if active_store is not None:
            try:
                active_store.migrate_legacy_etf_budget()
            except Exception:
                pass
            res = active_store.reserve_budget("bg-etf", 86400, 1, now_utc=now)
            return bool(res.allowed)

    base = Path(os.environ.get('LOCALAPPDATA', Path.home()/'.local'/'share'))/'my_site'/'htf-budget'
    root = htf_store.private_root(path if path is not None else base)
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(htf_store._file(root, 'budget.sqlite3'), timeout=3, isolation_level=None)
    try:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS attempts(provider TEXT PRIMARY KEY, attempted REAL NOT NULL)')
        old = db.execute("SELECT attempted FROM attempts WHERE provider='bg-etf'").fetchone()
        if old is not None and now.timestamp()-old[0] < 86400:
            db.rollback()
            return False
        db.execute("INSERT OR REPLACE INTO attempts VALUES('bg-etf', ?)", (now.timestamp(),))
        db.commit()
        return True
    finally:
        db.close()


def _changes(old, new):
    if old is None or (old.version, old.metadata) != (new.version, new.metadata):
        return list(new.values)
    return [d for d in set(old.values) | set(new.values)
            if old.values.get(d) != new.values.get(d) or old.issues.get(d) != new.issues.get(d)]


def _check_series_compatibility(old, incoming, *, backfill: bool) -> bool:
    """Validate provider method compatibility and detect compatible version bumps."""
    if old is None or backfill:
        return False
    version_bumped = False
    for key, fresh in incoming.items():
        original = old.series.get(key)
        if original is None:
            continue
        if (original.provider, original.unit, original.metadata) != (fresh.provider, fresh.unit, fresh.metadata):
            raise htf_store.StoreError('Provider method changed; explicit full backfill/reconciliation is required')
        if original.version != fresh.version:
            version_bumped = True
    return version_bumped


def _active_supervisor_store(store=None):
    if store is not None:
        return store
    if os.environ.get('SCREENER_DATA_ROOT') or not cache._same_path(cache.CACHE_ROOT, cache.DEFAULT_CACHE_ROOT):
        from api.data.supervisor_store import SupervisorStore
        return SupervisorStore()
    return None


def _persist_receipt(root: Path, receipt: dict) -> dict:
    item = dict(receipt)
    body = item.pop('body', b'')
    if not isinstance(body, bytes):
        body = bytes(body)
    identifier = hashlib.sha256(body).hexdigest()
    obj_path = htf_store._file(root, 'objects/' + identifier + '.bin')
    obj_path.parent.mkdir(parents=True, exist_ok=True)
    if not obj_path.exists():
        cache._atomic_write_bytes(body, obj_path)
    return {**item, 'body_sha256': identifier}


def _restore_receipt(root: Path, item: dict) -> dict:
    restored = dict(item)
    identifier = restored.pop('body_sha256')
    if not htf_store._HASH.fullmatch(str(identifier)):
        raise htf_store.StoreError('Invalid HTF provider checkpoint payload reference')
    obj_path = htf_store._file(root, 'objects/' + identifier + '.bin')
    body = obj_path.read_bytes()
    if hashlib.sha256(body).hexdigest() != identifier:
        raise htf_store.StoreError('HTF provider checkpoint payload digest mismatch')
    return {**restored, 'body': body}


def _save_provider_state(
    root: Path,
    *,
    run_id: str,
    base_generation: str | None,
    begin: str,
    end: str,
    backfill: bool,
    full_rebuild: bool,
    completed_steps: list[str],
    incoming: dict[str, HtfSeries],
    raw: list[dict],
    finalized: str | None,
    halvings: dict,
    proof: dict | None,
    store=None,
    status: str = 'in_progress',
) -> None:
    root.mkdir(parents=True, exist_ok=True)
    raw_refs = [_persist_receipt(root, r) for r in raw]
    doc = {
        'schema': 1,
        'run_id': run_id,
        'base_generation': base_generation,
        'begin': begin,
        'end': end,
        'backfill': bool(backfill),
        'full_rebuild': bool(full_rebuild),
        'completed_steps': list(completed_steps),
        'incoming': {k: asdict(v) for k, v in incoming.items()},
        'raw': raw_refs,
        'finalized': finalized,
        'halvings': halvings,
        'proof': proof,
    }
    doc['digest'] = digest({k: v for k, v in doc.items() if k != 'digest'})
    cache._atomic_write_bytes(canonical(doc).encode('utf-8'), htf_store._file(root, _PROVIDER_CHECKPOINT_FILE))
    active_store = _active_supervisor_store(store)
    if active_store is not None:
        active_store.save_checkpoint(
            job_id='htf_evidence',
            dataset_id='htf_evidence',
            run_id=run_id,
            step_index=len(completed_steps),
            total_steps=len(HTF_PROVIDER_STEPS),
            cursor={
                'completed_steps': list(completed_steps),
                'begin': begin,
                'end': end,
                'backfill': bool(backfill),
                'base_generation': base_generation,
            },
            status=status,
        )


def _load_provider_state(root: Path, base_generation: str | None) -> dict | None:
    path = htf_store._file(root, _PROVIDER_CHECKPOINT_FILE)
    if not path.exists():
        return None
    doc = htf_store._json(path)
    if not isinstance(doc, dict) or doc.get('schema') != 1:
        return None
    if doc.get('digest') != digest({k: v for k, v in doc.items() if k != 'digest'}):
        return None
    if doc.get('base_generation') != base_generation:
        return None
    incoming = {k: HtfSeries(**v) for k, v in (doc.get('incoming') or {}).items()}
    raw = [_restore_receipt(root, r) for r in (doc.get('raw') or [])]
    return {
        'run_id': doc['run_id'],
        'begin': doc['begin'],
        'end': doc['end'],
        'backfill': bool(doc['backfill']),
        'full_rebuild': bool(doc['full_rebuild']),
        'completed_steps': list(doc.get('completed_steps') or []),
        'incoming': incoming,
        'raw': raw,
        'finalized': doc.get('finalized'),
        'halvings': doc.get('halvings') or {},
        'proof': doc.get('proof'),
    }


def _clear_provider_state(root: Path) -> None:
    path = htf_store._file(root, _PROVIDER_CHECKPOINT_FILE)
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def _fetch_primary_step(
    step: str,
    client,
    begin: str,
    end: str,
    incoming: dict,
    raw: list,
    finalized,
    halvings,
    proof,
):
    if step == 'coinmetrics':
        incoming['price'], receipt = coinmetrics_adapter.fetch(client, begin, end)
        raw.append(receipt)
        time.sleep(1)  # Coin Metrics: never faster than one query/second.
    elif step == 'bitview':
        boundary_end = (datetime.fromisoformat(end).date() + timedelta(days=1)).isoformat()
        bv, finalized, halvings, receipts, proof = bitview_adapter.fetch(client, begin, boundary_end)
        incoming.update(bv)
        raw.extend(receipts)
    elif step == 'ofr':
        incoming['ofr'], receipt = ofr_adapter.fetch(client)
        raw.append(receipt)
    return finalized, halvings, proof


def _fetch_primary(client, begin, end):
    incoming, raw = {}, []
    finalized, halvings, proof = None, {}, None
    for step in ('coinmetrics', 'bitview', 'ofr'):
        finalized, halvings, proof = _fetch_primary_step(
            step, client, begin, end, incoming, raw, finalized, halvings, proof,
        )
    return incoming, raw, finalized, halvings, proof


def refresh(
    root=None,
    *,
    backfill=False,
    start=None,
    offline=False,
    resume=False,
    resume_providers=False,
    client=None,
    store=None,
):
    root = htf_store.private_root(root)
    pointer = htf_store.read_generation(root)
    base_gen = pointer['generation'] if pointer else None
    old = htf_store.load_dataset(root)
    previous = htf_store.read_history(root)
    prior_comparison = htf_store._comparison(htf_store._artifact(root, 'comparison', pointer)) if pointer and 'comparison' in pointer else None
    now = datetime.now(timezone.utc)
    end = (now.date()-timedelta(days=1)).isoformat()
    full_rebuild = old is None or backfill
    active_store = _active_supervisor_store(store)
    run_id = uuid4().hex
    if resume:
        from api.data import htf_checkpoint
        if backfill or offline or start is not None:
            raise SourceError('--resume is an offline checkpoint operation, separate from backfill/start/offline')
        dataset, raw, context = htf_checkpoint.load(root)
        if context['base_generation'] != base_gen:
            raise htf_store.StoreError('Active generation changed after checkpoint; explicit reconciliation required')
        changes, full_rebuild = context['changes'], context['full']
    elif offline:
        if old is None:
            raise SourceError('Offline recompute requires an existing retained dataset')
        dataset, raw, changes = old, [], [end]
    else:
        if start is not None and not backfill:
            raise SourceError('--start requires explicit --backfill')
        resumed_state = _load_provider_state(root, base_gen) if resume_providers else None
        if resumed_state is not None:
            run_id = resumed_state['run_id']
            begin = resumed_state['begin']
            end = resumed_state['end']
            backfill = resumed_state['backfill']
            full_rebuild = resumed_state['full_rebuild']
            completed_steps = list(resumed_state['completed_steps'])
            incoming = dict(resumed_state['incoming'])
            raw = list(resumed_state['raw'])
            finalized = resumed_state['finalized']
            halvings = resumed_state['halvings']
            proof = resumed_state['proof']
        else:
            if old is None or backfill:
                begin = iso_day(start) if start else ORIGIN.date().isoformat()
            else:
                begin = max(ORIGIN.date().isoformat(), (datetime.fromisoformat(old.finalized_through or end).date()-timedelta(days=7)).isoformat())
            if begin > end or (datetime.fromisoformat(end)-datetime.fromisoformat(begin)).days > 9998:
                raise SourceError('Backfill range is reversed or exceeds the bounded query limit')
            completed_steps, incoming, raw, finalized, halvings, proof = [], {}, [], None, {}, None

        owns_client = client is None
        client = client or httpx.Client(timeout=30, follow_redirects=False)
        try:
            try:
                version_bumped = False
                for step in ('coinmetrics', 'bitview', 'ofr'):
                    if step in completed_steps:
                        continue
                    finalized, halvings, proof = _fetch_primary_step(
                        step, client, begin, end, incoming, raw, finalized, halvings, proof,
                    )
                    if _check_series_compatibility(old, incoming, backfill=backfill):
                        version_bumped = True
                        break
                    completed_steps.append(step)
                    _save_provider_state(
                        root, run_id=run_id, base_generation=base_gen, begin=begin, end=end,
                        backfill=backfill, full_rebuild=full_rebuild, completed_steps=completed_steps,
                        incoming=incoming, raw=raw, finalized=finalized, halvings=halvings, proof=proof,
                        store=active_store,
                    )

                if version_bumped:
                    backfill = True
                    full_rebuild = True
                    begin = ORIGIN.date().isoformat()
                    _clear_provider_state(root)
                    completed_steps, incoming, raw, finalized, halvings, proof = [], {}, [], None, {}, None
                    for step in ('coinmetrics', 'bitview', 'ofr'):
                        finalized, halvings, proof = _fetch_primary_step(
                            step, client, begin, end, incoming, raw, finalized, halvings, proof,
                        )
                        completed_steps.append(step)
                        _save_provider_state(
                            root, run_id=run_id, base_generation=base_gen, begin=begin, end=end,
                            backfill=backfill, full_rebuild=full_rebuild, completed_steps=completed_steps,
                            incoming=incoming, raw=raw, finalized=finalized, halvings=halvings, proof=proof,
                            store=active_store,
                        )

                if 'etf' not in completed_steps:
                    reserve_sig = inspect.signature(reserve_etf_request)
                    reserved = (
                        reserve_etf_request(datetime.now(timezone.utc), store=active_store)
                        if 'store' in reserve_sig.parameters
                        else reserve_etf_request(datetime.now(timezone.utc))
                    )
                    if reserved:
                        incoming['etf_flow_btc'], receipt = htf_etf_adapter.fetch(
                            client, '2024-01-11' if old is None or backfill else max('2024-01-11', begin), end,
                        )
                        raw.append(receipt)
                    elif old is None or 'etf_flow_btc' not in old.series:
                        raise SourceError('ETF shared model budget is reserved; no retained ETF data exists yet')
                    completed_steps.append('etf')
                    _save_provider_state(
                        root, run_id=run_id, base_generation=base_gen, begin=begin, end=end,
                        backfill=backfill, full_rebuild=full_rebuild, completed_steps=completed_steps,
                        incoming=incoming, raw=raw, finalized=finalized, halvings=halvings, proof=proof,
                        store=active_store,
                    )
            except BaseException:
                if active_store is not None and completed_steps:
                    active_store.fail_checkpoint('htf_evidence')
                raise
        finally:
            if owns_client:
                client.close()
        merged, changes = dict(old.series) if old else {}, []
        for key, fresh in incoming.items():
            original = old.series.get(key) if old else None
            if original is not None and (original.provider, original.version, original.unit, original.metadata) == (fresh.provider, fresh.version, fresh.unit, fresh.metadata):
                # Remove only previously represented days inside this explicit
                # query interval. Never retain a vanished row as current data.
                lo = min(fresh.values, default=begin) if key == 'ofr' else max(begin, '2024-01-11') if key == 'etf_flow_btc' else begin
                hi = end
                for day in original.values:
                    if lo <= day <= hi and day not in fresh.values:
                        fresh.values[day] = None
                        fresh.issues[day] = 'Previously reported observation is absent in the explicit reconciliation interval'
                        fresh.first_seen[day] = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
                merged[key] = htf_store.merge_series(original, fresh)
            elif original is not None and not backfill:
                raise htf_store.StoreError('Provider method changed; explicit full backfill/reconciliation is required')
            else:
                if original is not None and begin != ORIGIN.date().isoformat():
                    raise htf_store.StoreError('An incompatible method requires full reconciliation from the fixed origin')
                merged[key] = fresh
            changes.extend(_changes(original, merged[key]))
        dataset = HtfDataset(merged, finalized, halvings, {'finality': proof,
            'collected_at': datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
            'etf': 'retained' if 'etf_flow_btc' not in incoming else 'one reported aggregate query',
            'reconciliation': 'explicit full/backfill' if backfill or old is None else 'bounded tail'})
        from api.data import htf_checkpoint
        htf_checkpoint.save(dataset, raw, {'changes': sorted(set(changes)), 'full': full_rebuild,
            'base_generation': base_gen}, root)
    # Materialize new research fields without changing/refetching primary data.
    if prior_comparison is None or prior_comparison['method_hash'] != comparison_definition(dataset)['method_hash']:
        full_rebuild = True
    cut = datetime.now(timezone.utc)
    evidence = score_dataset(dataset, cut=cut, basis='first_seen')
    last = evidence['data_day']
    if last is None:
        raise SourceError('No common finalized crypto day; active generation is preserved')
    first = max(ORIGIN.date().isoformat(), min(changes, default=last))
    if full_rebuild:
        first = ORIGIN.date().isoformat()
    first = min(first, last)
    revised = score_history(dataset, first, last)
    history = [r for r in previous if r['data_day'] < first] + revised
    comparison = build_comparison(dataset, revised, previous=None if full_rebuild else prior_comparison)
    generation = htf_store.publish_generation(dataset, evidence, history, raw, root,
                                               comparison=comparison, expected_generation=base_gen,
                                               audit_store=active_store)
    _clear_provider_state(root)
    if active_store is not None:
        active_store.complete_checkpoint('htf_evidence')
    return {'generation': generation, 'data_day': last, 'status': evidence['status'],
            'score': evidence['score'], 'profile': evidence['profile'], 'history_rows': len(history),
            'basis': 'first_seen current; explicitly modeled/revised historical replay'}


def main(argv=None):
    parser = argparse.ArgumentParser(description='Explicit bounded private Bitcoin Context refresh; no production task activation')
    parser.add_argument('--root', type=Path, help='Private root outside every checkout/market cache; default LOCALAPPDATA/my_site/htf')
    parser.add_argument('--backfill', action='store_true', help='Explicit full/reconciliation fetch; never bypasses the shared ETF budget')
    parser.add_argument('--start', help='ISO backfill start, default fixed price origin; missing older history remains unavailable')
    parser.add_argument('--offline', action='store_true', help='Recompute retained data without any provider request')
    parser.add_argument('--resume', action='store_true', help='Resume a completed acquisition checkpoint without provider requests or budget reset')
    args = parser.parse_args(argv)
    try:
        print(json.dumps(refresh(args.root, backfill=args.backfill, start=args.start, offline=args.offline, resume=args.resume), allow_nan=False))
    except (SourceError, htf_store.StoreError, OSError, sqlite3.Error) as exc:
        print(json.dumps({'status':'error','reason':str(exc),'active_generation':'preserved'}), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
