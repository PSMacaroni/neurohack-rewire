"""Unit 8: learned policy (fast recommendations for new patients).

Contract:
    patient_features(ctx) -> (4*N + 1,) vector: q_beta, q_tau, hyperactivity, log-alpha deviation, year
    class NearestNeighborPolicy: fit(X, plans) / recommend(features) -> Plan     (baseline, 8e)
    class SurrogatePolicy:       fit(...) / recommend(ctx) -> Plan               (8b option A)

STUB(Unit8): nearest neighbor is implemented (it's the honest fallback). The surrogate MLP is a TODO.
"""
from __future__ import annotations

import numpy as np

from .pipeline import PatientContext
from .types import Plan


def patient_features(ctx: PatientContext) -> np.ndarray:
    s, u, h = ctx.snapshot, ctx.untreated, ctx.healthy
    return np.concatenate([s.q_beta, s.q_tau, u.hyperactivity,
                           u.log_alpha_power - h.log_alpha_power, [ctx.year / 30.0]]).astype(np.float32)


class NearestNeighborPolicy:
    def fit(self, X: np.ndarray, plans: list[Plan]) -> "NearestNeighborPolicy":
        self.X, self.plans = np.asarray(X), plans
        self.mu, self.sd = self.X.mean(0), self.X.std(0) + 1e-6
        return self

    def recommend(self, features: np.ndarray) -> Plan:
        z = (self.X - self.mu) / self.sd
        q = (features - self.mu) / self.sd
        return self.plans[int(np.argmin(((z - q) ** 2).sum(1)))]


class SurrogatePolicy:
    """TODO(8b-A): MLP predicting J for (patient features, single-region plan) trained on stage-1
    scans (~480 rows per patient). recommend(): score all candidate plans, return the best,
    optionally polish with ~10 real simulations. Architecture 8c: 321+plan -> 256 -> 256 -> 1."""

    def fit(self, *args, **kwargs):
        raise NotImplementedError("Unit 8: train the surrogate (see docs/BRIEF.md Unit 8)")

    def recommend(self, ctx: PatientContext) -> Plan:
        raise NotImplementedError
