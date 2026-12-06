"""Unit 8: the surrogate learns a planted rule and recommends from it; nearest neighbor copies its neighbor."""
import numpy as np

from rewire import config, policy, regions


def fake_records(n, rng):
    allowed = regions.allowed_regions()
    recs = []
    for _ in range(n):
        f = rng.random(6).astype(np.float32)                 # small input: this checks the code path
        good = allowed[int(f[0] > 0.5)]                      # the patient's best region depends on feature 0
        reg = rng.choice(allowed, 60)
        sign = rng.choice([1, -1], 60)
        amp = rng.choice([0.25, 0.5, 1.0], 60)
        J = 1.02 - 0.2 * amp * ((reg == good) & (sign == 1))
        recs.append({"features": f.tolist(), "scan": {"region": reg.tolist(), "sign": sign.tolist(),
                                                      "amplitude": amp.tolist(), "J": J.tolist()}})
    return recs


def test_surrogate_finds_planted_target(monkeypatch):
    monkeypatch.setattr(config, "POLICY_MAX_EPOCHS", 150)
    monkeypatch.setattr(config, "POLICY_HIDDEN", 64)
    rng = np.random.default_rng(0)
    s = policy.SurrogatePolicy().fit(fake_records(150, rng), fake_records(30, rng))
    allowed = regions.allowed_regions()
    hits = 0
    for r in fake_records(10, rng):
        plan = s.recommend(np.array(r["features"], np.float32))
        hits += bool(plan.targets) and plan.targets[0].region == allowed[int(r["features"][0] > 0.5)] \
            and plan.targets[0].sign == 1
    assert hits >= 8


def test_nearest_neighbor_copies_plan():
    from rewire.types import Plan, Target
    X = np.eye(3, dtype=np.float32)
    plans = [Plan([Target(i, 1, 0.5)]) for i in range(3)]
    nn = policy.NearestNeighborPolicy().fit(X, plans)
    assert nn.recommend(np.array([0, 0.9, 0.1], np.float32)).targets[0].region == 1
