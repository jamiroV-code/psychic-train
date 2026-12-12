"""Tests for the narrative bot's rotating log file and LLM key redaction filter (WP5 step 42, AC-A2, OT-03)."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

import pytest

from api.data.attention import llm_onboarding_bot as bot
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_telegram as tg
from api.tests.data.attention import llm_onboarding_fakes as f
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _env(monkeypatch, isolated_cache):
    deny_network(monkeypatch)
    yield
    # Clean up any handler/filter attached to root or bot logger during tests
    root = logging.getLogger()
    for h in list(root.handlers):
        if getattr(h, "_mysite_service", None) == bot.LOG_SERVICE_NAME:
            root.removeHandler(h)
            try:
                h.close()
            except Exception:
                pass
    bot.logger.filters[:] = [flt for flt in bot.logger.filters if not isinstance(flt, bot.LlmKeyRedactingFilter)]


def _make_bot(*, attach_log: bool = False):
    r = f.runner("live", client=f.FakeClient(), api=f.FakeApi())
    return bot.Bot(
        runner=r,
        ctx=tg.Ctx(runner=r, api=r.d.api, chat_id=f.CHAT, owner_user_id=f.OWNER),
        pid=111,
        alive=lambda p: True,
        attach_log=attach_log,
    )


def test_bot_log_file_is_rotating_with_declared_size_and_backups():
    b = _make_bot(attach_log=True)
    assert b.start()
    handlers = [h for h in logging.getLogger().handlers if getattr(h, "_mysite_service", None) == bot.LOG_SERVICE_NAME]
    assert len(handlers) == 1
    h = handlers[0]
    assert isinstance(h, RotatingFileHandler)
    assert h.maxBytes == bot.LOG_MAX_BYTES
    assert h.backupCount == bot.LOG_BACKUP_COUNT
    assert str(ov.log_dir()) in h.baseFilename


def test_fake_key_is_redacted_in_the_bot_log():
    b = _make_bot(attach_log=True)
    log_path = b.configure_log()
    assert log_path is not None
    fake_secret = "sk-proj-ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890"
    bot.logger.info("test leak token=%s", fake_secret)
    for h in logging.getLogger().handlers:
        if getattr(h, "_mysite_service", None) == bot.LOG_SERVICE_NAME:
            h.flush()
    text = log_path.read_text(encoding="utf-8")
    assert fake_secret not in text
    assert "redacted" in text.lower()


def test_llm_key_filter_is_attached_after_the_lock():
    # Another live process holds the lock -> start() returns False and does NOT attach log/filter
    b1 = _make_bot(attach_log=False)
    assert b1.start()
    b2 = _make_bot(attach_log=True)
    b2.pid = 222
    assert not b2.start()
    assert not any(isinstance(flt, bot.LlmKeyRedactingFilter) for flt in bot.logger.filters)
    assert not any(getattr(h, "_mysite_service", None) == bot.LOG_SERVICE_NAME for h in logging.getLogger().handlers)


def test_one_summary_line_per_pass(caplog):
    b = _make_bot(attach_log=False)
    with caplog.at_level(logging.INFO, logger=bot.logger.name):
        b.tick()
    pass_lines = [rec.getMessage() for rec in caplog.records if "daily pass" in rec.getMessage()]
    assert len(pass_lines) == 1
    assert "outcome=" in pass_lines[0]


def test_attach_log_default_false_writes_nothing():
    b = _make_bot()
    assert b.attach_log is False
    assert b.start()
    assert not (ov.log_dir() / f"{bot.LOG_SERVICE_NAME}.log").exists()


def test_attach_log_twice_adds_one_handler():
    b = _make_bot(attach_log=True)
    b.configure_log()
    b.configure_log()
    handlers = [h for h in logging.getLogger().handlers if getattr(h, "_mysite_service", None) == bot.LOG_SERVICE_NAME]
    filters = [flt for flt in bot.logger.filters if isinstance(flt, bot.LlmKeyRedactingFilter)]
    assert len(handlers) == 1
    assert len(filters) == 1


def test_tests_never_touch_the_real_log_dir():
    # ov.log_dir() points inside the isolated pytest tmp dir, never the real default_root()
    assert ov.log_dir() != ov.default_root() / "log"
