"""The programs of the server (ops spec r3, sections c4, d1 to d3 and i3): every file in `deploy/systemd/` keeps its rules.

`faults` names what is wrong with one file. The real files have none, and each planted fault is found.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

DEPLOY = Path(__file__).resolve().parents[3] / "deploy"
SYSTEMD, HELPER = DEPLOY / "systemd", DEPLOY / "linux" / "wait-tailscale-ip"

DATA = "/var/lib/my_site"
OTHERS = tuple(f"{DATA}_{name}" for name in ("exec", "exec_paper", "backup"))
BASE = {"NoNewPrivileges": "yes", "ProtectSystem": "strict", "ProtectHome": "yes", "PrivateTmp": "yes", "PrivateDevices": "yes",
        "ProtectKernelTunables": "yes", "ProtectControlGroups": "yes", "LockPersonality": "yes", "RestrictRealtime": "yes"}
LISTENS = {"mysite-api", "mysite-web"}
WORKER, SYNC, WATCH, BACKUP = "mysite-research-worker", "mysite-sync-main", "mysite-watch", "mysite-backup"
# Everybody else is `mysite` with 0027
WHO = {WORKER: ("mysite-research", "0007"), SYNC: ("mysite-deploy", "0022"), WATCH: ("mysite-watch", "0027"), BACKUP: ("mysite-backup", "0027")}
MONOTONIC = {f"{SYNC}.timer": {"OnBootSec": ["5min"], "OnUnitInactiveSec": ["15min"]}, f"{WATCH}.timer": {"OnBootSec": ["3min"], "OnUnitActiveSec": ["2min"]}}
# What each program may write, read from the code (plan S1, F8). A program that is not here is not allowed.
WRITES = {
    "mysite-api": {DATA},
    "mysite-web": {"/opt/my_site/web/.next/cache"},
    "mysite-pair-collector": {f"{DATA}/cache/pair_trading"},
    "mysite-pair-archive": {f"{DATA}/cache/pair_trading"},
    "mysite-narrative-bot": {f"{DATA}/llm_onboarding", f"{DATA}/cache/attention/onboarding"},
    "mysite-collector": {f"{DATA}/cache/attention", f"{DATA}/cache/_state"},
    WORKER: {f"{DATA}/lake/tmp/research-worker", f"{DATA}/state/research", f"{DATA}/research"},
    SYNC: {f"{DATA}/state/sync", "/opt/my_site", "/opt/mysite-python", "/opt/mysite-duckdb"},
    WATCH: {f"{DATA}/state/watch"},
    BACKUP: {f"{DATA}_backup"},
    "mysite-attention-refresh": {DATA},                        # writes in the cache, the records, the budgets and the logs, as the API
    "mysite-attention-voices": {DATA},
    "mysite-solana": {DATA},
}
BATCH = {WORKER, "mysite-solana"}                                # the slice that gives way to the site
SLICES = {
    "prod-core.slice": {"CPUWeight": ["500"], "IOWeight": ["500"], "MemoryLow": ["2G"]},
    "research-batch.slice": {"CPUWeight": ["50"], "IOWeight": ["100"], "CPUQuota": ["400%"], "MemoryMax": ["3G"], "MemorySwapMax": ["1G"]},
}
WORKER_READS = {f"{DATA}/lake", f"{DATA}/archive", f"{DATA}/state/system_toggles.json"}


def parse(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in text.splitlines():
        if line and line[0] not in "#[":
            key, value = line.split("=", 1)
            out.setdefault(key.strip(), []).append(value.strip())
    return out


def paths(unit: dict[str, list[str]], *keys: str) -> list[str]:
    return [p.lstrip("-").split(":")[0] for key in keys for value in unit.get(key, []) for p in value.split()]


def inside(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder + "/")


def faults(name: str, text: str) -> list[str]:
    stem, kind = name.rsplit(".", 1)
    if kind == "slice":
        if name not in SLICES:
            return ["unknown file"]
        unit = parse(text)
        unit.pop("Description", None)
        return [] if unit == SLICES[name] else ["wrong limits"]
    if stem not in WRITES:                                       # also the retired mysite-htf-refresh and its like
        return ["unknown file"]
    unit, bad = parse(text), []
    if name in MONOTONIC:                                        # after a while off they simply run again
        return [] if {k: v for k, v in unit.items() if k.startswith("On")} == MONOTONIC[name] else ["another rhythm"]
    if kind == "timer":
        if unit.get("Persistent") != ["true"]:
            bad.append("a missed run is not made up")
        if any(not c.endswith((" Europe/Brussels", " UTC")) for c in unit.get("OnCalendar", [""])):
            bad.append("no time zone")
        return bad
    env = dict(e.split("=", 1) for line in unit.get("Environment", []) for e in shlex.split(line))
    worker = stem == WORKER
    start = " ".join(unit.get("ExecStart", []))
    for key, value in BASE.items():
        if unit.get(key) != [value]:
            bad.append(f"{key} is not {value}")
    user, umask = WHO.get(stem, ("mysite", "0027"))
    if unit.get("User") != [user]:
        bad.append("wrong user")
    if unit.get("UMask") != [umask]:
        bad.append("wrong umask")
    if unit.get("Slice") != ["research-batch.slice" if stem in BATCH else "prod-core.slice"]:
        bad.append("wrong slice")
    if "MemoryMax" not in unit:
        bad.append("no memory limit")
    if stem == SYNC:                                             # it replaces the site's Python, so it runs on that of the machine
        if start != "/usr/bin/python3 /opt/my_site/deploy/linux/sync_main.py":
            bad.append("not the program of the checkout")
    elif "uv run" in start or not start.startswith(("/opt/my_site/api/.venv/bin/python ", "/usr/bin/node ")):
        bad.append("not the program of the checkout")
    if any(address in text for address in ("0.0.0.0", "[::]")):
        bad.append("listens everywhere")
    if stem in LISTENS:
        if env.get("MYSITE_TS_IP") != "100.x.y.z" or "${MYSITE_TS_IP}" not in start or "wait-tailscale-ip" not in str(unit.get("ExecStartPre")):
            bad.append("address is not the checked one")
    elif stem != SYNC and unit.get("SocketBindDeny") != ["any"]:  # tools that build pages may open a port for themselves
        bad.append("may listen")
    if stem in (SYNC, WATCH) and env.get("MYSITE_TS_IP") != "100.x.y.z":
        bad.append("address is not the placeholder")
    if stem not in ("mysite-web", SYNC) and env.get("SCREENER_CACHE_ROOT") != f"{DATA}/cache":
        bad.append("no cache folder")                            # `cache.require_single_root` would end the program
    if stem != "mysite-web" and env.get("SCREENER_DUCKDB_EXTENSIONS") != "/opt/mysite-duckdb":
        bad.append("no DuckDB extensions")                       # the home folder is hidden, where DuckDB looks by itself
    if stem == "mysite-api" and env.get("SCREENER_CORS_ORIGINS") != "http://100.x.y.z:3000":
        bad.append("the pages' address is not the placeholder")
    if stem == "mysite-api" and env.get("SCREENER_PERP_LOG_PATH") != f"{DATA}/perp/confirmations.jsonl":
        bad.append("the Perps confirmations are not with the data")   # else in the checkout: not writable, and in no backup
    if any(part in key.upper() for key in env for part in ("TOKEN", "KEY", "SECRET", "PASSWORD", "CHAT_ID")):
        bad.append("a key in the file")
    if any(not f.startswith("-/etc/my_site/") for f in unit.get("EnvironmentFile", [])):
        bad.append("keys from a strange place")

    writes, hidden = set(paths(unit, "ReadWritePaths", "BindPaths")), paths(unit, "InaccessiblePaths")
    if writes != WRITES[stem]:
        bad.append("wrong write paths")
    if not set(OTHERS) - ({f"{DATA}_backup"} if stem in (WATCH, BACKUP) else set()) <= set(hidden):
        bad.append("sees the order program or the backups")
    if stem == BACKUP and (unit.get("IPAddressDeny") != ["any"] or unit.get("RestrictAddressFamilies") != ["AF_UNIX"]):
        bad.append("the backup has a network")
    if (stem.startswith("mysite-attention-") or stem == "mysite-solana") and unit.get("ConditionPathExists") != ["!/etc/my_site/trial.env"]:
        bad.append("fetches during the trial")
    if stem == BACKUP and unit.get("ReadOnlyPaths") != [DATA]:
        bad.append("the backup may write in the data")
    seen = paths(unit, "ReadWritePaths", "ReadOnlyPaths", "BindPaths", "BindReadOnlyPaths")
    if stem == SYNC and (unit.get("TemporaryFileSystem") != [f"{DATA}:ro"] or paths(unit, "BindPaths") != [f"{DATA}/state/sync"]):
        bad.append("the updates see the data")
    if any(inside(p, h) for p in seen for h in hidden):
        bad.append("a path below a hidden one")                  # systemd refuses to start such a unit
    if stem == "mysite-web" and DATA not in hidden:
        bad.append("the pages see the data")
    if worker:
        if unit.get("IPAddressDeny") != ["any"] or unit.get("RestrictAddressFamilies") != ["AF_UNIX"]:
            bad.append("the worker has a network")
        if f"{DATA}/state/system_toggles.json" not in paths(unit, "BindReadOnlyPaths"):
            bad.append("the worker cannot see its switch")       # then it is off for ever, without a word
        if not set(paths(unit, "BindReadOnlyPaths")) <= WORKER_READS or "ReadOnlyPaths" in unit:
            bad.append("the worker sees too much")
        if unit.get("TemporaryFileSystem") != [f"{DATA}:ro"]:
            bad.append("the worker sees all data")
    return bad


FILES = {p.name: p for p in sorted(SYSTEMD.iterdir())}


@pytest.mark.parametrize("name", FILES)
def test_every_file_keeps_the_rules(name):
    raw = FILES[name].read_bytes()
    assert b"\r" not in raw and raw.isascii()
    assert faults(name, raw.decode()) == []


def test_every_program_is_there():
    assert set(FILES) == {f"{stem}.service" for stem in WRITES} | set(SLICES) | {"mysite-pair-archive.timer", "mysite-backup.timer", "mysite-attention-refresh.timer", "mysite-attention-voices.timer", "mysite-solana.timer", *MONOTONIC}


@pytest.mark.parametrize("name, old, new, said", [
    ("mysite-api.service", "User=mysite\n", "", "wrong user"),
    ("mysite-api.service", "User=mysite\n", "User=root\n", "wrong user"),
    ("mysite-api.service", "ExecStart=/opt/my_site/api/.venv/bin/python", "ExecStart=/usr/local/bin/uv run python", "not the program of the checkout"),
    ("mysite-api.service", "--host ${MYSITE_TS_IP}", "--host 0.0.0.0", "listens everywhere"),
    ("mysite-api.service", "ExecStartPre=/bin/sh /opt/my_site/deploy/linux/wait-tailscale-ip\n", "", "address is not the checked one"),
    ("mysite-api.service", "Environment=SCREENER_CACHE_ROOT=/var/lib/my_site/cache\n", "", "no cache folder"),
    ("mysite-api.service", "EnvironmentFile=-/etc/my_site/api.env", "Environment=TELEGRAM_BOT_TOKEN=1", "a key in the file"),
    ("mysite-api.service", "Environment=PYTHONUNBUFFERED=1", 'Environment="PYTHONUNBUFFERED=1" "telegram_bot_token=1"', "a key in the file"),
    ("mysite-api.service", "Environment=SCREENER_DUCKDB_EXTENSIONS=/opt/mysite-duckdb\n", "", "no DuckDB extensions"),
    ("mysite-api.service", "ORIGINS=http://100.x.y.z:3000", "ORIGINS=http://100.101.102.103:3000", "the pages' address is not the placeholder"),
    ("mysite-api.service", "ORIGINS=http://100.x.y.z:3000", "ORIGINS=*", "the pages' address is not the placeholder"),
    ("mysite-api.service", "Environment=SCREENER_PERP_LOG_PATH=/var/lib/my_site/perp/confirmations.jsonl\n", "", "the Perps confirmations are not with the data"),
    ("mysite-api.service", "InaccessiblePaths=-/var/lib/my_site_exec ", "InaccessiblePaths=", "sees the order program or the backups"),
    ("mysite-web.service", "ReadWritePaths=-/opt/my_site/web/.next/cache", "ReadWritePaths=/var/lib/my_site", "wrong write paths"),
    ("mysite-web.service", "InaccessiblePaths=/var/lib/my_site ", "InaccessiblePaths=", "the pages see the data"),
    ("mysite-web.service", "ProtectHome=yes\n", "", "ProtectHome is not yes"),
    ("mysite-pair-collector.service", "MemoryMax=1G\n", "", "no memory limit"),
    ("mysite-pair-collector.service", "SocketBindDeny=any\n", "", "may listen"),
    ("mysite-pair-collector.service", "Slice=prod-core.slice", "Slice=system.slice", "wrong slice"),
    ("mysite-pair-collector.service", "-/var/lib/my_site_backup", "-/var/lib/my_site_backup /var/lib/my_site/cache", "a path below a hidden one"),
    ("mysite-narrative-bot.service", " /var/lib/my_site/cache/attention/onboarding", "", "wrong write paths"),
    ("mysite-collector.service", "/var/lib/my_site/cache/attention ", "/var/lib/my_site/attention ", "wrong write paths"),
    ("mysite-research-worker.service", "IPAddressDeny=any\n", "", "the worker has a network"),
    ("mysite-research-worker.service", " -/var/lib/my_site/state/system_toggles.json", "", "the worker cannot see its switch"),
    ("mysite-research-worker.service", "TemporaryFileSystem=/var/lib/my_site:ro\n", "", "the worker sees all data"),
    ("mysite-research-worker.service", "UMask=0007", "UMask=0027", "wrong umask"),
    ("mysite-research-worker.service", "BindReadOnlyPaths=", "BindReadOnlyPaths=/var/lib/my_site/state/supervisor.sqlite3 ", "the worker sees too much"),
    ("mysite-sync-main.service", "User=mysite-deploy", "User=mysite", "wrong user"),
    ("mysite-sync-main.service", "TemporaryFileSystem=/var/lib/my_site:ro\n", "", "the updates see the data"),
    ("mysite-sync-main.service", "ExecStart=/usr/bin/python3 ", "ExecStart=/opt/my_site/api/.venv/bin/python ", "not the program of the checkout"),
    ("mysite-sync-main.timer", "15min", "1min", "another rhythm"),
    ("mysite-watch.service", "User=mysite-watch", "User=mysite", "wrong user"),
    ("mysite-watch.service", "ReadWritePaths=/var/lib/my_site/state/watch", "ReadWritePaths=/var/lib/my_site/state", "wrong write paths"),
    ("mysite-watch.service", "MYSITE_TS_IP=100.x.y.z", "MYSITE_TS_IP=100.101.102.103", "address is not the placeholder"),
    ("mysite-research-worker.service", "BindReadOnlyPaths=", "BindReadOnlyPaths=/var/lib/my_site/state/direction_computed ", "the worker sees too much"),
    ("mysite-watch.service", "InaccessiblePaths=-/var/lib/my_site_exec ", "InaccessiblePaths=", "sees the order program or the backups"),
    ("mysite-attention-voices.service", "ConditionPathExists=!/etc/my_site/trial.env\n", "", "fetches during the trial"),
    ("mysite-solana.service", "ConditionPathExists=!/etc/my_site/trial.env\n", "", "fetches during the trial"),
    ("mysite-solana.service", "Slice=research-batch.slice", "Slice=prod-core.slice", "wrong slice"),
    ("mysite-backup.service", "User=mysite-backup", "User=mysite", "wrong user"),
    ("mysite-backup.service", "IPAddressDeny=any\n", "", "the backup has a network"),
    ("mysite-backup.service", "ReadOnlyPaths=/var/lib/my_site\n", "", "the backup may write in the data"),
    ("mysite-backup.service", "ReadWritePaths=/var/lib/my_site_backup", "ReadWritePaths=/var/lib/my_site_backup /var/lib/my_site", "wrong write paths"),
    ("prod-core.slice", "MemoryLow=2G\n", "", "wrong limits"),
    ("research-batch.slice", "MemoryMax=3G\n", "", "wrong limits"),
    ("research-batch.slice", "CPUQuota=400%", "CPUQuota=600%", "wrong limits"),
    ("mysite-pair-archive.timer", " Europe/Brussels", "", "no time zone"),
    ("mysite-pair-archive.timer", "Persistent=true\n", "", "a missed run is not made up"),
])
def test_a_planted_fault_is_found(name, old, new, said):
    text = FILES[name].read_text(encoding="ascii")
    assert text.count(old) == 1
    assert said in faults(name, text.replace(old, new))


@pytest.mark.parametrize("name", ["mysite-htf-refresh.service", "mysite-perp-collector.service", "mysite-route-feeder.timer", "other.slice"])
def test_a_file_nobody_knows_is_refused(name):
    assert faults(name, "") == ["unknown file"]


@pytest.mark.skipif(os.name == "nt", reason="systemd is on Linux only")
def test_systemd_itself_accepts_them(tmp_path):
    """`verify` wants the programs and users to exist, so the check runs on copies that start /bin/true as root."""
    tool = shutil.which("systemd-analyze")
    assert tool, "this check must run on the CI machine"
    for name, path in FILES.items():
        lines = path.read_text(encoding="ascii").splitlines()
        lines = ["ExecStart=/bin/true" if x.startswith("ExecStart=") else x for x in lines if not x.startswith(("User=", "ExecStartPre="))]
        (tmp_path / name).write_text("\n".join(lines) + "\n", encoding="ascii")
    env = {**os.environ, "SYSTEMD_UNIT_PATH": f"{tmp_path}:"}
    for name in FILES:
        got = subprocess.run([tool, "verify", "--man=no", str(tmp_path / name)], capture_output=True, text=True, env=env, timeout=60)
        ours = [line for line in (got.stdout + got.stderr).splitlines() if str(tmp_path) in line or "mysite-" in line]
        assert got.returncode == 0 and ours == [], (name, got.stdout, got.stderr)
    broken = tmp_path / "mysite-api.service"
    broken.write_text(broken.read_text().replace("MemoryMax=3G", "MemoryMaximum=3G"), encoding="ascii")
    got = subprocess.run([tool, "verify", "--man=no", str(broken)], capture_output=True, text=True, env=env, timeout=60)
    assert "MemoryMaximum" in got.stderr


@pytest.mark.skipif(os.name == "nt", reason="a shell script for Linux")
@pytest.mark.parametrize("answers, wanted, code", [
    (["100.1.2.3"], "100.1.2.3", 0), (["", "", "100.1.2.3"], "100.1.2.3", 0),                     # at once, and late
    (["100.9.9.9"], "100.1.2.3", 1), ([""], "100.1.2.3", 1), ([""], "", 1),
    (["100.1.2.3"], "100.x.y.z", 1)])                                                            # the placeholder of the repo
def test_a_program_waits_for_its_own_address(tmp_path, answers, wanted, code):
    lines = "\n".join(f"{i}) echo '{a}';;" for i, a in enumerate(answers))
    (tmp_path / "tailscale").write_text(
        f"#!/bin/sh\nn=$(cat {tmp_path}/n 2>/dev/null || echo 0)\necho $((n + 1)) > {tmp_path}/n\ncase $n in\n{lines}\n*) echo '{answers[-1]}';;\nesac\n")
    (tmp_path / "tailscale").chmod(0o755)
    got = subprocess.run(["/bin/sh", str(HELPER)], capture_output=True, text=True, timeout=60, env={
        "PATH": f"{tmp_path}:{os.environ['PATH']}", "MYSITE_TS_IP": wanted, "MYSITE_TS_WAIT": "6"})
    assert got.returncode == code, got.stderr
