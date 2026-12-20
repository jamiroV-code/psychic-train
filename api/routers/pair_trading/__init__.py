"""Pair Trading section router: one prefix, one explicit include per API module (registry transfer order)."""
from __future__ import annotations

from fastapi import APIRouter

from api.routers.pair_trading import collection, pair, screen, supply, universe
from api.routers.pair_trading import conditions                               # Phase 08
from api.routers.pair_trading import headlines                                # Phase 05a
from api.routers.pair_trading import timeline                                 # Phase 07
from api.routers.pair_trading import export                                   # PT-UI-5 (UI 8.6)

router = APIRouter(prefix="/api/pair-trading")
router.include_router(universe.router)
router.include_router(collection.router)                    # Phase 02
router.include_router(screen.router)                        # Phase 03
router.include_router(pair.router)                          # Phase 04
router.include_router(supply.router)                        # Phase 06 Stage 2a
router.include_router(conditions.router)                    # Phase 08
router.include_router(headlines.router)                     # Phase 05a
router.include_router(timeline.router)                      # Phase 07
router.include_router(export.router)                        # PT-UI-5: section export (a download, UTILITY_ROUTERS)
