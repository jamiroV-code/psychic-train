"""Explicit private HTF acquisition/recompute. Never called from API reads.

Run from the repository root: uv run --project api python -m api.scripts.refresh_htf --help
No recurring task is created. Full source reconciliation is an explicit action.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

import httpx

from api.analytics.htf_evidence import ORIGIN, score_dataset, score_history
from api.analytics.htf_comparison import build_comparison, comparison_definition
from api.data import bitview_adapter, coinmetrics_adapter, htf_etf_adapter, htf_store, ofr_adapter
from api.data.htf_transport import SourceError, iso_day
from api.models.htf import HtfDataset


def reserve_etf_request(now, path=None):
    """One attempted model query per rolling 24h, shared across storage roots.

    Other consumers can exhaust the upstream shared budget first: 429 stops the
    run without any alternate host/key/retry. A reservation survives failures.
    """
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


def _fetch_primary(client, begin, end):
    incoming, raw = {}, []
    incoming['price'], receipt = coinmetrics_adapter.fetch(client, begin, end)
    raw.append(receipt)
    time.sleep(1)  # Coin Metrics: never faster than one query/second.
    boundary_end = (datetime.fromisoformat(end).date()+timedelta(days=1)).isoformat()
    bv, finalized, halvings, receipts, proof = bitview_adapter.fetch(client, begin, boundary_end)
    incoming.update(bv)
    raw.extend(receipts)
    incoming['ofr'], receipt = ofr_adapter.fetch(client)
    raw.append(receipt)
    return incoming, raw, finalized, halvings, proof


def refresh(root=None, *, backfill=False, start=None, offline=False, resume=False, client=None):
    root = htf_store.private_root(root)
    pointer = htf_store.read_generation(root)
    old = htf_store.load_dataset(root)
    previous = htf_store.read_history(root)
    prior_comparison = htf_store._comparison(htf_store._artifact(root, 'comparison', pointer)) if pointer and 'comparison' in pointer else None
    now = datetime.now(timezone.utc)
    end = (now.date()-timedelta(days=1)).isoformat()
    full_rebuild = old is None or backfill
    if resume:
        from api.data import htf_checkpoint
        if backfill or offline or start is not None:
            raise SourceError('--resume is an offline checkpoint operation, separate from backfill/start/offline')
        dataset, raw, context = htf_checkpoint.load(root)
        if context['base_generation'] != (pointer['generation'] if pointer else None):
            raise htf_store.StoreError('Active generation changed after checkpoint; explicit reconciliation required')
        changes, full_rebuild = context['changes'], context['full']
    elif offline:
        if old is None:
            raise SourceError('Offline recompute requires an existing retained dataset')
        dataset, raw, changes = old, [], [end]
    else:
        if start is not None and not backfill:
            raise SourceError('--start requires explicit --backfill')
        if old is None or backfill:
            begin = iso_day(start) if start else ORIGIN.date().isoformat()
        else:
            begin = max(ORIGIN.date().isoformat(), (datetime.fromisoformat(old.finalized_through or end).date()-timedelta(days=7)).isoformat())
        if begin > end or (datetime.fromisoformat(end)-datetime.fromisoformat(begin)).days > 9998:
            raise SourceError('Backfill range is reversed or exceeds the bounded query limit')
        owns_client = client is None
        client = client or httpx.Client(timeout=30, follow_redirects=False)
        try:
            incoming, raw, finalized, halvings, proof = _fetch_primary(client, begin, end)
            if old is not None and not backfill:
                for key, fresh in incoming.items():
                    original = old.series.get(key)
                    if original is not None and (original.provider, original.unit, original.metadata) != (fresh.provider, fresh.unit, fresh.metadata):
                        raise htf_store.StoreError('Provider method changed; explicit full backfill/reconciliation is required')
                if any(
                    (original := old.series.get(key)) is not None and original.version != fresh.version
                    for key, fresh in incoming.items()
                ):
                    backfill = True
                    full_rebuild = True
                    begin = ORIGIN.date().isoformat()
                    incoming, raw, finalized, halvings, proof = _fetch_primary(client, begin, end)
            if reserve_etf_request(datetime.now(timezone.utc)):
                incoming['etf_flow_btc'], receipt = htf_etf_adapter.fetch(client, '2024-01-11' if old is None or backfill else max('2024-01-11', begin), end)
                raw.append(receipt)
            elif old is None or 'etf_flow_btc' not in old.series:
                raise SourceError('ETF shared model budget is reserved; no retained ETF data exists yet')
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
            'base_generation': pointer['generation'] if pointer else None}, root)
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
                                               comparison=comparison, expected_generation=pointer['generation'] if pointer else None)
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
