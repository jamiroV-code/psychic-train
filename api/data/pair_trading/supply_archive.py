"""Immutable daily supply archive (Phase 06 Stage 1, S1-B1; contracts REF 12.1; decisions 1-3).

    <CACHE_ROOT>/pair_trading/supply/archive/<source_id>/<YYYY-MM-DD>/<member>
    <CACHE_ROOT>/pair_trading/supply/archive/<source_id>/<YYYY-MM-DD>/runs/<run-time>.json

First write wins: a member's bytes go to a temporary file in `archive/<source_id>/.staging/` (same volume), are
flushed and fsynced, then hard-linked to the final name with `os.link` (fails with `FileExistsError` when the
member exists, on NTFS and POSIX) and the temporary name is removed; the member is then set read-only. `os.replace`
is never used for a member, because it overwrites. Any other link failure (a file system without hard links) is a
`write-failed` outcome, never a silent overwrite. Only the run's own UTC date (taken once at run start) is written;
an earlier day's folder is never written again. A date with no member is a gap. Readers ignore `.staging/`.

No network source keeps a raw body: each source has a fixed member list (`retain_raw` no).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path, PurePosixPath

from api.data import cache

FORMAT = 1
STAGING = ".staging"
RUNS = "runs"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_COIN_MEMBER = re.compile(r"^schedules/[a-z0-9][a-z0-9-]*\.json$")
# Allowed members per source (decision 1). Anything else, a raw body included, is refused.
MEMBERS: dict[str, tuple[str, ...]] = {
    "curated-unlock-schedules": ("universe.json", "manifest.json"),
    "coingecko-supply": ("supply_inputs.json",),
    "xrpl-escrow": ("escrows.json", "check.json"),
    "unlock-page-watch": ("pages.json", "review_needed.json"),
}


class ArchiveRefused(ValueError):
    """A write the archive never makes: another date, an unknown member or source, a path outside the day."""


@dataclass(frozen=True)
class MemberWrite:
    member: str
    outcome: str                                # written | already-present | write-failed
    sha256: str
    bytes: int
    reason: str = ""
    meta: dict = field(default_factory=dict)


@dataclass
class Day:
    members: dict[str, bytes]
    runs: list[dict]


def archive_root() -> Path:
    return cache.cache_root() / "pair_trading" / "supply" / "archive"


def json_bytes(doc: dict) -> bytes:
    """A JSON member or run file with its `format` first; LF, final newline."""
    return (json.dumps({"format": FORMAT, **doc}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _check_member(source_id: str, member: str) -> PurePosixPath:
    allowed = MEMBERS.get(source_id)
    if allowed is None:
        raise ArchiveRefused(f"archive: unknown source {source_id!r}")
    pp = PurePosixPath(member)
    if not member or pp.is_absolute() or ".." in pp.parts or pp.parts[0] in (STAGING, RUNS):
        raise ArchiveRefused(f"archive: member {member!r} is outside the day folder")
    ok = member in allowed or (source_id == "curated-unlock-schedules" and _COIN_MEMBER.fullmatch(member))
    if not ok:
        raise ArchiveRefused(f"archive: {member!r} is not a member of {source_id}")
    return pp


def _check_date(d: date, run_date: date) -> None:
    if d != run_date:
        raise ArchiveRefused(f"archive: only the run date {run_date} is written, not {d}")


def _link_into_place(source_id: str, final: Path, payload: bytes) -> tuple[str, str]:
    """`(outcome, reason)`. The temporary file never stays behind."""
    staging = archive_root() / source_id / STAGING
    staging.mkdir(parents=True, exist_ok=True)
    tmp = staging / f"{uuid.uuid4().hex}.tmp"
    try:
        with open(tmp, "xb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        final.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(tmp, final)
        except FileExistsError:
            return "already-present", ""
        except OSError as exc:
            return "write-failed", f"link failed: {type(exc).__name__}: {exc}"
        # Windows refuses to delete a read-only link, and both names share one attribute: unlink, then protect.
        tmp.unlink()
        os.chmod(final, stat.S_IREAD)
        return "written", ""
    finally:
        if tmp.exists():
            tmp.unlink()


def write_member(source_id: str, d: date, member: str, payload: bytes, meta: dict, *,
                 run_date: date) -> MemberWrite:
    """Write `payload` once as `<source_id>/<d>/<member>`; an existing member is `already-present` and kept."""
    pp = _check_member(source_id, member)
    _check_date(d, run_date)
    digest = hashlib.sha256(payload).hexdigest()
    final = archive_root() / source_id / d.isoformat() / Path(*pp.parts)
    if final.exists():
        return MemberWrite(member, "already-present", digest, len(payload), meta=meta)
    outcome, reason = _link_into_place(source_id, final, payload)
    return MemberWrite(member, outcome, digest, len(payload), reason, meta)


def write_run(source_id: str, d: date, run: dict, *, run_date: date) -> Path:
    """`runs/<YYYYMMDDTHHMMSSZ>.json` (a suffix when that second is taken); never replaces a run file."""
    if source_id not in MEMBERS:
        raise ArchiveRefused(f"archive: unknown source {source_id!r}")
    _check_date(d, run_date)
    stamp = re.sub(r"[-:]", "", str(run.get("run_at") or "")).replace("+0000", "Z") or "run"
    folder = archive_root() / source_id / d.isoformat() / RUNS
    payload = json_bytes(run)
    for n in range(1, 1000):
        final = folder / (f"{stamp}.json" if n == 1 else f"{stamp}-{n}.json")
        if final.exists():
            continue
        outcome, reason = _link_into_place(source_id, final, payload)
        if outcome == "written":
            return final
        if outcome == "write-failed":
            raise OSError(reason)
    raise OSError("archive: no free run file name")


def _day_dir(source_id: str, d: date) -> Path:
    return archive_root() / source_id / d.isoformat()


def read_day(source_id: str, d: date) -> Day:
    root = _day_dir(source_id, d)
    members: dict[str, bytes] = {}
    runs: list[dict] = []
    if root.is_dir():
        for p in sorted(root.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if rel.startswith(RUNS + "/"):
                try:
                    runs.append(json.loads(p.read_bytes()))
                except ValueError:
                    runs.append({"unreadable": rel})
            else:
                members[rel] = p.read_bytes()
    return Day(members, runs)


def dates(source_id: str) -> list[date]:
    """Dates with at least one member file (a run file alone is a gap)."""
    base = archive_root() / source_id
    out = []
    if base.is_dir():
        for p in base.iterdir():
            if p.is_dir() and DATE_RE.fullmatch(p.name) and any(
                    f.is_file() and f.relative_to(p).parts[0] != RUNS for f in p.rglob("*")):
                out.append(date.fromisoformat(p.name))
    return sorted(out)


def latest(source_id: str) -> date | None:
    ds = dates(source_id)
    return ds[-1] if ds else None


def first_date(source_id: str) -> date | None:
    ds = dates(source_id)
    return ds[0] if ds else None


def gaps(source_id: str, today: date) -> list[date]:
    """Every date from the first archived day through `today` that has no member. Nothing is filled."""
    ds = set(dates(source_id))
    if not ds:
        return []
    d, out = min(ds), []
    while d <= today:
        if d not in ds:
            out.append(d)
        d += timedelta(days=1)
    return out
