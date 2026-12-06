"""J's recall term: no memory deficit -> no recall reward (the year-18 J = -165 bug)."""
from types import SimpleNamespace

from rewire.pipeline import objective_J
from rewire.types import Plan


def test_no_deficit_no_recall_reward():
    ctx = SimpleNamespace(recall_healthy=0.950, recall_untreated=0.948)
    assert objective_J(1.0, Plan(), 0.960, ctx) == 1.0


def test_real_deficit_rewards_recall():
    ctx = SimpleNamespace(recall_healthy=0.95, recall_untreated=0.35)
    assert abs(objective_J(1.0, Plan(), 0.65, ctx) - 0.5) < 1e-9
