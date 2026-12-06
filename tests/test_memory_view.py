"""The memory picture must be one of the recalls memory.recall_score averages, not a separate simulation."""
import pytest

from rewire import memory, memory_view


@pytest.mark.parametrize("d", [0.0, 0.5])
def test_picture_matches_recall_score(d):
    mem = memory.HopfieldMemory(seed=11)
    r = memory_view.recall_state(mem, d, 1.0, 11)
    assert r["batch_score"] == pytest.approx(mem.recall_score(d, 1.0, 11), abs=1e-12)
    assert len(r["wrong"]) == int(round((1 - r["overlap"]) * mem.n / 2)) or r["overlap"] == 0
