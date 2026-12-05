"""Contract tests. They check shapes and invariants, not science, so they pass on stubs AND on the
real units. If you replace a stub and one of these fails, your unit broke its contract.

    pytest -q
"""
import numpy as np
import pytest

from rewire import brain, cohort, config, disease, memory, readouts, stim
from rewire.pipeline import build_context, evaluate
from rewire.types import Plan, Target

N = config.N_REGIONS


@pytest.fixture(scope="module")
def ctx():
    return build_context(cohort.make_cohort(n=2)[0], year=config.COHORT_STAGES[-1])


def test_connectome_shape():
    C, D = brain.load_connectome()
    assert C.shape == D.shape == (N, N)
    assert np.allclose(np.diag(C), 0)


def test_simulate_shape():
    C, D = brain.load_connectome()
    t, x = brain.simulate(C, D, brain.healthy_node_params(), seconds=2)
    assert x.shape[0] == N and x.shape[1] == len(t)
    assert np.isfinite(x).all()


def test_disease_monotone():
    snaps = disease.progress(cohort.make_cohort(n=1)[0], brain.load_connectome()[0])
    assert snaps[-1].q_tau.mean() >= snaps[0].q_tau.mean()
    for s in snaps:
        assert s.q_beta.shape == s.q_tau.shape == (N,)
        assert ((s.q_beta >= 0) & (s.q_beta <= 1)).all()


def test_readouts(ctx):
    r = ctx.untreated
    assert r.fc.shape == (N, N)
    assert 1 < r.peak_freq < 30
    assert readouts.distance_to_healthy(ctx.healthy, ctx.healthy, ctx.untreated) == pytest.approx(0, abs=1e-6)


def test_untreated_J_is_one(ctx):
    r = evaluate(ctx, Plan())
    assert r.J == pytest.approx(1.0, abs=0.2)


def test_memory_bounds():
    m = memory.HopfieldMemory(seed=0)
    healthy = m.recall_score(0.0, 1.0, 0)
    damaged = m.recall_score(0.6, 1.0, 0)
    assert 0 <= damaged <= healthy <= 1


def test_stim_input_shape():
    u = stim.plan_to_input(Plan([Target(3, 1, 0.5, "40hz")]), N, seconds=1)
    assert u.shape[0] == N
    assert np.abs(u[3]).max() > 0 and np.abs(u[4]).max() == 0


def test_dose_cap():
    p = stim.enforce_dose_cap(Plan([Target(0, 1, 5.0)]))
    assert p.targets[0].amplitude <= config.A_MAX_STIM
