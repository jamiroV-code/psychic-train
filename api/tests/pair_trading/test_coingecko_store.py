"""Encrypted CoinGecko store (Phase 06 Stage 1, S1-CG1/CG4; REF 16.3-16.4). Fake codec except the DPAPI test."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone

import pytest

from api.data.pair_trading import coingecko_store as st
from api.tests.pair_trading.cg_fakes import FakeCodec, RaisingCodec

NOW = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)
C = FakeCodec()


@pytest.fixture(autouse=True)
def _fake_codec(monkeypatch):
    monkeypatch.setattr(st, "DEFAULT_CODEC", C)


def doc(n="1"):
    return {"rows": [{"id": "bitcoin", "circulating_supply": n}]}


def test_write_then_read_across_the_file_boundary_and_bytes_are_not_json():
    p = st.write("coingecko-supply", doc(), fetched_at=NOW)
    assert p.name == "20261127T120000Z.bin"
    raw = p.read_bytes()
    with pytest.raises(ValueError):
        json.loads(raw)
    assert b"bitcoin" not in raw
    (at, got) = st.newest("coingecko-supply")
    assert at == NOW and got.state == "ok" and got.value["rows"] == doc()["rows"]
    assert got.value["fetched_at"] == "2026-11-27T12:00:00Z"


def test_unreadable_file_reads_source_unavailable_and_stays():
    p = st.write("coingecko-supply", doc(), fetched_at=NOW)
    p.write_bytes(p.read_bytes()[:7])                       # truncated
    at, got = st.newest("coingecko-supply")
    assert (got.value, got.state, got.reason) == (None, "source-unavailable", "stored CoinGecko file unreadable")
    assert p.exists()
    p2 = st.write("coingecko-supply", doc(), fetched_at=NOW + timedelta(hours=1))
    assert st.newest("coingecko-supply", codec=RaisingCodec())[1].reason == "stored CoinGecko file unreadable"
    assert p2.exists()


def test_read_since_newest_first():
    for h in (0, 1, 2):
        st.write("coingecko-supply", doc(str(h)), fetched_at=NOW + timedelta(hours=h))
    got = st.read("coingecko-supply", NOW + timedelta(hours=1))
    assert [a for a, _ in got] == [NOW + timedelta(hours=2), NOW + timedelta(hours=1)]


def test_prune_boundaries_and_never_the_newest():
    old48 = st.write("coingecko-supply", doc(), fetched_at=NOW - timedelta(hours=48))
    old48s = st.write("coingecko-supply", doc(), fetched_at=NOW - timedelta(hours=48, seconds=1))
    assert st.prune("coingecko-supply", now=NOW) == 1
    assert old48.exists() and not old48s.exists()
    # the newest file is kept even when older than 48 h
    assert st.prune("coingecko-supply", now=NOW + timedelta(days=10)) == 0 and old48.exists()


def test_prune_removes_an_undecryptable_old_file_by_its_name():
    bad = st.write("coingecko-supply", doc(), fetched_at=NOW - timedelta(hours=50))
    bad.write_bytes(b"garbage")
    young_bad = st.write("coingecko-supply", doc(), fetched_at=NOW - timedelta(hours=47))
    young_bad.write_bytes(b"garbage")
    st.write("coingecko-supply", doc(), fetched_at=NOW)
    assert st.prune("coingecko-supply", now=NOW) == 1
    assert not bad.exists() and young_bad.exists()


def test_replace_newest_keeps_one_copy_per_key():
    st.replace_newest("coingecko-coin-profile", "bitcoin", {"id": "bitcoin"}, fetched_at=NOW)
    st.replace_newest("coingecko-coin-profile", "bitcoin", {"id": "bitcoin", "v": "2"},
                      fetched_at=NOW + timedelta(hours=23))
    files = list((st.root("coingecko-coin-profile") / "bitcoin").iterdir())
    assert len(files) == 1
    at, got = st.newest_key("coingecko-coin-profile", "bitcoin")
    assert at == NOW + timedelta(hours=23) and got.value["v"] == "2"
    assert st.keys("coingecko-coin-profile") == ["bitcoin"]


@pytest.mark.parametrize("age,state", [(timedelta(hours=24), "ok"), (timedelta(hours=24, seconds=1), "stale"),
                                       (timedelta(hours=24, milliseconds=1), "stale")])
def test_age_state_boundaries(age, state):
    obs = (NOW - age).isoformat().replace("+00:00", "Z")
    s, reason = st.age_state({"observed_at": obs, "fetched_at": None}, NOW)
    assert s == state and reason == ("" if state == "ok" else "CoinGecko value older than 24 h")
    s2, _ = st.age_state({"observed_at": None, "fetched_at": obs}, NOW)
    assert s2 == state
    assert st.age_state({"observed_at": obs, "kind": "dated-history"}, NOW) == ("ok", "")


def test_archive_codec_round_trip_and_damage():
    raw = st.encode_doc({"x": "1"})
    assert raw != json.dumps({"x": "1"}).encode() and st.decode_doc(raw).value == {"x": "1"}
    bad = st.decode_doc(raw[:5])
    assert (bad.value, bad.state, bad.reason) == (None, "source-unavailable", "stored CoinGecko file unreadable")


def test_never_writes_a_json_parsable_file():
    for i in range(3):
        st.write("coingecko-supply", doc(str(i)), fetched_at=NOW + timedelta(minutes=i))
    for p in st.root("coingecko-supply").rglob("*"):
        if p.is_file():
            with pytest.raises(ValueError):
                json.loads(p.read_bytes())


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI is Windows only")
def test_real_dpapi_round_trip(tmp_path):
    codec = st.DpapiCodec()
    plain = json.dumps({"rows": [{"id": "bitcoin"}]}).encode()
    blob = codec.encode(plain)
    (tmp_path / "x.bin").write_bytes(blob)
    assert blob != plain and plain not in blob
    assert codec.decode((tmp_path / "x.bin").read_bytes()) == plain
    with pytest.raises(OSError):
        codec.decode(b"not a dpapi blob")


@pytest.mark.skipif(sys.platform == "win32", reason="off-Windows refusal")
def test_dpapi_refuses_off_windows(monkeypatch):
    monkeypatch.setattr(st, "DEFAULT_CODEC", None)
    with pytest.raises(OSError):
        st.write("coingecko-supply", doc(), fetched_at=NOW)
    assert not st.root("coingecko-supply").exists() or not any(st.root("coingecko-supply").iterdir())
