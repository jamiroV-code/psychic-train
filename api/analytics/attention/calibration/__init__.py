"""Offline weekly calibration package (P5, FR-26..FR-30, AC-13..AC-15).

Pure analytics + append-only register under `<DataRoot>/attention/calibration/`.
No network, no writes to any live config or weights file.
"""
from __future__ import annotations

HORIZONS: tuple[int, ...] = (3, 7, 14, 30)
MIN_TEFF: float = 26.0
LAMBDA_0: float = 1.0
MAX_SOURCE_WEIGHT: float = 0.35
MAX_QUARTERLY_MOVE_PTS: float = 5.0
