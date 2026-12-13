"""Owner settings for LLM narrative onboarding: `api/data/llm_onboarding.json` (FR-2).

`load` returns validated `Settings` or raises `ValueError` with a plain message that never echoes a value.
`safe_load` never raises: a bad file gives `Settings(mode="off")` plus the reason, so the caller alerts and nothing
runs (FR-2: never defaults that silently run). The switch is independent of `coin_onboarding.json`.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from api.data.attention import onboarding_settings

DATA_DIR = onboarding_settings.SETTINGS_PATH.parent
SETTINGS_PATH = DATA_DIR / "llm_onboarding.json"
DISCOVERY_PATH = DATA_DIR / "attention_narratives.json"
HISTORY_PATH = DATA_DIR / "narratives.json"

MODES = ("off", "shadow", "live")
KINDS = ("cloudflare", "openai")
STRUCTURED = ("json_schema", "prompt")
CONFIDENCE_POLICIES = ("send-flagged",)
FREE_NEURONS_PER_DAY = 10_000
ID_RE = re.compile(r"[a-z0-9-]{1,40}")
NAME_RE = re.compile(r"[a-z0-9-]{1,40}")
TIME_RE = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
INT_KEYS = {"max_coins_per_day": (0, 20), "per_coin_call_cap": (1, 5), "daily_call_budget": (0, 100),
            "min_seconds_between_calls": (0, 3600), "daily_neuron_cap": (0, FREE_NEURONS_PER_DAY - 1),
            "request_timeout_seconds": (5, 600), "expiry_days": (1, 60), "trends_hold_days": (1, 60),
            "definition_redraft_limit": (0, 10), "picker_page_size": (2, 20)}
KEYS = {"mode", "providers", "cloudflare", "confidence_policy", "quiet_delivery", "correspondence", *INT_KEYS}
OPTIONAL_KEYS = {"_comment", "wikimedia_hourly_cap", "pass_fallback_time"}
PASS_EARLIEST_TIME = "07:50"
PROVIDER_KEYS = {"name", "kind", "base_url", "model", "structured", "enabled", "neurons_per_m_in",
                 "neurons_per_m_out", "max_tokens"}
CLOUDFLARE_KEYS = {"models_search_path", "over_limit_codes", "withdrawn_codes", "unavailable_codes"}


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    kind: str
    base_url: str
    model: str
    structured: str = "json_schema"
    enabled: bool = True
    neurons_per_m_in: int = 0
    neurons_per_m_out: int = 0
    max_tokens: int = 2000


@dataclass(frozen=True)
class CloudflareConfig:
    models_search_path: str = "/accounts/{account_id}/ai/models/search"
    over_limit_codes: tuple[int, ...] = (4006,)
    withdrawn_codes: tuple[int, ...] = (5028,)
    unavailable_codes: tuple[int, ...] = (5007, 5035)


@dataclass(frozen=True)
class Settings:
    mode: str = "off"
    providers: tuple[ProviderConfig, ...] = ()
    cloudflare: CloudflareConfig = field(default_factory=CloudflareConfig)
    max_coins_per_day: int = 3
    per_coin_call_cap: int = 2
    daily_call_budget: int = 20
    min_seconds_between_calls: int = 60
    daily_neuron_cap: int = 9000
    request_timeout_seconds: int = 120
    expiry_days: int = 7
    trends_hold_days: int = 7
    confidence_policy: str = "send-flagged"
    quiet_delivery: str = "08:00"
    definition_redraft_limit: int = 2
    picker_page_size: int = 8
    correspondence: dict = field(default_factory=dict)
    wikimedia_hourly_cap: int = 300
    pass_fallback_time: str = "09:00"

    @property
    def enabled_providers(self) -> tuple[ProviderConfig, ...]:
        return tuple(p for p in self.providers if p.enabled)


def _fail(what: str):
    raise ValueError(f"llm onboarding settings: {what}")


def _int(v, lo: int, hi: int) -> bool:
    return type(v) is int and lo <= v <= hi


def _owner_ids() -> tuple[set[str], set[str]]:
    """(Discovery ids, history ids incl. pending entries) read straight from the owner files."""
    try:
        disc = json.loads(DISCOVERY_PATH.read_text(encoding="utf-8"))
        hist = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        d = {n["id"] for n in disc["narratives"] if isinstance(n, dict) and isinstance(n.get("id"), str)}
        h = {n["id"] for n in hist["narratives"] if isinstance(n, dict) and isinstance(n.get("id"), str)}
    except (OSError, ValueError, KeyError, TypeError):
        _fail("cannot read the owner narrative files for the correspondence check")
    return d, h


def _provider(raw, i: int) -> ProviderConfig:
    where = f"providers[{i}]"
    if not isinstance(raw, dict) or set(raw) != PROVIDER_KEYS:
        _fail(f"{where} must have exactly the keys {', '.join(sorted(PROVIDER_KEYS))}")
    if not isinstance(raw["name"], str) or not NAME_RE.fullmatch(raw["name"]):
        _fail(f"{where} name must be a lowercase slug")
    if raw["kind"] not in KINDS:
        _fail(f"{where} kind must be one of {', '.join(KINDS)}")
    if raw["structured"] not in STRUCTURED:
        _fail(f"{where} structured must be one of {', '.join(STRUCTURED)}")
    url = raw["base_url"]
    if not isinstance(url, str) or not url.startswith("https://") or len(url) > 200 or not url.isprintable():
        _fail(f"{where} base_url must be an https URL")
    if raw["kind"] == "cloudflare" and "{account_id}" not in url:
        _fail(f"{where} base_url must contain the {{account_id}} placeholder")
    if not isinstance(raw["model"], str) or not 1 <= len(raw["model"]) <= 100 or not raw["model"].isprintable():
        _fail(f"{where} model must be 1-100 printable characters")
    if type(raw["enabled"]) is not bool:
        _fail(f"{where} enabled must be true or false")
    for k in ("neurons_per_m_in", "neurons_per_m_out"):
        if not _int(raw[k], 0, 10_000_000):
            _fail(f"{where} {k} must be a whole number from 0 to 10000000")
    if not _int(raw["max_tokens"], 64, 16000):
        _fail(f"{where} max_tokens must be a whole number from 64 to 16000")
    if raw["enabled"] and raw["kind"] == "cloudflare" and not (raw["neurons_per_m_in"] and raw["neurons_per_m_out"]):
        _fail(f"{where} an enabled cloudflare provider needs its neuron rates")
    return ProviderConfig(**raw)


def _codes(v, what: str) -> tuple[int, ...]:
    if not isinstance(v, list) or not all(_int(c, 1, 99999) for c in v):
        _fail(f"cloudflare.{what} must be a list of whole numbers")
    return tuple(v)


def validate(doc) -> Settings:
    if not isinstance(doc, dict):
        _fail("the file must hold one JSON object")
    unknown = sorted(set(doc) - KEYS - OPTIONAL_KEYS)
    if unknown:
        _fail(f"unknown keys {', '.join(unknown)}")
    missing = sorted(KEYS - set(doc))
    if missing:
        _fail(f"missing keys {', '.join(missing)}")
    if doc["mode"] not in MODES:
        _fail(f"mode must be one of {', '.join(MODES)}")
    for k, (lo, hi) in INT_KEYS.items():
        if not _int(doc[k], lo, hi):
            _fail(f"{k} must be a whole number from {lo} to {hi}")
    if doc["confidence_policy"] not in CONFIDENCE_POLICIES:
        _fail(f"confidence_policy must be one of {', '.join(CONFIDENCE_POLICIES)}")
    if not isinstance(doc["quiet_delivery"], str) or not TIME_RE.fullmatch(doc["quiet_delivery"]):
        _fail("quiet_delivery must be HH:MM")
    provs = doc["providers"]
    if not isinstance(provs, list) or not 1 <= len(provs) <= 5:
        _fail("providers must be a list of 1 to 5 entries")
    providers = tuple(_provider(p, i) for i, p in enumerate(provs))
    if len({p.name for p in providers}) != len(providers):
        _fail("provider names must be unique")
    cf = doc["cloudflare"]
    if not isinstance(cf, dict) or set(cf) != CLOUDFLARE_KEYS:
        _fail(f"cloudflare must have exactly the keys {', '.join(sorted(CLOUDFLARE_KEYS))}")
    path = cf["models_search_path"]
    if not isinstance(path, str) or not path.startswith("/") or "{account_id}" not in path or len(path) > 120:
        _fail("cloudflare.models_search_path must be an absolute path with {account_id}")
    cloudflare = CloudflareConfig(path, _codes(cf["over_limit_codes"], "over_limit_codes"),
                                  _codes(cf["withdrawn_codes"], "withdrawn_codes"),
                                  _codes(cf["unavailable_codes"], "unavailable_codes"))
    corr = doc["correspondence"]
    if not isinstance(corr, dict) or not all(isinstance(k, str) and ID_RE.fullmatch(k) and isinstance(v, str)
                                             and ID_RE.fullmatch(v) for k, v in corr.items()):
        _fail("correspondence must map a Discovery narrative id to a history narrative id")
    if len(set(corr.values())) != len(corr):
        _fail("correspondence must map to distinct history narrative ids")
    disc, hist = _owner_ids()
    bad = sorted(k for k in corr if k not in disc) + sorted(v for v in corr.values() if v not in hist)
    if bad:
        _fail(f"correspondence names {len(bad)} id(s) missing from the owner narrative files")
    if "wikimedia_hourly_cap" in doc:
        if not _int(doc["wikimedia_hourly_cap"], 1, 100_000):
            _fail("wikimedia_hourly_cap must be a positive whole number")
        wikimedia_hourly_cap = doc["wikimedia_hourly_cap"]
    else:
        wikimedia_hourly_cap = Settings.wikimedia_hourly_cap
    if "pass_fallback_time" in doc:
        fb = doc["pass_fallback_time"]
        if not isinstance(fb, str) or not TIME_RE.fullmatch(fb) or fb <= PASS_EARLIEST_TIME:
            _fail(f"pass_fallback_time must be HH:MM after {PASS_EARLIEST_TIME}")
        pass_fallback_time = fb
    else:
        pass_fallback_time = Settings.pass_fallback_time
    ints = {k: doc[k] for k in INT_KEYS}
    return Settings(mode=doc["mode"], providers=providers, cloudflare=cloudflare,
                    confidence_policy=doc["confidence_policy"], quiet_delivery=doc["quiet_delivery"],
                    correspondence=dict(corr), wikimedia_hourly_cap=wikimedia_hourly_cap,
                    pass_fallback_time=pass_fallback_time, **ints)


def load(path: Path | None = None) -> Settings:
    try:
        doc = json.loads((path or SETTINGS_PATH).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"llm onboarding settings: cannot read the file ({type(exc).__name__})") from None
    except ValueError:
        raise ValueError("llm onboarding settings: the file is not valid JSON") from None
    return validate(doc)


def safe_load(path: Path | None = None) -> tuple[Settings, str]:
    """(settings, "") or (Settings(mode="off"), reason): an invalid file behaves as off (FR-2)."""
    try:
        return load(path), ""
    except ValueError as exc:
        return Settings(mode="off"), str(exc)


_cached: dict = {}


def current(path: Path | None = None) -> tuple[Settings, str]:
    """`safe_load`, re-read only when the file's (mtime, size) changes: a running bot picks up a mode change on the
    next call with no restart (SPEC). An unreadable/invalid file behaves as mode off."""
    p = path or SETTINGS_PATH
    try:
        st = p.stat()
        key = (str(p), st.st_mtime_ns, st.st_size)
    except OSError:
        key = (str(p), None, None)
    if _cached.get("key") != key:
        _cached["key"], _cached["value"] = key, safe_load(p)
    return _cached["value"]
