"""Seed the Pair Trading E2E fixture (chained after seed_e2e_equities.py in web/playwright.config.ts).

Safety, as `seed_e2e_cache._guard`: refuses unless `SCREENER_CACHE_ROOT` is set and is not the real cache root, and
unless `PAIR_TRADING_IDENTITY_PATH` and `PAIR_TRADING_SOURCES_PATH` are set and do not resolve to the committed
registries. Each phase adds one explicit seed call below; `check()` failing exits non-zero with the missing states.
Facts go to `web/e2e/.pair-trading-manifest.json` (generated; never committed).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

MANIFEST_PATH = _REPO_ROOT / "web" / "e2e" / ".pair-trading-manifest.json"


def _guard() -> Path:
    from api.data import cache
    from api.data.pair_trading import identity, sources

    raw = os.environ.get("SCREENER_CACHE_ROOT")
    if not raw:
        sys.exit("REFUSING: SCREENER_CACHE_ROOT is not set.")
    root = Path(raw).resolve()
    if root == cache.DEFAULT_CACHE_ROOT.resolve():
        sys.exit(f"REFUSING: SCREENER_CACHE_ROOT points at the real cache ({root}).")
    for env, real in ((identity.ENV, identity.DEFAULT_PATH), (sources.ENV, sources.DEFAULT_PATH)):
        value = os.environ.get(env)
        if not value:
            sys.exit(f"REFUSING: {env} is not set; the seeder would overwrite the committed {real.name}.")
        if Path(value).resolve() == real.resolve():
            sys.exit(f"REFUSING: {env} points at the committed {real.name} ({real}).")
    return root


def main() -> int:
    root = _guard()
    from api.scripts.pair_trading_seed import collection, universe
    from api.scripts.pair_trading_seed import pair as pair_seed
    from api.scripts.pair_trading_seed import screen as screen_seed
    from api.scripts.pair_trading_seed import supply as supply_seed
    from api.scripts.pair_trading_seed import conditions as conditions_seed
    from api.scripts.pair_trading_seed import headlines as headlines_seed                    # Phase 05a
    from api.scripts.pair_trading_seed import timeline as timeline_seed                      # Phase 07

    today = datetime.now(timezone.utc).date()
    facts = {"universe": universe.seed(today)}
    facts["collection"] = collection.seed(today)                                    # Phase 02
    problems = [f"universe: {p}" for p in universe.check(facts["universe"])]
    problems += [f"collection: {p}" for p in collection.check(facts["collection"])]
    facts["screen"] = screen_seed.seed(today, facts)                                # Phase 03 (refreshes universe facts)
    problems += [f"screen: {p}" for p in screen_seed.check(facts["screen"], facts["universe"])]
    facts["pair"] = pair_seed.seed(today, facts)                                    # Phase 04
    problems += [f"pair: {p}" for p in pair_seed.check(facts["pair"])]
    facts["supply"] = supply_seed.seed(today, facts)                               # Phase 06 Stage 2a
    problems += [f"supply: {p}" for p in supply_seed.check(facts["supply"])]
    facts["conditions"] = conditions_seed.seed(today, facts)                       # Phase 08
    problems += [f"conditions: {p}" for p in conditions_seed.check(facts["conditions"])]
    facts["headlines"] = headlines_seed.seed(today, facts)                         # Phase 05a
    problems += [f"headlines: {p}" for p in headlines_seed.check(facts["headlines"])]
    facts["timeline"] = timeline_seed.seed(today, facts)                           # Phase 07
    problems += [f"timeline: {p}" for p in timeline_seed.check(facts["timeline"])]
    from api.scripts.pair_trading_seed import section as section_seed                       # Phase 09 (last)
    facts["section"] = section_seed.seed(today, facts)
    problems += [f"section: {p}" for p in section_seed.check(facts["section"])]
    if problems:
        sys.exit("PAIR TRADING FIXTURE DID NOT COME OUT AS DESIGNED:\n  " + "\n  ".join(problems))
    MANIFEST_PATH.write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(f"pair-trading fixture seeded under {root}; manifest {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
