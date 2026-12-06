"""Unit 4h checks: recall falls with damage, compensation brings it partly back, same seed same answer."""
from rewire import memory
from rewire.types import Plan, Target
from rewire import regions
import numpy as np


def test_recall_falls_and_compensation_helps():
    m = memory.HopfieldMemory(seed=0)
    curve = [m.recall_score(d, 1.0, 0) for d in (0.0, 0.3, 0.6, 0.9)]
    assert curve[0] > 0.9 and all(a > b for a, b in zip(curve, curve[1:]))
    cap = 1 / (1 - 0.8 * 0.5)
    assert m.recall_score(0.5, cap, 0) > m.recall_score(0.5, 1.0, 0) + 0.05
    assert m.recall_score(0.5, 1.3, 7) == m.recall_score(0.5, 1.3, 7)


def test_compensation_only_from_reaching_targets():
    W = np.zeros((80, 80))
    near = Plan([Target(regions.indices_of(["Temporal_Inf_L"])[0], 1, 1.0)])
    far = Plan([Target(regions.indices_of(["Precentral_L"])[0], 1, 1.0)])
    calm = Plan([Target(regions.indices_of(["Temporal_Inf_L"])[0], -1, 1.0)])
    assert memory.compensation_from_plan(near, W, 0.7) > memory.compensation_from_plan(far, W, 0.7) > 0.999
    assert memory.compensation_from_plan(calm, W, 0.7) == 1.0
