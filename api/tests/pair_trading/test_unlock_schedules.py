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
IDS = {"quartzine-fixture", "other-fixture", "ferrolite-fixture"}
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


# --- rate rows (S1-A7d; REF 12.5, CR-P06-RATE). Fictional `.test` project, invented values. ------------------------

from datetime import datetime, timezone  # noqa: E402
from decimal import Decimal  # noqa: E402

from api.data.pair_trading import coingecko_store  # noqa: E402
from api.tests.pair_trading import no_verdict  # noqa: E402

RATE_BASE = json.loads((FIX / "valid" / "ferrolite-fixture.json").read_text(encoding="utf-8"))
FD = "https://docs.ferrolite.test"
STAKED = {"amount": "44188630", "amount_text": "44,188,630 Total ETH staked", "source_url": FD + "/staking",
          "checked_at": "2026-11-26"}


def rentry():
    return copy.deepcopy(RATE_BASE)


def rrow(e):
    return e["events"][0]


def test_rate_fixture_valid_and_approved_copy_effective(tmp_path):
    assert problems(rentry(), expected_id="ferrolite-fixture") == []
    (tmp_path / "ferrolite-fixture.json").write_bytes(us.dump_entry(approved(rentry())))
    assert us.load_entry(tmp_path / "ferrolite-fixture.json", coin_ids=IDS, today=TODAY).effective


@pytest.mark.parametrize("v", ["1.5", "0.0001", "100"])
def test_rate_percent_valid(v):
    e = rentry()
    rrow(e)["rate_percent"] = v
    rrow(e)["stated_rule"] = None
    assert problems(e) == []


@pytest.mark.parametrize("v", ["0", "-1", "+1", "1e2", "5%", " 5", "1,5", "100.0001", 5])
def test_rate_percent_invalid(v):
    e = rentry()
    rrow(e)["rate_percent"] = v
    rrow(e)["stated_rule"] = None
    has(problems(e), "rate_percent")


def test_rate_percent_json_float_is_invalid():
    raw = json.dumps(rentry()).replace('"rate_percent": "1.5"', '"rate_percent": 1.5').encode()
    doc, ps = us.parse_bytes(raw)
    assert ps == []
    has(problems(doc), "rate_percent")


def test_rule_only_rows():
    e = rentry()
    rrow(e).update(rate_percent=None, rate_text=None)
    assert problems(e) == []
    rrow(e)["stated_rule"] = None
    has(problems(e), "rate_percent null needs a stated_rule")
    e = rentry()
    rrow(e)["rate_text"] = None
    has(problems(e), "rate_text")
    e = rentry()
    rrow(e)["rate_percent"] = None
    has(problems(e), "rate_text")


@pytest.mark.parametrize("base", ["total-supply", "staked-supply", "as-stated"])
def test_rate_base_values(base):
    e = rentry()
    rrow(e)["rate_base"] = base
    assert problems(e) == []


@pytest.mark.parametrize("field,v,text", [("rate_base", "circulating-supply", "rate_base"),
                                          ("rate_base", None, "rate_base"), ("rate_base_text", "", "rate_base_text")])
def test_rate_base_invalid(field, v, text):
    e = rentry()
    rrow(e)[field] = v
    has(problems(e), text)


def test_stated_rule_rules():
    e = rentry()
    rrow(e)["stated_rule"] = None
    assert problems(e) == []
    e = rentry()
    rrow(e)["stated_rule"].update(initial_rate_percent=None, yearly_change_percent=None, floor_rate_percent=None)
    assert problems(e) == []
    e = rentry()
    rrow(e)["rate_percent"] = "1.5"                        # equal to the floor: valid
    assert problems(e) == []
    for change, text in [({"extra": "x"}, "unknown field"), ({"rule_text": ""}, "rule_text"),
                         ({"floor_rate_percent": "9"}, "floor"), ({"yearly_change_percent": "0"}, "yearly_change"),
                         ({"yearly_change_percent": "-100.5"}, "yearly_change"),
                         ({"yearly_change_percent": "1e1"}, "yearly_change"),
                         ({"source_url": "https://elsewhere.test/x"}, "stated_rule")]:
        e = rentry()
        rrow(e)["stated_rule"].update(change)
        has(problems(e), text)
    e = rentry()
    del rrow(e)["stated_rule"]["floor_rate_percent"]
    has(problems(e), "missing field")
    e = rentry()
    rrow(e)["rate_percent"] = "1.4"
    has(problems(e), "below the stated floor")


@pytest.mark.parametrize("base", ["staked-supply", "as-stated"])
def test_stated_base_valid(base):
    e = rentry()
    rrow(e).update(rate_base=base, stated_base=dict(STAKED))
    assert problems(e) == []
    rrow(e)["stated_base"]["checked_at"] = "2026-11-27"     # equal to today
    assert problems(e) == []


@pytest.mark.parametrize("change,text", [
    ({"amount": "0"}, "amount"), ({"amount": "-1"}, "amount"), ({"amount": "44,188,630"}, "amount"),
    ({"amount": "4.4e7"}, "amount"), ({"amount": 44188630}, "amount"), ({"amount_text": ""}, "amount_text"),
    ({"source_url": "https://elsewhere.test/x"}, "stated_base"), ({"checked_at": "2026-11-28"}, "checked_at"),
    ({"checked_at": "2026-11"}, "checked_at"), ({"extra": 1}, "unknown field"),
])
def test_stated_base_invalid(change, text):
    e = rentry()
    rrow(e).update(rate_base="staked-supply", stated_base={**STAKED, **change})
    has(problems(e), text)


def test_stated_base_missing_key_float_and_total_supply():
    e = rentry()
    sb = dict(STAKED)
    del sb["checked_at"]
    rrow(e).update(rate_base="staked-supply", stated_base=sb)
    has(problems(e), "missing field")
    e = rentry()
    rrow(e)["stated_base"] = dict(STAKED)                    # fixture base is total-supply
    has(problems(e), "stated_base is not allowed with total-supply")
    e = rentry()
    rrow(e).update(rate_base="staked-supply", stated_base=dict(STAKED))
    doc, _ = us.parse_bytes(json.dumps(e).replace('"amount": "44188630"', '"amount": 44188630.0').encode())
    has(problems(doc), "amount")


@pytest.mark.parametrize("v,ok", [(None, True), (FD + "/protocol/rewards", True), ("https://elsewhere.test/x", False),
                                  ("http://docs.ferrolite.test/x", False), ("", False)])
def test_rate_base_source_url(v, ok):
    e = rentry()
    rrow(e)["rate_base_source_url"] = v
    assert (problems(e) == []) is ok


@pytest.mark.parametrize("label,url,ok", [("stakers", None, True), ("stakers", FD + "/staking", True),
                                          (None, None, True), ("", None, False),
                                          ("stakers", "https://elsewhere.test/x", False),
                                          (None, FD + "/staking", False)])
def test_recipient_label_and_url(label, url, ok):
    e = rentry()
    rrow(e).update(recipient_label=label, recipient_label_source_url=url)
    assert (problems(e) == []) is ok


def test_valid_from_rules():
    e = rentry()
    rrow(e)["valid_from"] = "2026-11-26"
    assert problems(e) == []
    rrow(e)["valid_from"] = "2026-11-27"
    has(problems(e), "valid_from")
    rrow(e)["valid_from"] = "2026-11"
    has(problems(e), "valid_from")


def test_rate_row_key_set():
    e = rentry()
    rrow(e)["tokens"] = "5"
    has(problems(e), "unknown field(s): tokens")
    e = rentry()
    del rrow(e)["valid_from"]
    has(problems(e), "missing field(s): valid_from")


def test_status_rules_with_rate_rows():
    q = entry()
    e = rentry()
    has_sched = rentry()
    has_sched["status"] = "has-schedule"
    has_sched["project_domains"] += q["project_domains"]
    has_sched["events"] = [q["events"][0], rrow(e)]
    assert problems(has_sched) == []
    only_rate = rentry()
    only_rate["status"] = "has-schedule"
    has(problems(only_rate), "has-schedule needs")
    mixed = copy.deepcopy(has_sched)
    mixed["status"] = "continuous-emission"
    has(problems(mixed), "continuous-emission allows only")
    nsp = rentry()
    nsp["status"] = "no-schedule-published"
    nsp["checked_sources"][0]["outcome"] = "no-schedule-stated"
    has(problems(nsp), "has no events")


def test_event_id_unique_across_shapes():
    q = entry()
    e = rentry()
    e["project_domains"] += q["project_domains"]
    row = q["events"][0]
    row["event_id"] = "staking-issuance"
    e["events"].append(row)
    has(problems(e), "duplicate event_id")


def test_unknown_kind_reports_the_kind_only():
    e = rentry()
    rrow(e)["kind"] = "rate-based"
    ps = problems(e)
    has(ps, "kind must be one of one-off, step-change, continuous-emission, rate-based-issuance or null")
    assert not any("unknown field" in p or "missing field" in p for p in ps)
    q = entry()
    q["events"][0]["kind"] = "rate-based"
    has(problems(q), "rate-based-issuance or null")


def test_hashes_unchanged_and_rate_keys_ordered():
    assert us.content_sha256(entry()) == GOLDEN
    e = rentry()
    rrow(e)["stated_rule"] = dict(reversed(list(rrow(e)["stated_rule"].items())))
    out = json.loads(us.dump_entry(dict(reversed(list(e.items())))))
    assert list(out["events"][0]) == list(us.RATE_EVENT_KEYS)
    assert list(out["events"][0]["stated_rule"]) == list(us.RULE_KEYS)
    assert out == RATE_BASE


def test_rate_cited_urls(tmp_path):
    e = rentry()
    rrow(e).update(rate_base="staked-supply", stated_base=dict(STAKED), recipient_label_source_url=FD + "/recipients")
    (tmp_path / "ferrolite-fixture.json").write_bytes(us.dump_entry(e))
    cs = us.load_schedules(tmp_path, eligible_ids=[], identity=registry("ferrolite-fixture"), today=TODAY)
    urls = {u.url: u.event_ids for u in us.cited_urls(cs)}
    for path in ("/protocol/rewards", "/protocol/issuance", "/staking", "/recipients"):
        assert urls[FD + path] == ("staking-issuance",), path
    rrow(e).update(rate_base_source_url=None, stated_base=None, rate_base="total-supply",
                   recipient_label_source_url=None, stated_rule=None)
    (tmp_path / "ferrolite-fixture.json").write_bytes(us.dump_entry(e))
    cs = us.load_schedules(tmp_path, eligible_ids=[], identity=registry("ferrolite-fixture"), today=TODAY)
    assert {u.url for u in us.cited_urls(cs)} == {FD + "/protocol/issuance"}


# --- helper goldens (hand-checked; the arithmetic is in each comment) ---------------------------------------------

NOW = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)


def rate(pct, base="total-supply", stated=None, rule=None):
    r = rrow(rentry())
    r.update(rate_percent=pct, rate_base=base, stated_base=stated, stated_rule=rule)
    return r


def supply(total, observed="2026-11-27T11:00:00Z", fetched="2026-11-27T11:05:00Z", coin="ferrolite-fixture", **kw):
    return {"coin_id": coin, "circulating_supply": kw.get("circ"), "max_supply": None, "total_supply": total,
            "observed_at": observed, "fetched_at": fetched}


@pytest.mark.parametrize("pct,total,value", [
    ("1.5", "600000000", "9000000"),                                    # G1: 600,000,000 x 1.5 / 100
    ("5", "1250000000.5", "62500000.025"),                              # G2: 1,250,000,000.5 x 5 / 100
    ("100", "1000", "1000"),                                            # G3: 1000 x 100 / 100
    ("0.0001", "20030493.123456789012", "20.030493123456789012"),       # G4: x 0.000001
    ("3", "100000000000.0000000000000000000001", "3000000000.000000000000000000000003"),   # G5: 34 digits
])
def test_helper_goldens_g1_to_g5(pct, total, value):
    f = us.rate_tokens_per_year("ferrolite-fixture", rate(pct), supply(total), now=NOW)
    assert (f.value, f.state, f.reason) == (value, "ok", "")
    assert (f.source_id, f.source_label, f.base_field) == ("coingecko-supply", "CoinGecko markets", "total_supply")
    assert f.observed_at == "2026-11-27T11:00:00Z" and f.fetched_at == "2026-11-27T11:05:00Z"
    assert f.label == f"calculated from {pct}% x total_supply (via CoinGecko) on 2026-11-27"


def test_helper_g6_to_g9_age():
    g6 = us.rate_tokens_per_year("ferrolite-fixture", rate("1.5"), supply("600000000", "2026-11-26T12:00:00Z"),
                                 now=NOW)                               # exactly 24 h 00 min 00 s
    assert (g6.value, g6.state) == ("9000000", "ok")
    g7 = us.rate_tokens_per_year("ferrolite-fixture", rate("1.5"), supply("600000000", "2026-11-26T11:59:59Z"),
                                 now=NOW)                               # 24 h + 1 s
    assert (g7.value, g7.state, g7.reason) == ("9000000", "stale", coingecko_store.STALE)
    assert g7.label.endswith("on 2026-11-26")
    g8 = us.rate_tokens_per_year("ferrolite-fixture", rate("1.5"), supply("600000000", None, "2026-11-27T11:00:00Z"),
                                 now=NOW)
    assert (g8.value, g8.state, g8.observed_at) == ("9000000", "ok", "2026-11-27T11:00:00Z")
    assert g8.label.endswith("on 2026-11-27")
    g9 = us.rate_tokens_per_year("ferrolite-fixture", rate("1.5"), supply("600000000", "2026-11-26T23:30:00Z"),
                                 now=datetime(2026, 11, 27, 10, 0, tzinfo=timezone.utc))
    assert (g9.state, g9.label) == ("ok", "calculated from 1.5% x total_supply (via CoinGecko) on 2026-11-26")


def test_helper_g10_to_g12_stated_base():
    sb = {**STAKED, "checked_at": "2026-11-27"}
    g10 = us.rate_tokens_per_year("ferrolite-fixture", rate("2.5", "staked-supply", sb), None, now=NOW)
    assert (g10.value, g10.state, g10.reason) == ("1104715.75", "ok", "")      # 44,188,630 x 2.5 / 100
    assert (g10.source_id, g10.source_label) == ("curated-unlock-schedules",
                                                 "Curated unlock schedules (project documents)")
    assert (g10.observed_at, g10.fetched_at, g10.base_field) == ("2026-11-27T00:00:00Z", None, "stated_base.amount")
    assert g10.label == ("calculated from 2.5% x staked supply 44188630 as stated on docs.ferrolite.test "
                         "(checked 2026-11-27)")
    g11 = us.rate_tokens_per_year("ferrolite-fixture", rate("2.5", "staked-supply", sb), None,
                                  now=datetime(2027, 3, 1, tzinfo=timezone.utc))
    assert (g11.value, g11.state, g11.label) == ("1104715.75", "ok", g10.label)
    sb12 = {**STAKED, "amount": "250000000.5"}
    g12 = us.rate_tokens_per_year("ferrolite-fixture", rate("4", "as-stated", sb12), supply("999"), now=NOW)
    assert (g12.value, g12.state) == ("10000000.02", "ok")                    # 250,000,000.5 x 4 / 100
    assert g12.label == ("calculated from 4% x stated base 250000000.5 as stated on docs.ferrolite.test "
                         "(checked 2026-11-26)")


# 100 significant digits; x 1.5 / 100 needs 101 (checked by hand: 15 followed by 96 zeros, then .015)
BIG = "1" + "0" * 98 + ".1"


@pytest.mark.parametrize("row,sup,kw,reason", [
    (lambda: rate(None, rule=RATE_BASE["events"][0]["stated_rule"]), lambda: supply("600000000"), {},
     "no current rate stated; the page states a rule"),
    (lambda: rate("2.5", "staked-supply"), lambda: supply("600000000"), {}, "no staked-supply figure stored"),
    (lambda: rate("2.5", "as-stated"), lambda: supply("600000000"), {},
     "rate base not mapped to a stored supply figure"),
    (lambda: rate("1.5"), lambda: None, {}, "no CoinGecko supply snapshot"),
    (lambda: rate("1.5"), lambda: None, {"missing_reason": "Demo key missing"},
     "no CoinGecko supply snapshot: Demo key missing"),
    (lambda: rate("1.5"), lambda: supply(None), {}, "CoinGecko states no total_supply"),
    (lambda: rate("1.5"), lambda: supply("0"), {}, "CoinGecko states no total_supply"),
    (lambda: rate("1.5"), lambda: supply("abc"), {}, "CoinGecko states no total_supply"),
    (lambda: rate("1.5"), lambda: supply(None, circ="500"), {}, "CoinGecko states no total_supply"),
    (lambda: rate("1.5"), lambda: supply("600000000", None, None), {}, "no CoinGecko supply snapshot"),
    (lambda: rate("1.5"), lambda: supply(BIG), {}, "calculated figure needs more than 100 digits"),
])
def test_helper_named_states(row, sup, kw, reason):
    f = us.rate_tokens_per_year("ferrolite-fixture", row(), sup(), now=NOW, **kw)
    assert (f.value, f.state, f.reason, f.label) == (None, "unavailable-input", reason, None)


def test_helper_sweep_no_zero_and_no_verdict_words():
    outs = [us.rate_tokens_per_year("ferrolite-fixture", rate(p), supply(t), now=NOW)
            for p in ("1.5", "100", "0.0001") for t in ("1", "600000000", None, "0", BIG)]
    outs.append(us.rate_tokens_per_year("ferrolite-fixture", rate("2.5", "staked-supply", dict(STAKED)), None,
                                        now=NOW))
    for f in outs:
        assert f.value != "0" and (f.value is None or Decimal(f.value) > 0)
        assert not no_verdict.hits(f"{f.reason} {f.label or ''}", no_verdict.VALUE_WORDS)


def test_helper_value_errors():
    with pytest.raises(ValueError):
        us.rate_tokens_per_year("quartzine-fixture", entry()["events"][0], supply("1"), now=NOW)
    with pytest.raises(ValueError):
        us.rate_tokens_per_year("ferrolite-fixture", rate("1.5"), supply("1"), now=datetime(2026, 11, 27))
    with pytest.raises(ValueError):
        us.rate_tokens_per_year("ferrolite-fixture", rate("1.5"), supply("1", coin="other-fixture"), now=NOW)
