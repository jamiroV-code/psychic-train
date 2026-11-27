"""Curated unlock-schedule validator (Phase 06 Stage 1, S1-A3; decision 16). Fictional project on `.test` hosts."""
from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

import pytest

from api.data.pair_trading import unlock_schedules as us

FIX = Path(__file__).parent / "fixtures" / "supply" / "schedules"
BASE = json.loads((FIX / "valid" / "quartzine-fixture.json").read_text(encoding="utf-8"))
IDS = {"quartzine-fixture", "other-fixture"}
TODAY = date(2026, 11, 27)
# Hand-computed: sha256 of the canonical bytes of the fixture without `review` (contains "Équipe et conseillers").
GOLDEN = "f0cf1160ffa5c851833bfb245222123db2b18b610f046d0d512f59dc2d714d1c"


def registry(*ids):
    from api.models.pair_trading.universe import Registry
    return Registry.model_validate({"as_of": "2026-11-16", "status": "reviewed",
                                    "coins": {i: {"symbol": i[:3].upper()} for i in ids}})


def entry():
    return copy.deepcopy(BASE)


def problems(e, **kw):
    return [str(p) for p in us.validate_entry(e, coin_ids=IDS, today=TODAY, **kw)]


def approved(e):
    e["review"].update(status="approved", approved_on="2026-11-26", approved_by="owner",
                       record_ref="report#b01", content_sha256=us.content_sha256(e))
    return e


def has(ps, text):
    assert any(text in p for p in ps), ps


def test_valid_fixture_has_no_problem():
    assert problems(entry(), expected_id="quartzine-fixture") == []
    assert problems(approved(entry())) == []


def test_golden_hash_with_non_ascii_label_is_stable_under_key_order_and_whitespace():
    e = entry()
    assert us.content_sha256(e) == GOLDEN
    reordered = json.loads(json.dumps(dict(reversed(list(e.items())))))
    assert us.content_sha256(reordered) == GOLDEN
    spaced, _ = us.parse_bytes(json.dumps(e, indent=7).encode("utf-8"))
    assert us.content_sha256(spaced) == GOLDEN
    e["review"]["batch"] = "B09"                          # the review block is outside the hash
    assert us.content_sha256(e) == GOLDEN
    e["events"][0]["tokens"] = "12500001"
    assert us.content_sha256(e) != GOLDEN


def test_edit_after_approval_is_not_effective(tmp_path):
    e = approved(entry())
    e["events"][0]["date"] = "2026-12-02"
    has(problems(e), "edited after approval")
    (tmp_path / "quartzine-fixture.json").write_bytes(us.dump_entry(e))
    c = us.load_entry(tmp_path / "quartzine-fixture.json", coin_ids=IDS, today=TODAY)
    assert not c.effective


def test_effective_only_when_approved_and_valid(tmp_path):
    (tmp_path / "quartzine-fixture.json").write_bytes(us.dump_entry(entry()))
    assert not us.load_entry(tmp_path / "quartzine-fixture.json", coin_ids=IDS, today=TODAY).effective
    (tmp_path / "quartzine-fixture.json").write_bytes(us.dump_entry(approved(entry())))
    assert us.load_entry(tmp_path / "quartzine-fixture.json", coin_ids=IDS, today=TODAY).effective


@pytest.mark.parametrize("raw,text", [
    (b"\xef\xbb\xbf{}", "byte-order mark"),
    (b'{"format": 1, "format": 1}', "duplicate key"),
    (b'{"a": {"b": 1, "b": 2}}', "duplicate key"),
    (b"\xff\xfe", "not UTF-8"),
    (b"[1]", "JSON object"),
])
def test_parse_rejects_bom_duplicate_keys_and_non_objects(raw, text):
    doc, ps = us.parse_bytes(raw)
    assert doc is None
    has([str(p) for p in ps], text)


def test_float_tokens_and_unknown_fields_are_rejected():
    doc, _ = us.parse_bytes(json.dumps(entry()).replace('"12500000"', "12500000.5").encode())
    has(problems(doc), "tokens must be a positive decimal string")
    e = entry()
    e["vendor_note"] = "x"
    has(problems(e), "unknown field(s): vendor_note")
    e = entry()
    e["events"][0]["ath"] = "1"
    has(problems(e), "unknown field(s): ath")
    e = entry()
    del e["events"][0]["reviewer"]
    has(problems(e), "missing field(s): reviewer")


def test_coin_id_known_and_equal_to_file_name():
    e = entry()
    e["coin_id"] = "ghost-coin"
    has(problems(e), "not a coin id or alt_id")
    has(problems(entry(), expected_id="other-fixture"), "does not equal the file name")


@pytest.mark.parametrize("url", [
    "https://sub.docs.quartzine.test/tokenomics",          # subdomain of a listed host
    "https://quartzine.test/tokenomics",                   # parent host
    "https://www.quartzine.test/about",                    # listed host, path outside its prefix
    "http://docs.quartzine.test/tokenomics",               # not https
    "https://docs.quartzine.test:8443/tokenomics",          # other port
    "https://user@docs.quartzine.test/tokenomics",         # user info
    "https://news.example.test/quartzine",                 # not a project host
])
def test_cited_url_outside_project_domains_is_invalid(url):
    e = entry()
    e["events"][0]["source_url"] = url
    has(problems(e), "events[0]")


def test_url_rules_apply_to_every_cited_field():
    for path in (("checked_sources", 0, "url"), ("events", 1, "flag_source_url")):
        e = entry()
        e[path[0]][path[1]][path[2]] = "https://elsewhere.test/x"
        assert problems(e), path
    e = entry()
    e["onchain_checks"] = [{"kind": "xrpl-escrow", "accounts": ["rPEPPER7kfTD9w2To4CQk6UCfuHM9c6GDY"],
                            "accounts_source_url": "https://elsewhere.test/accounts"}]
    has(problems(e), "accounts_source_url")
    e["onchain_checks"][0]["accounts_source_url"] = "https://docs.quartzine.test/accounts"
    assert problems(e) == []
    e["onchain_checks"][0]["accounts"] = ["not-an-address"]
    has(problems(e), "r-addresses")


def test_port_443_and_www_host_rules():
    e = entry()
    e["events"][0]["source_url"] = "https://docs.quartzine.test:443/tokenomics"
    assert problems(e) == []
    e["events"][0]["source_url"] = "https://www.docs.quartzine.test/tokenomics"
    has(problems(e), "not on a host")


def test_domain_row_needs_evidence_url():
    e = entry()
    e["project_domains"][0]["evidence_url"] = None
    has(problems(e), "evidence_url")


def test_has_schedule_needs_a_dated_event():
    e = entry()
    for ev in e["events"]:
        ev.update(kind=None, kind_text="released per the plan")
    has(problems(e), "has-schedule needs")


def test_continuous_emission_status_rules():
    e = entry()
    e["status"] = "continuous-emission"
    has(problems(e), "continuous-emission allows only")
    row = e["events"][0]
    row.update(kind="continuous-emission", tokens=None, tokens_derivation=None, tokens_per_year="3600000",
               rate_basis="block reward 0.1 per block", date="2020-01-01", end=None)
    e["events"] = [row]
    assert problems(e) == []
    row["end"] = "2030-01-01"
    has(problems(e), "continuous-emission allows only")
    e["status"] = "has-schedule"                             # an emission row with an end is a schedule
    assert problems(e) == []


def test_rate_step_may_have_null_tokens_only_on_step_change():
    e = entry()
    ev = e["events"][0]
    ev.update(tokens=None, tokens_derivation=None)
    has(problems(e), "tokens is null only on a step-change")
    ev.update(kind="step-change", tokens_per_year="1000", rate_basis="halving")
    assert problems(e) == []


def test_no_schedule_published_and_not_yet_researched():
    e = entry()
    e["status"] = "no-schedule-published"
    has(problems(e), "has no events")
    e["events"] = []
    has(problems(e), "no-schedule-stated")
    e["checked_sources"][0]["outcome"] = "no-schedule-stated"
    assert problems(e) == []
    e = entry()
    e["status"] = "not-yet-researched"
    has(problems(e), "not-yet-researched has no events")
    e["events"] = []
    assert problems(e) == []


@pytest.mark.parametrize("d,prec,end,ok", [
    ("2026-12-01", "day", None, True), ("2026-12", "day", None, False), ("2026-12", "month", "2026-12-31", True),
    ("2026-12", "month", None, False), ("2027-Q1", "quarter", "2027-03-31", True), ("2027-Q5", "quarter",
                                                                                     "2027-03-31", False),
    ("2027-Q1", "month", "2027-03-31", False), ("2026-02-30", "day", None, False),
    ("2026-12-01", "day", "2026-11-01", False),
])
def test_date_matches_precision_and_needs_end(d, prec, end, ok):
    e = entry()
    e["events"][0].update(date=d, date_precision=prec, end=end)
    assert (problems(e) == []) is ok


@pytest.mark.parametrize("v", ["0", "-5", "1e6", "1,000", "", " 5"])
def test_amounts_are_positive_decimal_strings(v):
    e = entry()
    e["events"][0]["tokens"] = v
    has(problems(e), "tokens must be a positive decimal string")


def test_computed_from_stated_share_needs_inputs():
    e = entry()
    e["events"][1]["derivation_inputs"] = None
    has(problems(e), "derivation_inputs")
    e = entry()
    e["events"][1]["derivation_inputs"]["total_tokens"] = "90000000"
    has(problems(e), "exactly")
    e = entry()
    e["events"][0]["derivation_inputs"] = {"share_percent": "1", "total_tokens": "1"}
    has(problems(e), "only with computed-from-stated-share")


def test_kind_null_needs_kind_text():
    e = entry()
    e["events"][0]["kind"] = None
    has(problems(e), "kind_text")
    e["events"][0]["kind_text"] = "unlocked per the published plan"
    assert problems(e) == []


def test_flags_need_basis_and_link():
    e = entry()
    e["events"][1]["flag_source_url"] = None
    has(problems(e), "flag_basis project-statement and flag_source_url")
    e = entry()
    e["events"][1]["flag_basis"] = "news"
    has(problems(e), "flag_basis project-statement")
    e = entry()
    e["events"][0]["flag_basis"] = "project-statement"
    has(problems(e), "only with a flag")


def test_duplicate_event_id_and_bad_slug():
    e = entry()
    e["events"][1]["event_id"] = "team-cliff"
    has(problems(e), "duplicate event_id")
    e["events"][1]["event_id"] = "Team Cliff"
    has(problems(e), "slug")


def test_checked_at_not_after_today():
    e = entry()
    e["events"][0]["checked_at"] = "2026-11-28"
    has(problems(e), "checked_at")
    e = entry()
    e["checked_sources"][0]["checked_at"] = "2026-11-28"
    has(problems(e), "checked_at")


def test_approval_fields_rules():
    e = approved(entry())
    e["review"]["approved_by"] = "worker"
    has(problems(e), "approved_by must be owner")
    e = approved(entry())
    e["review"]["record_ref"] = None
    has(problems(e), "record_ref")
    e = approved(entry())
    e["review"]["approved_on"] = "2026-11-30"
    has(problems(e), "approved_on")
    e = entry()
    e["review"]["content_sha256"] = GOLDEN
    has(problems(e), "proposed entry carries no approval fields")
    e = entry()
    e["review"]["batch"] = "first"
    has(problems(e), "batch")


def test_load_schedules_reads_folder_and_lists_missing_coins(tmp_path):
    reg = registry("quartzine-fixture", "other-fixture")
    (tmp_path / "quartzine-fixture.json").write_bytes(us.dump_entry(approved(entry())))
    (tmp_path / "bad.json").write_bytes(b"\xef\xbb\xbf{}")
    cs = us.load_schedules(tmp_path, eligible_ids=["quartzine-fixture", "other-fixture"], identity=reg, today=TODAY)
    assert cs.coins["quartzine-fixture"].effective
    assert cs.coins["other-fixture"].status == "not-yet-researched" and not cs.coins["other-fixture"].has_file
    assert cs.coins["bad"].problems and not cs.coins["bad"].effective
    assert set(us.effective_entries(cs)) == {"quartzine-fixture"}
    missing = us.load_schedules(tmp_path / "nope", eligible_ids=["other-fixture"], identity=reg, today=TODAY)
    assert not missing.folder_exists and missing.error is None and set(missing.coins) == {"other-fixture"}


def test_cited_urls_drop_fragments_and_name_events_and_hosts(tmp_path):
    reg = registry("quartzine-fixture")
    (tmp_path / "quartzine-fixture.json").write_bytes(us.dump_entry(entry()))
    cs = us.load_schedules(tmp_path, eligible_ids=[], identity=reg, today=TODAY)
    urls = {u.url: u for u in us.cited_urls(cs)}
    assert set(urls) == {"https://docs.quartzine.test/tokenomics", "https://www.quartzine.test/blog/treasury"}
    assert urls["https://docs.quartzine.test/tokenomics"].event_ids == ("investors-q1", "team-cliff")
    assert not urls["https://docs.quartzine.test/tokenomics"].effective
    assert us.project_hosts(cs) == ["docs.quartzine.test", "www.quartzine.test"]
    assert us.project_hosts(cs, batch="B02") == []


def test_dump_entry_fixed_format_round_trips():
    raw = us.dump_entry(entry())
    assert raw.endswith(b"\n") and b"\r" not in raw and "Équipe".encode() in raw
    assert list(json.loads(raw)) == list(us.TOP_KEYS)
    assert json.loads(raw) == BASE
