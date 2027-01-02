"""The book of every try (Step 6, plan PR 1): what was going to be tried, every look at what really happened, what came of it, and what was
said about it. Four tables in the file of the research queue, and every one only grows: a row is never changed and never removed.

- A **campaign** is written before anybody sees a result: its question, its descriptions word for word with the role of each.
- A **look** is written and on the disk before a job reads its first number. A look without a result counts as a try that was lost.
- A **trial** is what came of a look: its state, and the series of days in whole millionths of a dollar.
- A **report** is what the proof said about a campaign.

Every row holds the digest of the row before it in its table, so a row that is changed, removed or put between breaks the chain, and then nothing is
written any more. This module opens no connection: `experiments_queue` does, and hands it one inside a transaction."""
from __future__ import annotations

from array import array
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date
import hashlib
import json
import secrets
import sqlite3
import sys
import threading
from typing import Any
import uuid
import zlib

ROLES = ("candidate", "registered", "explains", "robustness", "look")
STATES = ("completed", "failed", "cancelled", "interrupted")
REPORTS = ("decision", "note")
STRATEGIES = ("trend_legs", "strong_weak", "spot_season")
CODEC = "zlib+i64le/v1"
MOST_DAYS = 20_000
TABLES = ("campaigns", "looks", "trials", "validation_reports")
FIRST = "empty"

_CREATE = (
    """CREATE TABLE IF NOT EXISTS campaigns (
      seq INTEGER PRIMARY KEY, campaign_id TEXT NOT NULL UNIQUE, created_utc TEXT NOT NULL, name TEXT NOT NULL,
      hypothesis TEXT NOT NULL CHECK (length(hypothesis) BETWEEN 1 AND 2000), stage INTEGER NOT NULL CHECK (stage IN (1, 2)),
      period_start TEXT NOT NULL, period_end TEXT NOT NULL, ingest_cutoff INTEGER NOT NULL, human_prior_cutoff TEXT, carried_from TEXT,
      specs_json TEXT NOT NULL, prev_digest TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)""",
    """CREATE TABLE IF NOT EXISTS looks (
      seq INTEGER PRIMARY KEY, look_id TEXT NOT NULL UNIQUE, campaign_id TEXT NOT NULL, job_id TEXT NOT NULL UNIQUE, spec_sha256 TEXT NOT NULL,
      begun_utc TEXT NOT NULL, prev_digest TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)""",
    f"""CREATE TABLE IF NOT EXISTS trials (
      seq INTEGER PRIMARY KEY, trial_id TEXT NOT NULL UNIQUE, look_id TEXT NOT NULL UNIQUE, recorded_utc TEXT NOT NULL,
      status TEXT NOT NULL CHECK (status IN {STATES}), error_code TEXT, run_digest TEXT, code_commit TEXT, numbers_json TEXT NOT NULL,
      series_json TEXT NOT NULL, prev_digest TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)""",
    """CREATE TABLE IF NOT EXISTS trial_series (
      trial_id TEXT NOT NULL, name TEXT NOT NULL, codec TEXT NOT NULL, data BLOB NOT NULL, PRIMARY KEY (trial_id, name))""",
    f"""CREATE TABLE IF NOT EXISTS validation_reports (
      seq INTEGER PRIMARY KEY, report_id TEXT NOT NULL UNIQUE, campaign_id TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN {REPORTS}),
      created_utc TEXT NOT NULL, method_json TEXT NOT NULL, results_json TEXT NOT NULL, prev_digest TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)""",
)
SCHEMA = (*_CREATE, *(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{what.lower()} BEFORE {what} ON {table} BEGIN SELECT RAISE(ABORT, 'append-only ledger'); END"
                      for table in (*TABLES, "trial_series") for what in ("UPDATE", "DELETE")))


class Refused(ValueError):
    """`str()` is the code: `unregistered-spec`, `duplicate-trial`, `unknown-campaign` and the like."""


class LedgerBroken(RuntimeError):
    """A chain does not hold. Nothing is written any more, and the file stays as it is."""


# ---------------------------------------------------------------- a series of days

@dataclass(frozen=True)
class Days:
    """What an account gained or lost on every day, in millionths of a dollar, from `first` on, and the money it began with."""
    first: date
    start_micro: int
    micro: tuple[int, ...]

    def packed(self) -> bytes:
        if not 1 <= len(self.micro) <= MOST_DAYS or any(isinstance(v, bool) or not isinstance(v, int) for v in (self.start_micro, *self.micro)):
            raise ValueError("whole millionths of a dollar, for one day or more")
        try:
            out = array("q", self.micro)
        except OverflowError as e:
            raise ValueError("a number that does not fit in 64 bits") from e
        if sys.byteorder == "big":
            out.byteswap()
        return zlib.compress(out.tobytes(), 9)

    def returns(self, reference_micro: int | None = None) -> list[float]:
        """The change of every day as a part of the money: of the fixed size `reference_micro`, or of the account at the end of the day before.
        An account with nothing left earns nothing more."""
        if reference_micro is not None and (type(reference_micro) is not int or reference_micro <= 0):
            raise ValueError("the fixed size is a whole number above zero")
        out, account = [], self.start_micro
        for gain in self.micro:
            out.append(gain / (reference_micro or account) if account > 0 else 0.0)
            account += gain if account > 0 else 0
        return out

    def about(self) -> dict[str, Any]:
        raw = zlib.decompress(self.packed())
        return {"first": self.first.isoformat(), "days": len(self.micro), "start_micro": self.start_micro, "sha256": hashlib.sha256(raw).hexdigest()}


def unpack(about: Mapping[str, Any], codec: str, data: bytes) -> Days:
    try:
        raw = zlib.decompress(data) if codec == CODEC else b""
    except (zlib.error, TypeError) as e:
        raise LedgerBroken("a series cannot be read") from e
    if hashlib.sha256(raw).hexdigest() != about["sha256"] or len(raw) != 8 * about["days"]:
        raise LedgerBroken("a series is not what was written")
    out = array("q")
    out.frombytes(raw)
    if sys.byteorder == "big":
        out.byteswap()
    return Days(date.fromisoformat(about["first"]), about["start_micro"], tuple(out))


# ---------------------------------------------------------------- the chain

def _text(what: Any) -> str:
    return json.dumps(what, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _digest(table: str, row: Mapping[str, Any]) -> str:
    return hashlib.sha256(_text([table, {k: v for k, v in row.items() if k != "digest"}]).encode("ascii")).hexdigest()


def _append(con: sqlite3.Connection, table: str, row: dict[str, Any]) -> None:
    if not con.in_transaction:
        raise RuntimeError("the ledger is written inside a transaction")
    last = con.execute(f"SELECT seq, digest FROM {table} ORDER BY seq DESC LIMIT 1").fetchone()
    row = {"seq": 1 if last is None else last["seq"] + 1, **row, "prev_digest": FIRST if last is None else last["digest"]}
    row["digest"] = _digest(table, row)
    con.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))


def verify(con: sqlite3.Connection) -> dict[str, int]:
    """Walks every chain and every series. The number of rows per table, or `LedgerBroken`."""
    count: dict[str, int] = {}
    for table in TABLES:
        before, n = FIRST, 0
        for n, row in enumerate(con.execute(f"SELECT * FROM {table} ORDER BY seq"), 1):
            row = dict(row)
            if row["seq"] != n or row["prev_digest"] != before or row["digest"] != _digest(table, row):
                raise LedgerBroken(f"{table}, row {row['seq']}")
            before = row["digest"]
        count[table] = n
    campaigns: dict[str, set[str]] = {}
    for r in con.execute("SELECT campaign_id, carried_from, specs_json FROM campaigns ORDER BY seq"):
        if r["carried_from"] is not None and r["carried_from"] not in campaigns:
            raise LedgerBroken("a campaign goes on from one that is not there")
        campaigns[r["campaign_id"]] = {Registered(**s).sha256 for s in json.loads(r["specs_json"])}
    if any(r["campaign_id"] not in campaigns for r in con.execute("SELECT campaign_id FROM validation_reports")):
        raise LedgerBroken("a report about a campaign that is not there")
    looks = {r["look_id"] for r in con.execute("SELECT look_id FROM looks")}
    if any(r["spec_sha256"] not in campaigns.get(r["campaign_id"], ()) for r in con.execute("SELECT campaign_id, spec_sha256 FROM looks")):
        raise LedgerBroken("a look at something that was not registered")
    told = {}
    for row in con.execute("SELECT trial_id, look_id, series_json FROM trials"):
        if row["look_id"] not in looks:
            raise LedgerBroken("a trial without a look")
        told |= {(row["trial_id"], name): about for name, about in json.loads(row["series_json"]).items()}
    for row in con.execute("SELECT * FROM trial_series"):
        unpack(told.pop((row["trial_id"], row["name"]), {"sha256": "", "days": 0}), row["codec"], row["data"])
    if told:
        raise LedgerBroken("a series is gone")
    return count


def head(con: sqlite3.Connection) -> str:
    """One short sign for the whole ledger as it is now. It goes out every day, so nobody can write another history unseen."""
    last = [(t, (con.execute(f"SELECT digest FROM {t} ORDER BY seq DESC LIMIT 1").fetchone() or [FIRST])[0]) for t in TABLES]
    return hashlib.sha256(_text(last).encode()).hexdigest()


# ---------------------------------------------------------------- what is written

@dataclass(frozen=True)
class Registered:
    text: str                                                        # the whole description, as `spec.text` writes it
    role: str
    name: str

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()

    @property
    def strategies(self) -> tuple[str, ...]:
        """Of a strategy book: the strategies in it, read from the description itself."""
        try:
            spec = json.loads(self.text)
        except ValueError:
            return ()
        return tuple(s for s in STRATEGIES if spec.get(s)) if isinstance(spec, dict) and spec.get("kind") == "strategy_book" else ()

    def rule(self, strategy: str) -> Any:
        part = json.loads(self.text).get(strategy)
        return part.get("rule") if isinstance(part, dict) else None


@dataclass(frozen=True)
class Campaign:
    campaign_id: str
    name: str
    hypothesis: str
    stage: int
    period: tuple[str, str]
    ingest_cutoff: int
    human_prior_cutoff: str | None
    carried_from: str | None
    specs: tuple[Registered, ...]
    digest: str

    def role(self, sha256: str) -> str:
        return next((s.role for s in self.specs if s.sha256 == sha256), "")


def register(con: sqlite3.Connection, *, now: str, name: str, hypothesis: str, stage: int, period: tuple[date, date], ingest_cutoff: int,
             specs: Sequence[Registered], human_prior_cutoff: date | None = None, carried_from: str | None = None) -> str:
    """A campaign, closed from the moment it is written: what is not in it now can never be tried in it."""
    digests = [s.sha256 for s in specs]
    candidates_fit(specs)
    if only_explains(specs) and carried_from is None:
        raise Refused("explains-what")
    if len(set(digests)) != len(digests):
        raise Refused("duplicate-spec")
    if any(s.role not in ROLES or s.role == "look" or not s.name.strip() for s in specs):
        raise Refused("unknown-role")
    if not hypothesis.strip() or not name.strip():
        raise Refused("question-needed")
    if type(stage) is not int or stage not in (1, 2) or type(ingest_cutoff) is not int or ingest_cutoff < 1:
        raise Refused("stage-or-cutoff-invalid")
    if period[0] >= period[1]:
        raise Refused("period-empty")
    if carried_from is not None and campaign(con, carried_from) is None:
        raise Refused("unknown-campaign")
    if any(len(s.strategies) > 1 and _seen(con, s.strategies, stage) for s in specs):
        raise Refused("combination-after-the-look")
    campaign_id = str(uuid.uuid4())
    _append(con, "campaigns", {
        "campaign_id": campaign_id, "created_utc": now, "name": name, "hypothesis": hypothesis, "stage": stage, "period_start": period[0].isoformat(),
        "period_end": period[1].isoformat(), "ingest_cutoff": ingest_cutoff, "human_prior_cutoff": human_prior_cutoff and human_prior_cutoff.isoformat(),
        "carried_from": carried_from, "specs_json": _text([asdict(s) for s in specs])})
    return campaign_id


def only_explains(specs: Sequence[Registered]) -> bool:
    """A campaign that asks why, about the one it goes on from. Nothing in it can earn anything, so nothing in it is sealed."""
    return bool(specs) and all(s.role == "explains" for s in specs)


def candidates_fit(specs: Sequence[Registered]) -> None:
    """One candidate; or strategy books, each strategy once, and beside them at most one combination of all of them (D21). What only explains a
    combination, or tries its sturdiness, may stand beside it. Or explanations alone, of one strategy each."""
    if only_explains(specs) and all(len(s.strategies) == 1 for s in specs):
        return
    candidates = [s for s in specs if s.role == "candidate"]
    if not candidates or len(candidates) > 1 and not all(s.strategies for s in candidates):
        raise Refused("one-candidate-needed")
    single = [s for s in candidates if len(s.strategies) == 1]
    alone = {s.strategies[0]: s for s in single}
    if len(alone) != len(single):
        raise Refused("one-candidate-per-strategy")
    chosen = [s for s in candidates if len(s.strategies) > 1]
    others = [s for s in specs if len(s.strategies) > 1 and s.role != "candidate"]
    if (len(chosen) > 1 or any(s.role == "registered" for s in others) or others and not chosen
            or any(set(s.strategies) != set(alone) for s in (*chosen, *others))
            or any(s.rule(name) is None or s.rule(name) != chosen[0].rule(name) for name, s in alone.items() if chosen)):
        raise Refused("combination-after-the-look")


def _seen(con: sqlite3.Connection, strategies: Iterable[str], stage: int, *, but: str = "") -> bool:
    """Has anybody looked at one of these strategies in another campaign of this stage, whatever its numbers were?"""
    wanted = set(strategies)
    for r in con.execute("SELECT campaign_id FROM campaigns WHERE stage = ? AND campaign_id <> ?", (stage, but)).fetchall():
        other = campaign(con, r["campaign_id"])
        looked = {x["spec_sha256"] for x in con.execute("SELECT spec_sha256 FROM looks WHERE campaign_id = ?", (r["campaign_id"],))}
        if any(s.sha256 in looked and wanted & set(s.strategies) for s in other.specs):
            return True
    return False


def decided(con: sqlite3.Connection, campaign_id: str) -> bool:
    return con.execute("SELECT 1 FROM validation_reports WHERE campaign_id = ? AND kind = 'decision'", (campaign_id,)).fetchone() is not None


def begin(con: sqlite3.Connection, *, now: str, campaign_id: str, job_id: str, spec_sha256: str) -> str:
    """This job begins to look. The caller commits before it reads anything."""
    found = campaign(con, campaign_id)
    if found is None:
        raise Refused("unknown-campaign")
    if not found.role(spec_sha256):
        raise Refused("unregistered-spec")
    if decided(con, campaign_id):
        raise Refused("campaign-decided")
    together = next(s for s in found.specs if s.sha256 == spec_sha256).strategies
    if len(together) > 1 and _seen(con, together, found.stage, but=campaign_id):
        raise Refused("combination-after-the-look")
    if con.execute("SELECT 1 FROM looks l JOIN trials t USING (look_id) WHERE l.campaign_id = ? AND l.spec_sha256 = ? AND t.status = 'completed'",
                   (campaign_id, spec_sha256)).fetchone():
        raise Refused("duplicate-trial")
    if con.execute("SELECT 1 FROM looks l LEFT JOIN trials t USING (look_id) WHERE l.campaign_id = ? AND l.spec_sha256 = ? AND t.look_id IS NULL",
                   (campaign_id, spec_sha256)).fetchone():
        raise Refused("another-look-is-open")
    look_id = str(uuid.uuid4())
    _append(con, "looks", {"look_id": look_id, "campaign_id": campaign_id, "job_id": job_id, "spec_sha256": spec_sha256, "begun_utc": now})
    return look_id


def record(con: sqlite3.Connection, *, now: str, look_id: str, status: str, error_code: str | None = None, run_digest: str | None = None,
           code_commit: str | None = None, numbers: Mapping[str, Any] | None = None, series: Mapping[str, Days] | None = None) -> str:
    """What came of a look. Once: a second one for the same look is refused by the table."""
    if status not in STATES or (status == "completed") != bool(series) or (status == "completed") != (error_code is None):
        raise ValueError("a completed trial has its series, and every other one a reason")
    look = con.execute("SELECT campaign_id FROM looks WHERE look_id = ?", (look_id,)).fetchone()
    if look is None:
        raise Refused("unknown-look")
    if status == "completed" and decided(con, look["campaign_id"]):
        raise Refused("campaign-decided")
    trial_id, series = str(uuid.uuid4()), dict(series or {})
    _append(con, "trials", {
        "trial_id": trial_id, "look_id": look_id, "recorded_utc": now, "status": status, "error_code": error_code, "run_digest": run_digest, "code_commit": code_commit,
        "numbers_json": _text(dict(numbers or {})), "series_json": _text({name: days.about() for name, days in series.items()})})
    con.executemany("INSERT INTO trial_series VALUES (?, ?, ?, ?)", [(trial_id, name, CODEC, days.packed()) for name, days in series.items()])
    return trial_id


def report(con: sqlite3.Connection, *, now: str, campaign_id: str, kind: str, method: Mapping[str, Any], results: Mapping[str, Any]) -> str:
    if campaign(con, campaign_id) is None:
        raise Refused("unknown-campaign")
    if kind == "decision":
        if decided(con, campaign_id):
            raise Refused("campaign-decided")
        if con.execute("SELECT 1 FROM looks l LEFT JOIN trials t USING (look_id) WHERE l.campaign_id = ? AND t.look_id IS NULL", (campaign_id,)).fetchone():
            raise Refused("another-look-is-open")
    report_id = str(uuid.uuid4())
    _append(con, "validation_reports", {"report_id": report_id, "campaign_id": campaign_id, "kind": kind, "created_utc": now,
                                        "method_json": _text(dict(method)), "results_json": _text(dict(results))})
    return report_id


# ---------------------------------------------------------------- what is read

def campaign(con: sqlite3.Connection, campaign_id: str) -> Campaign | None:
    r = con.execute("SELECT * FROM campaigns WHERE campaign_id = ?", (campaign_id,)).fetchone()
    return None if r is None else Campaign(
        r["campaign_id"], r["name"], r["hypothesis"], r["stage"], (r["period_start"], r["period_end"]), r["ingest_cutoff"], r["human_prior_cutoff"], r["carried_from"],
        tuple(Registered(**s) for s in json.loads(r["specs_json"])), r["digest"])


def overview(con: sqlite3.Connection, campaign_id: str | None = None) -> list[dict[str, Any]]:
    """Every campaign, or one, newest first: how many descriptions it has, at how many of them somebody looked, and whether it is decided."""
    return [dict(r) for r in con.execute("""
        SELECT campaign_id, name, hypothesis, stage, created_utc, period_start, period_end, json_array_length(specs_json) AS tries,
               (SELECT count(DISTINCT spec_sha256) FROM looks l WHERE l.campaign_id = c.campaign_id) AS looked,
               EXISTS (SELECT 1 FROM validation_reports r WHERE r.campaign_id = c.campaign_id AND r.kind = 'decision') AS decided
        FROM campaigns c WHERE ? IS NULL OR campaign_id = ? ORDER BY seq DESC""", (campaign_id, campaign_id))]


@dataclass(frozen=True)
class Report:
    report_id: str
    kind: str
    created_utc: str
    method: Mapping[str, Any]
    results: Mapping[str, Any]


def reports(con: sqlite3.Connection, campaign_id: str) -> list[Report]:
    """What was said about a campaign, oldest first."""
    return [Report(r["report_id"], r["kind"], r["created_utc"], json.loads(r["method_json"]), json.loads(r["results_json"]))
            for r in con.execute("SELECT * FROM validation_reports WHERE campaign_id = ? ORDER BY seq", (campaign_id,))]


def campaign_of(con: sqlite3.Connection, trial_id: str) -> str | None:
    r = con.execute("SELECT l.campaign_id FROM trials t JOIN looks l USING (look_id) WHERE t.trial_id = ?", (trial_id,)).fetchone()
    return None if r is None else r["campaign_id"]


def look_of(con: sqlite3.Connection, job_id: str) -> tuple[str, str | None] | None:
    """The look of a job, and the state of its trial when there is one."""
    r = con.execute("SELECT l.look_id, t.status FROM looks l LEFT JOIN trials t USING (look_id) WHERE l.job_id = ?", (job_id,)).fetchone()
    return None if r is None else (r["look_id"], r["status"])


@dataclass(frozen=True)
class Trial:
    trial_id: str
    job_id: str
    spec_sha256: str
    role: str
    name: str
    status: str
    error_code: str | None
    sealed: bool                                                     # an explanation stays closed until the decision of its campaign is written
    numbers: Mapping[str, Any] | None
    series: Mapping[str, Days] | None
    digest: str
    runs: tuple[str, ...] = ()                                       # the names of its series


def trials(con: sqlite3.Connection, campaign_id: str, *, names: Iterable[str] = (), for_the_proof: bool = False, only: str | None = None) -> list[Trial]:
    """Every look of a campaign with what came of it, oldest first; one that is still open or was lost has the status `interrupted` and no digest.
    `names`: which series to unpack. What is sealed comes without any number; only the proof itself may count with it (`for_the_proof`).
    `only`: this one trial."""
    found = campaign(con, campaign_id)
    if found is None:
        raise Refused("unknown-campaign")
    opened = decided(con, campaign_id) or only_explains(found.specs)
    out, known, wanted = [], {s.sha256: s for s in found.specs}, set(names)
    for r in con.execute("SELECT l.job_id, l.spec_sha256, t.* FROM looks l LEFT JOIN trials t USING (look_id) WHERE l.campaign_id = ? AND (? IS NULL OR t.trial_id = ?) ORDER BY l.seq",
                         (campaign_id, only, only)).fetchall():
        spec = known[r["spec_sha256"]]
        sealed = spec.role == "explains" and not opened and not for_the_proof
        series, runs = None, ()
        if r["status"] == "completed" and not sealed:
            about = json.loads(r["series_json"])
            runs = tuple(about)
            series = {s["name"]: unpack(about[s["name"]], s["codec"], s["data"]) for s in con.execute("SELECT * FROM trial_series WHERE trial_id = ?", (r["trial_id"],)) if s["name"] in wanted} if wanted else {}
        out.append(Trial(r["trial_id"] or "", r["job_id"], r["spec_sha256"], spec.role, spec.name, r["status"] or "interrupted", r["error_code"], sealed,
                         None if sealed or r["numbers_json"] is None else json.loads(r["numbers_json"]), series, r["digest"] or "", runs))
    return out


def looks_before(con: sqlite3.Connection, campaign_id: str) -> int:
    """`carried_looks`: every try of the campaigns this one goes on from, all the way back. Tries of the role `robustness` are not counted (MF 9.3)."""
    n, seen, at = 0, {campaign_id}, campaign(con, campaign_id)
    while at is not None and at.carried_from is not None and at.carried_from not in seen:
        seen.add(at.carried_from)
        before = campaign(con, at.carried_from)
        n += sum(before.role(r["spec_sha256"]) != "robustness" for r in con.execute("SELECT spec_sha256 FROM looks WHERE campaign_id = ?", (at.carried_from,)))
        at = before
    return n


# ---------------------------------------------------------------- who may look now

@dataclass(frozen=True)
class Look:
    look_id: str
    job_id: str
    spec_sha256: str
    thread: int


_open: dict[str, Look] = {}


def admit(look_id: str, job_id: str, spec_sha256: str) -> str:
    """Only `experiments_queue.looking` calls this, after the look is on the disk. The token stands nowhere but in this process."""
    token = secrets.token_hex(16)
    _open[token] = Look(look_id, job_id, spec_sha256, threading.get_ident())
    return token


def dismiss(token: str) -> None:
    _open.pop(token, None)


def look_behind(token: str | None) -> Look | None:
    """The look this token stands for, in the thread it was made in."""
    look = _open.get(token) if token else None
    return look if look is not None and look.thread == threading.get_ident() else None


def admitted(token: str | None, spec_sha256: str | None = None) -> bool:
    look = look_behind(token)
    return look is not None and spec_sha256 in (None, look.spec_sha256)
