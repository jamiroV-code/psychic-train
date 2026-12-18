"""AC-19 over the whole section (Phase 09 Step C): the no-verdict gate lists are complete for every path, the schema
and payload passes run over the section at once (baseline, every source failed, every store dropped, every family
stale), store files carry no vendor judgment field, planted labels turn the gate red, and the web word list equals
the API lists. Reads the lists of `no_verdict.py`; edits none of the guard files.
"""
from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path
from typing import Literal

import pandas as pd
import pytest
from pydantic import BaseModel, Field, create_model

from api.data import cache
from api.data.pair_trading import coingecko_store, sources
from api.scripts.pair_trading_seed import section
from api.tests.pair_trading import no_verdict as nv
from api.tests.pair_trading.test_seed_section import _on_stack, build_stack  # noqa: F401 - shared stack fixture
from api.tests.pair_trading.test_section_source_failure import INTERNAL

WEB_LIST = Path(__file__).resolve().parents[3] / "web" / "components" / "pair-trading" / "__tests__" / "fixtures.ts"


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    s = build_stack(tmp_path_factory, "section-payload")
    yield s
    s.mp.undo()


@pytest.fixture(scope="module")
def openapi():
    from api.main import app
    return app.openapi()


def _root_schemas(openapi: dict) -> dict[str, str]:
    out = {}
    for path, item in openapi["paths"].items():
        if path.startswith(nv.SECTION_PREFIX) and path not in nv.UTILITY_PATHS:       # file downloads: no JSON model
            ref = item["get"]["responses"]["200"]["content"]["application/json"]["schema"].get("$ref", "")
            out[path] = ref.rsplit("/", 1)[-1]
    return out


def _payload_problems(payloads: dict, openapi: dict) -> list[str]:
    schemas = openapi["components"]["schemas"]
    roots = _root_schemas(openapi)
    out = []
    for key, payload in payloads.items():
        assert "_status_code" not in payload, key
        out += [f"{key} {p}" for p in nv.payload_problems(payload, roots[key.split("?")[0]], schemas)]
    return out


# --- C1 completeness ------------------------------------------------------------------------------------------------

def test_every_section_path_has_a_seeded_request(openapi):
    paths = {p for p in openapi["paths"] if p.startswith(nv.SECTION_PREFIX) and p not in nv.UTILITY_PATHS}
    seeded = {p for p, _ in nv.SEEDED_REQUESTS}
    assert paths and sorted(paths - seeded) == []
    assert sorted(seeded - paths) == []


def test_every_reachable_response_model_is_in_the_gate_list(openapi):
    reachable = set(nv.section_schemas(openapi))
    listed = set(nv.schemas_of(nv.SECTION_MODELS))
    assert sorted(reachable - listed) == []
    assert set(_root_schemas(openapi).values()) <= {m.__name__ for m in nv.SECTION_MODELS}


def test_source_text_markers_are_exactly_the_closed_list(openapi):
    marked = {(name, field) for name, sch in nv.section_schemas(openapi).items()
              for field, prop in (sch.get("properties") or {}).items()
              if isinstance(prop, dict) and prop.get("source_text")}
    assert marked and sorted(marked - nv.SOURCE_TEXT_FIELDS) == []


# --- C2 schema pass ---------------------------------------------------------------------------------------------------

def test_schema_pass_over_the_whole_section(openapi):
    schemas = nv.section_schemas(openapi)
    assert nv.schema_problems(schemas) == []
    assert nv.exception_problems(schemas) == []
    assert list(nv.FACTUAL_EXCEPTIONS) == [("UniverseCoin", "market_cap_rank")]
    assert [n for n, s in schemas.items() if "market_cap_rank" in (s.get("properties") or {})] == ["UniverseCoin"]


# --- C3 payload pass in every state -------------------------------------------------------------------------------

def test_payload_pass_baseline(stack, openapi):
    assert _payload_problems(stack.baseline, openapi) == []


def test_payload_pass_every_source_failed(stack, openapi):
    since = stack.now - timedelta(hours=1)
    for sid in sources.load():
        section.fail_source(sid, since=since)
    assert _payload_problems(stack.read(), openapi) == []


def test_payload_pass_every_store_dropped(stack, openapi):
    for sid in sources.load():
        if sid not in section.NO_STORE:
            section.drop_store(sid)
    assert _payload_problems(stack.read(), openapi) == []


def test_payload_pass_every_family_stale(stack, openapi):
    for sid, row in sources.load().items():
        if row.stale_after_seconds and row.approval["status"] == "approved" and sid not in INTERNAL:
            section.age_source(sid, now=stack.now, by_seconds=row.stale_after_seconds + 60)
    assert _payload_problems(stack.read(), openapi) == []


# --- C4 store files -------------------------------------------------------------------------------------------------

def _keys(node) -> set[str]:
    out: set[str] = set()
    if isinstance(node, dict):
        for k, v in node.items():
            out.add(str(k))
            out |= _keys(v)
    elif isinstance(node, list):
        for v in node:
            out |= _keys(v)
    return out


def test_no_vendor_judgment_field_in_any_store(stack):
    root = cache.cache_root() / "pair_trading"
    names: dict[str, set[str]] = {}
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = str(p.relative_to(root)).replace("\\", "/")
        if p.suffix == ".parquet":
            names[rel] = set(pd.read_parquet(p).columns)
        elif p.suffix == ".json" and p.read_bytes()[:1] in (b"{", b"["):
            names[rel] = _keys(json.loads(p.read_text(encoding="utf-8")))
        elif p.suffix in (".bin", ".json"):                  # CoinGecko copies are stored encrypted
            doc = coingecko_store.decode_doc(p.read_bytes())
            assert doc.state == "ok", rel
            names[rel] = _keys(doc.value)
    assert any(r.endswith(".bin") for r in names) and any(r.endswith(".parquet") for r in names)
    # Coin ids, symbols and space ids are data used as keys (a coin named "pick-fixture" would be data, not a
    # judgment field); judgment words are checked on the field names only.
    bad = {rel: sorted(k for k in keys if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)+|[A-Z0-9]+|.*\.eth", k)
                       and nv.hits(k, nv.FIELD_WORDS))
           for rel, keys in names.items()}
    assert {r: b for r, b in bad.items() if b} == {}


# --- C5 planted labels ----------------------------------------------------------------------------------------------

PER_PHASE = {"01": "SectionResponse", "02": "CollectionResponse", "03": "ScreenResponse", "04": "PairResponse",
             "05": "HeadlinesResponse", "06": "SupplyUnlocksResponse", "07": "TimelineResponseV2",
             "08": "ConditionsResponse"}


@pytest.mark.parametrize("phase,name", sorted(PER_PHASE.items()))
def test_planted_field_name_turns_the_gate_red(phase, name):
    model = next(m for m in nv.SECTION_MODELS if m.__name__ == name)
    planted = create_model(f"Planted{phase}", __base__=model, momentum_score=(float | None, None))
    assert nv.schema_problems(nv.schemas_of([model])) == []
    assert any("momentum_score" in p for p in nv.schema_problems(nv.schemas_of([planted])))


def test_planted_enum_value_turns_the_gate_red():
    planted = create_model("PlantedEnum", tone=(Literal["neutral", "bullish"], "neutral"))
    assert any("bullish" in p for p in nv.schema_problems(nv.schemas_of([planted])))


class _Quoted(BaseModel):
    title: str = Field(json_schema_extra={"source_text": True})
    label: str


def test_payload_word_is_red_outside_source_text_and_green_inside():
    schemas = nv.schemas_of([_Quoted])
    allowed = nv.SOURCE_TEXT_FIELDS | {("_Quoted", "title")}
    clean = {"title": "Analysts turn bullish on the token", "label": "listing"}
    assert nv.payload_problems(clean, "_Quoted", schemas, allowed) == []
    assert nv.payload_problems({**clean, "label": "bullish"}, "_Quoted", schemas, allowed) != []


def test_verdict_in_a_falsely_marked_source_text_field_is_red():
    schemas = nv.schemas_of([_Quoted])
    assert any("source_text marker outside the closed list: _Quoted.title" in p for p in nv.schema_problems(schemas))


# --- C6 word-list parity ----------------------------------------------------------------------------------------------

def test_web_word_list_equals_the_api_lists():
    text = WEB_LIST.read_text(encoding="utf-8")
    block = re.search(r"FORBIDDEN_WORDS\s*=\s*\[(.*?)\]", text, re.S)
    assert block, "FORBIDDEN_WORDS not found in the web fixtures"
    web = set(re.findall(r'"([^"]+)"', block.group(1)))
    api = set(nv.VALUE_WORDS) | set(nv.COUNTDOWN_WORDS)                  # TT-46: countdown words in both lists
    assert (sorted(api - web), sorted(web - api)) == ([], [])
