"""Unit 4: Hopfield recall layer.

Contract:
    HopfieldMemory(seed).recall_score(damage_d, compensation_c, synapse_seed) -> float in [0, 1]
    memory_damage(snapshot) -> d          (mean tau damage over MEMORY_REGIONS)
    compensation_from_plan(plan, W, d) -> c

Remember the trap (brief 4c): deterministic sign() updates ignore weight scaling, so recall
MUST use noisy Glauber updates at temperature HOP_T, otherwise compensation does nothing.

Real version (4a-4f): Hebbian storage, a fixed symmetric deletion mask per patient (nested, so more
damage always removes a superset of synapses), survivors scaled by c, asynchronous Glauber recall.
All 20 patterns x HOP_SEEDS noise seeds run as one batch, neuron by neuron, so a call takes ~tens of ms.
Same synapse_seed -> same mask and same noise, so treated vs untreated recall is a paired comparison.
"""
from __future__ import annotations

import numpy as np

from . import config, regions, stim
from .types import Plan, Snapshot


class HopfieldMemory:
    def __init__(self, n: int = config.HOP_N, p: int = config.HOP_P, seed: int = config.RNG_SEED):
        self.n, self.p = n, p
        rng = np.random.default_rng(seed)
        self.patterns = rng.choice([-1, 1], size=(p, n)).astype(float)
        self.W = self.patterns.T @ self.patterns / n          # 4b Hebbian
        np.fill_diagonal(self.W, 0.0)

    def recall_score(self, damage_d: float, compensation_c: float = 1.0, synapse_seed: int = 0) -> float:
        """4d-4f. Mean overlap with the stored pattern after HOP_SWEEPS Glauber sweeps from cues with
        HOP_CUE_FLIP of bits flipped; averaged over patterns and HOP_SEEDS noise seeds."""
        rng = np.random.default_rng([synapse_seed, 4])
        u = np.triu(rng.random((self.n, self.n)), 1)
        u = u + u.T                                            # symmetric: pair (i, j) lives or dies together
        frac = config.HOP_LAMBDA * float(np.clip(damage_d, 0, 1))
        c = min(compensation_c, 1 / max(1 - frac, 1e-6))       # 4e cap
        W = np.where(u >= frac, self.W, 0.0) * c

        xi = np.tile(self.patterns, (config.HOP_SEEDS, 1))     # (S*P, N)
        flip = rng.random(xi.shape) < config.HOP_CUE_FLIP
        x = np.where(flip, -xi, xi)
        beta2 = 2.0 / config.HOP_T
        for _ in range(config.HOP_SWEEPS):
            order = rng.permutation(self.n)
            draws = rng.random((self.n, x.shape[0]))
            for k, i in enumerate(order):                      # asynchronous: one neuron at a time
                h = x @ W[i]
                x[:, i] = np.where(draws[k] < 1 / (1 + np.exp(-beta2 * h)), 1.0, -1.0)
        return float(np.clip((xi * x).mean(axis=1), 0, 1).mean())


def memory_damage(snap: Snapshot) -> float:
    idx = regions.indices_of(config.MEMORY_REGIONS)
    return float(np.mean(snap.q_tau[idx]))


def compensation_from_plan(plan: Plan, W: np.ndarray, damage_d: float) -> float:
    """Brief 4e: c = 1 + kappa * s, capped at 1/(1 - lambda d). s = sum over exciting targets of
    amplitude x reach, where reach = mean over MEMORY_REGIONS of (field spread + connectome link).
    The brief counts a direct hit as 1 because its hippocampus is deep (unreachable by tDCS/TMS);
    our ventral-temporal proxies are partly scalp-reachable, so a direct hit counts only for the
    memory regions it actually reaches (Temporal_Inf ~0.45, Temporal_Mid ~0.33, most regions ~0.01)."""
    mem = regions.indices_of(config.MEMORY_REGIONS)
    reach = (stim.spread_matrix()[:, mem] + W[:, mem]).mean(axis=1)
    s = sum(t.amplitude * reach[t.region] for t in plan.targets if t.sign > 0)
    c = 1 + config.HOP_KAPPA * s
    return float(min(c, 1 / max(1 - config.HOP_LAMBDA * damage_d, 1e-6)))
