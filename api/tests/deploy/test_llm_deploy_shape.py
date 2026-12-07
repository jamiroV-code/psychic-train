"""Static shape of the narrative-bot deploy scripts (Phase 8; AC-16 deploy half). Nothing here runs PowerShell."""
from __future__ import annotations

from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[3] / "deploy"


def _read(name: str) -> str:
    return (DEPLOY / name).read_text(encoding="utf-8")


def test_set_llm_keys_mirrors_telegram_key_script():
    text = _read("set-llm-keys.ps1")
    for token in ("[switch]$Status", "[switch]$Remove", "ValidateSet('cloudflare', 'groq')", "-AsSecureString",
                  "ConvertFrom-SecureString", "$script:LlmKeyPath", "icacls"):
        assert token in text, token
    assert "Get-Clipboard" not in text            # hidden prompts only
    assert "Write-Host $" not in text             # never prints a value
    common = _read("_common.ps1")
    assert "$script:LlmKeyPath = Join-Path $script:MySiteHome 'llm_keys.dat'" in common


def test_start_narrative_bot_shape():
    text = _read("start-narrative-bot.ps1")
    assert "'-m', 'api.data.attention.llm_onboarding_bot'" in text and "'--frozen'" in text
    dry = text[text.index("if ($DryRun) {"):text.index("Import-TelegramConfig\n")]
    assert "exit 0" in dry and "ConvertTo-SecureString" not in dry
    assert text.index("Import-TelegramConfig\n") < text.index("& $config.UvPath @botArgs")
    assert text.index("Import-LlmKeys") < text.index("& $config.UvPath @botArgs")
    assert "$env:SCREENER_DATA_ROOT" in text and "$env:SCREENER_CACHE_ROOT" in text
    lower = text.lower()
    assert "git " not in lower and "git.exe" not in lower


def test_register_narrative_bot_task_settings():
    text = _read("register-narrative-bot-task.ps1")
    for token in ("'mysite-narrative-bot'", "-AtLogOn", "-LogonType Interactive", "-RunLevel Limited",
                  "-RestartCount 3", "-ExecutionTimeLimit ([TimeSpan]::Zero)", "-MultipleInstances IgnoreNew",
                  "[switch]$Unregister", "[switch]$DryRun", "start-narrative-bot.ps1", "-Force"):
        assert token in text, token
    assert "Highest" not in text and "SYSTEM" not in text
    assert text.index("if ($DryRun)") < text.index("Register-ScheduledTask")


def test_llm_key_readers_tolerate_missing_optional_keys():
    # Under Set-StrictMode, `$parsed.$name` throws when the optional groq_api_key is absent.
    for name in ("set-llm-keys.ps1", "set-attention-keys.ps1", "_common.ps1"):
        text = _read(name)
        assert "$parsed.$name" not in text, name
        assert "$parsed.PSObject.Properties[$name]" in text, name
