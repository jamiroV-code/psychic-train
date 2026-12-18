"""P5 Step 3 (D5-10): YouTube and Farcaster initial_batch list cards."""
from __future__ import annotations

from datetime import date

import pytest

from api.data.attention import voice_lists
from api.tests.network_guard import deny_network


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def test_youtube_initial_batch_builds_validates_and_fits_card():
    batches = voice_lists.initial_batch("youtube", today=date(2026, 12, 18))
    assert len(batches) == 1
    prop = batches[0]
    assert prop["list"] == "youtube_channels"
    assert prop["initial"] is True
    assert len(prop["add"]) == 17
    merged = voice_lists.merged_doc("youtube_channels", None, prop, "2026-12-18T00:00:00+00:00")
    assert len(merged["entries"]) == 17
    canaries = [e for e in merged["entries"].values() if e.get("canary")]
    assert len(canaries) == 3


def test_farcaster_initial_batch_refused_while_seed_empty():
    with pytest.raises(voice_lists.BatchError, match="empty-seed"):
        voice_lists.initial_batch("farcaster", today=date(2026, 12, 18))
