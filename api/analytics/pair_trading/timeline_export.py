"""Research export (Timetable v2 Slice 6, frozen 5.6, 4.6; Q12; TT-60, TT-61).

`GET /timeline/export?format=json|csv|parquet&...` returns one zip, built in memory and never written to the store:
`bars`, `context`, `events`, `footprints` (one file each in the chosen format) and `manifest.json`.

Determinism: rows sorted by fixed keys; CSV floats as the shortest round-trip `repr`, a missing value as an empty
field with its code column; JSON with sorted keys, compact separators and `allow_nan=False` (missing is `null`);
Parquet through `cache.parquet_bytes` (fixed options); zip entries in fixed order with the 1980-01-01 timestamp.
`generated_at` lives only in the manifest and is not part of `content_sha256` (the SHA-256 over the data files'
names and hashes), so the same inputs give identical data-file bytes and the same `content_sha256`.

Look-ahead safety: with `asof`, the selection holds no event with `known_at > asof` (the read model's known mask)
and no bar closing after `asof` is written. Limit: 50 MB (`export_too_large`). Code version (D-D-3): `git rev-parse
HEAD` of the checkout, read once when this module loads (API start), else "unknown".
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import subprocess
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import orjson
import pandas as pd

from api.analytics.pair_trading import timeline_footprint as tf
from api.data import cache
from api.models.pair_trading.export import ExportManifest

SCHEMA_VERSION = 1
FORMATS = ("json", "csv", "parquet")
FILES = ("bars", "context", "events", "footprints")
MAX_BYTES = 50 * 1024 * 1024
ZIP_TIME = (1980, 1, 1, 0, 0, 0)
Z_WINDOWS = (20, 60, 90)
CONTEXT_CHANNELS = ("pair-ratio", "leg-changes", "btc-vs-average", "share-above-average", "corr", "vol-ratio",
                    "volume-relative", "hedge-ratio")


class ExportTooLarge(ValueError):
    pass


def _git_head() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent,   # git finds the checkout
                             capture_output=True, text=True, timeout=5, check=True).stdout.strip()
        return out if len(out) == 40 else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


CODE_VERSION = _git_head()

# --- column dictionary (name, type, unit, meaning) -------------------------------------------------------------------

S, F, I, B = "string", "float64", "int64", "bool"
COLUMNS: dict[str, list[tuple[str, str, str | None, str]]] = {
    "bars": [("ts_open_utc", S, "UTC", "bar open"), ("ts_close_utc", S, "UTC", "bar close: earliest moment known"),
             ("leg", S, None, "long or short"), ("coin_id", S, None, "coin id"), ("source_id", S, None, "venue"),
             ("close_usd", F, "USD", "close in US dollars"), ("volume_usd", F, "USD", "volume in US dollars"),
             ("usd_state", S, None, "US-dollar conversion state of the bar")],
    "context": [("ts_close_utc", S, "UTC", "bar close"), ("channel", S, None, "context channel key"),
                ("line", S, None, "line key within the channel"), ("unit", S, None, "unit of the channel"),
                ("z_window_days", I, "days", "spread window L (spread-standardized only)"),
                ("hedge_mode", S, None, "unit or ols"), ("z_fit", S, None, "same or prior"),
                ("value", F, "see unit", "line value at the bar close"),
                ("reason_code", S, None, "closed code when the value is missing")],
    "events": [("id", S, None, "event id"), ("kind", S, None, "event kind"), ("coin_id", S, None, "coin, null when "
               "market-wide"), ("effective_at", S, "UTC", "effective time"), ("known_at", S, "UTC", "first seen"),
               ("announced_at", S, "UTC", "announcement time"), ("scheduled_for", S, "UTC", "scheduled time"),
               ("observed_at", S, "UTC", "observed time"), ("date_precision", S, None, "instant, day, month or "
               "quarter"), ("end", S, "UTC", "end of a period"), ("size_value", F, "see size_measure",
               "event size as served"), ("size_measure", S, None, "measure of size_value"),
               ("revisions", S, "JSON text", "versions known at asof"), ("title", S, None, "source title"),
               ("url", S, None, "source link"), ("source_id", S, None, "source"),
               ("known_after_event", B, None, "first seen after its effective time")],
    "footprints": [("event_id", S, None, "event id"), ("subject", S, None, "pair or coin"),
                   ("align_by", S, None, "alignment instant"), ("orient", S, None, "pair orientation"),
                   ("alignment", S, None, "hour, day-open or day-end"), ("t0", S, "UTC", "alignment bar close")],
}
FOOTPRINT_FIELDS: tuple[str, ...] = tuple(dict.fromkeys((*tf.PAIR_FIELDS, *tf.COIN_FIELDS)))
for _f in FOOTPRINT_FIELDS:
    COLUMNS["footprints"] += [(f"{_f}__value", F, tf.UNITS[_f], f"{_f} value"),
                              (f"{_f}__state", S, None, "ok or missing"),
                              (f"{_f}__reason", S, None, "closed code when missing"),
                              (f"{_f}__bars_used", I, "bars", "bars used"),
                              (f"{_f}__bars_expected", I, "bars", "bars expected")]

LAKEHOUSE = {
    "note": "Quant lakehouse Step 1 mapping (frozen 4.6): the export keeps its own names; a lake ingest assigns "
            "knowledge_ts_utc (its own commit time), quality_flag and source_version.",
    "bars": {"series_id": "coin_id + source_id + leg", "event_ts_utc": "ts_open_utc",
             "earliest_known": "ts_close_utc", "value": "close_usd, volume_usd"},
    "events": {"event_ts_utc": "known_at", "value_columns": ["effective_at", "announced_at", "scheduled_for"]},
    "context": {"event_ts_utc": "ts_close_utc"},
    "footprints": {"event_ts_utc": "t0"},
}


@dataclass
class Tables:
    rows: dict[str, list[dict]]
    attribution: list[str]
    fingerprints: dict
    columns: dict[str, list[tuple[str, str, str | None, str]]] | None = None   # section views: their own tables
    view: str | None = None                                                    # section export (UI 8.6); None here

    def names(self) -> tuple[str, ...]:
        return tuple(self.columns) if self.columns is not None else FILES

    def cols(self, name: str) -> list[tuple[str, str, str | None, str]]:
        return (self.columns or COLUMNS)[name]


# --- encoders ----------------------------------------------------------------------------------------------------------

def _csv_cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def to_csv(spec: list, rows: list[dict]) -> bytes:
    cols = [c[0] for c in spec]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for r in rows:
        w.writerow([_csv_cell(r.get(c)) for c in cols])
    return buf.getvalue().encode("utf-8")


def to_json(spec: list, rows: list[dict]) -> bytes:
    cols = [c[0] for c in spec]
    doc = [{c: r.get(c) for c in cols} for r in rows]
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False).encode()


def to_parquet(spec: list, rows: list[dict]) -> bytes:
    import pyarrow as pa
    types = {S: pa.string, F: pa.float64, I: pa.int64, B: pa.bool_}
    arrays, fields = [], []
    for col, typ, _u, _d in spec:
        t = types[typ]()
        arrays.append(pa.array([r.get(col) for r in rows], type=t))
        fields.append(pa.field(col, t))
    return cache.parquet_bytes(pa.Table.from_arrays(arrays, schema=pa.schema(fields)))


ENCODERS = {"json": to_json, "csv": to_csv, "parquet": to_parquet}


def data_files(tables: Tables, fmt: str) -> list[tuple[str, bytes]]:
    enc = ENCODERS[fmt]
    return [(f"{name}.{fmt}", enc(tables.cols(name), tables.rows[name])) for name in tables.names()]


def content_sha256(files: list[tuple[str, bytes]]) -> str:
    h = hashlib.sha256()
    for name, data in files:
        h.update(f"{name}:{hashlib.sha256(data).hexdigest()}\n".encode())
    return h.hexdigest()


def manifest(tables: Tables, files: list[tuple[str, bytes]], *, fmt: str, query: dict, generated_at: str) -> dict:
    out = {"view": tables.view} if tables.view is not None else {}
    return {**out, "schema_version": SCHEMA_VERSION, "format": fmt, "query": query, "code_version": CODE_VERSION,
            "input_fingerprints": tables.fingerprints, "generated_at": generated_at,
            "row_counts": {n: len(tables.rows[n]) for n in tables.names()},
            "files": {name: hashlib.sha256(data).hexdigest() for name, data in files},
            "content_sha256": content_sha256(files),
            "columns": {n: [{"name": c, "type": t, "unit": u, "meaning": d} for c, t, u, d in tables.cols(n)]
                        for n in tables.names()},
            "attribution": tables.attribution,
            "align_by": query.get("align_by"), "orient": query.get("orient"), "z_fit": query.get("z_fit"),
            "study_preset": query.get("preset"), "lakehouse_mapping": LAKEHOUSE,
            "missing_values": "null (JSON, Parquet) or empty (CSV), with the reason in the matching code column"}


def package(tables: Tables, *, fmt: str, query: dict, generated_at: str) -> bytes:
    """The zip: data files in `FILES` order, then `manifest.json`; fixed timestamps; 422 above 50 MB."""
    return package_and_hash(tables, fmt=fmt, query=query, generated_at=generated_at)[0]


def package_and_hash(tables: Tables, *, fmt: str, query: dict, generated_at: str) -> tuple[bytes, str]:
    """`package` and the data files' `content_sha256` (sent as the `X-Content-SHA256` header, so a journal's "Check
    again" compares hashes without opening the zip)."""
    files = data_files(tables, fmt)
    if sum(len(d) for _, d in files) > MAX_BYTES:
        raise ExportTooLarge(tf.PHRASES[tf.EXPORT_TOO_LARGE])
    doc = manifest(tables, files, fmt=fmt, query=query, generated_at=generated_at)
    ExportManifest.model_validate(doc)                           # the contract the no-verdict gate walks (UI-53)
    man = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in [*files, ("manifest.json", man)]:
            info = zipfile.ZipInfo(name, date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    out = buf.getvalue()
    if len(out) > MAX_BYTES:
        raise ExportTooLarge(tf.PHRASES[tf.EXPORT_TOO_LARGE])
    return out, content_sha256(files)


def _cell(v):
    if isinstance(v, (list, tuple)):
        return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str)
    if isinstance(v, float) and not np.isfinite(v):
        return None
    return v


def flatten(obj, prefix: str = "") -> dict:
    """A nested dict as `a.b` columns; lists as JSON text (the section tables, UI 8.6)."""
    out: dict = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, f"{key}."))
        else:
            out[key] = _cell(v)
    return out


def infer_columns(rows: list[dict]) -> list[tuple[str, str, str | None, str]]:
    """Sorted column names with a type per column: bool, int64, float64 when every present value is one; else
    string (other values as text)."""
    names = sorted({k for r in rows for k in r})
    out = []
    for n in names:
        vals = [r.get(n) for r in rows if r.get(n) is not None]
        if vals and all(isinstance(v, bool) for v in vals):
            t = B
        elif vals and all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
            t = I
        elif vals and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
            t = F
        else:
            t = S
        out.append((n, t, None, n))
    return out


def typed_rows(rows: list[dict], cols: list[tuple[str, str, str | None, str]]) -> list[dict]:
    """Values cast to their column type (ints in a float column as floats; text columns as text)."""
    kinds = {c: t for c, t, _u, _d in cols}
    out = []
    for r in rows:
        row = {}
        for c, t in kinds.items():
            v = r.get(c)
            if v is not None:
                v = float(v) if t == F else str(v) if t == S and not isinstance(v, str) else v
            row[c] = v
        out.append(row)
    return out


# --- tables from the read model and the bar store ------------------------------------------------------------------------

def _iso(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def bar_rows(series_by_leg: dict[str, tuple[str, object]], tf_: str, lo: pd.Timestamp, hi: pd.Timestamp) -> list[dict]:
    """Per leg and bar opening in [lo, hi) and closing at or before hi (the cap: now's newest close or `asof`)."""
    step = pd.Timedelta(hours={"1h": 1, "4h": 4, "1d": 24}[tf_])
    out = []
    for leg in ("long", "short"):
        if leg not in series_by_leg:
            continue
        cid, s = series_by_leg[leg]
        if s is None or getattr(s, "market", None) is None or s.frame.empty:
            continue
        f = s.frame.drop_duplicates("ts_open").sort_values("ts_open")
        f = f[(f["ts_open"] >= lo) & (f["ts_open"] + step <= hi)]
        for t, c, v, st in zip(f["ts_open"], f.get("close_usd", pd.Series(dtype=float)),
                               f.get("volume_usd", pd.Series(dtype=float)), f.get("usd_state", pd.Series(dtype=object))):
            out.append({"ts_open_utc": _iso(t), "ts_close_utc": _iso(t + step), "leg": leg, "coin_id": cid,
                        "source_id": s.source_id, "close_usd": None if pd.isna(c) else float(c),
                        "volume_usd": None if pd.isna(v) else float(v), "usd_state": None if st is None else str(st)})
    out.sort(key=lambda r: (r["leg"], r["ts_open_utc"]))
    return out


def _gap_code(line, t: str) -> str | None:
    for g in line.gaps:
        if g.start < t <= g.end or g.start == t:
            return g.reason_code
    return line.gaps[0].reason_code if line.gaps else None


def context_rows(tiles: list, *, hedge: str, z_fit: str) -> list[dict]:
    """Each line value of each tile response (`(z_window_days or None, ContextSeriesResponse)`), one row per bar
    close; a missing value carries its gap's code. Tiles do not overlap, so no close repeats."""
    out = {}
    for z_l, resp in tiles:
        for ch in resp.channels:
            for ln in ch.lines:
                for t, v in zip(ln.times, ln.values):
                    key = (ch.key, ln.key, z_l, t)
                    out[key] = {"ts_close_utc": t, "channel": ch.key, "line": ln.key, "unit": ch.unit,
                                "z_window_days": z_l, "hedge_mode": hedge, "z_fit": z_fit,
                                "value": None if v is None else float(v),
                                "reason_code": None if v is not None else _gap_code(ln, t)}
    return [out[k] for k in sorted(out, key=lambda k: (k[0], k[1], k[2] or 0, k[3]))]


def event_rows(items: list[dict]) -> list[dict]:
    out = []
    for it in items:
        rec = it.get("record") or {}
        size = rec.get("size")
        out.append({"id": rec.get("id"), "kind": rec.get("kind"), "coin_id": rec.get("coin_id"),
                    "effective_at": it.get("effective_at"), "known_at": it.get("known_at"),
                    "announced_at": it.get("announced_at"), "scheduled_for": rec.get("scheduled_for"),
                    "observed_at": rec.get("observed_at"), "date_precision": rec.get("date_precision"),
                    "end": rec.get("end"),
                    "size_value": float(size["value"]) if isinstance(size, dict) and size.get("value") is not None
                    else None,
                    "size_measure": rec.get("size_measure"),
                    "revisions": json.dumps(it.get("revisions") or [], sort_keys=True, separators=(",", ":")),
                    "title": it.get("title"), "url": it.get("url"),
                    "source_id": (rec.get("prov") or {}).get("source_id"),
                    "known_after_event": bool(it.get("known_after_event"))})
    out.sort(key=lambda r: (r["effective_at"] or "", r["id"] or ""))
    return out


def footprint_rows(fps: list[dict]) -> list[dict]:
    out = []
    for fp in fps:
        for subject in ("pair", "coin"):
            block = fp.get(subject)
            if not block:
                continue
            row = {"event_id": fp["event_id"], "subject": subject, "align_by": fp["align_by"], "orient": fp["orient"],
                   "alignment": fp["alignment"], "t0": fp["t0"]}
            for f in FOOTPRINT_FIELDS:
                m = block.get(f)
                if m is None:
                    continue
                row.update({f"{f}__value": m["value"], f"{f}__state": m["state"], f"{f}__reason": m["reason"],
                            f"{f}__bars_used": m["bars_used"], f"{f}__bars_expected": m["bars_expected"]})
            out.append(row)
    out.sort(key=lambda r: (r["event_id"], r["subject"]))
    return out


def build(snap, pos: np.ndarray, *, legs: tuple[str, str] | None, symbols: tuple[str, str] | None, tf_: str,
          start: pd.Timestamp, end: pd.Timestamp, asof: pd.Timestamp | None, align_by: str, orient: str,
          hedge: str, z_fit: str, anchor: str | None, now: datetime, universe) -> Tables:
    """Every table for one query (no store write)."""
    from api.analytics.pair_trading import timeline_context as tc
    from api.analytics.pair_trading import timeline_supply, timeline_wire
    clock = asof if asof is not None else pd.Timestamp(now)
    from api.analytics.pair_trading import anchors
    cap = min(pd.Timestamp(end), anchors.newest_close(tf_, clock))
    series = tc._read(list(legs), tf_, cap, now) if legs else {}
    bars = bar_rows({"long": (legs[0], series.get(legs[0])), "short": (legs[1], series.get(legs[1]))}
                    if legs else {}, tf_, pd.Timestamp(start), cap)
    tiles = []
    leg_objs = (tc.Leg(symbols[0], legs[0]), tc.Leg(symbols[1], legs[1])) if legs and symbols else None
    tile_names = _tiles(tf_, pd.Timestamp(start), cap)
    for tile in tile_names:
        base = tc.TileQuery(channels=CONTEXT_CHANNELS, tf=tf_, tile=tile, anchor=anchor, legs=leg_objs, hedge=hedge,
                            z_fit=z_fit, asof=asof)
        tiles.append((None, tc.build_context_tile(base, now, universe=universe)))
        if leg_objs:
            for z_l in Z_WINDOWS:
                q = tc.TileQuery(channels=("spread-standardized",), tf=tf_, tile=tile, anchor=anchor, legs=leg_objs,
                                 z_l=z_l, hedge=hedge, z_fit=z_fit, asof=asof)
                tiles.append((z_l, tc.build_context_tile(q, now, universe=universe)))
    ctx = [r for r in context_rows(tiles, hedge=hedge, z_fit=z_fit) if start <= pd.Timestamp(r["ts_close_utc"]) <= cap]
    asof_ms = None if asof is None else int(asof.value // 1_000_000)
    now_ms = timeline_supply.now_ms(now)
    items = []
    for k in pos.tolist():
        b = timeline_wire.event_item(snap, snap.id[k], asof_ms, now_ms)
        if b is not None:
            items.append(orjson.loads(b))
    events = event_rows(items)
    fps = tf.compute(snap, pos, legs=legs, align_by=align_by, orient=orient, now=now, asof_ms=asof_ms)
    attribution = sorted({f"Prices: {s.prov.source_label if s.prov else s.source_id}"
                          for s in series.values() if s is not None and s.market is not None})
    if any(e["size_value"] is not None for e in events):
        attribution.append("Data provided by CoinGecko")
    fingerprints = {"index_as_of": snap.index_as_of,
                    "bars": hashlib.sha256(repr(tc.fingerprints(list(legs), (tf_, "1h"))).encode()).hexdigest()
                    if legs else None}
    return Tables(rows={"bars": bars, "context": ctx, "events": events, "footprints": footprint_rows(fps)},
                  attribution=attribution, fingerprints=fingerprints)


def _tiles(tf_: str, lo: pd.Timestamp, hi: pd.Timestamp) -> list[str]:
    """The calendar tiles (1h ISO weeks, 4h months, 1d quarters) covering [lo, hi]."""
    out, t = [], lo.normalize()
    while t <= hi:
        if tf_ == "1h":
            y, w, _ = t.isocalendar()
            name = f"{y}-W{w:02d}"
            t = t + pd.Timedelta(days=7 - t.weekday())
        elif tf_ == "4h":
            name = f"{t.year}-{t.month:02d}"
            t = (t + pd.offsets.MonthBegin(1)).normalize()
        else:
            name = f"{t.year}-Q{(t.month - 1) // 3 + 1}"
            t = (t + pd.offsets.QuarterBegin(1, startingMonth=1)).normalize()
        if not out or out[-1] != name:
            out.append(name)
    return out


__all__ = ["CODE_VERSION", "COLUMNS", "FILES", "FORMATS", "MAX_BYTES", "ExportTooLarge", "Tables", "build",
           "content_sha256", "data_files", "manifest", "package"]
