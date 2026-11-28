"""Curated unlock-schedule files (Phase 06 Stage 1, decisions 16 and 17; contracts REF 12).

One reviewed JSON file per coin in `api/data/pair_trading/unlock_schedules/<coin_id>.json`, written from each
project's own documents and approved by the owner per entry. This module reads and validates them: pure, no network,
no environment name, no import of the universe (the caller passes the eligible ids).

An entry is effective only when it validates and `review.status == "approved"` with a `content_sha256` equal to the
SHA-256 of its canonical bytes (the entry without its `review` block, `sort_keys`, compact separators,
`ensure_ascii=False`, UTF-8). Anything else reads "awaiting review" downstream; nothing of it reaches a measure.
"""
from __future__ import annotations

import decimal
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

DEFAULT_ROOT = Path(__file__).resolve().parent / "unlock_schedules"
FORMAT = 1
BOM = b"\xef\xbb\xbf"

STATUSES = ("has-schedule", "continuous-emission", "no-schedule-published", "not-yet-researched")
KINDS = ("one-off", "step-change", "continuous-emission")
PRECISIONS = ("day", "month", "quarter")
DERIVATIONS = ("stated", "computed-from-stated-share")
OUTCOMES = ("used", "no-schedule-stated", "unreadable-bot-check", "robots-disallowed", "not-found",
            "checked-schedule-unchanged")
REVIEW_STATES = ("proposed", "approved")

# Schema order (also the key order `approve` writes). Unknown keys are an error at every level.
TOP_KEYS = ("format", "coin_id", "symbol", "status", "project_domains", "checked_sources", "events",
            "onchain_checks", "review")
DOMAIN_KEYS = ("host", "path_prefix", "evidence_url")
CHECKED_KEYS = ("url", "checked_at", "reviewer", "outcome")
EVENT_KEYS = ("event_id", "kind", "kind_text", "date", "date_precision", "end", "tokens", "tokens_derivation",
              "derivation_inputs", "tokens_per_year", "rate_basis", "recipient_label", "treasury_transfer",
              "relocked", "flag_basis", "flag_source_url", "source_url", "source_published_on", "checked_at",
              "reviewer")
DERIVATION_KEYS = ("share_percent", "total_tokens")
ONCHAIN_KEYS = ("kind", "accounts", "accounts_source_url")
REVIEW_KEYS = ("status", "batch", "approved_on", "approved_by", "content_sha256", "record_ref")

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")
QUARTER_RE = re.compile(r"^(\d{4})-Q([1-4])$")
AMOUNT_RE = re.compile(r"^\d+(\.\d+)?$")
BATCH_RE = re.compile(r"^B\d{2}$")
XRPL_ACCOUNT_RE = re.compile(r"^r[1-9A-HJ-NP-Za-km-z]{24,34}$")

# Rate rows (contracts REF 12.5, CR-P06-RATE, owner 2026-11-27): issuance stated as a percentage per year. A row with
# this kind has its own key set; format 1 is kept, so entries without a rate row keep their bytes and hashes.
RATE_KIND = "rate-based-issuance"
ALL_KINDS = (*KINDS, RATE_KIND)
RATE_BASES = ("total-supply", "staked-supply", "as-stated")
RATE_EVENT_KEYS = ("event_id", "kind", "valid_from", "rate_percent", "rate_text", "rate_base", "rate_base_text",
                   "rate_base_source_url", "stated_rule", "stated_base", "recipient_label",
                   "recipient_label_source_url", "source_url", "source_published_on", "checked_at", "reviewer")
RULE_KEYS = ("rule_text", "initial_rate_percent", "yearly_change_percent", "floor_rate_percent", "source_url")
BASE_KEYS = ("amount", "amount_text", "source_url", "checked_at")
SIGNED_RE = re.compile(r"^-?\d+(\.\d+)?$")
SUPPLY_SOURCE = ("coingecko-supply", "CoinGecko markets")                          # (source_id, source_label)
CURATED_SOURCE = ("curated-unlock-schedules", "Curated unlock schedules (project documents)")
KIND_MESSAGE = "kind must be one of one-off, step-change, continuous-emission, rate-based-issuance or null"
# REF 12.5 reasons of the calculated figure (exact text).
RULE_ONLY = "no current rate stated; the page states a rule"
NO_STAKED = "no staked-supply figure stored"
UNMAPPED = "rate base not mapped to a stored supply figure"
NO_SNAPSHOT = "no CoinGecko supply snapshot"
NO_TOTAL = "CoinGecko states no total_supply"
TOO_LONG = "calculated figure needs more than 100 digits"


@dataclass(frozen=True)
class Problem:
    where: str
    text: str

    def __str__(self) -> str:
        return f"{self.where}: {self.text}"


@dataclass(frozen=True)
class CitedUrl:
    url: str                                    # fragment dropped
    host: str
    coin_id: str
    event_ids: tuple[str, ...]                  # events citing it (empty for domain, checked-source or account links)
    effective: bool


@dataclass
class CoinEntry:
    coin_id: str
    has_file: bool
    raw: bytes | None = None                    # exact file bytes (archived as they are)
    entry: dict | None = None                   # parsed entry; None on a parse error or without a file
    problems: list[Problem] = field(default_factory=list)
    effective: bool = False

    @property
    def status(self) -> str:
        if self.entry is None:
            return "not-yet-researched" if not self.has_file else "invalid"
        return self.entry.get("status") if isinstance(self.entry.get("status"), str) else "invalid"

    @property
    def review_status(self) -> str | None:
        rv = (self.entry or {}).get("review")
        return rv.get("status") if isinstance(rv, dict) else None


@dataclass
class CuratedSet:
    root: Path
    coins: dict[str, CoinEntry]
    folder_exists: bool
    error: str | None = None                    # the folder exists but cannot be listed


class _Duplicate(ValueError):
    pass


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise _Duplicate(f"duplicate key {k!r}")
        out[k] = v
    return out


def parse_bytes(raw: bytes) -> tuple[dict | None, list[Problem]]:
    """UTF-8 without BOM, no duplicate key anywhere, numbers never floats (every amount is a string)."""
    if raw.startswith(BOM):
        return None, [Problem("file", "byte-order mark not allowed")]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, [Problem("file", f"not UTF-8: {exc.reason}")]
    try:
        doc = json.loads(text, object_pairs_hook=_pairs, parse_float=Decimal)
    except _Duplicate as exc:
        return None, [Problem("file", str(exc))]
    except ValueError as exc:
        return None, [Problem("file", f"not JSON: {exc}")]
    if not isinstance(doc, dict):
        return None, [Problem("file", "must be a JSON object")]
    return doc, []


def canonical_bytes(entry: dict) -> bytes:
    body = {k: v for k, v in entry.items() if k != "review"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def content_sha256(entry: dict) -> str:
    return hashlib.sha256(canonical_bytes(entry)).hexdigest()


def normalize_url(url) -> tuple[str, str] | None:
    """`(url without fragment, lower-cased host)`, or None when not plain https on port 443 without user info."""
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.password is not None:
        return None
    if port not in (None, 443):
        return None
    host = parts.hostname.lower()
    return urlunsplit(("https", host, parts.path or "/", parts.query, "")), host


def _day(v) -> date | None:
    if not isinstance(v, str) or not DAY_RE.fullmatch(v):
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


def _amount(v) -> Decimal | None:
    if not isinstance(v, str) or not AMOUNT_RE.fullmatch(v):
        return None
    try:
        d = Decimal(v)
    except InvalidOperation:
        return None
    return d if d > 0 else None


def _period_start(value: str, precision: str) -> date | None:
    if precision == "day":
        return _day(value)
    if precision == "month":
        m = MONTH_RE.fullmatch(value)
        if m and 1 <= int(m.group(2)) <= 12:
            return date(int(m.group(1)), int(m.group(2)), 1)
        return None
    if precision == "quarter":
        m = QUARTER_RE.fullmatch(value)
        return date(int(m.group(1)), (int(m.group(2)) - 1) * 3 + 1, 1) if m else None
    return None


def _keys(obj, keys: tuple[str, ...], where: str, out: list[Problem]) -> bool:
    if not isinstance(obj, dict):
        out.append(Problem(where, "must be an object"))
        return False
    extra = sorted(set(obj) - set(keys))
    missing = [k for k in keys if k not in obj]
    if extra:
        out.append(Problem(where, f"unknown field(s): {', '.join(extra)}"))
    if missing:
        out.append(Problem(where, f"missing field(s): {', '.join(missing)}"))
    return not extra and not missing


def _text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


class _Urls:
    def __init__(self, domains: list[dict]):
        self.rows = [(d["host"].lower(), d["path_prefix"]) for d in domains
                     if isinstance(d, dict) and isinstance(d.get("host"), str)
                     and isinstance(d.get("path_prefix"), str)]

    def check(self, url, where: str, out: list[Problem]) -> None:
        n = normalize_url(url)
        if n is None:
            out.append(Problem(where, f"{url!r} is not an https URL on port 443 without user info"))
            return
        _, host = n
        path = urlsplit(n[0]).path
        if not any(host == h and path.startswith(p) for h, p in self.rows):
            out.append(Problem(where, f"{url!r} is not on a host and path prefix listed in project_domains"))


def validate_entry(entry, *, coin_ids, today: date, expected_id: str | None = None) -> list[Problem]:
    """Every rule of decision 16. `coin_ids`: ids and `alt_ids` of `identity.json`; `expected_id`: the file name."""
    out: list[Problem] = []
    if not _keys(entry, TOP_KEYS, "entry", out):
        if not isinstance(entry, dict):
            return out
    if entry.get("format") != FORMAT or isinstance(entry.get("format"), bool):
        out.append(Problem("format", f"must be {FORMAT}"))
    cid = entry.get("coin_id")
    if not isinstance(cid, str) or cid not in set(coin_ids):
        out.append(Problem("coin_id", f"{cid!r} is not a coin id or alt_id in identity.json"))
    if expected_id is not None and cid != expected_id:
        out.append(Problem("coin_id", f"{cid!r} does not equal the file name {expected_id!r}"))
    if not _text(entry.get("symbol")):
        out.append(Problem("symbol", "must be a non-empty string"))
    status = entry.get("status")
    if status not in STATUSES:
        out.append(Problem("status", f"must be one of {', '.join(STATUSES)}"))

    domains = entry.get("project_domains")
    if not isinstance(domains, list):
        out.append(Problem("project_domains", "must be a list"))
        domains = []
    for i, d in enumerate(domains):
        w = f"project_domains[{i}]"
        if not _keys(d, DOMAIN_KEYS, w, out):
            continue
        if not _text(d["host"]) or d["host"] != d["host"].lower() or "/" in d["host"] or ":" in d["host"]:
            out.append(Problem(w, "host must be a lower-case host name"))
        if not isinstance(d["path_prefix"], str) or not d["path_prefix"].startswith("/"):
            out.append(Problem(w, "path_prefix must start with /"))
        if normalize_url(d["evidence_url"]) is None:
            out.append(Problem(w, "evidence_url must be an https URL"))
    urls = _Urls(domains)

    checked = entry.get("checked_sources")
    if not isinstance(checked, list):
        out.append(Problem("checked_sources", "must be a list"))
        checked = []
    for i, c in enumerate(checked):
        w = f"checked_sources[{i}]"
        if not _keys(c, CHECKED_KEYS, w, out):
            continue
        urls.check(c["url"], w, out)
        d = _day(c["checked_at"])
        if d is None or d > today:
            out.append(Problem(w, "checked_at must be YYYY-MM-DD, not after today"))
        if not _text(c["reviewer"]):
            out.append(Problem(w, "reviewer must be a non-empty string"))
        if c["outcome"] not in OUTCOMES:
            out.append(Problem(w, f"outcome must be one of {', '.join(OUTCOMES)}"))

    events = entry.get("events")
    if not isinstance(events, list):
        out.append(Problem("events", "must be a list"))
        events = []
    seen: set[str] = set()
    good_events = []
    for i, ev in enumerate(events):
        w = f"events[{i}]"
        kind = ev.get("kind") if isinstance(ev, dict) else None
        if isinstance(ev, dict) and kind is not None and kind not in ALL_KINDS:
            out.append(Problem(w, KIND_MESSAGE))            # the kind decides the key set: checked first
            continue
        if kind == RATE_KIND:
            if _keys(ev, RATE_EVENT_KEYS, w, out):
                good_events.append(ev)
                _check_rate_row(ev, w, urls, today, seen, out)
            continue
        if not _keys(ev, EVENT_KEYS, w, out):
            continue
        good_events.append(ev)
        _check_event(ev, w, urls, today, seen, out)

    _check_status(status, good_events, checked, out)

    onchain = entry.get("onchain_checks")
    if not isinstance(onchain, list):
        out.append(Problem("onchain_checks", "must be a list"))
        onchain = []
    for i, oc in enumerate(onchain):
        w = f"onchain_checks[{i}]"
        if not _keys(oc, ONCHAIN_KEYS, w, out):
            continue
        if oc["kind"] != "xrpl-escrow":
            out.append(Problem(w, "kind must be xrpl-escrow"))
        accts = oc["accounts"]
        if not isinstance(accts, list) or not accts or not all(
                isinstance(a, str) and XRPL_ACCOUNT_RE.fullmatch(a) for a in accts) or len(set(accts)) != len(accts):
            out.append(Problem(w, "accounts must be a non-empty list of distinct XRPL r-addresses"))
        urls.check(oc["accounts_source_url"], f"{w}.accounts_source_url", out)

    _check_review(entry, today, out)
    return out


def _check_event(ev: dict, w: str, urls: _Urls, today: date, seen: set[str], out: list[Problem]) -> None:
    eid = ev["event_id"]
    if not isinstance(eid, str) or not SLUG_RE.fullmatch(eid):
        out.append(Problem(w, "event_id must be a lower-case slug"))
    elif eid in seen:
        out.append(Problem(w, f"duplicate event_id {eid!r}"))
    else:
        seen.add(eid)
    kind = ev["kind"]
    if kind is not None and kind not in KINDS:
        out.append(Problem(w, KIND_MESSAGE))
    if kind is None and not _text(ev["kind_text"]):
        out.append(Problem(w, "kind null requires kind_text quoting the document"))
    if ev["kind_text"] is not None and not isinstance(ev["kind_text"], str):
        out.append(Problem(w, "kind_text must be a string or null"))
    prec = ev["date_precision"]
    start = _period_start(ev["date"], prec) if isinstance(ev["date"], str) and prec in PRECISIONS else None
    if start is None:
        out.append(Problem(w, "date must match date_precision (YYYY-MM-DD | YYYY-MM | YYYY-Qn)"))
    end = ev["end"]
    if end is not None:
        e = _day(end)
        if e is None or (start is not None and e < start):
            out.append(Problem(w, "end must be YYYY-MM-DD, not before date"))
    if prec in ("month", "quarter") and end is None:
        out.append(Problem(w, "a month or quarter event needs an end"))
    tokens, per_year = ev["tokens"], ev["tokens_per_year"]
    if tokens is not None and _amount(tokens) is None:
        out.append(Problem(w, "tokens must be a positive decimal string"))
    if per_year is not None and _amount(per_year) is None:
        out.append(Problem(w, "tokens_per_year must be a positive decimal string"))
    if kind == "continuous-emission":
        if tokens is not None or per_year is None or not _text(ev["rate_basis"]):
            out.append(Problem(w, "a continuous-emission row has tokens_per_year and rate_basis, tokens null"))
    elif kind == "step-change":
        if tokens is None and per_year is None:
            out.append(Problem(w, "a step-change needs tokens or, for a rate change, tokens_per_year"))
    else:
        if tokens is None:
            out.append(Problem(w, "tokens is null only on a step-change that changes a rate"))
        if per_year is not None:
            out.append(Problem(w, "tokens_per_year belongs to continuous-emission rows and rate steps"))
    if per_year is not None and not _text(ev["rate_basis"]):
        out.append(Problem(w, "tokens_per_year needs rate_basis"))
    if per_year is None and ev["rate_basis"] is not None:
        out.append(Problem(w, "rate_basis without tokens_per_year"))
    deriv, inputs = ev["tokens_derivation"], ev["derivation_inputs"]
    if tokens is None:
        if deriv is not None or inputs is not None:
            out.append(Problem(w, "tokens_derivation and derivation_inputs need tokens"))
    elif deriv not in DERIVATIONS:
        out.append(Problem(w, f"tokens_derivation must be one of {', '.join(DERIVATIONS)}"))
    elif deriv == "computed-from-stated-share":
        p: list[Problem] = []
        if not _keys(inputs, DERIVATION_KEYS, f"{w}.derivation_inputs", p):
            out.extend(p or [Problem(w, "computed-from-stated-share requires derivation_inputs")])
        else:
            share, total = _amount(inputs["share_percent"]), _amount(inputs["total_tokens"])
            if share is None or total is None:
                out.append(Problem(w, "derivation_inputs share_percent and total_tokens must be positive decimals"))
            elif _amount(tokens) is not None and share * total / 100 != Decimal(tokens):
                out.append(Problem(w, "tokens must equal share_percent x total_tokens / 100 exactly"))
    elif inputs is not None:
        out.append(Problem(w, "derivation_inputs only with computed-from-stated-share"))
    if not _text(ev["recipient_label"]):
        out.append(Problem(w, "recipient_label must quote the source"))
    flags = (ev["treasury_transfer"], ev["relocked"])
    if any(f is not None and not isinstance(f, bool) for f in flags):
        out.append(Problem(w, "treasury_transfer and relocked are true, false or null"))
    if any(f is not None for f in flags):
        if ev["flag_basis"] != "project-statement" or ev["flag_source_url"] is None:
            out.append(Problem(w, "a flag needs flag_basis project-statement and flag_source_url"))
        else:
            urls.check(ev["flag_source_url"], f"{w}.flag_source_url", out)
    elif ev["flag_basis"] is not None or ev["flag_source_url"] is not None:
        out.append(Problem(w, "flag_basis and flag_source_url only with a flag"))
    urls.check(ev["source_url"], f"{w}.source_url", out)
    if ev["source_published_on"] is not None and _day(ev["source_published_on"]) is None:
        out.append(Problem(w, "source_published_on must be YYYY-MM-DD or null"))
    d = _day(ev["checked_at"])
    if d is None or d > today:
        out.append(Problem(w, "checked_at must be YYYY-MM-DD, not after today"))
    if not _text(ev["reviewer"]):
        out.append(Problem(w, "reviewer must be a non-empty string"))


def _check_status(status, events: list[dict], checked: list, out: list[Problem]) -> None:
    kinds = [e.get("kind") for e in events]
    if status == "has-schedule":                       # rate rows are allowed and do not meet the rule on their own
        if not (any(k in ("one-off", "step-change") for k in kinds) or any(
                e.get("kind") == "continuous-emission" and e.get("end") is not None for e in events)):
            out.append(Problem("status", "has-schedule needs a one-off or step-change event or a "
                                         "continuous-emission row with an end"))
    elif status == "continuous-emission":
        ok = all((e.get("kind") == "continuous-emission" and e.get("end") is None)
                 or (e.get("kind") == "step-change" and e.get("tokens") is None)
                 or e.get("kind") == RATE_KIND for e in events)
        if not ok or not ("continuous-emission" in kinds or RATE_KIND in kinds):
            out.append(Problem("status", "continuous-emission allows only open-ended rate rows and their "
                                         "step-change rate steps"))
    elif status == "no-schedule-published":
        if events:
            out.append(Problem("status", "no-schedule-published has no events"))
        if not any(isinstance(c, dict) and c.get("outcome") == "no-schedule-stated" for c in checked):
            out.append(Problem("status", "no-schedule-published needs a checked source with outcome "
                                         "no-schedule-stated"))
    elif status == "not-yet-researched" and events:
        out.append(Problem("status", "not-yet-researched has no events"))


def _rate_value(v) -> Decimal | None:
    """A rate in percent: a positive decimal string, at most 100."""
    d = _amount(v)
    return d if d is not None and d <= 100 else None


def _check_rate_row(ev: dict, w: str, urls: _Urls, today: date, seen: set[str], out: list[Problem]) -> None:
    """REF 12.5. The source-text fields hold page words only; the owner checks that in `show`."""
    eid = ev["event_id"]
    if not isinstance(eid, str) or not SLUG_RE.fullmatch(eid):
        out.append(Problem(w, "event_id must be a lower-case slug"))
    elif eid in seen:
        out.append(Problem(w, f"duplicate event_id {eid!r}"))
    else:
        seen.add(eid)
    checked = _day(ev["checked_at"])
    if checked is None or checked > today:
        out.append(Problem(w, "checked_at must be YYYY-MM-DD, not after today"))
    valid_from = _day(ev["valid_from"])
    if valid_from is None or (checked is not None and valid_from > checked):
        out.append(Problem(w, "valid_from must be YYYY-MM-DD, not after checked_at"))
    rule = ev["stated_rule"]
    pct = ev["rate_percent"]
    rate = None
    if pct is None:
        if rule is None:
            out.append(Problem(w, "rate_percent null needs a stated_rule (the page states a rule)"))
        if ev["rate_text"] is not None:
            out.append(Problem(w, "rate_text must be null when rate_percent is null"))
    else:
        rate = _rate_value(pct)
        if rate is None:
            out.append(Problem(w, "rate_percent must be a decimal string above 0 and at most 100"))
        if not _text(ev["rate_text"]):
            out.append(Problem(w, "rate_text must quote the page when rate_percent is set"))
    if ev["rate_base"] not in RATE_BASES:
        out.append(Problem(w, f"rate_base must be one of {', '.join(RATE_BASES)}"))
    if not _text(ev["rate_base_text"]):
        out.append(Problem(w, "rate_base_text must quote the page"))
    if ev["rate_base_source_url"] is not None:
        urls.check(ev["rate_base_source_url"], f"{w}.rate_base_source_url", out)
    if rule is not None:
        rw = f"{w}.stated_rule"
        if _keys(rule, RULE_KEYS, rw, out):
            if not _text(rule["rule_text"]):
                out.append(Problem(rw, "rule_text must quote the page"))
            initial, floor = rule["initial_rate_percent"], rule["floor_rate_percent"]
            ini_v = _rate_value(initial) if initial is not None else None
            flo_v = _rate_value(floor) if floor is not None else None
            if initial is not None and ini_v is None:
                out.append(Problem(rw, "initial_rate_percent must be a decimal string above 0 and at most 100"))
            if floor is not None and flo_v is None:
                out.append(Problem(rw, "floor_rate_percent must be a decimal string above 0 and at most 100"))
            change = rule["yearly_change_percent"]
            if change is not None:
                ok = isinstance(change, str) and SIGNED_RE.fullmatch(change) is not None
                if not ok or Decimal(change) == 0 or abs(Decimal(change)) > 100:
                    out.append(Problem(rw, "yearly_change_percent must be a signed non-zero decimal string "
                                           "from -100 to 100"))
            if ini_v is not None and flo_v is not None and flo_v > ini_v:
                out.append(Problem(rw, "floor_rate_percent must not be above initial_rate_percent"))
            if rate is not None and flo_v is not None and rate < flo_v:
                out.append(Problem(w, "rate_percent is below the stated floor"))
            urls.check(rule["source_url"], f"{rw}.source_url", out)
    base = ev["stated_base"]
    if base is not None:
        bw = f"{w}.stated_base"
        if ev["rate_base"] == "total-supply":
            out.append(Problem(w, "stated_base is not allowed with total-supply"))
        if _keys(base, BASE_KEYS, bw, out):
            if _amount(base["amount"]) is None:
                out.append(Problem(bw, "amount must be a positive decimal string in whole tokens"))
            if not _text(base["amount_text"]):
                out.append(Problem(bw, "amount_text must quote the page"))
            urls.check(base["source_url"], f"{bw}.source_url", out)
            d = _day(base["checked_at"])
            if d is None or d > today:
                out.append(Problem(bw, "checked_at must be YYYY-MM-DD, not after today"))
    label, label_url = ev["recipient_label"], ev["recipient_label_source_url"]
    if label is not None and not _text(label):
        out.append(Problem(w, "recipient_label must quote the page or be null"))
    if label_url is not None:
        if label is None:
            out.append(Problem(w, "recipient_label_source_url must be null when recipient_label is null"))
        urls.check(label_url, f"{w}.recipient_label_source_url", out)
    urls.check(ev["source_url"], f"{w}.source_url", out)
    if ev["source_published_on"] is not None and _day(ev["source_published_on"]) is None:
        out.append(Problem(w, "source_published_on must be YYYY-MM-DD or null"))
    if not _text(ev["reviewer"]):
        out.append(Problem(w, "reviewer must be a non-empty string"))


def _check_review(entry: dict, today: date, out: list[Problem]) -> None:
    rv = entry.get("review")
    if not _keys(rv, REVIEW_KEYS, "review", out):
        return
    if rv["status"] not in REVIEW_STATES:
        out.append(Problem("review", "status must be proposed or approved"))
    if not isinstance(rv["batch"], str) or not BATCH_RE.fullmatch(rv["batch"]):
        out.append(Problem("review", "batch must look like B01"))
    if rv["status"] == "approved":
        d = _day(rv["approved_on"])
        if d is None or d > today:
            out.append(Problem("review", "approved_on must be YYYY-MM-DD, not after today"))
        if rv["approved_by"] != "owner":
            out.append(Problem("review", "approved_by must be owner"))
        if not _text(rv["record_ref"]):
            out.append(Problem("review", "an approved entry needs record_ref"))
        try:
            current = content_sha256(entry)
        except (TypeError, ValueError):            # a float or other non-JSON value: invalid anyway
            current = None
        if current is None or rv["content_sha256"] != current:
            out.append(Problem("review", "content_sha256 does not match the content (edited after approval)"))
    elif any(rv[k] is not None for k in ("approved_on", "approved_by", "content_sha256", "record_ref")):
        out.append(Problem("review", "a proposed entry carries no approval fields"))


def coin_ids_of(registry) -> set[str]:
    """Every id and alt_id of an identity `Registry`."""
    out = set()
    for cid, coin in registry.coins.items():
        out.add(cid)
        out.update(coin.alt_ids)
    return out


def load_entry(path: Path, *, coin_ids, today: date) -> CoinEntry:
    cid = path.stem
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return CoinEntry(cid, True, problems=[Problem("file", f"unreadable: {type(exc).__name__}")])
    doc, problems = parse_bytes(raw)
    if doc is None:
        return CoinEntry(cid, True, raw=raw, problems=problems)
    problems = validate_entry(doc, coin_ids=coin_ids, today=today, expected_id=cid)
    rv = doc.get("review") if isinstance(doc.get("review"), dict) else {}
    return CoinEntry(cid, True, raw=raw, entry=doc, problems=problems,
                     effective=not problems and rv.get("status") == "approved")


def load_schedules(root: Path | None = None, *, eligible_ids, identity=None, today: date) -> CuratedSet:
    """Every file in `root` plus a `not-yet-researched` row for each eligible coin without a file."""
    root = Path(root) if root is not None else DEFAULT_ROOT
    if identity is None:
        from api.data.pair_trading import identity as identity_mod
        identity = identity_mod.load_registry()
    ids = coin_ids_of(identity)
    coins: dict[str, CoinEntry] = {}
    exists, error = root.is_dir(), None
    if exists:
        try:
            files = sorted(p for p in root.iterdir() if p.suffix == ".json" and p.is_file())
        except OSError as exc:
            files, error = [], f"curated folder unreadable: {type(exc).__name__}"
        for p in files:
            coins[p.stem] = load_entry(p, coin_ids=ids, today=today)
    elif root.exists():
        error = "curated folder is not a directory"
    for cid in eligible_ids:
        if cid and cid not in coins:
            coins[cid] = CoinEntry(cid, False)
    return CuratedSet(root=root, coins=coins, folder_exists=exists, error=error)


def effective_entries(curated: CuratedSet) -> dict[str, dict]:
    return {cid: c.entry for cid, c in curated.coins.items() if c.effective and c.entry is not None}


def _entry_urls(entry: dict) -> list[tuple[str, tuple[str, ...]]]:
    found: list[tuple[str, tuple[str, ...]]] = []
    for ev in entry.get("events") or []:
        if not isinstance(ev, dict):
            continue
        eid = ev.get("event_id") if isinstance(ev.get("event_id"), str) else ""
        ids = (eid,) if eid else ()
        for key in ("source_url", "flag_source_url", "rate_base_source_url", "recipient_label_source_url"):
            if ev.get(key):
                found.append((ev[key], ids))
        for key in ("stated_rule", "stated_base"):
            sub = ev.get(key)
            if isinstance(sub, dict) and sub.get("source_url"):
                found.append((sub["source_url"], ids))
    for oc in entry.get("onchain_checks") or []:
        if isinstance(oc, dict) and oc.get("accounts_source_url"):
            found.append((oc["accounts_source_url"], ()))
    for c in entry.get("checked_sources") or []:
        if isinstance(c, dict) and c.get("url"):
            found.append((c["url"], ()))
    return found


def cited_urls(curated: CuratedSet) -> list[CitedUrl]:
    """One row per (url, coin): every cited URL with its citing events; fragments dropped."""
    out: list[CitedUrl] = []
    for cid, c in sorted(curated.coins.items()):
        if c.entry is None:
            continue
        merged: dict[str, tuple[str, set[str]]] = {}
        for url, eids in _entry_urls(c.entry):
            n = normalize_url(url)
            if n is None:
                continue
            host, ids = merged.get(n[0], (n[1], set()))
            ids.update(eids)
            merged[n[0]] = (host, ids)
        for url, (host, ids) in merged.items():
            out.append(CitedUrl(url, host, cid, tuple(sorted(ids)), c.effective))
    return out


def project_hosts(curated: CuratedSet, batch: str | None = None) -> list[str]:
    """Hosts the page watcher would check for these entries (all, or one batch)."""
    keep = {cid for cid, c in curated.coins.items() if c.entry is not None and (
        batch is None or (isinstance(c.entry.get("review"), dict) and c.entry["review"].get("batch") == batch))}
    return sorted({u.host for u in cited_urls(curated) if u.coin_id in keep})


def dump_entry(entry: dict) -> bytes:
    """The one fixed file format: schema key order, 2-space indent, `ensure_ascii=False`, LF, final newline."""
    return (json.dumps(_ordered(entry), indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _order(obj: dict, keys: tuple[str, ...]) -> dict:
    out = {k: obj[k] for k in keys if k in obj}
    out.update({k: v for k, v in obj.items() if k not in out})
    return out


def _ordered(entry: dict) -> dict:
    e = _order(entry, TOP_KEYS)
    sub = {"project_domains": DOMAIN_KEYS, "checked_sources": CHECKED_KEYS, "onchain_checks": ONCHAIN_KEYS}
    for key, keys in sub.items():
        if isinstance(e.get(key), list):
            e[key] = [_order(x, keys) if isinstance(x, dict) else x for x in e[key]]
    if isinstance(e.get("events"), list):
        e["events"] = [_order(x, RATE_EVENT_KEYS if x.get("kind") == RATE_KIND else EVENT_KEYS)
                       if isinstance(x, dict) else x for x in e["events"]]
    for ev in e.get("events") or []:
        if not isinstance(ev, dict):
            continue
        for key, keys in (("derivation_inputs", DERIVATION_KEYS), ("stated_rule", RULE_KEYS),
                          ("stated_base", BASE_KEYS)):
            if isinstance(ev.get(key), dict):
                ev[key] = _order(ev[key], keys)
    if isinstance(e.get("review"), dict):
        e["review"] = _order(e["review"], REVIEW_KEYS)
    return e


# --- calculated yearly figure of a rate row (REF 12.5; pure: no network, no store read, no environment) -------------

@dataclass(frozen=True)
class RateFigure:
    value: str | None          # exact decimal string, tokens per year; None unless state is ok or stale
    state: str                 # "ok" | "stale" | "unavailable-input"
    reason: str                # exact REF 12.5 text; "" when ok
    label: str | None          # one of the two REF 12.5 labels when value is set
    source_id: str | None
    source_label: str | None
    base_field: str | None     # "total_supply" or "stated_base.amount" when used
    observed_at: str | None
    fetched_at: str | None


def _none(reason: str) -> RateFigure:
    return RateFigure(None, "unavailable-input", reason, None, None, None, None, None, None)


def _product(rate: str, base: str) -> str | None:
    """`rate x base / 100`, exact to 100 digits; None when it needs more (never rounded)."""
    with decimal.localcontext() as ctx:
        ctx.prec = 100
        ctx.traps[decimal.Inexact] = True
        try:
            v = Decimal(rate) * Decimal(base) / 100
            return format(v.normalize(), "f")
        except decimal.Inexact:
            return None


def rate_tokens_per_year(coin_id: str, row: dict, supply: dict | None, *, now: datetime,
                         missing_reason: str = "") -> RateFigure:
    """REF 12.5 table, first match wins. `supply`: one `supply_projection` record of this coin, or None."""
    from api.data.pair_trading.coingecko_store import STALE, STALE_AFTER, parse_time
    if row.get("kind") != RATE_KIND:
        raise ValueError("rate_tokens_per_year: not a rate-based-issuance row")
    if now.tzinfo is None:
        raise ValueError("rate_tokens_per_year: now must be timezone-aware")
    if supply is not None and supply.get("coin_id") != coin_id:
        raise ValueError(f"rate_tokens_per_year: supply record is for {supply.get('coin_id')!r}, not {coin_id!r}")
    rate = row.get("rate_percent")
    if rate is None:
        return _none(RULE_ONLY)
    base_kind, stated = row.get("rate_base"), row.get("stated_base")
    if base_kind in ("staked-supply", "as-stated") and stated is not None:
        value = _product(rate, stated["amount"])
        if value is None:
            return _none(TOO_LONG)
        name = "staked supply" if base_kind == "staked-supply" else "stated base"
        host = (normalize_url(stated["source_url"]) or ("", ""))[1]
        label = (f"calculated from {rate}% x {name} {stated['amount']} as stated on {host} "
                 f"(checked {stated['checked_at']})")
        return RateFigure(value, "ok", "", label, CURATED_SOURCE[0], CURATED_SOURCE[1], "stated_base.amount",
                          f"{stated['checked_at']}T00:00:00Z", None)
    if base_kind == "staked-supply":
        return _none(NO_STAKED)
    if base_kind == "as-stated":
        return _none(UNMAPPED)
    if supply is None:
        return _none(f"{NO_SNAPSHOT}: {missing_reason}" if missing_reason else NO_SNAPSHOT)
    total = supply.get("total_supply")
    try:
        total_ok = isinstance(total, str) and Decimal(total).is_finite() and Decimal(total) > 0
    except InvalidOperation:
        total_ok = False
    if not total_ok:
        return _none(NO_TOTAL)
    age_ts = supply.get("observed_at") or supply.get("fetched_at")
    if not age_ts:
        return _none(NO_SNAPSHOT)
    value = _product(rate, total)
    if value is None:
        return _none(TOO_LONG)
    at = parse_time(age_ts)
    stale = now - at > STALE_AFTER
    day = at.astimezone(timezone.utc).date().isoformat()
    label = f"calculated from {rate}% x total_supply (via CoinGecko) on {day}"
    return RateFigure(value, "stale" if stale else "ok", STALE if stale else "", label, SUPPLY_SOURCE[0],
                      SUPPLY_SOURCE[1], "total_supply", age_ts, supply.get("fetched_at"))
