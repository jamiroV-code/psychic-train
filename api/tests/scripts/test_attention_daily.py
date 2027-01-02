"""The daily Narrative tasks of the server do what the PC does (plan S7)."""
from __future__ import annotations

from pathlib import Path
import re

import pytest

from api.data import cache
from api.scripts import attention_daily as ad

DEPLOY = Path(__file__).resolve().parents[3] / "deploy"
STREAM = {"github": "NARRATIVE_GITHUB_TOKEN", "youtube": "NARRATIVE_YOUTUBE_KEY", "neynar": "NARRATIVE_NEYNAR_KEY", "monid": "NARRATIVE_MONID_KEY", "": ""}


def steps_of(text: str) -> list[ad.Step]:
    """The `$steps` of a PowerShell file."""
    out = []
    for block in re.findall(r"@\{(.*?)\}", text[text.index("$steps = @("):text.index("$stepLogDir")], re.S):
        found = {k: v for k, v in re.findall(r"(\w+)\s*=\s*('[^']*'|\$\w+)", block)}
        gate = found.get("System", found.get("Gate", "''")).strip("'")
        name = found["Name"].strip("'")
        sources = re.search(r"'--sources', '([^']+)'", block)
        key = STREAM[found.get("KeySource", "''").strip("'")] or (ad.COINGECKO if name in ("enrichment", "perp_oi", "dex_activity") else "")
        out.append(ad.Step(name, sources[1] if sources else "", found["Fatal"] == "$true", f"attention_{gate}" if gate in ("perp_oi", "dex_activity") else gate, key))
    return out


@pytest.mark.parametrize("file, ours", [("run-attention-refresh.ps1", ad.REFRESH), ("run-attention-voices.ps1", ad.VOICES)])
def test_the_steps_are_those_of_the_pc(file, ours):
    text = (DEPLOY / file).read_text(encoding="utf-8")
    assert steps_of(text) == list(ours) and len(ours) >= 7
    assert steps_of(text.replace("Name = 'pit'", "Name = 'pot'").replace("'youtube_channels'", "'youtube'")) != list(ours)


@pytest.fixture
def runs(isolated_cache, monkeypatch):
    """Every program that would start: its arguments and the keys it sees. `codes`: what it answers."""
    seen, codes = [], {}
    secret = {k: f"secret-{k}" for k in (ad.COINGECKO, *ad.TELEGRAM, *(v for v in STREAM.values() if v))}
    for k, v in secret.items():
        monkeypatch.setenv(k, v)

    class Program:
        def __init__(self, command, env, **_):
            args = " ".join(command[1:])
            name = next((n for n in codes if n in args), "")
            seen.append((args, sorted(k for k in secret if k in env)))
            code = codes.get(name, 0)
            self.stdout, self.code = iter([f"said by {args}\n"] if isinstance(code, int) else [f"{code}\n"]), code if isinstance(code, int) else 0
            if "attention_extra" in args and self.code == 0:
                (Path(command[-1]) / "probe-ok.txt").write_text("wikipedia,coingecko")

        def wait(self):
            return self.code

    monkeypatch.setattr(ad.subprocess, "Popen", Program)
    return seen, codes


def keys_of(seen, part):
    return [keys for args, keys in seen if part in args]


def test_each_step_sees_only_its_own_key(runs, capsys):
    seen, _ = runs
    assert ad.main(["voices"]) == 0
    assert keys_of(seen, "--sources github_dev") == [["NARRATIVE_GITHUB_TOKEN"]] and keys_of(seen, "--sources reddit_monid") == [["NARRATIVE_MONID_KEY"]]
    assert keys_of(seen, "--sources telegram_channels") == [[]] and not any(keys_of(seen, "social_gate"))
    assert keys_of(seen, "deploy_alert") == [sorted(ad.TELEGRAM)]
    seen.clear()
    for name in (ad.COINGECKO, *ad.TELEGRAM):
        ad.os.environ[name] = f"secret-{name}"
    assert ad.main(["refresh"]) == 0
    assert keys_of(seen, "--sources enrichment") == [[ad.COINGECKO]] and keys_of(seen, "deploy_alert") == [sorted(ad.TELEGRAM)] and keys_of(seen, "--sources pit") == [[]]
    logs = "".join(p.read_text() for p in (cache.data_root() / "logs").rglob("*.log"))
    assert "secret-" not in capsys.readouterr().out + logs and "said by" in logs


ONE = {"--sources youtube_channels": "youtube_channels: unavailable OSError", "--sources news_gov": "news_gov: skipped no-salt"}


@pytest.mark.parametrize("down, said", [
    (ONE, "--resolve"), (ONE | {"--sources farcaster": 1}, "--reason 3_sources_unavailable"),
    (ONE | {"--sources reddit_monid": "reddit_monid: error sweep failed=40"}, "--reason 3_sources_unavailable"),
    ({"--sources": 1}, "--reason 7_sources_unavailable"), ({"social_gate": 1}, "--reason {gates}_sources_unavailable"), ({"social_gate": 3}, "--resolve")])
def test_when_many_sources_fail_at_once_somebody_is_told(runs, down, said):
    """On 02-01-27 six of the seven failed all at once, and nobody was told."""
    seen, codes = runs
    codes |= down
    said = said.format(gates=sum(bool(s.gate) for s in ad.VOICES))
    assert ad.main(["voices"]) == 0
    assert seen[-1][0] == f"-m api.scripts.deploy_alert --key {ad.VOICES_ALERT} {said}"


def test_the_units_say_where_the_salt_is():
    from api.data.attention import reddit_items
    for name in ("refresh", "voices"):
        text = (DEPLOY / f"systemd/mysite-attention-{name}.service").read_text(encoding="ascii")
        assert f"Environment={reddit_items.SALT_ENV}=/var/lib/my_site/attention/voice-salt\n" in text and f"Environment={reddit_items.CREATE_ENV}=0\n" in text and "ProtectHome=yes\n" in text


def test_a_good_morning(runs):
    seen, _ = runs
    assert ad.main(["refresh"]) == 0
    args = [a for a, _ in seen]
    assert args[0] == "api/scripts/refresh_attention.py" and args[-2:] == ["api/scripts/record_probe.py --sources wikipedia,coingecko",
                                                                            f"-m api.scripts.deploy_alert --key {ad.ALERT} --resolve"]
    assert not [a for a in args if "xsearch" in a or a.endswith("--sources reddit")]
    folder = cache.data_root() / "logs/attention-refresh-steps"
    assert (folder / "xsearch.log").read_text() == "xsearch: not-probed does not run on the server\n"


def test_what_fails(runs):
    seen, codes = runs
    codes |= {"--sources trends": 1, "--sources categories": 7, "--system attention_perp_oi": 3}
    assert ad.main(["refresh"]) == 7
    args = [a for a, _ in seen]
    assert args[-1].endswith("--reason step_categories_exit_7") and any("--sources calibration" in a for a in args)
    assert not [a for a in args if a.endswith("--sources perp_oi")]
    assert (cache.data_root() / "logs/attention-refresh-steps/perp_oi.log").read_text() == "perp_oi: not-probed disabled by owner\n"
    seen.clear(), codes.clear()
    codes["attention_extra"] = 2
    assert ad.main(["refresh"]) == 2 and seen[-1][0].endswith("--reason step_verify_exit_2") and not [a for a, _ in seen if "record_probe" in a]
