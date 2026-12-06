"""What the memory network actually recalls, neuron by neuron, for the demo's picture.

Contract:
    recall_state(mem, damage_d, compensation_c=1.0, synapse_seed=0, pattern=0)
        -> dict(stored, cue, recalled, wrong, overlap)        arrays of length HOP_N (+1/-1), wrong = indices

Same steps and the same random stream as memory.HopfieldMemory.recall_score (Agent A's), run for the whole
batch so every random draw matches; we keep the row of one stored memory (`pattern`) under the first noise
seed. So the picture is exactly one of the recalls the score averages, not a separate simulation.
"""
from __future__ import annotations

import numpy as np

from . import config


def recall_state(mem, damage_d: float, compensation_c: float = 1.0, synapse_seed: int = 0, pattern: int = 0) -> dict:
    rng = np.random.default_rng([synapse_seed, 4])
    u = np.triu(rng.random((mem.n, mem.n)), 1)
    u = u + u.T
    frac = config.HOP_LAMBDA * float(np.clip(damage_d, 0, 1))
    c = min(compensation_c, 1 / max(1 - frac, 1e-6))
    W = np.where(u >= frac, mem.W, 0.0) * c
    xi = np.tile(mem.patterns, (config.HOP_SEEDS, 1))
    flip = rng.random(xi.shape) < config.HOP_CUE_FLIP
    x = np.where(flip, -xi, xi)
    cue = x[pattern].copy()
    beta2 = 2.0 / config.HOP_T
    for _ in range(config.HOP_SWEEPS):
        order = rng.permutation(mem.n)
        draws = rng.random((mem.n, x.shape[0]))
        for k, i in enumerate(order):
            h = x @ W[i]
            x[:, i] = np.where(draws[k] < 1 / (1 + np.exp(-beta2 * h)), 1.0, -1.0)
    stored, recalled = xi[pattern], x[pattern]
    return {"stored": stored, "cue": cue, "recalled": recalled,
            "wrong": np.flatnonzero(recalled != stored).tolist(),
            "overlap": float(np.clip((stored * recalled).mean(), 0, 1)),
            "overlaps": np.clip((xi[:mem.p] * x[:mem.p]).mean(axis=1), 0, 1),       # every memory, first seed
            "batch_score": float(np.clip((xi * x).mean(axis=1), 0, 1).mean())}


def typical_pattern(mem, damage_d: float, synapse_seed: int = 0) -> int:
    """The stored memory whose recall at this damage is closest to the average: an honest example."""
    r = recall_state(mem, damage_d, 1.0, synapse_seed)
    return int(np.argmin(np.abs(r["overlaps"] - r["batch_score"])))
