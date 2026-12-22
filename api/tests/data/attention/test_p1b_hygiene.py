"""WP0c hygiene tests: unused imports in dex_contracts & real bot mode in dex_activity proposal."""

from __future__ import annotations

import ast
import json
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest

from api.data.attention import (
    dex_activity,
    dex_contracts,
    llm_onboarding_settings,
    llm_onboarding_store as st,
    onboarding_store,
    web_evidence,
)
from api.tests.network_guard import deny_network
from api.tests.p1b_support import approve_rows, p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_dex_contracts_has_no_unused_import():
    src = Path(dex_contracts.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported: set[str] = set()
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__":
                continue
            for alias in node.names:
                imported.add(alias.asname or alias.name)
        elif isinstance(node, ast.Name):
            used.add(node.id)
    unused = sorted(imported - used)
    assert unused == [], f"unused imports in dex_contracts.py: {unused}"


@pytest.mark.parametrize("mode", ["live", "shadow", "off"], ids=["live", "shadow", "off"])
def test_dex_contracts_map_without_a_card_in_every_llm_bot_mode(tmp_path, monkeypatch, mode):
    approve_rows(tmp_path, monkeypatch, ["dexscreener-pairs"], status="approved", collect=True)
    # Build a valid llm_onboarding.json based on the committed file with the requested mode
    cfg_doc = json.loads(Path(llm_onboarding_settings.SETTINGS_PATH).read_text(encoding="utf-8"))
    cfg_doc["mode"] = mode
    cfg_path = tmp_path / f"llm_onboarding_{mode}.json"
    cfg_path.write_text(json.dumps(cfg_doc), encoding="utf-8")
    monkeypatch.setattr(llm_onboarding_settings, "SETTINGS_PATH", cfg_path)
    llm_onboarding_settings._cached.clear()

    today = date(2026, 12, 15)
    now = datetime(2026, 12, 15, 7, 30, tzinfo=timezone.utc)
    web_evidence.commit_point("close_1d", "UNI", date(2026, 12, 14), 10.0, now=now, method="test", positive=True)
    onboarding_store.write_json(
        "dex_platforms.json",
        {
            "complete": True,
            "as_of": today.isoformat(),
            "coins": {
                "uniswap": {"symbol": "UNI", "asset_platform_id": "ethereum", "platforms": {"ethereum": "0xUniEth"}}
            },
        },
    )
    pair = {
        "chainId": "ethereum",
        "pairAddress": "0xp1",
        "baseToken": {"address": "0xUniEth"},
        "quoteToken": {"address": "0xUSDC"},
        "priceUsd": "10.0",
        "liquidity": {"usd": 200_000.0},
        "txns": {"h24": {"buys": 30, "sells": 20}},
    }
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=[pair], headers={"content-type": "application/json"}))
    with httpx.Client(transport=transport) as client:
        line = dex_activity.run(["UNI"], client, today, lambda _: None, now=now, universe_counts={"UNI": 1})
    assert "proposal=applied" in line                 # owner 21-12-26: automatic, no card, whatever the bot mode
    assert [r for r in st.all_records() if r["kind"] == "dex-contracts"] == []
