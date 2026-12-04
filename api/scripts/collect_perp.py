"""Perp collector (RFC-001 Stage 3).

    uv run --project api python api/scripts/collect_perp.py --job hl-snapshot
    uv run --project api python api/scripts/collect_perp.py --job hl-snapshot --dry-run
    uv run --project api python api/scripts/collect_perp.py --coverage [--days N]

Exit codes (no CLI flag or exit-code meaning changes in later updates):
    0  every coin written, no problems
    1  nothing written (fetch failed, lock held, write failed)
    2  written but flagged (a coin missing, an expected key absent, a refused
       coin, a release problem after the write, or a left-behind take-over guard)
Argument errors exit 2 from argparse before any run starts. A collection run always writes
the sidecar with the exit code it produced; --dry-run and --coverage write no sidecar.
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import argparse
import datetime as dt
import json

import httpx

from api.data import cache
from api.data.perp import hl_snapshot as hs
from api.data.perp import textlog
from api.data.perp.paths import hl_snapshot_path, perp_root

JOBS = ("hl-snapshot",)
EXIT_OK, EXIT_NOTHING, EXIT_FLAGGED = 0, 1, 2
_UTC = dt.timezone.utc
RUN_LOCK_STALE_SECONDS = 600
PROBLEM_GUARD_LEFT = "takeover-guard-left"
MAX_DIAGNOSTIC_PROBLEMS = 16
_SAFE_PROBLEM_CODES = frozenset({
    "body-too-large", "bad-json", "shape-drift", "no-response", "transport-error",
    "http-client-error", "http-error", "source-problem", "more-problems",
    "run-lock-token-lost", "run-lock-failed", "run-deadline-exceeded",
    "takeover-guard-left", "lock-release-denied",
    "data-read-denied", "data-write-denied", "torn-line", "lock-present",
    "lock-read-denied", "lock-create-denied", "lock-empty-or-unparseable",
    "lock-token-mismatch", "guard-present", "guard-held", "token-lost-after-create",
})


def _utc(now: dt.datetime | None) -> dt.datetime:
    if now is None:
        return dt.datetime.now(_UTC)
    if now.tzinfo is None:
        return now.replace(tzinfo=_UTC)
    return now.astimezone(_UTC)


def _stamp(when: dt.datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _sidecar_path(job: str) -> Path:
    return perp_root() / f"_last_run_{job}.json"


def _guard_state(coin: str, month: str) -> dict[str, bool]:
    path = hl_snapshot_path(coin, month)
    return {"lock": textlog.lock_path(path).exists(), "guard": textlog.guard_path(path).exists()}


def _run_data_path() -> Path:
    """The whole-run lock is the textlog lock of `_locks/hl-snapshot`, so its
    lock file is `hl-snapshot.lock` and its guard is `hl-snapshot.lock.takeover`."""
    return perp_root() / "_locks" / "hl-snapshot"


def run_target() -> Path:
    return textlog.lock_path(_run_data_path())


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Perp collector")
    parser.add_argument("--job", choices=JOBS)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--coverage", action="store_true")
    parser.add_argument("--days", type=int, default=2)
    args = parser.parse_args(argv)
    if not args.coverage and args.job is None:
        parser.error("--job is required unless --coverage is given")
    return args


def coverage_report(days: int, now: dt.datetime | None = None) -> int:
    end = _utc(now).date()
    start = end - dt.timedelta(days=days - 1)
    months = hs._months(start, end)
    for coin in hs.COINS:
        daily = hs.coverage(coin, start, end)
        present = sum(1 for _, has_snapshot in daily if has_snapshot)
        print(f"{coin} ok={present} gap={len(daily) - present}")
        states = [_guard_state(coin, month) for month in months]
        print(
            f"{coin} lock={_word(any(state['lock'] for state in states))} "
            f"guard={_word(any(state['guard'] for state in states))}"
        )
    run_guard = textlog.guard_path(_run_data_path())
    print(f"run-lock lock={_word(run_target().exists())} guard={_word(run_guard.exists())}")
    return EXIT_OK


def _word(flag: bool) -> str:
    return "present" if flag else "absent"

def _safe_problem_code(problem: str) -> str:
    if problem in _SAFE_PROBLEM_CODES:
        return problem
    if problem.startswith("http-"):
        status = problem[5:]
        if len(status) == 3 and status.isascii() and status.isdigit():
            return problem
    parts = problem.split(":", 2)
    if len(parts) == 2 and parts[0] in ("coin-missing", "not-written", "row-too-large"):
        return f"{parts[0]}:{parts[1]}" if parts[1] in hs.COINS else "source-problem"
    if len(parts) == 3 and parts[1] in hs.COINS and parts[0] in ("key-absent", "null-value"):
        if parts[2] in hs.EXPECTED_KEYS:
            return f"{parts[0]}:{parts[1]}:{parts[2]}"
    return "source-problem"


def _safe_problem_codes(problems: list[str]) -> list[str]:
    codes: list[str] = []
    seen: set[str] = set()
    for problem in problems:
        code = _safe_problem_code(problem)
        if code in seen:
            continue
        if len(codes) == MAX_DIAGNOSTIC_PROBLEMS - 1:
            codes.append("more-problems")
            break
        codes.append(code)
        seen.add(code)
    return codes


def _fetch_and_write(
    snapshot_client: httpx.AsyncClient | None, snapshot_transport: httpx.AsyncBaseTransport | None,
    now: dt.datetime | None, handle: textlog.Handle,
) -> tuple[int, list[str], int, str | None]:
    result = hs.fetch_snapshot(client=snapshot_client, now=now, transport=snapshot_transport)
    problems = list(result.problems)
    if result.status != "ok":
        return EXIT_NOTHING, problems, 0, None
    response_month = result.collected_at_utc[:7]
    written, _ = hs.write_snapshot(result, handle, problems)
    if written == 0:
        return EXIT_NOTHING, problems, 0, response_month
    if problems or written < len(hs.COINS):
        return EXIT_FLAGGED, problems, written, response_month
    return EXIT_OK, problems, written, response_month


def _collect(
    job: str, snapshot_client: httpx.AsyncClient | None,
    snapshot_transport: httpx.AsyncBaseTransport | None, now: dt.datetime | None,
) -> int:
    started = _utc(now)
    run_problems: list[str] = []
    code, problems = EXIT_NOTHING, []
    response_month = None
    try:
        _run_data_path().parent.mkdir(parents=True, exist_ok=True)
        with textlog.locked(_run_data_path(), wait_seconds=0.0, takeover=True,
                            stale_seconds=RUN_LOCK_STALE_SECONDS) as handle:
            run_problems = handle.problems
            code, problems, _, response_month = _fetch_and_write(
                snapshot_client, snapshot_transport, now, handle,
            )
    except textlog.LockHeld as held:
        code, problems = EXIT_NOTHING, [held.reason, *held.problems]
    except OSError:
        code, problems = EXIT_NOTHING, ["run-lock-failed"]
    problems.extend(run_problems)
    run_guard = textlog.guard_path(_run_data_path())
    if PROBLEM_GUARD_LEFT not in problems and run_guard.exists():
        problems.append(PROBLEM_GUARD_LEFT)
    if code == EXIT_OK and problems:
        code = EXIT_FLAGGED
    finished = _utc(now) if now is not None else dt.datetime.now(_UTC)
    month = response_month or _stamp(started)[:7]
    lock_guard = {coin: _guard_state(coin, month) for coin in hs.COINS}
    lock_guard["run-lock"] = {"guard": run_guard.exists(), "lock": run_target().exists()}
    payload = {"job": job, "started_utc": _stamp(started), "finished_utc": _stamp(finished),
               "exit_code": code, "problems": _safe_problem_codes(problems), "lock_guard": lock_guard}
    try:
        path = _sidecar_path(job)
        path.parent.mkdir(parents=True, exist_ok=True)
        cache._atomic_write_json(payload, path)
    except OSError:
        print("sidecar could not be written", file=sys.stderr)
        code = max(code, EXIT_FLAGGED)
    return code


def _dry_run(
    snapshot_client: httpx.AsyncClient | None, snapshot_transport: httpx.AsyncBaseTransport | None,
    now: dt.datetime | None,
) -> int:
    result = hs.fetch_snapshot(client=snapshot_client, now=now, transport=snapshot_transport)
    print(json.dumps({
        "status": result.status,
        "coins": {coin: int(coin in result.coins) for coin in hs.COINS},
        "problems": _safe_problem_codes(result.problems),
    }, sort_keys=True, separators=(",", ":")))
    return EXIT_OK if result.status == "ok" else EXIT_NOTHING


def run(
    argv: list[str], client: httpx.Client | None = None, now: dt.datetime | None = None,
    snapshot_client: httpx.AsyncClient | None = None,
    snapshot_transport: httpx.AsyncBaseTransport | None = None,
) -> int:
    args = _parse(argv)
    if args.coverage:
        return coverage_report(args.days, now)
    if client is not None:
        raise TypeError("snapshot jobs accept snapshot_client or snapshot_transport, not a synchronous client")
    if args.dry_run:
        return _dry_run(snapshot_client, snapshot_transport, now)
    return _collect(args.job, snapshot_client, snapshot_transport, now)




def main(argv: list[str] | None = None) -> int:
    return run(sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    sys.exit(main())
