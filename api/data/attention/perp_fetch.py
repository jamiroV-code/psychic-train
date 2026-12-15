"""Keyless HTTP fetchers and parsers for perp OI and context data (WP2/WP3, AC-6, FR-13).

P-06 note: P-06 not run yet; shipped defaults are BINANCE_OI_DAY_OFFSET = 0 and
PREMIUM_WEIGHT = 10.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx

from api.data.attention import http_retry, source_halt
from api.data.attention.ledger_pacer import LedgerPacer, LedgerRefused
from api.data.pair_trading import sources

BINANCE_OI_DAY_OFFSET = 0
PREMIUM_WEIGHT = 10
FUTURES_DATA_KEY = "binance_futures_data"
FAPI_KEY = "fapi.binance.com"
FAPI_USED_WEIGHT_LIMIT = 2400
FAPI_USED_WEIGHT_STOP = 1920  # 80% of 2400

BINANCE_SOURCE_ID = "binance-usdm-activity"
BINANCE_PREMIUM_INDEX_URL = "https://fapi.binance.com/fapi/v1/premiumIndex"
BINANCE_OI_HIST_URL = "https://fapi.binance.com/futures/data/openInterestHist"
BINANCE_TAKER_RATIO_URL = "https://fapi.binance.com/futures/data/takerlongshortRatio"
BINANCE_LONG_SHORT_URL = "https://fapi.binance.com/futures/data/globalLongShortAccountRatio"

HL_SOURCE_ID = "hyperliquid-activity"
HL_INFO_URL = "https://api.hyperliquid.xyz/info"
HL_KEY = "api.hyperliquid.xyz"
HL_META_WEIGHT = 20

USER_AGENT = "my-site-perp-oi/1.0 (+https://github.com/jamiroV-code/psychic-train)"
_RETRY_STATUSES = (500, 502, 503)


class SourceStopped(Exception):
    """Raised when a collector must stop cleanly (418, 429, budget, or time limit)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _gated_client(
    source_id: str,
    url: str,
    client: httpx.Client | None,
) -> tuple[httpx.Client | None, bool]:
    host = urlsplit(url).hostname
    row = sources.load().get(source_id)
    if row is None or host not in row.hosts:
        return None, False
    own = client is None
    factory = (lambda: httpx.Client(timeout=15.0)) if own else (lambda: client)
    gated = sources.gated_client(source_id, "collect", factory)
    if gated is None:
        return None, False
    return gated, own


def _check_deadline(deadline: float | None, monotonic: Callable[[], float] | None) -> None:
    if deadline is not None:
        clock = monotonic or time.monotonic
        if clock() >= deadline:
            raise SourceStopped("budget")


def _used_weight_exceeded(resp: httpx.Response) -> bool:
    raw = resp.headers.get("X-MBX-USED-WEIGHT-1m")
    if raw is None:
        return False
    try:
        return int(str(raw).strip()) > FAPI_USED_WEIGHT_STOP
    except ValueError:
        return False


def _is_json_response(resp: httpx.Response) -> bool:
    ctype = (resp.headers.get("content-type") or "").lower()
    if ctype and "json" not in ctype:
        return False
    return True


def _fetch_json(
    *,
    source_id: str,
    url: str,
    ledger_key: str,
    weight: int,
    caller: str = "perp_oi",
    halt_source: str = "perp_oi",
    method: str = "GET",
    params: dict | None = None,
    json_body: dict | None = None,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    notes: list[str] | None = None,
) -> object | None:
    _check_deadline(deadline, monotonic)
    gated, own = _gated_client(source_id, url, client)
    if gated is None:
        if notes is not None:
            notes.append(f"{source_id}: host gate refused")
        return None

    sleep_fn = sleep or (lambda _: None)
    now_dt = now or datetime.now(timezone.utc)
    pacer_clock = (lambda: now_dt.timestamp()) if now is not None else time.time
    pacer = LedgerPacer(ledger_key, weight=weight, caller=caller, timeout_s=60.0, clock=pacer_clock)
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        resp = http_retry.get_with_retry(
            gated,
            url,
            params=params,
            headers=headers,
            retries=2,
            base=1.0,
            timeout=15.0,
            retry_statuses=_RETRY_STATUSES,
            sleep=sleep_fn,
            pacer=pacer,
            method=method,
            json=json_body,
        )
    except LedgerRefused:
        raise SourceStopped("budget")
    except httpx.HTTPError:
        return None
    finally:
        if own:
            gated.close()

    if resp.status_code == 418:
        source_halt.halt(halt_source, now=now_dt, reason="http-418")
        raise SourceStopped("http-418")
    if resp.status_code == 429:
        source_halt.halt(halt_source, now=now_dt, reason="http-429")
        raise SourceStopped("http-429")
    if _used_weight_exceeded(resp):
        raise SourceStopped("budget")
    if resp.status_code != 200 or not _is_json_response(resp):
        return None
    try:
        return resp.json()
    except ValueError:
        return None


# --- Binance parsers ---


def parse_open_interest_hist(
    payload: object,
    today: date,
    *,
    day_offset: int | None = None,
) -> dict[date, tuple[float, float]] | None:
    """Parse Binance `openInterestHist` list into `{day: (usd_oi, base_contracts)}`."""
    if not isinstance(payload, list):
        return None
    offset = BINANCE_OI_DAY_OFFSET if day_offset is None else int(day_offset)
    out: dict[date, tuple[float, float]] = {}
    for row in payload:
        if not isinstance(row, dict):
            continue
        try:
            ts_ms = int(row["timestamp"])
            usd_val = float(row["sumOpenInterestValue"])
            base_val = float(row["sumOpenInterest"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (math.isfinite(usd_val) and usd_val > 0.0 and math.isfinite(base_val) and base_val > 0.0):
            continue
        d = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).date() - timedelta(days=offset)
        if d >= today:
            continue
        out[d] = (usd_val, base_val)
    return out


def parse_ratio_hist(
    payload: object,
    today: date,
    *,
    value_key: str,
    day_offset: int | None = None,
) -> dict[date, float] | None:
    """Parse Binance 1d ratio list (`buySellRatio` or `longShortRatio`) into `{day: value}`."""
    if not isinstance(payload, list):
        return None
    offset = BINANCE_OI_DAY_OFFSET if day_offset is None else int(day_offset)
    out: dict[date, float] = {}
    for row in payload:
        if not isinstance(row, dict):
            continue
        try:
            ts_ms = int(row["timestamp"])
            val = float(row[value_key])
        except (KeyError, TypeError, ValueError):
            continue
        if not (math.isfinite(val) and val > 0.0):
            continue
        d = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).date() - timedelta(days=offset)
        if d >= today:
            continue
        out[d] = val
    return out


def parse_premium_index(payload: object) -> dict[str, float | None] | None:
    """Parse Binance `premiumIndex` list into `{usdt_symbol: last_funding_rate | None}`."""
    if not isinstance(payload, list):
        return None
    out: dict[str, float | None] = {}
    for row in payload:
        if not isinstance(row, dict):
            continue
        sym = str(row.get("symbol") or "").strip().upper()
        if not sym.endswith("USDT"):
            continue
        rate: float | None = None
        raw = row.get("lastFundingRate")
        if raw is not None:
            try:
                v = float(raw)
                if math.isfinite(v):
                    rate = v
            except (TypeError, ValueError):
                rate = None
        out[sym] = rate
    return out


# --- Binance fetchers ---


def fetch_premium_index(
    *,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    notes: list[str] | None = None,
) -> dict[str, float | None] | None:
    payload = _fetch_json(
        source_id=BINANCE_SOURCE_ID,
        url=BINANCE_PREMIUM_INDEX_URL,
        ledger_key=FAPI_KEY,
        weight=PREMIUM_WEIGHT,
        client=client,
        sleep=sleep,
        now=now,
        deadline=deadline,
        monotonic=monotonic,
        notes=notes,
    )
    if payload is None:
        return None
    return parse_premium_index(payload)


def fetch_oi_hist(
    symbol: str,
    limit: int,
    today: date,
    *,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    day_offset: int | None = None,
    notes: list[str] | None = None,
) -> dict[date, tuple[float, float]] | None:
    payload = _fetch_json(
        source_id=BINANCE_SOURCE_ID,
        url=BINANCE_OI_HIST_URL,
        ledger_key=FUTURES_DATA_KEY,
        weight=1,
        params={"symbol": symbol, "period": "1d", "limit": int(limit)},
        client=client,
        sleep=sleep,
        now=now,
        deadline=deadline,
        monotonic=monotonic,
        notes=notes,
    )
    if payload is None:
        return None
    return parse_open_interest_hist(payload, today, day_offset=day_offset)


def fetch_taker_ratio(
    symbol: str,
    limit: int,
    today: date,
    *,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    day_offset: int | None = None,
    notes: list[str] | None = None,
) -> dict[date, float] | None:
    payload = _fetch_json(
        source_id=BINANCE_SOURCE_ID,
        url=BINANCE_TAKER_RATIO_URL,
        ledger_key=FUTURES_DATA_KEY,
        weight=1,
        params={"symbol": symbol, "period": "1d", "limit": int(limit)},
        client=client,
        sleep=sleep,
        now=now,
        deadline=deadline,
        monotonic=monotonic,
        notes=notes,
    )
    if payload is None:
        return None
    return parse_ratio_hist(payload, today, value_key="buySellRatio", day_offset=day_offset)


def fetch_long_short_ratio(
    symbol: str,
    limit: int,
    today: date,
    *,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    day_offset: int | None = None,
    notes: list[str] | None = None,
) -> dict[date, float] | None:
    payload = _fetch_json(
        source_id=BINANCE_SOURCE_ID,
        url=BINANCE_LONG_SHORT_URL,
        ledger_key=FUTURES_DATA_KEY,
        weight=1,
        params={"symbol": symbol, "period": "1d", "limit": int(limit)},
        client=client,
        sleep=sleep,
        now=now,
        deadline=deadline,
        monotonic=monotonic,
        notes=notes,
    )
    if payload is None:
        return None
    return parse_ratio_hist(payload, today, value_key="longShortRatio", day_offset=day_offset)


# --- Hyperliquid parser and fetcher ---


@dataclass(frozen=True)
class HlAssetCtx:
    name: str
    open_interest: float
    oracle_px: float
    funding: float | None
    day_ntl_vlm: float | None


def parse_hl_meta_and_ctxs(payload: object) -> dict[str, HlAssetCtx] | None:
    """Parse Hyperliquid `metaAndAssetCtxs` `[meta, ctxs]` into `{name: HlAssetCtx}`."""
    if not isinstance(payload, list) or len(payload) != 2:
        return None
    meta, ctxs = payload[0], payload[1]
    if not isinstance(meta, dict) or not isinstance(ctxs, list):
        return None
    universe = meta.get("universe")
    if not isinstance(universe, list) or len(universe) != len(ctxs):
        return None
    out: dict[str, HlAssetCtx] = {}
    for item, ctx in zip(universe, ctxs):
        if not isinstance(item, dict) or not isinstance(ctx, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name or ":" in name or item.get("isDelisted") is True:
            continue
        try:
            oi = float(ctx["openInterest"])
            px = float(ctx["oraclePx"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (math.isfinite(oi) and oi > 0.0 and math.isfinite(px) and px > 0.0):
            continue
        funding: float | None = None
        if ctx.get("funding") is not None:
            try:
                fv = float(ctx["funding"])
                if math.isfinite(fv):
                    funding = fv
            except (TypeError, ValueError):
                funding = None
        day_vlm: float | None = None
        if ctx.get("dayNtlVlm") is not None:
            try:
                vv = float(ctx["dayNtlVlm"])
                if math.isfinite(vv) and vv > 0.0:
                    day_vlm = vv
            except (TypeError, ValueError):
                day_vlm = None
        out[name] = HlAssetCtx(
            name=name,
            open_interest=oi,
            oracle_px=px,
            funding=funding,
            day_ntl_vlm=day_vlm,
        )
    return out


def fetch_hl_ctx(
    *,
    client: httpx.Client | None = None,
    sleep=None,
    now: datetime | None = None,
    deadline: float | None = None,
    monotonic: Callable[[], float] | None = None,
    notes: list[str] | None = None,
) -> dict[str, HlAssetCtx] | None:
    payload = _fetch_json(
        source_id=HL_SOURCE_ID,
        url=HL_INFO_URL,
        ledger_key=HL_KEY,
        weight=HL_META_WEIGHT,
        method="POST",
        json_body={"type": "metaAndAssetCtxs"},
        client=client,
        sleep=sleep,
        now=now,
        deadline=deadline,
        monotonic=monotonic,
        notes=notes,
    )
    if payload is None:
        return None
    return parse_hl_meta_and_ctxs(payload)
