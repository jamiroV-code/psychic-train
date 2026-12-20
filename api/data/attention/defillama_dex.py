"""DefiLlama daily DEX volume context collector for `dex_volume_ctx` (P1c, C-7, C-8).

Reuses each coin's saved DefiLlama choice (`defillama.saved_choice`). Stores closed
UTC days only via `web_evidence.commit_points(..., positive=True)` with
`method="defillama-dex-volume"`. Stored as context only, never weighted.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import httpx

from api.data.attention import defillama, source_halt, store, web_evidence, web_queries
from api.data.pair_trading import budget, sources as pt_sources
from api.scripts import social_gate

STORE_NAME = "dex_volume_ctx"
SYSTEM_ID = "attention_dex_volume_ctx"
SOURCE_ID = "defillama-dex-volume"
BUDGET_HOST = "api.llama.fi"
HALT_SOURCE = "defillama_dex_volume"
METHOD = "defillama-dex-volume"
PROVIDER = "defillama"
BASE = "https://api.llama.fi"
TIMEOUT = 15.0


@dataclass(frozen=True)
class DexVolumeResult:
    written: int
    coins: int
    skipped: int
    errors: int = 0
    stopped: str = "none"
    samples: tuple[tuple[str, str], ...] = ()


def _dex_path(kind: str, name: str) -> str:
    return f"/summary/dexs/{quote(name)}" if kind == "protocol" else f"/overview/dexs/{quote(name)}"


def _day(ts: int | float) -> date:
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).date()


def _parse_chart(chart: object, today: date) -> list[tuple[date, float]]:
    if not isinstance(chart, list):
        return []
    by_day: dict[date, float] = {}
    for entry in chart:
        if not isinstance(entry, (list, tuple)) or len(entry) < 2:
            continue
        raw_ts, raw_val = entry[0], entry[1]
        if raw_val is None or isinstance(raw_val, bool):
            continue
        try:
            d = _day(raw_ts)
            val = float(raw_val)
        except (TypeError, ValueError, OverflowError, OSError):
            continue
        if d >= today or not math.isfinite(val) or val <= 0:
            continue
        by_day[d] = val
    return sorted(by_day.items())


def collect_for_symbols(
    symbols: Iterable[str],
    *,
    client: httpx.Client,
    today: date,
    now: datetime | None = None,
    toggles_path: Path | None = None,
    disabled_env: str | None = None,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
    pace_seconds: float = 0.0,
) -> DexVolumeResult:
    """Collect closed daily DEX volume into `dex_volume_ctx` for `symbols`."""
    cleaned = list(dict.fromkeys(str(s).strip().upper() for s in symbols if str(s).strip()))
    enabled, reason = social_gate.source_enabled(
        SYSTEM_ID,
        toggles_path=toggles_path,
        disabled_env=disabled_env,
    )
    if not enabled or not pt_sources.permits(SOURCE_ID, "collect"):
        return DexVolumeResult(written=0, coins=0, skipped=len(cleaned), stopped=reason or "disabled")

    now_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    clk = clock or time.time
    slp = sleep or time.sleep
    yesterday = today - timedelta(days=1)

    written = 0
    coins = 0
    skipped = 0
    errors = 0
    stopped = "none"
    made_request = False
    samples: list[tuple[str, str]] = []

    for sym in cleaned:
        halted, hreason = source_halt.is_halted(HALT_SOURCE, now_utc)
        if halted:
            stopped = hreason or "halted"
            break

        choice = defillama.saved_choice(sym)
        if not choice or not choice.get("kind") or not choice.get("name"):
            skipped += 1
            continue

        existing = store.read_points(STORE_NAME, sym)
        if existing and existing[-1][0] >= yesterday:
            skipped += 1
            continue

        grant = budget.acquire(BUDGET_HOST, 1, caller="defillama_dex", timeout_s=5.0, clock=clk, sleep=slp)
        if isinstance(grant, budget.Refused):
            stopped = "budget"
            break

        if made_request and pace_seconds > 0:
            slp(pace_seconds)
        made_request = True

        url = BASE + _dex_path(str(choice["kind"]), str(choice["name"]))
        try:
            resp = client.get(
                url,
                params={"dataType": "dailyVolume"},
                headers={"User-Agent": web_queries.HONEST_USER_AGENT},
                timeout=TIMEOUT,
            )
        except httpx.HTTPError as exc:
            errors += 1
            samples.append((sym, f"fetch-failed: {type(exc).__name__}"))
            continue

        budget.report(BUDGET_HOST, used_weight_header=None, status=resp.status_code, clock=clk)
        if resp.status_code == 402:
            source_halt.halt(HALT_SOURCE, now_utc, reason="http-402")
            stopped = "http-402"
            break
        if resp.status_code in (418, 429):
            hcode = f"http-{resp.status_code}"
            source_halt.halt(HALT_SOURCE, now_utc, reason=hcode)
            stopped = hcode
            break
        if 400 <= resp.status_code < 500:
            skipped += 1
            continue
        if resp.status_code != 200:
            if resp.status_code >= 500 and not existing:
                # DefiLlama answers 500 "Internal server error" for a chain with no DEX volume (CosmosHub, Litecoin,
                # checked 20-12-26). With nothing stored yet that means no DEX data, not a failed coin.
                skipped += 1
                continue
            errors += 1
            samples.append((sym, f"fetch-failed: HTTP {resp.status_code}"))
            continue

        try:
            payload = resp.json()
        except ValueError:
            errors += 1
            samples.append((sym, "fetch-failed: invalid JSON"))
            continue

        pts = _parse_chart(payload.get("totalDataChart") if isinstance(payload, dict) else None, today)
        if not pts:
            skipped += 1
            continue

        rows = [(d, val, d < yesterday, PROVIDER, {}) for d, val in pts]
        w = web_evidence.commit_points(STORE_NAME, sym, rows, now=now_utc, method=METHOD, positive=True)
        written += w
        if w > 0:
            coins += 1

    return DexVolumeResult(
        written=written,
        coins=coins,
        skipped=skipped,
        errors=errors,
        stopped=stopped,
        samples=tuple(samples),
    )
