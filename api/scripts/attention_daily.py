"""The daily Narrative tasks on the server (plan S7), what `deploy/run-attention-*.ps1` does on the PC.

    python api/scripts/attention_daily.py refresh        every morning: all sources, the check of what came in, the record
    python api/scripts/attention_daily.py voices         at night, every hour: the sources that need several passes

A guard compares the steps here with those of the PowerShell files. Keys come from `/etc/my_site/attention.env`; this program takes them
out of its own environment first, and a step gets only its own. The key of our own encrypted files stays: every step may read those. X and Reddit's own API do not run on the server."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from typing import NamedTuple

REPO = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    sys.path.insert(0, str(REPO))
from api.data import cache  # noqa: E402
from api.scripts.social_gate import DISABLED_EXIT  # noqa: E402

COINGECKO, TELEGRAM = "PAIR_TRADING_COINGECKO_DEMO_KEY", ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
ALERT, VOICES_ALERT = "attention_refresh_failed", "attention_voices_failed"
MANY_DOWN = 3                                                        # one source may be away for a night; so many at once is ours to repair
NOT_HERE = ("x", "reddit")


class Step(NamedTuple):
    name: str
    sources: str = ""                                                # "": the default ones
    fatal: bool = False
    gate: str = ""                                                   # a system of `social_gate.py`, or one that does not run here
    key: str = ""


REFRESH = (
    Step("default", fatal=True),
    Step("categories", "categories", fatal=True),
    Step("xsearch", "xsearch", gate="x"),
    Step("exchange_volume", "exchange_volume"),
    Step("hyperliquid_volume", "hyperliquid_volume"),
    Step("trends", "trends"),
    Step("onboarding", "classify,resolve_wiki,resolve_trends,company_pages"),
    Step("venue_lists", "venue_lists"),
    Step("enrichment", "enrichment", key=COINGECKO),
    Step("pit", "pit"),
    Step("close_archive", "close_archive"),
    Step("perp_oi", "perp_oi", gate="attention_perp_oi", key=COINGECKO),
    Step("dex_activity", "dex_activity", gate="attention_dex_activity", key=COINGECKO),
    Step("reddit", "reddit", gate="reddit"),
    Step("shadow_signals", "shadow_signals"),
    Step("calibration", "calibration"),
)
VOICES = (
    Step("telegram_channels", "telegram_channels", gate="attention_telegram_channels"),
    Step("news_gov", "news_gov", gate="attention_news_gov"),
    Step("github_dev", "github_dev", gate="attention_github_dev", key="NARRATIVE_GITHUB_TOKEN"),
    Step("youtube_channels", "youtube_channels", gate="attention_youtube_channels", key="NARRATIVE_YOUTUBE_KEY"),
    Step("farcaster", "farcaster", gate="attention_farcaster", key="NARRATIVE_NEYNAR_KEY"),
    Step("reddit_monid", "reddit_monid", gate="attention_tiktok_rotated", key="NARRATIVE_MONID_KEY"),
    Step("tiktok_rotated", "tiktok_rotated", gate="attention_tiktok_rotated", key="NARRATIVE_MONID_KEY"),
)


class Tasks:
    def __init__(self, name: str) -> None:
        self.name = name
        self.keys = {k: v for k in (COINGECKO, *TELEGRAM, *(s.key for s in VOICES)) if (v := os.environ.pop(k, "").strip())}
        self.logs = cache.data_root() / "logs" / f"attention-{name}-steps"
        self.logs.mkdir(parents=True, exist_ok=True)
        for old in self.logs.glob("*"):
            if old.is_file():
                old.unlink()

    def run(self, name: str, *args: str, keys: tuple[str, ...] = ()) -> int:
        """One program; what it says goes to the screen and to its own file, which the verifier reads."""
        env = {**os.environ, **{k: self.keys[k] for k in keys if k in self.keys}}
        with (self.logs / f"{name}.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen([sys.executable, *args], cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, encoding="utf-8", errors="replace")
            for line in process.stdout:
                log.write(line)
                print(f"[{name}] {line.rstrip()}", flush=True)
            code = process.wait()
        print(f"{self.name} step {name}: exit {code}", flush=True)
        return code

    def skip(self, name: str, why: str) -> None:
        (self.logs / f"{name}.log").write_text(f"{name}: not-probed {why}\n", encoding="utf-8")
        print(f"{self.name} step {name}: skipped: {why}", flush=True)

    def step(self, s: Step) -> int:
        if s.gate in NOT_HERE:
            self.skip(s.name, "does not run on the server")
            return 0
        gate = self.run(f"gate_{s.name}", "api/scripts/social_gate.py", "--system", s.gate) if s.gate else 0
        if gate == DISABLED_EXIT:
            self.skip(s.name, "disabled by owner")
            return 0
        if gate:
            self.skip(s.name, f"its switch could not be read, exit {gate}")
            return gate
        return self.run(s.name, "api/scripts/refresh_attention.py", *(("--sources", s.sources) if s.sources else ()), keys=(s.key,) if s.key else ())

    def says_no(self, s: Step) -> bool:
        """The step ended well, and said that its source gave nothing."""
        log = (self.logs / f"{s.name}.log").read_text(encoding="utf-8")
        return any(line.startswith(f"{s.name}: {word}") for line in log.splitlines() for word in ("unavailable", "skipped no-salt", "error "))

    def alert(self, failed: str, key: str = ALERT) -> None:
        self.run("alert", "-m", "api.scripts.deploy_alert", "--key", key, *(("--reason", failed) if failed else ("--resolve",)), keys=TELEGRAM)


def refresh() -> int:
    tasks, code, failed = Tasks("refresh"), 0, ""
    for s in REFRESH:
        got = tasks.step(s)
        if got and s.fatal and not code:
            code, failed = got, s.name
    got = tasks.run("verify", "api/scripts/attention_extra.py", "--log-dir", str(tasks.logs))
    if got and not code:
        code, failed = got, "verify"
    good = tasks.logs / "probe-ok.txt"
    sources = good.read_text(encoding="utf-8").strip() if good.is_file() else ""
    if sources:
        tasks.run("record_probe", "api/scripts/record_probe.py", "--sources", sources)
    else:
        print("refresh step record_probe: skipped: no source verified ok")
    tasks.alert(f"step_{failed}_exit_{code}" if code else "")
    return code


def voices() -> int:
    tasks = Tasks("voices")
    down = sum(tasks.step(s) != 0 or tasks.says_no(s) for s in VOICES)
    tasks.alert(f"{down}_sources_unavailable" if down >= MANY_DOWN else "", VOICES_ALERT)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The daily Narrative tasks on the server")
    parser.add_argument("what", choices=("refresh", "voices"))
    return {"refresh": refresh, "voices": voices}[parser.parse_args(argv).what]()


if __name__ == "__main__":
    raise SystemExit(main())
