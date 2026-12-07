"""Verifier for the PC attention refresh (deploy/run-attention-refresh.ps1): pure classifiers plus a thin log reader.

Core sources (wikipedia, coingecko, universe, categories) must report a result line without `error`; wikipedia and
coingecko also need >0 ok series and a fresh store (attention_freshness). Each extra source prints one `source: ...`
line (refresh_attention.py). A provider block (HTTP 4xx/5xx, timeouts, rate limits) is `unavailable`: a warning, no
probe record, no failure. A line whose reasons are mostly code errors (exception classes outside PROVIDER_CLASSES, no
HTTP status), an `error` line that is not a provider failure, or a missing line is `failed`.

    python api/scripts/attention_extra.py --log-dir DIR

DIR holds the launcher's per-step logs (`default.log`, `categories.log`, `<extra source>.log`). Writes
`DIR/probe-ok.txt` (the sources record_probe.py may record) and exits 1 when any source failed.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import NamedTuple

if __package__ in (None, ""):  # direct invocation
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.scripts import attention_freshness  # noqa: E402

EXTRA_SOURCES = ("exchange_volume", "hyperliquid_volume", "trends", "reddit")
# Exception classes that mean "the provider said no / was unreachable", not "our code is broken".
PROVIDER_CLASSES = ("HTTPStatusError", "ConnectError", "ConnectTimeout", "ReadTimeout", "ReadError", "TimeoutException",
                    "RemoteProtocolError", "NetworkError", "RequestTimeout", "ExchangeNotAvailable",
                    "RateLimitExceeded", "DDoSProtection", "TooManyRequests",
                    # requests / urllib3 / builtin transport classes (Google refusing or dropping a runner)
                    "ConnectionError", "Timeout", "SSLError", "ProxyError", "ChunkedEncodingError", "ConnectionResetError",
                    "ConnectionAbortedError", "ConnectionRefusedError", "TimeoutError", "ProtocolError", "MaxRetryError",
                    "IncompleteRead", "TooManyRequestsError", "ResponseError", "HTTPError")
FAILURE_CLASS = {"ok": "none", "unavailable": "provider block (429/ConnectionError/capped)",
                 "failed": "code error", "not-probed": "not probed"}


def failure_class(status: str) -> str:
    """The one-line failure class the workflow prints for a classify() status."""
    return FAILURE_CLASS.get(status, status)


# Reasons that are data outcomes (nothing to fix in our code); never trip the breaker, never make a line red.
DATA_REASONS = ("no keyword mapped", "bad date", "partial row dropped", "empty response", "presumed-dead",
                "symbol not listed or no volume", "snapshot unavailable")
DATA_CLASSES = ("BadSymbol",)
_CODE_REASON = re.compile(r"(fetch|parse|store)-failed: (\w+)")


def reason_kind(reason: str) -> str:
    """'code' = a fetch-failed class outside PROVIDER_CLASSES (no HTTP status) or any parse/store failure;
    'data' = a plain data outcome; 'provider' = everything else (HTTP status, provider class, rate limit, token/search failure, skips)."""
    r = reason.strip()
    if r in DATA_REASONS:
        return "data"
    m = _CODE_REASON.fullmatch(r)
    if m and m.group(2) in DATA_CLASSES:
        return "data"
    if m and (m.group(1) != "fetch" or m.group(2) not in PROVIDER_CLASSES):
        return "code"  # parse/store failures are ours whatever the class; fetch needs a network class to be a block
    return "provider"


def _reasons_failed(text: str) -> bool:
    """True when the listed reasons are mostly code errors: code weight >= provider-or-data weight."""
    code = other = 0
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        m = re.search(r"\s+x(\d+)$", part)
        n = int(m.group(1)) if m else 1
        part = part[:m.start()] if m else part
        if reason_kind(part) == "code":
            code += n
        else:
            other += n
    return code > 0 and code >= other


class Result(NamedTuple):
    status: str  # ok | unavailable | not-probed | failed
    detail: str


def _clean(text: str, limit: int = 200) -> str:
    """One ASCII line with no workflow-command syntax."""
    out = re.sub(r"\s+", " ", text.encode("ascii", "replace").decode("ascii")).replace("::", ": ").replace("%", "")
    return out.strip()[:limit]


def classify(source: str, line: str | None) -> Result:
    if not line:
        return Result("failed", "no result line (step crashed or timed out)")
    rest = line[len(source) + 1:].strip()
    if rest.startswith("not-probed"):
        return Result("not-probed", _clean(rest[len("not-probed"):]) or "not probed")
    if rest.startswith("error "):
        err = rest[len("error "):]
        head = err.split(":", 1)[0]
        if re.search(r"\bHTTP [45]\d\d\b", head) or head.split(" ")[0] in PROVIDER_CLASSES:
            return Result("unavailable", _clean(err))
        return Result("failed", _clean(err))
    m = re.match(r"(\d+)/(\d+) ok, (\d+) rows written", rest)
    if not m or int(m.group(2)) == 0:
        return Result("failed", _clean(rest) or "unparseable result line")
    if int(m.group(1)) > 0 or int(m.group(3)) > 0:
        return Result("ok", _clean(rest))
    if "reasons:" in rest and _reasons_failed(rest.split("reasons:", 1)[1]):
        return Result("failed", _clean(rest))  # every/most reasons are code errors, not provider blocks
    return Result("unavailable", _clean(rest))  # every series was a provider/data outcome, nothing stored


def latest_day(source: str, root: Path) -> str | None:
    import pandas as pd
    days = [pd.read_parquet(p)["date"].max() for p in (root / source).glob("*.parquet")]
    return max(days).date().isoformat() if days else None


def verify(logs: dict[str, str | None], root: Path, today: date) -> tuple[list[str], list[str], list[str]]:
    """Returns (summary lines, sources to probe, failed sources); also yields ::warning:: lines in the summary."""
    out, probe, failed = [], [], []
    for src in EXTRA_SOURCES:
        lines = [ln for ln in (logs.get(src) or "").splitlines() if ln.startswith(src + ":")]
        r = classify(src, lines[-1] if lines else None)
        status, detail = r
        if status == "ok":
            latest = latest_day(src, root)
            v = attention_freshness.judge(src, latest, today)
            detail += f", latest day {latest}, stale before {v.threshold}"
            if v.ok:
                probe.append(src)
            else:
                status, detail = "failed", f"{v.reason}; {detail}"
        if status == "failed":
            failed.append(src)
        if status == "unavailable":
            out.append(f"::warning::attention source {src} unavailable: {detail}")
        out.append(f"summary {src}: {status} - {detail}")
    return out, probe, failed


CORE_SOURCES = ("wikipedia", "coingecko", "universe")


def verify_core(log: str, root: Path, today: date, *, categories: bool) -> tuple[list[str], list[str], list[str]]:
    """The core-job verifier (formerly inline in attention-refresh.yml): (summary lines, probe-ok sources, failed)."""
    out, probe, failed = [], [], []
    for src in (*CORE_SOURCES, "categories") if categories else CORE_SOURCES:
        lines = [ln for ln in log.splitlines() if ln.startswith(src + ":")]
        line = lines[-1] if lines else f"{src}: no result line"
        status = "ok"
        if not lines or " error " in line + " ":
            status = "FAILED"
        elif src in ("wikipedia", "coingecko"):
            m = re.match(rf"{src}: (\d+)/(\d+) ok", line)
            if not m or int(m.group(1)) == 0:
                status = "FAILED"
            else:
                latest = latest_day(src, root)
                v = attention_freshness.judge(src, latest, today)
                line += f", latest day {latest}, stale before {v.threshold}"
                if not v.ok:
                    status = f"FAILED ({v.reason})"
                else:
                    probe.append(src)
        if status != "ok":
            failed.append(src)
        out.append(f"summary {src}: {status} - {_clean(line)}")
    return out, probe, failed


def main(argv: list[str] | None = None, *, today: date | None = None) -> int:
    p = argparse.ArgumentParser(description="Verify the PC attention refresh step logs (no network).")
    p.add_argument("--log-dir", required=True, type=Path)
    args = p.parse_args(argv)
    from api.data import cache

    def read(name: str) -> str | None:
        f = args.log_dir / f"{name}.log"
        return f.read_text(encoding="utf-8", errors="replace") if f.exists() else None

    today = today or datetime.now(timezone.utc).date()
    root = cache.CACHE_ROOT / "attention"  # the store's own root (attention.store.store_path)
    cats = read("categories")
    core_log = (read("default") or "") + ("\n" + cats if cats is not None else "")
    out, probe, failed = verify_core(core_log, root, today, categories=cats is not None)
    x_out, x_probe, x_failed = verify({s: read(s) for s in EXTRA_SOURCES}, root, today)
    print("\n".join(out + x_out))
    (args.log_dir / "probe-ok.txt").write_text(",".join(probe + x_probe), encoding="ascii")
    if failed or x_failed:
        print(f"attention refresh failed (code error, stale store or missing result) for: {', '.join(failed + x_failed)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
