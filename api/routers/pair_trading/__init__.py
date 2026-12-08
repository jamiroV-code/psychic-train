"""Pair Trading section router: one prefix, one explicit include per API module (registry transfer order)."""
from __future__ import annotations

from fastapi import APIRouter

from api.routers.pair_trading import collection, pair, screen, supply, universe

router = APIRouter(prefix="/api/pair-trading")
router.include_router(universe.router)
router.include_router(collection.router)                    # Phase 02
router.include_router(screen.router)                        # Phase 03
router.include_router(pair.router)                          # Phase 04
router.include_router(supply.router)                        # Phase 06 Stage 2a
