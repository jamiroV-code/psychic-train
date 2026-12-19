"""`GET /api/pair-trading/export?view=…&format=…` (UI spec 8.6, PT-UI-5; UI-40, UI-53): one export format for the
section. The timetable's export writer (frozen 5.6) is reused as a library: deterministic data files, a
`manifest.json` with fingerprints, attribution, column dictionary and the lakehouse mapping, plus `view`. A
download, not a page (listed in `UTILITY_ROUTERS`); built in memory, never stored; `/timeline/export` is unchanged.

| view | tables |
|---|---|
| screen | rows, distribution |
| pairs | pairs |
| co-movement | matrix (long form: a, b, r, low, high, bars) |
| pair | context |
| timeline | as `/timeline/export` (the same builder and bytes) for the settings the timeline's export menu sends |

The tables are the served response of the view's own route, flattened (`a.b` columns, lists as JSON text): the
export adds no number of its own.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Literal

import anyio
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from api.analytics.pair_trading import timeline_export as tx
from api.models.pair_trading.timeline import AlignBy, Orient, StudyPreset
from api.routers.pair_trading import pair as pair_router
from api.routers.pair_trading import screen as screen_router
from api.routers.pair_trading import timeline as timeline_router
from api.routers.pair_trading.screen import SYMBOL_PATTERN

router = APIRouter()
VIEWS = ("screen", "pairs", "co-movement", "pair", "timeline")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _table(rows: list[dict]) -> tuple[list[dict], list]:
    cols = tx.infer_columns(rows)
    return tx.typed_rows(rows, cols), cols


def _tables(view: str, resp, sort_keys: dict[str, tuple[str, ...]]) -> tx.Tables:
    """Flattened tables from one served response, rows sorted by fixed keys."""
    body = resp.model_dump(mode="json", by_alias=True)
    raw: dict[str, list[dict]] = {}
    if view == "screen":
        raw["rows"] = [tx.flatten(r) for r in body["list"]]
        raw["distribution"] = [{"key": k, **v} for k, v in sorted((body.get("distribution") or {}).items())]
    elif view == "pairs":
        raw["pairs"] = [tx.flatten(r) for r in body["rows"]]
    elif view == "co-movement":
        sym = body["symbols"]
        raw["matrix"] = [{"a": sym[i], "b": sym[j], "r": body["r"][i][j], "low": body["low"][i][j],
                          "high": body["high"][i][j], "bars": body["bars_used"][i][j],
                          "bars_expected": body["bars_expected"], "state": body["states"][i][j]}
                         for i in range(len(sym)) for j in range(len(sym)) if i != j]
    else:
        raw["context"] = [tx.flatten({k: v for k, v in body.items() if k not in ("sources", "generated_at")})]
    rows, cols = {}, {}
    for name, r in raw.items():
        keys = sort_keys.get(name, ())
        r = sorted(r, key=lambda x: tuple("" if x.get(k) is None else str(x.get(k)) for k in keys))
        rows[name], cols[name] = _table(r)
    sources = sorted({s["label"] for s in body.get("sources") or [] if s.get("state") in ("ok", "stale")})
    attribution = [f"Source: {s}" for s in sources]
    if any("CoinGecko" in s for s in sources):
        attribution.append("Data provided by CoinGecko")
    fp = hashlib.sha256(json.dumps({k: body.get(k) for k in ("anchor_resolved", "newest_close", "end", "tf",
                                                              "universe_as_of") if k in body},
                                   sort_keys=True, default=str).encode()).hexdigest()
    return tx.Tables(rows=rows, attribution=attribution, fingerprints={"served": fp}, columns=cols, view=view)


SORT_KEYS = {"rows": ("symbol",), "distribution": ("key",), "pairs": ("long", "short"), "matrix": ("a", "b")}


def _hash_answer(view: str, sha: str) -> Response:
    return Response(json.dumps({"view": view, "content_sha256": sha}, sort_keys=True), media_type="application/json")


@router.get("/export", response_class=Response)
async def section_export(view: Literal["screen", "pairs", "co-movement", "pair", "timeline"] = Query(...),
                         format: Literal["json", "csv", "parquet"] = Query("csv"),
                         long: str | None = Query(None, pattern=SYMBOL_PATTERN),
                         short: str | None = Query(None, pattern=SYMBOL_PATTERN),
                         set_: str | None = Query(None, alias="set", max_length=2000),
                         tf: str | None = Query(None, max_length=4),
                         anchor: str | None = Query(None, max_length=40),
                         mode: str | None = Query(None, max_length=4),
                         narr: str | None = Query(None, max_length=2000),
                         window: str | None = Query(None, max_length=4),
                         cm: str | None = Query(None, max_length=8),
                         order: str = Query("aoe", max_length=8),
                         diff: bool = Query(False),
                         z_l: int = Query(60), hedge: str = Query("unit", max_length=4),
                         z_fit: str = Query("same", max_length=5),
                         asof: str | None = Query(None, max_length=40),
                         start: str | None = Query(None, max_length=10),
                         end: str | None = Query(None, max_length=10),
                         scope: Literal["all", "legs", "long", "short"] = Query("all"),
                         news: Literal["legs", "all"] = Query("legs"),
                         align_by: AlignBy = Query("effective_at"),
                         orient: Orient = Query("long_minus_short"),
                         preset: StudyPreset = Query("7d_14d"),
                         hash_only: bool = Query(False)) -> Response:
    """One section view's tables as a zip (UI 8.6); `view=timeline` returns the `/timeline/export` bytes. With
    `hash_only` the answer is `{view, content_sha256}` as JSON: a journal's "Check again" (UI 8.5) compares it with
    the hash it recorded, without downloading the zip."""
    query = {"view": view, "format": format, "long": long, "short": short, "set": set_, "tf": tf, "anchor": anchor,
             "mode": mode, "narr": narr, "window": window, "cm": cm, "order": order, "diff": diff, "z_l": z_l,
             "hedge": hedge, "z_fit": z_fit, "asof": asof}
    if view == "timeline":
        # The settings the timeline's export menu sends; a value the timeline export does not know is refused.
        if tf not in (None, "1h", "4h", "1d") or hedge not in ("unit", "ols") or z_fit not in ("same", "prior"):
            raise HTTPException(status_code=422, detail="view=timeline takes tf 1h, 4h or 1d, hedge unit or ols, "
                                                        "z_fit same or prior")
        resp = await timeline_router.timeline_export_route(
            format=format, start=start, end=end, long=long, short=short, narr=narr, kinds=None, scope=scope,
            asof=asof, facets=None, news=news, tf=tf or "1d", anchor=anchor, align_by=align_by, orient=orient,
            hedge=hedge, z_fit=z_fit, preset=preset)
        return _hash_answer(view, resp.headers["X-Content-SHA256"]) if hash_only else resp

    def served():
        if view == "screen":
            return screen_router.screen(anchor=anchor, tf=tf, mode=mode, narr=narr)
        if view == "pairs":
            if not set_:
                raise HTTPException(status_code=422, detail="view=pairs needs set")
            # Every pair, not the first page of 100: the pages come from one cached scan, then rows join in order.
            def page(n: int):
                return screen_router.screen_pairs(set_=set_, tf=tf or "1d", z_l=z_l, hedge=hedge, z_fit=z_fit,
                                                  anchor=anchor, sort="pair", dir_="asc", page=n, asof=asof)
            first = page(1)
            rows = [*first.rows, *(r for n in range(2, first.pages + 1) for r in page(n).rows)]
            return first.model_copy(update={"rows": rows})
        if view == "co-movement":
            return screen_router.co_movement_matrix(cm=cm, set_=set_, order=order, diff=diff, asof=asof)
        if not (long and short):
            raise HTTPException(status_code=422, detail="view=pair needs long and short")
        return pair_router.pair_context(long=long, short=short, tf=tf, window=window, wl=0.5)

    def build() -> tuple[bytes, str]:
        resp = served()
        tables = _tables(view, resp, SORT_KEYS)
        return tx.package_and_hash(tables, fmt=format, query=query,
                                   generated_at=_now().strftime("%Y-%m-%dT%H:%M:%SZ"))
    try:
        body, sha = await anyio.to_thread.run_sync(build)
    except tx.ExportTooLarge as exc:
        raise HTTPException(status_code=422, detail={"code": "export_too_large", "message": str(exc)}) from exc
    if hash_only:
        return _hash_answer(view, sha)
    name = f"pair-trading-{view}-{format}.zip"
    return Response(body, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "X-Content-SHA256": sha})
