"""Retain completed acquisition before expensive scoring, without publishing it.

A failed/killed calculation resumes offline; the shared provider budget is never
reset. Immutable objects are shared with committed generations, not duplicated.
"""
from dataclasses import asdict
import hashlib
import sqlite3

from api.data import cache, htf_store as store
from api.data.direction_store import canonical, digest
from api.data.htf_transport import iso_day


def save(dataset, raw_snapshots, context, root=None):
    root = store.private_root(root)
    root.mkdir(parents=True, exist_ok=True)
    pending = store._file(root, 'pending.json')
    if pending.exists():
        existing = store._json(pending)
        if not isinstance(existing, dict) or existing.get('schema') != 1 or existing.get('checkpoint') != digest({k:v for k,v in existing.items() if k != 'checkpoint'}):
            raise store.StoreError('Unknown pending file; preserve it instead of replacing unrelated data')
    db = sqlite3.connect(store._file(root, 'writer.sqlite3'), timeout=3, isolation_level=None)
    try:
        db.execute('BEGIN IMMEDIATE')
        current = store.read_generation(root)
        if context['base_generation'] != (current['generation'] if current else None):
            raise store.StoreError('Active HTF generation changed before acquisition checkpoint')
        def persist(body, suffix):
            identifier = hashlib.sha256(body).hexdigest()
            path = store._file(root, 'objects/' + identifier + suffix)
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                if hashlib.sha256(path.read_bytes()).hexdigest() != identifier:
                    raise store.StoreError('Existing immutable checkpoint object is corrupt')
            else:
                cache._atomic_write_bytes(body, path)
            return identifier
        encoded = canonical(asdict(dataset)).encode('utf-8')
        if len(encoded) > 64*1024*1024:
            raise store.StoreError('HTF checkpoint dataset exceeds its size bound')
        dataset_id = persist(encoded, '.json')
        raw = []
        for receipt in raw_snapshots:
            item = dict(receipt)
            body = item.pop('body')
            if not isinstance(body, bytes) or len(body) > 8*1024*1024:
                raise store.StoreError('Invalid checkpoint source payload')
            raw.append({**item, 'body_sha256': persist(body, '.bin')})
        manifest = {'schema': 1, 'dataset': dataset_id, 'raw': raw, 'context': context}
        checkpoint = {**manifest, 'checkpoint': digest(manifest)}
        archive = store._file(root, 'checkpoints/' + checkpoint['checkpoint'] + '.json')
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            cache._atomic_write_bytes(canonical(checkpoint).encode('utf-8'), archive)
        cache._atomic_write_bytes(canonical(checkpoint).encode('utf-8'), store._file(root, 'pending.json'))
        return checkpoint['checkpoint']
    finally:
        db.close()


def load(root=None):
    root = store.private_root(root)
    path = store._file(root, 'pending.json')
    if not path.exists():
        raise store.StoreError('No complete acquisition checkpoint exists to resume')
    checkpoint = store._json(path)
    if not isinstance(checkpoint, dict) or checkpoint.get('schema') != 1:
        raise store.StoreError('Unknown HTF acquisition checkpoint')
    if checkpoint.get('checkpoint') != digest({k:v for k,v in checkpoint.items() if k != 'checkpoint'}):
        raise store.StoreError('Acquisition checkpoint digest mismatch')
    context = checkpoint.get('context')
    if not isinstance(context, dict) or type(context.get('full')) is not bool or not isinstance(context.get('changes'), list):
        raise store.StoreError('Invalid acquisition checkpoint context')
    if context.get('base_generation') is not None and not store._HASH.fullmatch(str(context['base_generation'])):
        raise store.StoreError('Invalid checkpoint baseline')
    for day in context['changes']:
        iso_day(day)
    dataset = store.load_dataset(root, generation=checkpoint)
    if dataset is None or not isinstance(checkpoint.get('raw'), list):
        raise store.StoreError('Incomplete acquisition checkpoint')
    receipts = []
    for raw in checkpoint['raw']:
        item = dict(raw)
        identifier = item.pop('body_sha256')
        if not store._HASH.fullmatch(str(identifier)):
            raise store.StoreError('Invalid checkpoint payload reference')
        path = store._file(root, 'objects/' + identifier + '.bin')
        if path.stat().st_size > 8*1024*1024:
            raise store.StoreError('Checkpoint payload exceeds its bound')
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != identifier:
            raise store.StoreError('Checkpoint payload digest mismatch')
        receipts.append({**item, 'body': body})
    return dataset, receipts, context
