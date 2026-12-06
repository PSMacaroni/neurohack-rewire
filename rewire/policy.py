"""Unit 8: learned policy (fast recommendations for new patients).

Contract:
    patient_features(ctx) -> (4*N + 1,) vector: q_beta, q_tau, hyperactivity, log-alpha deviation, year
    class NearestNeighborPolicy: fit(X, plans) / recommend(features) -> Plan     (baseline, 8e)
    class SurrogatePolicy:       fit(...) / recommend(ctx) -> Plan               (8b option A)
    load_cohort(split) -> list[dict]             cohort results of one split (train/val/test), dropped removed
    recommend(ctx_or_features) -> Plan           the saved surrogate (results/policy_surrogate.pt); for the app

Surrogate (8b-A, 8c): MLP (features + region one-hot + sign + strength -> J), trained on every row of the
cohort's single-region scans (train split; val split for early stopping). recommend() scores every allowed
region x sign x strength grid point in one batch and returns the best, or "no stimulation" when no plan is
predicted to beat J = 1. It only proposes single steady targets (that is what the scans contain); the
optimizer can also use 10/40 Hz and 2 targets, so E8 measures what that costs.
"""
from __future__ import annotations

import json
from typing import Union

import numpy as np

from . import cohort, config, regions
from .pipeline import PatientContext
from .types import Plan, Target

SURROGATE_PATH = config.RESULTS_DIR / "policy_surrogate.pt"


def patient_features(ctx: PatientContext) -> np.ndarray:
    s, u, h = ctx.snapshot, ctx.untreated, ctx.healthy
    return np.concatenate([s.q_beta, s.q_tau, u.hyperactivity,
                           u.log_alpha_power - h.log_alpha_power, [ctx.year / 30.0]]).astype(np.float32)


def load_cohort(split: str) -> list[dict]:
    ids = set(cohort.split_ids(cohort.make_cohort())[split])
    recs = (json.loads(p.read_text()) for p in sorted(config.PATIENT_DIR.glob("p*_y*.json")))
    return [r for r in recs if r["patient_id"] in ids and "features" in r]


def plan_from_dict(d: dict) -> Plan:
    return Plan([Target(**t) for t in d["targets"]], label="optimized", global_amplitude=d.get("global_amplitude", 0))


class NearestNeighborPolicy:
    def fit(self, X: np.ndarray, plans: list[Plan]) -> "NearestNeighborPolicy":
        self.X, self.plans = np.asarray(X), plans
        self.mu, self.sd = self.X.mean(0), self.X.std(0) + 1e-6
        return self

    def recommend(self, features: np.ndarray) -> Plan:
        z = (self.X - self.mu) / self.sd
        q = (features - self.mu) / self.sd
        return self.plans[int(np.argmin(((z - q) ** 2).sum(1)))]


def _plan_inputs(region: np.ndarray, sign: np.ndarray, amp: np.ndarray) -> np.ndarray:
    onehot = np.zeros((len(region), config.N_REGIONS), np.float32)
    onehot[np.arange(len(region)), region] = 1
    return np.column_stack([onehot, sign, amp / config.A_MAX_STIM]).astype(np.float32)


class SurrogatePolicy:
    """MLP: [patient features (321), region one-hot (80), sign, strength] -> J. Architecture 8c."""

    def __init__(self, seed: int = config.RNG_SEED):
        self.seed = seed

    def _net(self, n_in: int):
        import torch.nn as nn
        h, p = config.POLICY_HIDDEN, config.POLICY_DROPOUT
        return nn.Sequential(nn.Linear(n_in, h), nn.ReLU(), nn.Dropout(p),
                             nn.Linear(h, h), nn.ReLU(), nn.Dropout(p), nn.Linear(h, 1))

    @staticmethod
    def rows(recs: list[dict]) -> tuple[np.ndarray, np.ndarray]:
        X, y = [], []
        for r in recs:
            sc = r["scan"]
            P = _plan_inputs(np.array(sc["region"]), np.array(sc["sign"], np.float32),
                             np.array(sc["amplitude"], np.float32))
            X.append(np.hstack([np.repeat(np.array(r["features"], np.float32)[None], len(P), 0), P]))
            y.append(np.array(sc["J"], np.float32))
        return np.vstack(X), np.concatenate(y)

    def fit(self, train: list[dict], val: list[dict]) -> "SurrogatePolicy":
        import torch
        torch.manual_seed(self.seed)
        torch.set_num_threads(config.POLICY_THREADS)
        Xtr, ytr = self.rows(train)
        Xva, yva = self.rows(val)
        self.mu, self.sd = Xtr.mean(0), Xtr.std(0) + 1e-6
        self.y0 = float(ytr.mean())
        f = lambda X: torch.tensor((X - self.mu) / self.sd)            # noqa: E731
        Xtr_t, Xva_t = f(Xtr), f(Xva)
        ytr_t, yva_t = torch.tensor(ytr - self.y0)[:, None], torch.tensor(yva - self.y0)[:, None]
        self.net = self._net(Xtr.shape[1])
        opt = torch.optim.AdamW(self.net.parameters(), lr=config.POLICY_LR)
        g = torch.Generator().manual_seed(self.seed)
        best, best_state, wait, self.history = np.inf, None, 0, []
        for epoch in range(config.POLICY_MAX_EPOCHS):
            self.net.train()
            for idx in torch.randperm(len(Xtr_t), generator=g).split(config.POLICY_BATCH):
                opt.zero_grad()
                loss = ((self.net(Xtr_t[idx]) - ytr_t[idx]) ** 2).mean()
                loss.backward()
                opt.step()
            self.net.eval()
            with torch.no_grad():
                v = float(((self.net(Xva_t) - yva_t) ** 2).mean())
            self.history.append(v)
            if v < best - 1e-7:
                best, wait = v, 0
                best_state = {k: t.clone() for k, t in self.net.state_dict().items()}
            elif (wait := wait + 1) >= config.POLICY_PATIENCE:
                break
        self.net.load_state_dict(best_state)
        self.val_rmse = best ** 0.5
        return self

    def predict(self, features: np.ndarray, region, sign, amp) -> np.ndarray:
        import torch
        P = _plan_inputs(np.asarray(region), np.asarray(sign, np.float32), np.asarray(amp, np.float32))
        X = np.hstack([np.repeat(np.asarray(features, np.float32)[None], len(P), 0), P])
        with torch.no_grad():
            return self.net(torch.tensor((X - self.mu) / self.sd)).numpy()[:, 0] + self.y0

    def candidates(self, device_mode: str = "tdcs_tms"):
        r = np.array(regions.allowed_regions(device_mode))
        amps = np.linspace(config.A_MAX_STIM / config.POLICY_AMP_STEPS, config.A_MAX_STIM, config.POLICY_AMP_STEPS)
        R, S, A = np.meshgrid(r, [1, -1], amps, indexing="ij")
        return R.ravel(), S.ravel(), A.ravel()

    def ranked(self, features: np.ndarray, device_mode: str = "tdcs_tms") -> list[tuple[float, Plan]]:
        """All grid plans, best predicted J first (used for top-3 hit rate)."""
        R, S, A = self.candidates(device_mode)
        J = self.predict(features, R, S, A)
        order = np.argsort(J)
        return [(float(J[i]), Plan([Target(int(R[i]), int(S[i]), float(A[i]))], label="policy")) for i in order]

    def recommend(self, ctx: Union[PatientContext, np.ndarray]) -> Plan:
        features = ctx if isinstance(ctx, np.ndarray) else patient_features(ctx)
        J, plan = self.ranked(features)[0]
        return plan if J < 1.0 else Plan(label="policy")          # nothing predicted to beat no treatment

    def save(self, path=SURROGATE_PATH):
        import torch
        torch.save({"state": self.net.state_dict(), "mu": self.mu, "sd": self.sd, "y0": self.y0,
                    "n_in": len(self.mu), "val_rmse": self.val_rmse}, path)

    @classmethod
    def load(cls, path=SURROGATE_PATH) -> "SurrogatePolicy":
        import torch
        d = torch.load(path, weights_only=False)
        self = cls()
        self.net = self._net(d["n_in"])
        self.net.load_state_dict(d["state"])
        self.net.eval()
        self.mu, self.sd, self.y0, self.val_rmse = d["mu"], d["sd"], d["y0"], d["val_rmse"]
        return self


_LOADED: dict = {}


def recommend(ctx_or_features: Union[PatientContext, np.ndarray]) -> Plan:
    """For the app: a plan in milliseconds from the trained surrogate (train with scripts/train_policy.py)."""
    if "s" not in _LOADED:
        _LOADED["s"] = SurrogatePolicy.load()
    return _LOADED["s"].recommend(ctx_or_features)
