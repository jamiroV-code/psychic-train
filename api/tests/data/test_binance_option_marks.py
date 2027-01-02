"""Step V V-0a: Binance option marks every 4 hours into a write-once archive (no network, fake answers)."""
from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from api.data import binance_option_marks_adapter as bom
from api.data import hl_archive
from api.data.dataset_registry import DatasetRegistry, REGISTRY
from api.data.freshness_supervisor import FreshnessSupervisor
from api.data.supervisor_store import SupervisorStore
from api.data.telegram_notifier import TelegramNotifier

UTC = timezone.utc
DAY_MS = 86_400_000


def at(day: int, hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, second, tzinfo=UTC)


def ms(t: datetime) -> int:
    return int(t.timestamp() * 1000)


SLOT = at(26, 4, 10)
MARK_FIELDS = {"markPrice": "1.0", "bidIV": "0.5", "askIV": "0.6", "markIV": "0.55", "delta": "0.25",
               "theta": "-1", "gamma": "0.001", "vega": "2", "highPriceLimit": "9", "lowPriceLimit": "0.1",
               "riskFreeInterest": "0.03"}


def option(symbol: str, underlying: str, expiry: datetime) -> dict:
    return {"symbol": symbol, "expiryDate": ms(expiry), "side": "CALL" if symbol.endswith("C") else "PUT",
            "strikePrice": "100000", "underlying": underlying, "unit": 1, "filters": [{"x": 1}],
            "initialMargin": "0.15", "priceScale": 4}


# Names carry the expiry day; Binance expires BTC and ETH options at 08:00 UTC.
EXP_SOON = datetime(2026, 12, 27, 8, 0, tzinfo=UTC)
EXP_99D = datetime(2027, 4, 4, 8, 0, tzinfo=UTC)    # 99 days 3 h 50 min after the 04:10 slot: kept
EXP_101D = datetime(2027, 4, 6, 8, 0, tzinfo=UTC)   # 101 days 3 h 50 min: dropped
EXP_PAST = datetime(2026, 12, 25, 8, 0, tzinfo=UTC)  # already expired: dropped
SYMBOLS = [
    option("BTC-261227-100000-C", "BTCUSDT", EXP_SOON),
    option("ETH-261227-3000-P", "ETHUSDT", EXP_SOON),
    option("BTC-270404-90000-P", "BTCUSDT", EXP_99D),
    option("BTC-270406-90000-C", "BTCUSDT", EXP_101D),
    option("ETH-261225-3000-C", "ETHUSDT", EXP_PAST),
    option("SOL-261227-200-C", "SOLUSDT", EXP_SOON),
]
KEPT = {"BTC-261227-100000-C", "ETH-261227-3000-P", "BTC-270404-90000-P"}


class FakeBinance:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.fail: dict[str, httpx.Response] = {}
        self.mark_body: object = [{"symbol": s["symbol"], **MARK_FIELDS} for s in SYMBOLS]

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.calls.append(path)
        assert request.url.host == "eapi.binance.com"
        if path in self.fail:
            return self.fail[path]
        if path == "/eapi/v1/mark":
            return httpx.Response(200, json=self.mark_body, headers={"x-mbx-used-weight-1m": "5"})
        if path == "/eapi/v1/exchangeInfo":
            return httpx.Response(200, json={"timezone": "UTC", "optionSymbols": SYMBOLS},
                                  headers={"x-mbx-used-weight-1m": "6"})
        return httpx.Response(404)

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)


def run(fake: FakeBinance, now: datetime) -> bom.Outcome:
    return bom.run(now, transport=fake.transport)


def archive_files() -> list[Path]:
    root = hl_archive.archive_root() / bom.DATASET
    return sorted(root.rglob("*.jsonl.gz")) if root.exists() else []


def read_lines(path: Path) -> list[dict]:
    side = json.loads(path.with_name(path.name + ".sha256.json").read_text())
    data = path.read_bytes()
    assert side["sha256"] == hashlib.sha256(data).hexdigest()
    assert side["schema"] == bom.SCHEMA
    lines = [json.loads(x) for x in gzip.decompress(data).splitlines()]
    assert side["records"] == len(lines)
    return lines


def seed_ledger(newest: datetime, lost: dict[str, str] | None = None) -> None:
    path = bom.ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": bom.SCHEMA, "newest_handled_utc": bom.iso(newest), "lost": lost or {}}))


def test_capture_writes_two_filtered_lines_once(isolated_cache):
    fake = FakeBinance()
    out = run(fake, at(26, 4, 10, 30))
    assert fake.calls == ["/eapi/v1/mark", "/eapi/v1/exchangeInfo"]
    assert (out.status, out.updated) == ("current", True)
    assert out.last_bar_utc == "2026-12-26T04:10:00Z" and out.expiry_utc == at(26, 8, 10)
    [path] = archive_files()
    assert path.relative_to(hl_archive.archive_root()).as_posix() == "direction_option_marks/2026/2026-12-26/04.jsonl.gz"
    mark, symbols = read_lines(path)
    assert {r["schema"] for r in (mark, symbols)} == {bom.SCHEMA}
    assert mark["request"]["path"] == "/eapi/v1/mark" and mark["request"]["filtered"] is True
    assert {r["symbol"] for r in mark["body"]} == KEPT
    assert all(r.keys() == {"symbol", *MARK_FIELDS} for r in mark["body"])
    assert {r["symbol"] for r in symbols["body"]} == KEPT
    assert all(tuple(r) == bom.SYMBOL_FIELDS for r in symbols["body"])

    before = path.read_bytes()
    again = run(fake, at(26, 4, 40))
    assert fake.calls == ["/eapi/v1/mark", "/eapi/v1/exchangeInfo"]
    assert (again.status, again.updated) == ("current", False)
    assert archive_files() == [path] and path.read_bytes() == before


@pytest.mark.parametrize("now, slot", [
    (at(26, 4, 10, 0), at(26, 4, 10)),
    (at(26, 4, 59, 59), at(26, 4, 10)),
    (at(26, 0, 9, 59), at(25, 20, 10)),
])
def test_slot_of(now, slot):
    assert bom.slot_of(now) == slot


@pytest.mark.parametrize("now, expiry", [(at(26, 4, 9, 59), at(26, 4, 10)), (at(26, 5, 0, 0), at(26, 8, 10))])
def test_outside_window_before_first_slot_is_waiting(isolated_cache, now, expiry):
    fake = FakeBinance()
    out = run(fake, now)
    assert fake.calls == []
    assert (out.status, out.updated, out.reason, out.expiry_utc) == ("current", False, "waiting_for_slot", expiry)
    assert out.permanent_gaps == []


def test_window_opens_at_ten_past(isolated_cache):
    fake = FakeBinance()
    run(fake, at(26, 4, 9, 59))
    assert run(fake, at(26, 4, 10, 0)).updated is True


@pytest.mark.parametrize("failure, cause", [
    (httpx.Response(503), "http-503"),
    (httpx.Response(200, content=b"<html>"), "bad_json"),
])
def test_retry_chain_then_lost(isolated_cache, failure, cause):
    fake = FakeBinance()
    fake.fail["/eapi/v1/mark"] = failure
    first = run(fake, at(26, 4, 10, 5))
    assert (first.status, first.reason, first.next_attempt_utc) == ("warning", f"slot_retry:{cause}", at(26, 4, 25))
    second = run(fake, at(26, 4, 25, 5))
    assert (second.status, second.next_attempt_utc) == ("warning", at(26, 4, 40))
    lost = run(fake, at(26, 4, 40, 5))
    assert (lost.status, lost.reason, lost.next_attempt_utc) == ("unavailable", f"slot_lost:{cause}", at(26, 8, 10))
    assert lost.action_required and "04:10" in lost.action_required
    assert lost.permanent_gaps == ["2026-12-26T04:10:00Z"]
    assert json.loads(bom.ledger_path().read_text())["lost"] == {"2026-12-26T04:10:00Z": f"slot_lost:{cause}"}
    assert archive_files() == []


def test_transport_error_is_retried(isolated_cache):
    def boom(request):
        raise httpx.ConnectError("down", request=request)

    out = bom.run(at(26, 4, 10, 5), transport=httpx.MockTransport(boom))
    assert (out.status, out.reason) == ("warning", "slot_retry:transport")


def test_429_and_418_lose_the_slot_at_once(isolated_cache):
    fake = FakeBinance()
    fake.fail["/eapi/v1/mark"] = httpx.Response(429)
    out = run(fake, at(26, 4, 10, 5))
    assert fake.calls == ["/eapi/v1/mark"]
    assert (out.status, out.reason, out.next_attempt_utc) == ("unavailable", "slot_lost:rate_limited", at(26, 8, 10))
    assert out.action_required
    fake.calls.clear()
    fake.fail["/eapi/v1/mark"] = httpx.Response(418, headers={"Retry-After": "36000"})
    banned = run(fake, at(26, 8, 10, 0))
    assert fake.calls == ["/eapi/v1/mark"]
    assert (banned.reason, banned.next_attempt_utc) == ("slot_lost:ip_banned", at(26, 18, 10))
    assert banned.permanent_gaps == ["2026-12-26T04:10:00Z", "2026-12-26T08:10:00Z"]
    fake.calls.clear()
    fake.fail.clear()
    during = run(fake, at(26, 12, 10, 5))  # a manual Retry or the next slot inside the 10-hour ban
    assert fake.calls == [] and during.reason == "slot_lost:ip_banned" and during.next_attempt_utc == at(26, 18, 10)
    after = run(fake, at(26, 20, 10, 5))  # after the ban: captures again, and reports 16:10, lost inside the ban
    assert after.updated and fake.calls == ["/eapi/v1/mark", "/eapi/v1/exchangeInfo"]
    assert json.loads(bom.ledger_path().read_text())["lost"]["2026-12-26T16:10:00Z"] == "slot_lost:ip_banned"


def test_451_stops_capture_until_marker_removed(isolated_cache):
    fake = FakeBinance()
    fake.fail["/eapi/v1/mark"] = httpx.Response(451)
    out = run(fake, at(26, 4, 10, 5))
    assert (out.status, out.reason) == ("unavailable", "region_blocked")
    assert "451" in out.action_required and "stopped.json" in out.action_required
    fake.calls.clear()
    later = run(fake, at(26, 8, 10, 5))
    assert fake.calls == [] and later.reason == "region_blocked"
    bom.stop_path().unlink()
    fake.fail.clear()
    resumed = run(fake, at(26, 12, 10, 5))
    assert resumed.status == "current"
    assert resumed.permanent_gaps == ["2026-12-26T04:10:00Z", "2026-12-26T08:10:00Z"]
    assert set(json.loads(bom.ledger_path().read_text())["lost"].values()) == {"region_blocked"}
    assert len(archive_files()) == 1


@pytest.mark.parametrize("response", [
    httpx.Response(401),
    httpx.Response(400, json={"code": -2014, "msg": "API-key format invalid."}),
])
def test_key_or_payment_demand_stops(isolated_cache, response):
    fake = FakeBinance()
    fake.fail["/eapi/v1/mark"] = response
    out = run(fake, at(26, 4, 10, 5))
    assert (out.status, out.reason) == ("unavailable", "key_or_payment_required")
    assert json.loads(bom.stop_path().read_text())["reason"] == "key_or_payment_required"
    fake.calls.clear()
    run(fake, at(26, 4, 25, 5))
    assert fake.calls == []


def test_terms_gate_refuses_without_request(isolated_cache, monkeypatch, tmp_path):
    from api.data.pair_trading import sources

    doc = json.loads(sources.DEFAULT_PATH.read_text(encoding="utf-8"))
    for row in doc["sources"]:
        if row["id"] == bom.SOURCE_ID:
            row["approval"] = {"status": "pending", "date": None, "record_ref": None,
                               "scope": {"collect": False, "retain": False, "display": False, "retain_raw": False}}
    path = tmp_path / "sources.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv(sources.ENV, str(path))
    fake = FakeBinance()
    out = run(fake, at(26, 4, 10, 5))
    assert fake.calls == [] and (out.status, out.reason) == ("unavailable", "not_approved")


def test_missed_slots_are_recorded_and_pruned(isolated_cache):
    seed_ledger(at(25, 20, 10), {"2026-12-18T04:10:00Z": "slot_lost:http-503"})
    fake = FakeBinance()
    out = run(fake, at(26, 8, 15))
    assert (out.status, out.reason, out.updated) == ("unavailable", "not_run", True)
    assert out.action_required and out.action_required.startswith("2 option-price slots lost")
    assert out.last_bar_utc == "2026-12-26T08:10:00Z" and out.next_attempt_utc == at(26, 12, 10)
    assert out.permanent_gaps == ["2026-12-26T00:10:00Z", "2026-12-26T04:10:00Z"]
    assert json.loads(bom.ledger_path().read_text())["lost"] == {
        "2026-12-26T00:10:00Z": "not_run", "2026-12-26T04:10:00Z": "not_run"}
    [path] = archive_files()
    assert path.name == "08.jsonl.gz"


def test_missed_slot_with_its_file_is_not_lost(isolated_cache):
    fake = FakeBinance()
    run(fake, at(26, 0, 10, 5))
    seed_ledger(at(25, 20, 10))
    out = run(fake, at(26, 4, 30))
    assert out.permanent_gaps == []


def test_exchange_info_failure_filters_by_symbol_name(isolated_cache):
    fake = FakeBinance()
    fake.fail["/eapi/v1/exchangeInfo"] = httpx.Response(503)
    out = run(fake, at(26, 4, 10, 5))
    assert (out.status, out.reason) == ("warning", "expiry_from_symbol")
    [path] = archive_files()
    [mark] = read_lines(path)
    assert mark["request"]["expiry_from"] == "symbol"
    assert {r["symbol"] for r in mark["body"]} == KEPT


@pytest.mark.parametrize("response, reason", [
    (httpx.Response(451), "region_blocked"),
    (httpx.Response(401), "key_or_payment_required"),
    (httpx.Response(400, json={"code": -2014, "msg": "API-key format invalid."}), "key_or_payment_required"),
])
def test_exchange_info_stop_keeps_the_slot_and_stops(isolated_cache, response, reason):
    fake = FakeBinance()
    fake.fail["/eapi/v1/exchangeInfo"] = response
    out = run(fake, at(26, 4, 10, 5))
    assert (out.status, out.reason, out.updated) == ("unavailable", reason, True)
    assert out.action_required and "stopped.json" in out.action_required
    assert out.next_attempt_utc == at(26, 8, 10) and out.last_bar_utc == "2026-12-26T04:10:00Z"
    assert json.loads(bom.stop_path().read_text())["reason"] == reason
    [path] = archive_files()
    assert {r["symbol"] for r in read_lines(path)[0]["body"]} == KEPT
    assert out.permanent_gaps == []
    fake.calls.clear()
    assert run(fake, at(26, 8, 10, 5)).reason == reason and fake.calls == []


def test_exchange_info_ban_keeps_the_slot_and_waits(isolated_cache):
    fake = FakeBinance()
    fake.fail["/eapi/v1/exchangeInfo"] = httpx.Response(418, headers={"Retry-After": "36000"})
    out = run(fake, at(26, 4, 10, 5))
    assert (out.status, out.reason, out.updated) == ("warning", "expiry_from_symbol:ip_banned", True)
    assert out.next_attempt_utc == at(26, 14, 10, 5) and out.expiry_utc == at(26, 14, 10, 5)
    assert len(archive_files()) == 1 and out.permanent_gaps == []
    assert not bom.stop_path().exists()
    fake.calls.clear()
    assert run(fake, at(26, 8, 10, 5)).reason == "slot_lost:ip_banned" and fake.calls == []


def test_shape_drift_archives_raw_body(isolated_cache):
    fake = FakeBinance()
    fake.mark_body = {"data": [{"sym": "BTC-261227-100000-C"}]}
    out = run(fake, at(26, 4, 10, 5))
    assert (out.status, out.reason) == ("warning", "shape_drift")
    assert fake.calls == ["/eapi/v1/mark"]
    [path] = archive_files()
    [line] = read_lines(path)
    assert line["request"]["filtered"] is False and line["body"] == fake.mark_body


def test_scope_guard_only_three_modules_name_the_dataset(tmp_path):
    api_root = Path(__file__).resolve().parents[2]
    # The war room names it in its list of series that are switched off, with the reason; it reads nothing of it.
    allowed = {"analytics/war_room/cycles.py", "data/binance_option_marks_adapter.py", "data/dataset_registry.py", "data/supervisor_adapters.py"}
    assert set(bom.modules_naming_dataset(api_root)) == allowed
    planted = tmp_path / "api"
    (planted / "data").mkdir(parents=True)
    (planted / "tests").mkdir()
    (planted / "data" / "x.py").write_text("NAME = 'direction_option_marks'\n")
    (planted / "tests" / "t.py").write_text("NAME = 'direction_option_marks'\n")
    assert bom.modules_naming_dataset(planted) == ["data/x.py"]


# --- through the supervisor (B2, B3, B4) ---------------------------------------------------------------------------

class Clock:
    def __init__(self, start: datetime) -> None:
        self.t0, self.now = start, start

    def utc(self) -> datetime:
        return self.now

    def mono(self) -> float:
        return 100.0 + (self.now - self.t0).total_seconds()


def supervisor(fake: FakeBinance, clock: Clock, sent: list[str]):
    from api.data import supervisor_adapters

    def telegram(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content)["text"])
        return httpx.Response(200, json={"ok": True})

    store = SupervisorStore()
    notifier = TelegramNotifier(store, bot_token="1:token", chat_id="42", transport=httpx.MockTransport(telegram))
    spec = REGISTRY.get(bom.DATASET)
    handler = lambda ctx: supervisor_adapters.direction_option_marks_result(bom.run(ctx.now_utc, transport=fake.transport))  # noqa: E731
    sup = FreshnessSupervisor(store=store, registry=DatasetRegistry((spec,)), notifier=notifier,
                              handlers={spec.handler_id: handler}, utc_clock=clock.utc, mono_clock=clock.mono,
                              priority_stagger_seconds=0.0)
    sup.initialize()
    return sup, store, notifier


def run_at(sup, clock: Clock, when: datetime) -> None:
    clock.now = when
    sup.step(wait=True)


def test_waiting_for_slot_records_no_fault(isolated_cache):
    fake, clock, sent = FakeBinance(), Clock(at(26, 2, 0)), []
    sup, store, notifier = supervisor(fake, clock, sent)
    run_at(sup, clock, at(26, 2, 0))
    clock.now = at(26, 3, 0)
    assert sup.enqueue_dataset(bom.DATASET, reason="manual")
    sup.step(wait=True)
    assert fake.calls == []
    assert notifier._get_alert_row(f"dataset:{bom.DATASET}") is None
    state = store.get_dataset_state(bom.DATASET)
    assert state is not None and state["status"] == "current" and state["consecutive_failures"] == 0
    assert sent == []


def test_lost_slot_alerts_at_once_in_quiet_hours_then_resolves(isolated_cache):
    fake, clock, sent = FakeBinance(), Clock(at(26, 0, 10, 5)), []
    fake.fail["/eapi/v1/mark"] = httpx.Response(503)
    sup, store, notifier = supervisor(fake, clock, sent)
    run_at(sup, clock, at(26, 0, 10, 5))
    run_at(sup, clock, at(26, 0, 25, 0))
    run_at(sup, clock, at(26, 0, 40, 0))
    row = notifier._get_alert_row(f"dataset:{bom.DATASET}")
    assert row is not None and row["severity"] == "urgent" and row["last_sent_utc"] is not None
    assert len(sent) == 1
    state = store.get_dataset_state(bom.DATASET)
    assert state is not None and state["status"] == "unavailable"
    assert state["next_attempt_utc"] == "2026-12-26T04:10:00Z"
    fake.fail.clear()
    run_at(sup, clock, at(26, 4, 10, 0))
    row = notifier._get_alert_row(f"dataset:{bom.DATASET}")
    assert row is not None and row["state"] == "inactive"
    assert len(sent) == 2 and sent[1].startswith("[RECOVERED]")
    state = store.get_dataset_state(bom.DATASET)
    assert state is not None and state["status"] == "current"


def test_rate_limited_slot_alerts_on_first_fault(isolated_cache):
    fake, clock, sent = FakeBinance(), Clock(at(26, 12, 10, 5)), []
    fake.fail["/eapi/v1/mark"] = httpx.Response(429)
    sup, _store, notifier = supervisor(fake, clock, sent)
    run_at(sup, clock, at(26, 12, 10, 5))
    row = notifier._get_alert_row(f"dataset:{bom.DATASET}")
    assert row is not None and row["last_sent_utc"] is not None
    assert len(sent) == 1
