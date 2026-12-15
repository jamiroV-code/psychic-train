"""Owner-run read-only P-06 Binance & Hyperliquid futures probe (Pin 2; no key, no file write)."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone

import httpx

USER_AGENT = "my-site-p06-probe/1.0 (+https://github.com/jamiroV-code/psychic-train)"
BINANCE_FAPI = "https://fapi.binance.com"
HYPERLIQUID_INFO = "https://api.hyperliquid.xyz/info"
WEIGHT_STOP_THRESHOLD = 1920

ALIAS_KEYS: tuple[str, ...] = (
    "KPEPE", "KSHIB", "KBONK", "KFLOKI", "KNEIRO", "KLUNC",
    "1000PEPE", "1000SHIB", "1000BONK", "1000FLOKI", "1000LUNC",
    "1000SATS", "1000RATS", "1000CAT", "1000CHEEMS", "1000XEC",
    "1MBABYDOGE", "1000000MOG",
)


def _stop_status(status: int) -> bool:
    return status in (418, 429) or status >= 500


def _mbx_headers(headers: httpx.Headers) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower().startswith("x-mbx-")}


def _used_weight(headers: httpx.Headers) -> int | None:
    raw = headers.get("x-mbx-used-weight-1m")
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def main(
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    own = client is None
    cli = client or httpx.Client(timeout=20.0, headers={"User-Agent": USER_AGENT})
    try:
        now_utc = datetime.now(timezone.utc)
        today_str = now_utc.date().isoformat()
        first = True

        endpoints = (
            "/futures/data/openInterestHist",
            "/futures/data/takerlongshortRatio",
            "/futures/data/globalLongShortAccountRatio",
        )
        for ep in endpoints:
            for sym in ("BTCUSDT", "1000PEPEUSDT"):
                if not first:
                    sleep(1.0)
                first = False
                resp = cli.get(
                    f"{BINANCE_FAPI}{ep}",
                    params={"symbol": sym, "period": "1d", "limit": 5},
                    headers={"User-Agent": USER_AGENT},
                )
                if _stop_status(resp.status_code):
                    print(f"STOP {ep} {sym} status={resp.status_code}")
                    return 2
                used = _used_weight(resp.headers)
                if used is not None and used > WEIGHT_STOP_THRESHOLD:
                    print(f"STOP {ep} {sym} used_weight={used} > {WEIGHT_STOP_THRESHOLD}")
                    return 2
                if resp.status_code == 200:
                    try:
                        rows = resp.json()
                    except ValueError:
                        print(f"STOP {ep} {sym} non-json status={resp.status_code}")
                        return 2
                else:
                    rows = []
                if not isinstance(rows, list):
                    rows = []
                keys = sorted(rows[0].keys()) if rows and isinstance(rows[0], dict) else []
                stamps = [
                    datetime.fromtimestamp(int(r["timestamp"]) / 1000.0, tz=timezone.utc).isoformat()
                    for r in rows if isinstance(r, dict) and "timestamp" in r
                ]
                has_today = any(s.startswith(today_str) for s in stamps)
                print(
                    f"binance {ep} {sym}: status={resp.status_code} rows={len(rows)} keys={keys} "
                    f"stamps={stamps} has_today={has_today} call_utc={now_utc.isoformat()} "
                    f"mbx={_mbx_headers(resp.headers)}"
                )

        sleep(1.0)
        resp = cli.get(f"{BINANCE_FAPI}/fapi/v1/premiumIndex", headers={"User-Agent": USER_AGENT})
        if _stop_status(resp.status_code):
            print(f"STOP premiumIndex status={resp.status_code}")
            return 2
        used_after = _used_weight(resp.headers)
        if used_after is not None and used_after > WEIGHT_STOP_THRESHOLD:
            print(f"STOP premiumIndex used_weight={used_after} > {WEIGHT_STOP_THRESHOLD}")
            return 2
        if resp.status_code == 200:
            try:
                prem = resp.json()
            except ValueError:
                print(f"STOP premiumIndex non-json status={resp.status_code}")
                return 2
        else:
            prem = []
        if not isinstance(prem, list):
            prem = []
        prem_syms = {str(r.get("symbol", "")).upper() for r in prem if isinstance(r, dict)}
        prem_keys = sorted(prem[0].keys()) if prem and isinstance(prem[0], dict) else []
        print(
            f"binance premiumIndex: status={resp.status_code} count={len(prem)} keys={prem_keys} "
            f"mbx={_mbx_headers(resp.headers)}"
        )

        sleep(1.0)
        hl_resp = cli.post(
            HYPERLIQUID_INFO,
            json={"type": "metaAndAssetCtxs"},
            headers={"User-Agent": USER_AGENT},
        )
        if _stop_status(hl_resp.status_code):
            print(f"STOP hyperliquid metaAndAssetCtxs status={hl_resp.status_code}")
            return 2
        if hl_resp.status_code == 200:
            try:
                hl_body = hl_resp.json()
            except ValueError:
                print(f"STOP hyperliquid metaAndAssetCtxs non-json status={hl_resp.status_code}")
                return 2
        else:
            hl_body = []
        universe = (hl_body[0].get("universe") or []) if isinstance(hl_body, list) and len(hl_body) >= 2 and isinstance(hl_body[0], dict) else []
        ctxs = hl_body[1] if isinstance(hl_body, list) and len(hl_body) >= 2 and isinstance(hl_body[1], list) else []
        hl_names = {str(u.get("name", "")).upper(): i for i, u in enumerate(universe) if isinstance(u, dict)}
        ctx_keys = sorted(ctxs[0].keys()) if ctxs and isinstance(ctxs[0], dict) else []
        print(f"hyperliquid metaAndAssetCtxs: status={hl_resp.status_code} universe={len(universe)} ctx_keys={ctx_keys}")
        for target in ("BTC", "KPEPE"):
            idx = hl_names.get(target)
            if idx is not None and idx < len(ctxs):
                c = ctxs[idx]
                oi = float(c.get("openInterest") or 0.0)
                px = float(c.get("oraclePx") or 0.0)
                print(
                    f"hyperliquid {target}: openInterest={oi} oraclePx={px} oi_usd={oi * px:.2f} "
                    f"funding={c.get('funding')} dayNtlVlm={c.get('dayNtlVlm')}"
                )

        binance_aliases = [k for k in ALIAS_KEYS if f"{k}USDT" in prem_syms]
        hl_aliases = [k for k in ALIAS_KEYS if k in hl_names]
        print(f"aliases: binance={binance_aliases} hyperliquid={hl_aliases}")
        return 0
    finally:
        if own:
            cli.close()


if __name__ == "__main__":
    sys.exit(main())
