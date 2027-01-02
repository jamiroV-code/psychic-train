"""Owner-decision scenarios at the real HTTP and hand-over boundaries, temp stores only."""
from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import importlib
import json
import re

import pytest
from fastapi.testclient import TestClient

from api.analytics.perp import handover, series
from api.data.perp import confirmation_log as log, daily_store, textlog
from api.main import app
from api.tests.perp import fixture_models

UTC = dt.timezone.utc
EMPTY = {"status": "no confirmed perp reading", "entries": []}
ENTRY_KEYS = {"reading", "data_day", "confirmed_at_utc", "model_id", "model_name", "model_version"}


@pytest.fixture
def setup(monkeypatch):
    clock = [dt.datetime(2026, 1, 10, 12, tzinfo=UTC)]
    monkeypatch.setattr(series, "utc_now", lambda: clock[0])
    monkeypatch.setenv("SCREENER_PERP_MODEL_MODULES", "api.tests.perp.fixture_models")
    for venue, sid, value in (("Binance", "premium", "1"), ("Bybit", "open_interest", "80")):
        outcome = daily_store.append_daily(
            venue, "BTC", sid, [(dt.date(2026, 1, day), value, 1) for day in range(3, 10)], clock[0],
        )
        assert not outcome.problems
    with TestClient(app) as client:
        yield client, clock


def models(client):
    response = client.get("/api/perp/models")
    assert response.status_code == 200, response.text
    return response.json()


def item(client, model_id="fixture-one"):
    return next(value for value in models(client)["models"] if value["id"] == model_id)


def act(client, action, model_id="fixture-one", **changes):
    current = item(client, model_id)
    body = {"model_version": current["version"]}
    if action in {"confirm", "reject"}:
        body.update(reading=current["suggestion"]["reading"], data_day=current["suggestion"]["data_day"])
    body.update(changes)
    return client.post(f"/api/perp/models/{model_id}/{action}", json=body)


def next_day(clock, premium):
    day = clock[0].date()
    clock[0] += dt.timedelta(days=1)
    outcome = daily_store.append_daily("Binance", "BTC", "premium", [(day, str(premium), 1)], clock[0])
    assert outcome.written == 1 and not outcome.problems


def test_empty_registry_never_invents_a_reading(monkeypatch):
    monkeypatch.delenv("SCREENER_PERP_MODEL_MODULES", raising=False)
    with TestClient(app) as client:
        assert client.get("/api/perp/handover").json() == EMPTY
        assert client.get("/api/perp/models").json() == {"history_status": "empty", "torn_tail": 0, "models": []}
        assert client.get("/api/perp/history").json() == []
    assert not log.log_path().exists()


def test_suggestion_confirmation_approval_withdraw_and_restart(setup):
    client, clock = setup
    assert item(client)["state"] == "pending"
    assert client.get("/api/perp/handover").json() == EMPTY
    assert act(client, "confirm").json() == {"status": "ok", "appended": True}
    assert item(client)["state"] == "confirmed"
    assert client.get("/api/perp/handover").json() == EMPTY
    assert act(client, "approve").status_code == 200
    confirmed = client.get("/api/perp/handover").json()
    assert confirmed["status"] == "confirmed" and len(confirmed["entries"]) == 1
    assert set(confirmed["entries"][0]) == ENTRY_KEYS
    assert confirmed["entries"][0]["reading"] == "mora"
    assert confirmed["entries"][0]["data_day"] == "2026-01-09"
    next_day(clock, -1)
    assert item(client)["state"] == "pending"
    assert client.get("/api/perp/handover").json() == confirmed
    importlib.reload(handover)
    assert handover.build_handover() == confirmed
    assert act(client, "withdraw").status_code == 200
    assert client.get("/api/perp/handover").json() == EMPTY
    assert item(client)["last_confirmed"]["reading"] == "mora"
    history = client.get("/api/perp/history").json()
    assert [row["event"] for row in history] == ["withdraw", "approve", "confirm"]


def test_multiple_changed_suggestions_do_not_move_confirmation(setup, monkeypatch):
    client, clock = setup
    words = ("mora", "sela", "tevo", "nori")
    spec = replace(fixture_models.MODELS[0], signal_range=words,
                   calculate=lambda frame: words[int(frame[("Binance", "premium")].iloc[-1]) - 1])
    monkeypatch.setattr(fixture_models, "MODELS", (spec,))
    assert act(client, "confirm").status_code == act(client, "approve").status_code == 200
    confirmed = handover.build_handover()
    for value, word in ((2, "sela"), (3, "tevo"), (4, "nori")):
        next_day(clock, value)
        current = item(client)
        assert current["state"] == "pending" and current["suggestion"]["reading"] == word
        assert handover.build_handover() == confirmed


def test_rejection_quiet_until_output_changes_and_returns(setup):
    client, clock = setup
    assert act(client, "reject").status_code == 200
    quiet = item(client)
    assert quiet["state"] == "rejected-quiet"
    assert quiet["quiet_rejection"]["reading"] == "mora"
    assert handover.build_handover() == EMPTY
    next_day(clock, -1)
    assert item(client)["state"] == "pending"
    next_day(clock, 1)
    assert item(client)["suggestion"]["reading"] == "mora"
    assert item(client)["state"] == "pending"
    assert item(client)["quiet_rejection"] is None
    assert handover.build_handover() == EMPTY


def test_rejection_never_overwrites_an_approved_confirmation(setup):
    client, clock = setup
    assert act(client, "confirm").status_code == act(client, "approve").status_code == 200
    confirmed = handover.build_handover()
    next_day(clock, -1)
    assert act(client, "reject").status_code == 200
    assert item(client)["state"] == "rejected-quiet"
    assert handover.build_handover() == confirmed


def test_model_independence_and_removed_model_exclusion(setup, monkeypatch):
    client, _ = setup
    first, second = fixture_models.MODELS
    monkeypatch.setattr(fixture_models, "MODELS", (first,))
    assert act(client, "confirm").status_code == act(client, "approve").status_code == 200
    before = item(client)
    confirmed = handover.build_handover()
    monkeypatch.setattr(fixture_models, "MODELS", (first, second))
    assert act(client, "confirm", second.id).status_code == act(client, "approve", second.id).status_code == 200
    assert item(client) == before
    monkeypatch.setattr(fixture_models, "MODELS", (first,))
    assert item(client) == before and handover.build_handover() == confirmed
    monkeypatch.setattr(fixture_models, "MODELS", ())
    assert handover.build_handover() == EMPTY


def test_version_approval_preserves_confirmation_and_reapproval_is_new(setup, monkeypatch):
    client, _ = setup
    assert act(client, "confirm").status_code == act(client, "approve").status_code == 200
    before = handover.build_handover()
    monkeypatch.setattr(fixture_models, "MODELS", tuple(replace(model, version="2") for model in fixture_models.MODELS))
    current = item(client)
    assert current["approved"] and current["approved_older_version"]
    assert current["approved_version"] == "1" and current["last_confirmed"]["older_version"]
    assert handover.build_handover() == before
    assert act(client, "approve").json()["appended"] is True
    assert act(client, "approve").json()["appended"] is False
    assert item(client)["approved_version"] == "2" and not item(client)["approved_older_version"]
    assert len(log.read().records) == 3
    assert act(client, "withdraw").status_code == 200
    assert handover.build_handover() == EMPTY
    assert item(client)["last_confirmed"]["model_version"] == "1"


def test_old_version_rejection_does_not_silence_new_version(setup, monkeypatch):
    client, _ = setup
    assert act(client, "reject").status_code == 200
    monkeypatch.setattr(fixture_models, "MODELS", tuple(replace(model, version="2") for model in fixture_models.MODELS))
    assert item(client)["state"] == "pending"


@pytest.mark.parametrize("changes", [{"reading": "sela"}, {"data_day": "2026-01-08"}, {"model_version": "obsolete"}])
def test_stale_decision_refused_without_history_change(setup, changes):
    client, _ = setup
    assert act(client, "confirm").status_code == 200
    before = log.log_path().read_bytes()
    response = act(client, "confirm", **changes)
    assert response.status_code == 409
    assert log.log_path().read_bytes() == before


@pytest.mark.parametrize("headers,body,status", [
    ({}, b'{"model_version":"1"}', 415),
    ({"Content-Type": "text/plain"}, b'{"model_version":"1"}', 415),
    ({"Content-Type": "application/json"}, b'', 422),
    ({"Content-Type": "application/json"}, b'{"model_version":"1","unexpected":true}', 422),
])
def test_json_body_required_without_writes(setup, headers, body, status):
    client, _ = setup
    assert act(client, "confirm").status_code == 200
    before = log.log_path().read_bytes()
    response = client.post("/api/perp/models/fixture-one/approve", content=body, headers=headers)
    assert response.status_code == status
    assert log.log_path().read_bytes() == before


def test_json_charset_and_repeated_http_confirm_are_idempotent(setup):
    client, _ = setup
    body = {"reading": "mora", "data_day": "2026-01-09", "model_version": "1"}
    response = client.post("/api/perp/models/fixture-one/confirm", content=json.dumps(body),
                           headers={"Content-Type": "application/json; charset=utf-8"})
    assert response.status_code == 200
    before = log.log_path().read_bytes()
    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(lambda _: client.post("/api/perp/models/fixture-one/confirm", json=body), range(20)))
    assert all(response.status_code == 200 and response.json()["appended"] is False for response in responses)
    assert log.log_path().read_bytes() == before and len(log.read().records) == 1


def test_requests_of_one_program_wait_in_line(setup, monkeypatch):
    """The lock file waits two seconds and has no order. Here each holds it for so long that without a line most would be refused."""
    client, _ = setup
    body = {"reading": "mora", "data_day": "2026-01-09", "model_version": "1"}
    real = log.textlog.locked
    monkeypatch.setattr(log.textlog, "locked", lambda path, *, wait_seconds, **kw: real(path, wait_seconds=0, **kw))
    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(lambda _: client.post("/api/perp/models/fixture-one/confirm", json=body).status_code, range(24)))
    assert set(codes) == {200} and len(log.read().records) == 1


@pytest.mark.parametrize("model_id", ["unknown", "..", "bad%2Fname"])
def test_invalid_identity_before_log_path(setup, monkeypatch, model_id):
    client, _ = setup
    def forbidden():
        raise AssertionError("unknown model reached log path")
    monkeypatch.setattr(log, "log_path", forbidden)
    response = client.post(f"/api/perp/models/{model_id}/approve", json={"model_version": "1"})
    assert response.status_code in {404, 422}


def test_bad_date_eth_query_and_unknown_query_rejected_before_log(setup, monkeypatch):
    client, _ = setup
    def forbidden():
        raise AssertionError("invalid request reached log")
    monkeypatch.setattr(log, "log_path", forbidden)
    assert client.post("/api/perp/models/fixture-one/confirm", json={
        "reading": "mora", "data_day": "2026-1-9", "model_version": "1",
    }).status_code == 422
    assert client.get("/api/perp/models?symbol=ETH").status_code == 422
    assert client.get("/api/perp/history?extra=1").status_code == 422
    assert client.get("/api/perp/handover?extra=1").status_code == 422


def test_unreadable_history_is_distinct_and_blocks_every_write(setup):
    client, _ = setup
    assert act(client, "confirm").status_code == act(client, "approve").status_code == 200
    path = log.log_path()
    raw = path.read_bytes()
    path.write_bytes(raw.replace(b'"reading":"mora"', b'"reading":"sela"', 1))
    before = path.read_bytes()
    assert handover.build_handover() == {"status": "history unreadable", "entries": []}
    assert models(client)["history_status"] == "unreadable"
    for action in ("confirm", "reject", "approve", "withdraw"):
        assert act(client, action).status_code == 409
        assert path.read_bytes() == before
    assert client.get("/api/perp/history").status_code == 409


def test_torn_tail_is_reported_and_append_preserves_prefix(setup):
    client, _ = setup
    assert act(client, "confirm").status_code == 200
    path = log.log_path()
    with path.open("ab") as stream:
        stream.write(b'{"event":')
    before = path.read_bytes()
    assert models(client)["torn_tail"] == 1
    assert act(client, "approve").status_code == 200
    assert path.read_bytes().startswith(before)
    assert handover.build_handover()["entries"][0]["reading"] == "mora"
    assert log.read().torn_tail == 1 and len(log.read().records) == 2


def test_lock_refusal_maps_to_503_and_never_takes_over(setup):
    client, _ = setup
    assert act(client, "confirm").status_code == 200
    path = log.log_path()
    before = path.read_bytes()
    lock = textlog.lock_path(path)
    lock.write_text(json.dumps({"token": "left-behind", "started_utc": "2000-01-01T00:00:00Z"}))
    lock_before = lock.read_bytes()
    response = client.post("/api/perp/models/fixture-one/approve", json={"model_version": "1"})
    assert response.status_code == 503 and response.json()["detail"] == "lock-left-behind"
    assert path.read_bytes() == before and lock.read_bytes() == lock_before
    lock.unlink()


def test_insufficient_and_error_precede_confirmation_and_refuse_writes(setup, monkeypatch):
    client, clock = setup
    assert act(client, "confirm").status_code == 200
    current_models = fixture_models.MODELS
    monkeypatch.setattr(fixture_models, "MODELS", (replace(current_models[0], calculate=lambda frame: "not-in-range"),))
    assert item(client)["state"] == "error"
    assert act(client, "reject", reading="mora", data_day="2026-01-09").status_code == 409
    monkeypatch.setattr(fixture_models, "MODELS", current_models)
    clock[0] += dt.timedelta(days=4)
    assert item(client)["state"] == "insufficient"
    assert item(client)["suggestion"]["reason"] == "stale-input"
    assert act(client, "confirm", reading="mora", data_day="2026-01-09").status_code == 409
    assert item(client)["last_confirmed"]["reading"] == "mora"


def test_model_inputs_are_same_day_and_payloads_make_no_claim(setup):
    client, _ = setup
    body = models(client)
    first = body["models"][0]
    assert first["inputs"] == [{"series_id": "premium", "venue": "Binance", "value": 1.0,
                                "as_of_utc": "2026-01-10T00:00:00Z", "date": "2026-01-09"}]
    assert act(client, "confirm").status_code == act(client, "approve").status_code == 200
    banned = re.compile(r"\b(confidence|probabilit(y|ies)|edge|short(s|ing)?|leverage|\d+x|target|stop(-loss)?)\b", re.I)
    def scan(value):
        if isinstance(value, dict):
            return [text for key, child in value.items() for text in [str(key), *scan(child)]]
        if isinstance(value, list):
            return [text for child in value for text in scan(child)]
        return [value] if isinstance(value, str) else []
    assert not [text for text in scan([models(client), handover.build_handover()]) if banned.search(text)]


@pytest.mark.parametrize("change", ["version", "calculation", "remove", "name"])
def test_registry_is_reloaded_inside_confirmation_lock(setup, monkeypatch, change):
    client, _ = setup
    assert act(client, "confirm").status_code == 200
    before = log.log_path().read_bytes()
    original = log.append
    prior = fixture_models.MODELS
    def registry_changes_before_acquisition(event, *, check_current):
        if change == "remove":
            updated = ()
        else:
            fields = ({"version": "2"} if change == "version" else
                      {"name": "FIXTURE renamed"} if change == "name" else
                      {"calculate": lambda frame: "sela"})
            updated = (replace(prior[0], **fields),)
        monkeypatch.setattr(fixture_models, "MODELS", updated)
        return original(event, check_current=check_current)
    monkeypatch.setattr(log, "append", registry_changes_before_acquisition)
    response = client.post("/api/perp/models/fixture-one/confirm", json={
        "reading": "mora", "data_day": "2026-01-09", "model_version": "1",
    })
    assert response.status_code == (404 if change == "remove" else 409)
    assert log.log_path().read_bytes() == before


@pytest.mark.parametrize("history_state", ["ok", "torn", "damaged"])
def test_every_history_operation_preserves_the_existing_prefix(setup, history_state):
    client, _ = setup
    assert act(client, "confirm").status_code == act(client, "approve").status_code == 200
    path = log.log_path()
    if history_state == "torn":
        with path.open("ab") as stream:
            stream.write(b'{"event":')
    elif history_state == "damaged":
        path.write_bytes(path.read_bytes().replace(b'"reading":"mora"', b'"reading":"sela"', 1))
    body = {"reading": "mora", "data_day": "2026-01-09", "model_version": "1"}
    operations = [
        lambda: client.get("/api/perp/models"),
        lambda: client.get("/api/perp/history"),
        lambda: client.get("/api/perp/handover"),
        lambda: client.post("/api/perp/models/fixture-one/confirm", json=body),
        lambda: client.post("/api/perp/models/fixture-one/reject", json=body),
        lambda: client.post("/api/perp/models/fixture-one/approve", json={"model_version": "1"}),
        lambda: client.post("/api/perp/models/fixture-one/withdraw", json={"model_version": "1"}),
        log.read,
        lambda: log.main(["--verify"]),
    ]
    for operation in operations:
        before = path.read_bytes()
        operation()
        assert path.read_bytes().startswith(before)
        assert set(path.parent.iterdir()) == {path}
