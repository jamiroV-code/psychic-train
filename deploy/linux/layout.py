"""The server as it must be: users, folders, keys, rights and the texts of the files outside the checkout (ops spec c4, d8, e1).

`install.py` makes it, `preflight.py` checks it, and `test_linux_layout_guard.py` compares it with the units and with the
folders in the code. Only Python's standard library: it runs before anything else is installed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

CHECKOUT = Path("/opt/my_site")
DATA = "/var/lib/my_site"
BACKUP = "/var/lib/my_site_backup"
KEYS = Path("/etc/my_site")
UNITS = Path("/etc/systemd/system")
POLKIT = Path("/etc/polkit-1/rules.d/50-mysite.rules")
APT = Path("/etc/apt/apt.conf.d/52mysite")
NFTABLES = Path("/etc/nftables.conf")
TRIAL = KEYS / "trial.env"                     # as long as it is there, this machine fetches nothing
SITE_PORT, API_PORT = 3000, 8000

# user -> the extra groups it is in. Each user has a group of its own name; no home, no login.
USERS: dict[str, tuple[str, ...]] = {
    "mysite-research": (),
    "mysite": ("mysite-research",),
    "mysite-watch": ("mysite", "mysite-backup"),   # reads through the groups, writes only its own folder
    "mysite-deploy": (),
    "mysite-backup": ("mysite", "mysite-research"),   # reads all data, writes only the backups
    "mysite-fetch": ("mysite-backup",),        # the PC, when it fetches a backup
}
# Everybody else has no login program. This one is a door that knows four words
LOGIN = {"mysite-fetch": f"{CHECKOUT.as_posix()}/deploy/linux/backup_door.py"}

_PROD, _SHARED, _DEPLOY = ("mysite", "mysite", 0o2750), ("mysite", "mysite-research", 0o2770), ("mysite-deploy", "mysite-deploy", 0o755)
# folder -> owner, group, mode. In this order: a folder comes after the one it lies in.
FOLDERS: dict[str, tuple[str, str, int]] = {
    "/etc/my_site": ("root", "root", 0o755),
    "/opt/my_site": _DEPLOY,
    "/opt/mysite-python": _DEPLOY,
    "/opt/mysite-duckdb": _DEPLOY,
    DATA: ("root", "mysite", 0o751),           # nobody can make, rename or remove a folder directly in it
    BACKUP: ("mysite-backup", "mysite-backup", 0o2750),
    f"{BACKUP}/sets": ("mysite-backup", "mysite-backup", 0o2750),
    f"{BACKUP}/ack": ("mysite-fetch", "mysite-backup", 0o2750),          # "fetched, checked", said by the PC
    **{f"{DATA}/{name}": _PROD for name in (
        "attention", "backups", "cache", "direction", "htf", "htf-budget", "lists", "llm_onboarding", "logs",
        "observations", "perp", "portfolio", "quarantine", "workspaces")},
    f"{DATA}/archive": ("mysite", "mysite-research", 0o2750),            # the research worker reads it
    # Written by programs that may write nowhere else: they cannot make these themselves
    f"{DATA}/cache/_state": _PROD,
    f"{DATA}/cache/attention": _PROD,
    f"{DATA}/cache/attention/onboarding": _PROD,
    f"{DATA}/cache/pair_trading": _PROD,
    f"{DATA}/lake": ("mysite", "mysite-research", 0o2750),
    f"{DATA}/lake/tmp": ("mysite", "mysite-research", 0o2750),
    f"{DATA}/lake/tmp/research-worker": ("mysite-research", "mysite-research", 0o750),
    f"{DATA}/research": _SHARED,
    f"{DATA}/research/direction": _SHARED,
    f"{DATA}/state": ("mysite", "mysite", 0o2751),
    f"{DATA}/state/direction_computed": _PROD,
    f"{DATA}/state/research": _SHARED,
    f"{DATA}/state/sync": ("mysite-deploy", "mysite-deploy", 0o750),
    f"{DATA}/state/watch": ("mysite-watch", "mysite", 0o2750),           # the API reads the age of the backup there
}
# Made in advance, empty. The database: the API and the worker both write it, and SQLite gives its helper files the same rights
SHARED_FILES: dict[str, tuple[str, str, int]] = {
    f"{DATA}/state/research/experiments.sqlite3": ("mysite", "mysite-research", 0o660),
    f"{DATA}/state/system_toggles.json": ("mysite", "mysite-research", 0o640),       # the research worker reads whether it may work
}
WEB_CACHE = ("mysite-deploy", "mysite", 0o2775)                          # web/.next/cache, once there is a build

# Locks the stored CoinGecko files. `install.py --make-store-key` makes it, once; the programs below must have the same one;
# `--apply` copies it into a file of this list that came later.
STORE_KEY, STORE_KEY_FILES = "PAIR_TRADING_STORE_KEY", ("api.env", "pair-trading.env", "attention.env")

# How we introduce ourselves to the SEC, who ask for a name and an address. No secret, but it holds spaces
SEC = "SEC_EDGAR_USER_AGENT"

# Key file -> the names that must get a value. `[]`: nothing secret, may stay empty.
KEY_FILES: dict[str, list[str]] = {
    "api.env": ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "LSE_API_KEY", "FRED_API_KEY", STORE_KEY],
    "attention.env": ["NARRATIVE_GITHUB_TOKEN", "NARRATIVE_YOUTUBE_KEY", "NARRATIVE_NEYNAR_KEY", "NARRATIVE_MONID_KEY",
                      "PAIR_TRADING_COINGECKO_DEMO_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", STORE_KEY],
    "collector.env": [],
    "onchain.env": ["SOLANA_PINAX_KEY", "SOLANA_MARKET_KEY"],
    "narrative.env": ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_AI_TOKEN", "GROQ_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"],
    "pair-trading.env": ["PAIR_TRADING_COINGECKO_DEMO_KEY", SEC, STORE_KEY],
    "research-worker.env": [],
    "sync.env": ["GITHUB_READ_TOKEN"],
    "watch.env": ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "HEARTBEAT_PING_KEY"],
    "web.env": [],
}

# What fetches, speaks or calculates. Off as long as TRIAL is there; the move is: remove that file, and `install.py --apply`.
AFTER_THE_MOVE = ("mysite-pair-collector.service", "mysite-narrative-bot.service", "mysite-research-worker.service",
                  "mysite-pair-archive.timer", "mysite-attention-refresh.timer", "mysite-attention-voices.timer", "mysite-solana.timer")

# What a user may do with which programs. Everybody else whose name begins with `mysite` may do nothing.
MAY_CONTROL: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "mysite-deploy": (("start", "stop", "restart"), (
        "mysite-api.service", "mysite-web.service", "mysite-pair-collector.service", "mysite-narrative-bot.service",
        "mysite-collector.service", "mysite-research-worker.service")),
    "mysite-watch": (("restart",), ("mysite-api.service", "mysite-web.service", "mysite-pair-collector.service")),
}

APT_TEXT = '''// Written by deploy/linux/install.py. The owner restarts the server himself.
Unattended-Upgrade::Automatic-Reboot "false";
'''
NO_SLEEP = ("sleep.target", "suspend.target", "hibernate.target", "hybrid-sleep.target")


def polkit_text() -> str:
    table = {user: {"verbs": verbs, "units": units} for user, (verbs, units) in MAY_CONTROL.items()}
    return f"""// Written by deploy/linux/install.py from layout.py. Who may start and stop which program.
var MAY = {json.dumps(table, indent=4)};
polkit.addRule(function(action, subject) {{
    if (subject.user.indexOf("mysite") !== 0) return polkit.Result.NOT_HANDLED;
    var may = MAY[subject.user];
    if (may && action.id == "org.freedesktop.systemd1.manage-units" &&
        may.units.indexOf(action.lookup("unit")) >= 0 && may.verbs.indexOf(action.lookup("verb")) >= 0)
        return polkit.Result.YES;
    return polkit.Result.NO;
}});
"""


def host_texts(address: str) -> dict[str, str]:
    """Per program the part that differs per machine: its Tailscale address."""
    head = "# Written by deploy/linux/install.py\n[Service]\n"
    ip = f"Environment=MYSITE_TS_IP={address}\n"
    return {"mysite-api.service": f"{head}{ip}Environment=SCREENER_CORS_ORIGINS=http://{address}:{SITE_PORT}\nEnvironmentFile=-{TRIAL.as_posix()}\n",
            "mysite-web.service": f"{head}{ip}", "mysite-sync-main.service": f"{head}{ip}", "mysite-watch.service": f"{head}{ip}"}


def key_file_text(name: str) -> str:
    lines = [f"# {name}: one NAME=value per line, without quotes. Only root can read this file."]
    return "\n".join(lines + [f"#{key}=" for key in KEY_FILES[name]]) + "\n"


def check_number(key: str) -> str:
    """Six signs that say whether a key was pasted right, and nothing about the key."""
    return hashlib.sha256(b"my_site check number " + key.strip().encode()).hexdigest()[:6]
