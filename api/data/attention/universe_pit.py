"""Point-in-time universe record and dropped-coin staging (Slice B, FR-B13).

Step 20 introduces `stage_dropped` (first-write-wins staging of watching coins dropped on a given day).
Step 54 adds `PIT_SCHEMA`, `build`, `write`, `bad_days`, and `missing_days`.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa

from api.data import cache
from api.data.attention import coin_ledger, onboarding_store, tradeable_markets

SCHEMA_VERSION = 1
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

PIT_SCHEMA = pa.schema([
    pa.field("data_day", pa.string(), nullable=False),
    pa.field("written_at", pa.string(), nullable=False),
    pa.field("schema_version", pa.int32(), nullable=False),
    pa.field("coin_id", pa.string(), nullable=False),
    pa.field("symbol", pa.string(), nullable=False),
    pa.field("rank", pa.int32(), nullable=True),
    pa.field("state", pa.string(), nullable=False),
    pa.field("class", pa.string(), nullable=True),
    pa.field("narrative_ids", pa.list_(pa.string()), nullable=False),
    pa.field("probation_hits", pa.int32(), nullable=True),
    pa.field("probation_span_days", pa.int32(), nullable=True),
    pa.field("tradeable_venues", pa.list_(pa.string()), nullable=False),
    pa.field("venue_status", pa.string(), nullable=False),
])

COLUMNS = [f.name for f in PIT_SCHEMA]


def stage_dropped(day: str, rows: list[dict]) -> bool:
    """Persist dropped watching-coin rows for `day`, first-write-wins. Returns True when written."""
    rel = f"pit_staging/{day}.json"
    if onboarding_store.read_json(rel) is not None:
        return False
    onboarding_store.write_json(rel, {"date": day, "rows": list(rows)})
    return True


def pit_dir(root: Path | None = None) -> Path:
    return (root if root is not None else cache.cache_root() / "attention" / "universe_pit")


def pit_path(day: str, root: Path | None = None) -> Path:
    date.fromisoformat(day)
    if not _DAY_RE.fullmatch(day):
        raise ValueError(f"invalid pit day: {day!r}")
    return pit_dir(root) / f"{day}.parquet"


def _venue_status_str(venues: dict[str, tradeable_markets.VenueList]) -> str:
    parts = []
    for v in tradeable_markets.TRACKED_VENUES:
        vl = venues.get(v)
        st = vl.state if vl is not None else "missing"
        parts.append(f"{v}={st}")
    return ";".join(parts)


def _tradeable_venues_for(symbol: str, venues: dict[str, tradeable_markets.VenueList]) -> list[str]:
    sym = symbol.upper()
    out = []
    for v in tradeable_markets.TRACKED_VENUES:
        vl = venues.get(v)
        if vl is not None and vl.state == "ok" and sym in vl.volumes:
            out.append(v)
    return sorted(set(out))


def build(
    day: str,
    ledger: dict[str, Any] | None,
    staged: list[dict[str, Any]] | None,
    venues: dict[str, tradeable_markets.VenueList],
    narratives: dict[str, list[str]],
    overlay: dict[str, str],
    *,
    written_at: str | None = None,
    probation_rank: int = 105,
) -> pd.DataFrame:
    """Build the point-in-time universe DataFrame for `day` with pinned column types."""
    ts = written_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    v_status = _venue_status_str(venues)
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    coins = (ledger or {}).get("coins") if isinstance(ledger, dict) else {}
    if isinstance(coins, dict):
        for cid in sorted(coins):
            e = coins[cid]
            if not isinstance(e, dict):
                continue
            seen_ids.add(cid)
            sym = str(e.get("symbol") or "").upper()
            eff_cls = overlay.get(sym) or e.get("class")
            if eff_cls not in (None, "normal", "unknown"):
                pit_state = "excluded"
            else:
                pit_state = str(e.get("state") or "watching")
            rec = coin_ledger.recent_of(e)
            rank = None
            if rec:
                last_r = rec[-1].get("r")
                rank = int(last_r) if isinstance(last_r, int) else None
                hits = sum(1 for x in rec if x.get("r") is not None and int(x["r"]) <= probation_rank)
                span = len(rec)
            else:
                hits = None
                span = None
            nids = sorted({str(n) for n in (narratives.get(sym) or []) if n})
            t_venues = _tradeable_venues_for(sym, venues)
            rows.append({
                "data_day": day,
                "written_at": ts,
                "schema_version": SCHEMA_VERSION,
                "coin_id": cid,
                "symbol": sym,
                "rank": rank,
                "state": pit_state,
                "class": str(eff_cls) if eff_cls is not None else None,
                "narrative_ids": nids,
                "probation_hits": hits,
                "probation_span_days": span,
                "tradeable_venues": t_venues,
                "venue_status": v_status,
            })

    for item in (staged or []):
        if not isinstance(item, dict):
            continue
        cid = str(item.get("coin_id") or "")
        if not cid or cid in seen_ids:
            continue
        seen_ids.add(cid)
        sym = str(item.get("symbol") or "").upper()
        raw_rank = item.get("rank")
        rank = int(raw_rank) if isinstance(raw_rank, int) and not isinstance(raw_rank, bool) else None
        raw_cls = overlay.get(sym) or item.get("class")
        nids = sorted({str(n) for n in (narratives.get(sym) or []) if n})
        rows.append({
            "data_day": day,
            "written_at": ts,
            "schema_version": SCHEMA_VERSION,
            "coin_id": cid,
            "symbol": sym,
            "rank": rank,
            "state": "dropped",
            "class": str(raw_cls) if raw_cls is not None else None,
            "narrative_ids": nids,
            "probation_hits": None,
            "probation_span_days": None,
            "tradeable_venues": _tradeable_venues_for(sym, venues),
            "venue_status": v_status,
        })

    if not rows:
        return pd.DataFrame({
            "data_day": pd.Series([], dtype="object"),
            "written_at": pd.Series([], dtype="object"),
            "schema_version": pd.array([], dtype="int32"),
            "coin_id": pd.Series([], dtype="object"),
            "symbol": pd.Series([], dtype="object"),
            "rank": pd.array([], dtype="Int32"),
            "state": pd.Series([], dtype="object"),
            "class": pd.Series([], dtype="object"),
            "narrative_ids": pd.Series([], dtype="object"),
            "probation_hits": pd.array([], dtype="Int32"),
            "probation_span_days": pd.array([], dtype="Int32"),
            "tradeable_venues": pd.Series([], dtype="object"),
            "venue_status": pd.Series([], dtype="object"),
        })

    df = pd.DataFrame(rows, columns=COLUMNS)
    df["schema_version"] = df["schema_version"].astype("int32")
    for col in ("rank", "probation_hits", "probation_span_days"):
        df[col] = pd.array(df[col].tolist(), dtype="Int32")
    return df


def write(day: str, df: pd.DataFrame, root: Path | None = None) -> bool:
    """Write `day.parquet` once (first-write-wins) via `cache._atomic_to_parquet(..., schema=PIT_SCHEMA)`."""
    p = pit_path(day, root)
    if p.exists():
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    cache._atomic_to_parquet(df, p, schema=PIT_SCHEMA)
    return True


def bad_days(root: Path | None = None) -> dict[str, str]:
    """Return `{day: venue_status}` for every stored PIT day where any tracked venue is not `ok`."""
    d = pit_dir(root)
    if not d.is_dir():
        return {}
    out: dict[str, str] = {}
    for p in sorted(d.glob("*.parquet")):
        if not _DAY_RE.fullmatch(p.stem):
            continue
        try:
            df = pd.read_parquet(p, columns=["venue_status"])
        except Exception:  # noqa: BLE001
            out[p.stem] = "unreadable"
            continue
        if df.empty:
            continue
        vs = str(df["venue_status"].iloc[0])
        if any(not part.endswith("=ok") for part in vs.split(";") if part):
            out[p.stem] = vs
    return out


def missing_days(root: Path | None = None) -> list[str]:
    """Report calendar days missing between the earliest and latest stored PIT files (never rebuilds)."""
    d = pit_dir(root)
    if not d.is_dir():
        return []
    days = sorted(date.fromisoformat(p.stem) for p in d.glob("*.parquet") if _DAY_RE.fullmatch(p.stem))
    if len(days) < 2:
        return []
    present = set(days)
    cur = days[0]
    end = days[-1]
    out: list[str] = []
    while cur <= end:
        if cur not in present:
            out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out
