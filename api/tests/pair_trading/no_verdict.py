"""No-verdict gate lists and checks for the Pair Trading section (contracts REF section 13; AC-19, C-7, C-20).

The gate works on typed boundaries only: response schema field names, enum/Literal values and string values of
seeded responses. Rendered copy is checked by the web tests. Nothing here scans source code for words.

Matching is case-insensitive substring. Each phase adds its own response models, seeded requests and
`source_text` fields to the explicit lists below while it holds this file.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

from api.models.pair_trading.collection import CollectionResponse
from api.models.pair_trading.pair import PairActivityResponse, PairContextResponse, PairResponse
from api.models.pair_trading.screen import CoMoveGridResponse, CoMoveResponse, CoMoveRow, ScreenResponse
from api.models.pair_trading.supply import SupplyCoverageResponse, SupplyRevisionsResponse, SupplyUnlocksResponse
from api.models.pair_trading.supply import SupplyEvidenceResponse                                    # Phase 06 S2b
from api.models.pair_trading.universe import IdentityResponse, SectionResponse, UniverseResponse
from api.models.pair_trading.conditions import (AggregatePricesResponse, ConditionsMarketResponse,   # Phase 08
                                                ConditionsResponse)                                 # Phase 08
from api.models.pair_trading.headlines import HeadlinesResponse                                     # Phase 05a
from api.models.pair_trading.timeline import EvidenceResponse, TimelineResponseV2                  # Phase 07
from api.models.pair_trading.timeline import LedgerPage, TimelineEventsResponse                    # Slice 1a
from api.models.pair_trading.timeline import ContextSeriesResponse                                  # Slice 2
from api.models.pair_trading.screen import ScreenEventsResponse                                      # PT-UI-2b1
from api.models.pair_trading.collection import CoverageResponse                                      # PT-UI-2c1
from api.models.pair_trading.screen import CoMoveMatrixResponse, PairScanResponse                     # PT-UI-3
from api.models.pair_trading.timeline import EventStudyResponse                                      # Slice 6

FIELD_WORDS = ("sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish",
               "recommend", "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure",
               "overhang", "resilien")
VALUE_WORDS = FIELD_WORDS + ("aggressive", "passive", "buying", "selling", "dumping", "accumulation")
# Countdown wording (Timetable v2 TT-46, D-C-5): a scheduled item is stated by its date, never by time left. Values
# only (a field may be named `days`); "in N days" is a pattern, the rest substrings like the lists above.
COUNTDOWN_WORDS = ("days until", "days left", "day left", "countdown", "t-minus")
COUNTDOWN_RE = re.compile(r"\bin \d+ days?\b", re.IGNORECASE)

# (schema name, field name) -> reason. A field here passes the field-name rule on that schema only.
FACTUAL_EXCEPTIONS: dict[tuple[str, str], str] = {
    ("UniverseCoin", "market_cap_rank"): "the universe snapshot's own market-value position (CoinGecko order); "
                                         "a fact about the list, not advice",
}

# Closed list of fields marked json_schema_extra={"source_text": True} (verbatim third-party text only).
# (schema name, field name). Phase 01 has none. Phase 06 (REF 13): recipient labels and the quoted rate texts;
# `kind_text` is a closed computed code (CR-P06-KINDCODE) and is checked like any other value.
SOURCE_TEXT_FIELDS: frozenset[tuple[str, str]] = frozenset({
    ("UnlockEvent", "recipient_label"), ("EmissionRate", "recipient_label"),             # Phase 06
    ("RateIssuance", "recipient_label"), ("RateIssuance", "rate_text"),                  # Phase 06
    ("RateIssuance", "rate_base_text"),                                                  # Phase 06
})
SOURCE_TEXT_FIELDS |= {("CategoryFigures", "name")}            # Phase 08: CoinGecko's own category name (row 7)
SOURCE_TEXT_FIELDS |= {("TreasuryEntry", "name")}              # Phase 06 S2b: holder's own name via CoinGecko (row 8)
SOURCE_TEXT_FIELDS |= {("HeadlineItem", "title"), ("HeadlineItem", "summary"),                   # Phase 05a CR-P05-6:
                       ("HeadlineItem", "source_state"), ("HeadlineTag", "matched_text")}        # source's own words
SOURCE_TEXT_FIELDS |= {("HeadlineItem", "url")}               # Phase 05a CR-P05-9: the venue's own link (slug)

SECTION_PREFIX = "/api/pair-trading/"
SECTION_MODELS: tuple[type[BaseModel], ...] = (SectionResponse, UniverseResponse, IdentityResponse,
                                                CollectionResponse,            # Phase 02
                                                ScreenResponse, CoMoveResponse,    # Phase 03
                                                CoMoveGridResponse,                # Phase 03
                                                PairResponse, PairActivityResponse,    # Phase 04
                                                PairContextResponse,               # Phase 04
                                                SupplyUnlocksResponse, SupplyRevisionsResponse,    # Phase 06
                                                SupplyCoverageResponse)            # Phase 06
SECTION_MODELS += (ConditionsResponse, ConditionsMarketResponse, AggregatePricesResponse)            # Phase 08
SEEDED_REQUESTS: tuple[tuple[str, dict], ...] = (
    ("/api/pair-trading/section", {}),
    ("/api/pair-trading/universe", {}),
    ("/api/pair-trading/identity", {"symbol": "POL"}),
    ("/api/pair-trading/identity", {"symbol": "SHIB"}),
    ("/api/pair-trading/identity", {"symbol": "PUMP"}),
    ("/api/pair-trading/identity", {"symbol": "SKY"}),
    ("/api/pair-trading/identity", {"symbol": "QZX"}),
    ("/api/pair-trading/collection", {}),                                           # Phase 02
    ("/api/pair-trading/screen", {}),                                               # Phase 03
    ("/api/pair-trading/screen", {"anchor": "week", "mode": "btc"}),                # Phase 03
    ("/api/pair-trading/screen/co-movement", {}),                                   # Phase 03
    ("/api/pair-trading/screen/co-movement", {"tf": "4h", "window": "90d", "with": "SHIB"}),   # Phase 03
    ("/api/pair-trading/screen/co-movement/grid", {"symbol": "SHIB"}),              # Phase 03
    ("/api/pair-trading/pair", {"long": "SHIB", "short": "PEPE"}),                  # Phase 04
    ("/api/pair-trading/pair/activity", {"long": "SHIB", "short": "PEPE"}),         # Phase 04
    ("/api/pair-trading/pair/context", {"long": "SHIB", "short": "PEPE"}),          # Phase 04
    ("/api/pair-trading/supply/unlocks", {"coin": "SHIB"}),                         # Phase 06
    ("/api/pair-trading/supply/unlocks/revisions", {"coin": "SHIB"}),               # Phase 06
    ("/api/pair-trading/supply/coverage", {}),                                      # Phase 06
)
SEEDED_REQUESTS += tuple(("/api/pair-trading/conditions", {"tf": tf})                  # Phase 08
                         for tf in ("1m", "5m", "15m", "1h", "4h", "1d")) + (("/api/pair-trading/conditions", {}),)
SEEDED_REQUESTS += (("/api/pair-trading/conditions/market", {}),                                    # Phase 08
                    ("/api/pair-trading/conditions/aggregate-prices", {}))                           # Phase 08
SECTION_MODELS += (SupplyEvidenceResponse,)                                                         # Phase 06 S2b
SEEDED_REQUESTS += (("/api/pair-trading/supply/evidence", {"coin": "SHIB"}),)                         # Phase 06 S2b
SECTION_MODELS += (HeadlinesResponse,)                                                              # Phase 05a
SEEDED_REQUESTS += (("/api/pair-trading/headlines", {}), ("/api/pair-trading/headlines", {"coin": "SHIB"}),  # 05a
                    ("/api/pair-trading/headlines", {"lane": "exchange-announcement"}),                     # 05a
                    ("/api/pair-trading/headlines", {"lane": "service-status"}),                            # 05a
                    ("/api/pair-trading/headlines", {"long": "SHIB", "short": "PEPE"}))                     # 05a
SEEDED_REQUESTS += (("/api/pair-trading/headlines", {"lane": "official"}),                                # 05b
                    ("/api/pair-trading/headlines", {"lane": "protocol"}),                                # 05b
                    ("/api/pair-trading/headlines", {"lane": "publisher"}))                               # 05b
SECTION_MODELS += (TimelineResponseV2, EvidenceResponse)          # Phase 07; `/timeline` serves v2 only (Slice 1b)
SEEDED_REQUESTS += (("/api/pair-trading/timeline", {}),                                                      # Phase 07
                    ("/api/pair-trading/timeline", {"long": "SHIB", "short": "PEPE"}),                     # Phase 07
                    ("/api/pair-trading/evidence", {"long": "SHIB", "short": "PEPE"}))                     # Phase 07
SOURCE_TEXT_FIELDS |= {("TimelineEvent", "title"), ("TimelineEvent", "url"),                  # Phase 07: proposal and
                       ("EventDetail", "source_state"), ("EventDetail", "recipient_label")}   # headline words, links
SECTION_MODELS += (TimelineEventsResponse, LedgerPage)                                  # Timetable v2 Slice 1a
SEEDED_REQUESTS += (("/api/pair-trading/timeline/events", {"ids": "shiba-inu:x"}),                # Slice 1a
                    # Slice 1b: unlock detail (sizes and their supply source) is served here, no longer by /timeline
                    ("/api/pair-trading/timeline/events", {"ids": "filecoin:team-cliff,quant-network:qnt-cliff"}),
                    ("/api/pair-trading/timeline/ledger", {}))                                    # Slice 1a
SOURCE_TEXT_FIELDS |= {("TimelineEventV2", "title"), ("TimelineEventV2", "url")}      # Slice 1a: v1 detail words
SECTION_MODELS += (ContextSeriesResponse,)                                                          # Slice 2
_CONTEXT_ALL = ("pair-ratio,leg-changes,spread-standardized,btc-vs-average,share-above-average,corr,vol-ratio,"
                "volume-relative,hedge-ratio")
SEEDED_REQUESTS += (("/api/pair-trading/timeline/context",                                          # Slice 2
                     {"channels": _CONTEXT_ALL, "tf": "1h", "tile": "2026-W47", "long": "SHIB", "short": "PEPE"}),
                    ("/api/pair-trading/timeline/context", {"channels": _CONTEXT_ALL, "tf": "1d", "tile": "2026-Q4"}))
SECTION_MODELS += (ScreenEventsResponse,)                                                          # PT-UI-2b1
SEEDED_REQUESTS += (("/api/pair-trading/screen/events", {"start": "2026-11-01", "end": "2026-12-31"}),  # PT-UI-2b1
                    ("/api/pair-trading/screen/events",                                            # PT-UI-2b1
                     {"start": "2026-11-01", "end": "2026-12-31", "asof": "2026-11-16"}))
SECTION_MODELS += (CoverageResponse,)                                                              # PT-UI-2c1
SEEDED_REQUESTS += (("/api/pair-trading/coverage", {}),)                                          # PT-UI-2c1
SECTION_MODELS += (PairScanResponse, CoMoveMatrixResponse)                                          # PT-UI-3
SEEDED_REQUESTS += (("/api/pair-trading/screen/pairs", {"set": "SHIB,PEPE,MNT", "tf": "4h"}),        # PT-UI-3
                    ("/api/pair-trading/screen/pairs",                                             # PT-UI-3
                     {"set": "SHIB,PEPE", "tf": "1d", "hedge": "ols", "asof": "2026-11-16T00:00:00Z"}),
                    ("/api/pair-trading/screen/co-movement/matrix", {"cm": "1h-30d", "set": "SHIB,PEPE,MNT"}),
                    ("/api/pair-trading/screen/co-movement/matrix", {"cm": "4h-90d", "diff": "true",  # PT-UI-3
                                                                     "order": "cluster"}))
SECTION_MODELS += (EventStudyResponse,)                                                             # Slice 6
# Utility routes (Bundle D gates: exports are files, not walked): a zip download with no JSON response model.
UTILITY_PATHS: tuple[str, ...] = ("/api/pair-trading/timeline/export",                              # Slice 6
                                  "/api/pair-trading/export")                                       # PT-UI-5
SEEDED_REQUESTS += (("/api/pair-trading/timeline/study", {}),                                        # Slice 6
                    ("/api/pair-trading/timeline/study", {"long": "SHIB", "short": "PEPE", "preset": "24h_72h",
                                                          "orient": "event_leg_minus_other"}),
                    ("/api/pair-trading/timeline/ledger", {"long": "SHIB", "short": "PEPE",          # Slice 6
                                                           "sort": "pair.change_post_24h"}),
                    ("/api/pair-trading/timeline/events", {"ids": "shiba-inu:x", "long": "SHIB",       # Slice 6
                                                           "short": "PEPE"}))
# Response headers the section sends (Slice 1a): checked against the word lists like any computed value.
RESPONSE_HEADERS = ("server-timing", "timing-allow-origin")

# Co-movement word list (REF 13, CR-CM-1): on top of the lists above, for the co-movement models and endpoints.
# "Past data only; not a forecast." is rendered copy, never a payload value, so "forecast" is not listed here.
COMOVE_WORDS = ("decoupl", "decorrelat", "alpha", "opportunit", "strong", "weak", "will move", "likely")
COMOVE_MODELS: tuple[type[BaseModel], ...] = (CoMoveResponse, CoMoveRow, CoMoveGridResponse,
                                               PairContextResponse,                # Phase 04
                                               ContextSeriesResponse,              # Slice 2: L1b is co-movement
                                               PairScanResponse, CoMoveMatrixResponse)   # PT-UI-3
COMOVE_PATHS = ("/api/pair-trading/screen/co-movement", "/api/pair-trading/screen/co-movement/grid",
                "/api/pair-trading/pair/context",                                   # Phase 04
                "/api/pair-trading/timeline/context",                               # Slice 2
                "/api/pair-trading/screen/pairs", "/api/pair-trading/screen/co-movement/matrix")   # PT-UI-3


def comove_schema_problems(schemas: dict[str, dict]) -> list[str]:
    """Field names and enum values of the co-movement schemas against both lists."""
    out = []
    for name, sch in schemas.items():
        for field in sch.get("properties") or {}:
            if hits(field, FIELD_WORDS + COMOVE_WORDS):
                out.append(f"field name {name}.{field}")
        for v in _enum_values(sch):
            if hits(v, VALUE_WORDS + COMOVE_WORDS):
                out.append(f"enum value {name}: {v!r}")
    return out


def comove_payload_problems(payload, path: str = "$") -> list[str]:
    """Every string value of a co-movement payload against the co-movement word list (no source_text fields)."""
    out = []
    if isinstance(payload, dict):
        for k, v in payload.items():
            out.extend(comove_payload_problems(v, f"{path}.{k}"))
    elif isinstance(payload, list):
        for i, v in enumerate(payload):
            out.extend(comove_payload_problems(v, f"{path}[{i}]"))
    elif isinstance(payload, str) and (w := hits(payload, COMOVE_WORDS)):
        out.append(f"{path}: {payload!r} contains {w}")
    return out


def hits(text: str, words: Iterable[str]) -> list[str]:
    low = text.lower()
    return [w for w in words if w in low]


def schemas_of(models: Iterable[type[BaseModel]]) -> dict[str, dict]:
    """Component schemas for throwaway or section models, in the same shape as `app.openapi()`."""
    _, top = models_json_schema([(m, "serialization") for m in models],
                                ref_template="#/components/schemas/{model}")
    return top.get("$defs", {})


def section_schemas(openapi: dict) -> dict[str, dict]:
    """Every component schema reachable from a path under the section prefix."""
    comps = openapi.get("components", {}).get("schemas", {})
    seen: set[str] = set()
    stack = [op for p, item in openapi["paths"].items() if p.startswith(SECTION_PREFIX) for op in item.values()]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
                name = ref.rsplit("/", 1)[1]
                if name not in seen:
                    seen.add(name)
                    stack.append(comps[name])
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return {n: comps[n] for n in sorted(seen) if not n.startswith(("HTTPValidationError", "ValidationError"))}


def _enum_values(node) -> Iterable[str]:
    if isinstance(node, dict):
        for key in ("enum",):
            for v in node.get(key, []) or []:
                if isinstance(v, str):
                    yield v
        if isinstance(node.get("const"), str):
            yield node["const"]
        for v in node.values():
            yield from _enum_values(v)
    elif isinstance(node, list):
        for v in node:
            yield from _enum_values(v)


def schema_problems(schemas: dict[str, dict], exceptions: dict[tuple[str, str], str] = FACTUAL_EXCEPTIONS,
                    source_text: frozenset[tuple[str, str]] = SOURCE_TEXT_FIELDS) -> list[str]:
    out = []
    for name, sch in schemas.items():
        for field, prop in (sch.get("properties") or {}).items():
            if (name, field) not in exceptions and hits(field, FIELD_WORDS):
                out.append(f"field name {name}.{field}")
            if isinstance(prop, dict) and prop.get("source_text") and (name, field) not in source_text:
                out.append(f"source_text marker outside the closed list: {name}.{field}")
        for v in _enum_values(sch):
            if hits(v, VALUE_WORDS):
                out.append(f"enum value {name}: {v!r}")
    for (name, field), reason in exceptions.items():
        if not reason.strip():
            out.append(f"exception {name}.{field} has no reason")
    return out


def exception_problems(schemas: dict[str, dict],
                       exceptions: dict[tuple[str, str], str] = FACTUAL_EXCEPTIONS) -> list[str]:
    """The single factual exception may appear on its own model only, and no second exception is allowed."""
    out = []
    if set(exceptions) != set(FACTUAL_EXCEPTIONS) or any(not r.strip() for r in exceptions.values()):
        out.append("the factual exception list changed")
    for name, sch in schemas.items():
        for field in sch.get("properties") or {}:
            if field == "market_cap_rank" and name != "UniverseCoin":
                out.append(f"market_cap_rank on {name}")
    return out


def _ref_name(node) -> str | None:
    """The component name a property schema points at, through `$ref`, `items` and `anyOf`/`oneOf` (nullable)."""
    if not isinstance(node, dict):
        return None
    ref = node.get("$ref")
    if isinstance(ref, str):
        return ref.rsplit("/", 1)[1]
    if "items" in node:
        return _ref_name(node["items"])
    for key in ("anyOf", "oneOf", "allOf"):
        for alt in node.get(key, []) or []:
            if (name := _ref_name(alt)) is not None:
                return name
    if isinstance(node.get("additionalProperties"), dict):
        return _ref_name(node["additionalProperties"])
    return None


def payload_problems(payload, schema: str | None = None, schemas: dict[str, dict] | None = None,
                     source_text: frozenset[tuple[str, str]] = SOURCE_TEXT_FIELDS, path: str = "$") -> list[str]:
    """Every string value not under a `source_text` field. The exemption is keyed on (schema, field): the walk
    follows the response schema, so a `title` key is exempt only on the model that marks it."""
    schemas = schemas or {}
    out = []
    if isinstance(payload, dict):
        props = (schemas.get(schema) or {}).get("properties") or {} if schema else {}
        for k, v in payload.items():
            if schema is not None and (schema, k) in source_text:
                continue
            out.extend(payload_problems(v, _ref_name(props.get(k)), schemas, source_text, f"{path}.{k}"))
    elif isinstance(payload, list):
        for i, v in enumerate(payload):
            out.extend(payload_problems(v, schema, schemas, source_text, f"{path}[{i}]"))
    elif isinstance(payload, str) and (w := hits(payload, VALUE_WORDS + COUNTDOWN_WORDS)
                                       + COUNTDOWN_RE.findall(payload)):
        out.append(f"{path}: {payload!r} contains {w}")
    return out
