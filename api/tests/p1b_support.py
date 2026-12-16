"""Shared test helpers and `p1b_env` fixture for P1b voice-source tests (WP0 step 3)."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import llm_onboarding_overlay as ov, universe_store
from api.data.pair_trading import sources as pt_sources


class FakeClock:
    """Deterministic monotonic/epoch clock for ledger pacing tests (zero real sleeps)."""

    def __init__(self, start: float = 1_797_294_600.0) -> None:
        # Default: 2026-12-15T00:30:00Z
        self._now = float(start)
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self._now

    def time(self) -> float:
        return self._now

    def monotonic(self) -> float:
        return self._now

    def sleep(self, dt: float) -> None:
        d = max(0.0, float(dt))
        self.slept.append(d)
        self._now += d

    def advance(self, dt: float) -> None:
        self._now += float(dt)

    def utc(self) -> datetime:
        return datetime.fromtimestamp(self._now, tz=timezone.utc)


_P1B_SOURCE_IDS = frozenset({"telegram-preview", "news-feeds", "discourse-forums", "hn-algolia",
                             "binance-vision-archive", "defillama-dex-volume"})  # + P1c rows (OH-P1c-1)


def approve_rows(
    tmp_path: Path,
    monkeypatch,
    ids: Iterable[str],
    *,
    status: str = "approved",
    collect: bool = True,
    filename: str = "sources.json",
) -> Path:
    """Copy the real committed `sources.json`, update `ids` (other P1b rows start pending), and set `PAIR_TRADING_SOURCES_PATH`."""
    id_set = set(ids)
    doc = json.loads(Path(pt_sources.__file__).with_name("sources.json").read_text(encoding="utf-8"))
    for row in doc.get("sources", []):
        rid = row.get("id")
        if rid in id_set:
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = bool(collect) if status == "approved" else False
            if status == "approved":
                row["approval"] = {
                    "status": "approved",
                    "date": "2026-12-15",
                    "scope": scope,
                    "record_ref": "test-p1b-approval",
                }
            else:
                row["approval"] = {
                    "status": status,
                    "date": None,
                    "scope": scope,
                    "record_ref": None,
                }
        elif rid in _P1B_SOURCE_IDS:
            scope = dict((row.get("approval") or {}).get("scope") or {})
            scope["collect"] = False
            row["approval"] = {
                "status": "pending",
                "date": None,
                "scope": scope,
                "record_ref": None,
            }
    dest = tmp_path / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv("PAIR_TRADING_SOURCES_PATH", str(dest))
    return dest


def counted_client(
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[httpx.Client, list[httpx.Request]]:
    """Return `(httpx.Client, calls)` recording every request handled by `MockTransport`."""
    calls: list[httpx.Request] = []

    def _wrap(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return handler(req)

    return httpx.Client(transport=httpx.MockTransport(_wrap), follow_redirects=False), calls


def write_universe(rows: list[dict], *, day: date = date(2026, 12, 15)) -> None:
    """Write a real universe snapshot via `universe_store.write_snapshot`."""
    universe_store.write_snapshot(day.isoformat(), rows)


def write_lists(
    *,
    telegram: Mapping | None = None,
    news: Mapping | None = None,
) -> ov.ApplyResult:
    """Write approved Telegram and/or news list overlays via real `ov.apply_all`."""
    changes: dict[str, dict] = {}
    if telegram is not None:
        changes[ov.TELEGRAM_CHANNELS] = dict(telegram)
    if news is not None:
        changes[ov.NEWS_SOURCES] = dict(news)
    return ov.apply_all(changes)


def set_toggle(
    tmp_path: Path,
    monkeypatch,
    system_id: str | Iterable[str],
    *,
    enabled: bool = True,
) -> Path:
    """Write a temp `system_toggles.json` enabling/disabling one or more system ids."""
    p = tmp_path / "system_toggles.json"
    cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    ids = [system_id] if isinstance(system_id, str) else list(system_id)
    for sid in ids:
        cur[sid] = bool(enabled)
    p.write_text(json.dumps(cur), encoding="utf-8")
    monkeypatch.setattr("api.data.dataset_registry.default_toggles_path", lambda: p)
    return p


@pytest.fixture
def p1b_env(isolated_cache, tmp_path, monkeypatch):
    """Per-test isolation for P1b: temp cache, 32-byte salt file, temp sources.json, empty overlay root."""
    salt_file = tmp_path / "p1b-test-salt"
    salt_file.write_bytes(b"p1b-test-salt-32-bytes-012345678")
    monkeypatch.setenv("SCREENER_REDDIT_SALT_FILE", str(salt_file))
    # Point PAIR_TRADING_SOURCES_PATH at a temp copy of the real committed file
    approve_rows(tmp_path, monkeypatch, (), filename="sources_default.json")
    return tmp_path
