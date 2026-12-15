"""Owner-run read-only P-05 DexScreener probe (Pin 1; no key, no file write, 1 s spacing)."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable

import httpx

USER_AGENT = "my-site-p05-probe/1.0 (+https://github.com/jamiroV-code/psychic-train)"
BASE_URL = "https://api.dexscreener.com"
EVM_CHAINS = frozenset({"ethereum", "bsc", "arbitrum", "optimism", "base", "polygon", "avalanche"})
LIQ_FLOOR_USD = 50_000.0

REFERENCE_TOKENS: tuple[tuple[str, str, str], ...] = (
    ("WETH", "ethereum", "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"),
    ("PEPE", "ethereum", "0x6982508145454Ce325dDbE47a25d4ec3d2311933"),
    ("JUP", "solana", "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"),
    ("CAKE", "bsc", "0x0E09FaBB73Bd3Ade0a17ECC321fD13a19e81cE82"),
)


def _same_addr(chain: str, a: str, b: str) -> bool:
    if chain in EVM_CHAINS:
        return a.lower() == b.lower()
    return a == b


def _rate_headers(headers: httpx.Headers) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in headers.items():
        low = k.lower()
        if any(tok in low for tok in ("limit", "remaining", "retry")):
            out[k] = v
    return out


def _summarize_pairs(chain: str, addr: str, pairs: list[dict]) -> tuple[int, int, int, float, set[str]]:
    base_matches = 0
    liq_matches = 0
    max_liq = 0.0
    addrs: set[str] = set()
    for p in pairs:
        if not isinstance(p, dict):
            continue
        base = (p.get("baseToken") or {}).get("address") or ""
        if _same_addr(chain, str(base), addr):
            base_matches += 1
            liq = float((p.get("liquidity") or {}).get("usd") or 0.0)
            if liq > max_liq:
                max_liq = liq
            if liq >= LIQ_FLOOR_USD:
                liq_matches += 1
                pa = p.get("pairAddress")
                if pa:
                    addrs.add(str(pa))
    return len(pairs), base_matches, liq_matches, max_liq, addrs


def _stop_status(status: int) -> bool:
    return status in (418, 429) or status >= 500


def _safe_json_list(resp: httpx.Response) -> list | None:
    if resp.status_code != 200:
        return []
    try:
        body = resp.json()
    except ValueError:
        return None
    return body if isinstance(body, list) else None


def main(
    *,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    own = client is None
    cli = client or httpx.Client(timeout=20.0, headers={"User-Agent": USER_AGENT})
    try:
        tp_addrs: dict[str, set[str]] = {}
        max_pool_count = 0
        first = True

        for sym, chain, addr in REFERENCE_TOKENS:
            if not first:
                sleep(1.0)
            first = False
            url = f"{BASE_URL}/token-pairs/v1/{chain}/{addr}"
            resp = cli.get(url, headers={"User-Agent": USER_AGENT})
            if _stop_status(resp.status_code):
                print(f"STOP token-pairs {sym} status={resp.status_code}")
                return 2
            pairs = _safe_json_list(resp)
            if pairs is None:
                print(f"STOP token-pairs {sym} non-json status={resp.status_code}")
                return 2
            n, base_n, liq_n, max_liq, addrs = _summarize_pairs(chain, addr, pairs)
            tp_addrs[sym] = addrs
            max_pool_count = max(max_pool_count, n)
            print(
                f"token-pairs {sym} ({chain}): status={resp.status_code} pairs={n} "
                f"base_match={base_n} liq50k={liq_n} max_liq={max_liq:.0f} headers={_rate_headers(resp.headers)}"
            )

        batch_calls = [
            ("ethereum", "WETH,PEPE", f"{REFERENCE_TOKENS[0][2]},{REFERENCE_TOKENS[1][2]}"),
            ("solana", "JUP", REFERENCE_TOKENS[2][2]),
            ("bsc", "CAKE", REFERENCE_TOKENS[3][2]),
        ]
        for chain, label, joined in batch_calls:
            sleep(1.0)
            url = f"{BASE_URL}/tokens/v1/{chain}/{joined}"
            resp = cli.get(url, headers={"User-Agent": USER_AGENT})
            if _stop_status(resp.status_code):
                print(f"STOP tokens {label} status={resp.status_code}")
                return 2
            pairs = _safe_json_list(resp)
            if pairs is None:
                print(f"STOP tokens {label} non-json status={resp.status_code}")
                return 2
            for sym, c, addr in REFERENCE_TOKENS:
                if c != chain:
                    continue
                n, base_n, liq_n, max_liq, addrs = _summarize_pairs(chain, addr, pairs)
                overlap = len(addrs & tp_addrs.get(sym, set()))
                total_tp = len(tp_addrs.get(sym, set()))
                print(
                    f"tokens {sym} ({chain}): status={resp.status_code} pairs={n} base_match={base_n} "
                    f"liq50k={liq_n} max_liq={max_liq:.0f} overlap={overlap}/{total_tp} "
                    f"headers={_rate_headers(resp.headers)}"
                )

        print(f"summary: max_pool_count={max_pool_count}")
        return 0
    finally:
        if own:
            cli.close()


if __name__ == "__main__":
    sys.exit(main())
