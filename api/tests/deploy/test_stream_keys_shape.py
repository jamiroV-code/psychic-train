"""WP0 Step 3: Shape & secret-hygiene guards for `deploy/set-stream-keys.ps1` and `Import-StreamKeys` (D2-2, FR-33)."""

from __future__ import annotations

import re

import pytest

from api.tests.network_guard import deny_network
from api.tests.tooling_guards._common import REPO_ROOT

DEPLOY_DIR = REPO_ROOT / "deploy"
SET_KEYS = DEPLOY_DIR / "set-stream-keys.ps1"
COMMON = DEPLOY_DIR / "_common.ps1"
VOICES = DEPLOY_DIR / "run-attention-voices.ps1"

SOURCES = ("github", "youtube", "neynar", "monid")
ENV_NAMES = (
    "NARRATIVE_GITHUB_TOKEN",
    "NARRATIVE_YOUTUBE_KEY",
    "NARRATIVE_NEYNAR_KEY",
    "NARRATIVE_MONID_KEY",
)
BANNED_WORDS = ("merge", "stash", "rebase", "authorization", "bearer", "credential", "password")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _read(path) -> str:
    return path.read_text(encoding="utf-8")


def test_set_stream_keys_exists_and_declares_sources_and_dpapi_file():
    assert SET_KEYS.exists()
    text = _read(SET_KEYS)
    assert "StreamKeyPath" in text
    assert "-AsSecureString" in text
    assert "ConvertFrom-SecureString" in text
    assert "-Status" in text and "-Remove" in text
    for src in SOURCES:
        assert f"'{src}'" in text, src
    assert "$tok" in text and "$secret" in text
    # Never prints stored key values.
    assert "Write-Host $tok" not in text
    assert "Write-Host $secret" not in text


def test_import_stream_keys_defined_in_common_with_all_four_env_vars():
    text = _read(COMMON)
    assert "stream_keys.dat" in text
    assert "function Import-StreamKeys" in text
    for env_name in ENV_NAMES:
        assert env_name in text, env_name


def test_only_run_attention_voices_may_call_import_stream_keys():
    callers: list[str] = []
    for p in sorted(DEPLOY_DIR.glob("*.ps1")):
        if p.name == "_common.ps1":
            continue
        if "Import-StreamKeys" in _read(p):
            callers.append(p.name)
    assert set(callers) <= {"run-attention-voices.ps1"}


def test_set_stream_keys_has_no_banned_guard_words_or_literal_https():
    text = _read(SET_KEYS)
    low = text.lower()
    for word in BANNED_WORDS:
        assert not re.search(rf"\b{re.escape(word)}\b", low), word
    assert "https://" not in low
