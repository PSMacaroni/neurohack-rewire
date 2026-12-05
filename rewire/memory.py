"""Unit 4: Hopfield recall layer.

Contract:
    HopfieldMemory(seed).recall_score(damage_d, compensation_c, synapse_seed) -> float in [0, 1]
    memory_damage(snapshot) -> d          (mean tau damage over MEMORY_REGIONS)
    compensation_from_plan(plan, W, d) -> c

Remember the trap (brief 4c): deterministic sign() updates ignore weight scaling, so recall
MUST use noisy Glauber updates at temperature HOP_T, otherwise compensation does nothing.

STUB(Unit4): recall_score returns a smooth formula shaped like the expected S-curve.
Replace with real Hebbian storage + Glauber recall (4a-4f). Keep the signatures.
"""
from __future__ import annotations

import numpy as np

from . import config, regions
from .types import Plan, Snapshot


class HopfieldMemory:
    def __init__(self, n: int = config.HOP_N, p: int = config.HOP_P, seed: int = config.RNG_SEED):
        self.n, self.p = n, p
        self.rng = np.random.default_rng(seed)
        self.patterns = self.rng.choice([-1, 1], size=(p, n))
        # TODO(4b): self.W = (patterns.T @ patterns) / n with zero diagonal

    def recall_score(self, damage_d: float, compensation_c: float = 1.0, synapse_seed: int = 0) -> float:
        """TODO(4d-4f): delete HOP_LAMBDA*d of synapses (fixed mask from synapse_seed),
        scale survivors by c (capped at 1/(1 - lambda*d)), Glauber recall from 20%-flipped cues,
        HOP_SWEEPS sweeps, mean overlap over patterns and HOP_SEEDS seeds."""
        kept = 1 - config.HOP_LAMBDA * damage_d
        c = min(compensation_c, 1 / max(kept, 1e-6))
        signal = kept * c
        return float(0.95 / (1 + np.exp(-12 * (signal - 0.55))))  # STUB S-curve


def memory_damage(snap: Snapshot) -> float:
    idx = regions.indices_of(config.MEMORY_REGIONS)
    return float(np.mean(snap.q_tau[idx]))


def compensation_from_plan(plan: Plan, W: np.ndarray, damage_d: float) -> float:
    """Brief 4e: c = 1 + kappa * s, s = sum over targets of amplitude x link strength to memory regions
    (a direct memory-region target counts as link 1). Only exciting targets help."""
    mem = regions.indices_of(config.MEMORY_REGIONS)
    s = 0.0
    for t in plan.targets:
        if t.sign <= 0:
            continue
        link = 1.0 if t.region in mem else float(W[t.region, mem].mean())
        s += t.amplitude * link
    c = 1 + config.HOP_KAPPA * s
    return min(c, 1 / max(1 - config.HOP_LAMBDA * damage_d, 1e-6))
