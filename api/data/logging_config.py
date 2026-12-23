"""Secret-safe rotating file logging for all my_site backend services."""
from __future__ import annotations

import logging
import os
import threading
import time
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from api.data import cache
from api.data.telegram_notifier import redact_secrets, suppress_httpx_info_logs

_CONFIG_LOCK = threading.Lock()


def _redacted_args(record: logging.LogRecord, safe: str) -> tuple | None:
    """The record's arguments with every text redacted, or None when the message they build is not exactly `safe`
    (a secret in the message itself, spread over two arguments, or passed as a number)."""
    if not isinstance(record.args, tuple):
        return None
    args = tuple(a if a is None or isinstance(a, (int, float)) else redact_secrets(a) for a in record.args)
    try:
        return args if str(record.msg) % args == safe else None
    except (TypeError, ValueError):
        return None


class SecretRedactingFilter(logging.Filter):
    """Redact bot tokens, chat IDs, API keys, Telegram URLs, and OS paths from log records.

    The arguments stay on the record, redacted, whenever they build the redacted message: uvicorn's access formatter
    unpacks five of them, and without them it wrote a traceback for every request."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = str(record.msg)
        safe = redact_secrets(rendered)
        args = _redacted_args(record, safe)
        if args is None:
            record.msg, record.args = safe, ()
        else:
            record.args = args

        if record.exc_info:
            try:
                tb_text = "".join(traceback.format_exception(*record.exc_info)).rstrip("\n")
            except Exception:
                tb_text = ""
            record.exc_text = redact_secrets(tb_text) if tb_text else None
            record.exc_info = None
        elif record.exc_text:
            record.exc_text = redact_secrets(record.exc_text)

        if record.stack_info:
            record.stack_info = redact_secrets(record.stack_info)
        return True


class _UtcIsoFormatter(logging.Formatter):
    converter = time.gmtime

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)sZ %(levelname)s %(name)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )


def attach_redacting_filter(target: logging.Filterer) -> None:
    """Attach a `SecretRedactingFilter` once to `target` (logger or handler)."""
    if not any(isinstance(f, SecretRedactingFilter) for f in target.filters):
        target.addFilter(SecretRedactingFilter())


def _attach_filter_to_service_handlers(root: logging.Logger) -> None:
    """Attach `SecretRedactingFilter` once to all root and uvicorn handlers."""
    for handler in list(root.handlers):
        attach_redacting_filter(handler)
    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv_logger = logging.getLogger(logger_name)
        for handler in list(uv_logger.handlers):
            attach_redacting_filter(handler)


def configure_service_logging(
    service_name: str,
    *,
    log_dir: Path | None = None,
    max_bytes: int = 5_000_000,
    backup_count: int = 5,
) -> Path | None:
    """Attach an idempotent, secret-redacting UTC `RotatingFileHandler` for `service_name`.

    Skips attaching a file handler automatically during pytest unless `log_dir`
    is explicitly provided by the caller/test.
    """
    suppress_httpx_info_logs()
    if log_dir is None and os.environ.get("PYTEST_CURRENT_TEST"):
        return None

    target_dir = Path(log_dir) if log_dir is not None else (cache.data_root() / "logs")
    target_dir.mkdir(parents=True, exist_ok=True)
    log_path = (target_dir / f"{service_name}.log").resolve()

    with _CONFIG_LOCK:
        root = logging.getLogger()
        if root.level == logging.NOTSET or root.level > logging.INFO:
            root.setLevel(logging.INFO)
        _attach_filter_to_service_handlers(root)

        for handler in list(root.handlers):
            if getattr(handler, "_mysite_service", None) == service_name:
                existing_file = getattr(handler, "baseFilename", None)
                if existing_file and os.path.normcase(os.path.abspath(existing_file)) == os.path.normcase(os.fspath(log_path)):
                    return log_path
                root.removeHandler(handler)
                try:
                    handler.close()
                except Exception:
                    pass

        handler = RotatingFileHandler(
            log_path,
            maxBytes=max(1024, int(max_bytes)),
            backupCount=max(1, int(backup_count)),
            encoding="utf-8",
            delay=True,
        )
        handler.setLevel(logging.INFO)
        handler.setFormatter(_UtcIsoFormatter())
        attach_redacting_filter(handler)
        handler._mysite_service = service_name  # type: ignore[attr-defined]
        root.addHandler(handler)
        return log_path
