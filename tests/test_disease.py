"""Unit 2 checks: snapshot grid is exact, damage is monotone and starts at the seeds. No brain sims."""
import numpy as np

from rewire import brain, config, disease
from rewire.types import PatientParams

C, _ = brain.load_connectome()
YEARS = np.arange(0, 31, 3.0)


def test_default_snapshots():
    snaps = disease.progress(PatientParams(0, 0), C)
    assert np.allclose([s.year for s in snaps], YEARS)


def test_snapshots_when_dt_shrinks():
    p = PatientParams(0, 0)
    assert np.allclose(disease.integrate(p, C, dt=2.0)["years"], YEARS)
    old = config.RHO
    try:
        config.RHO = 50.0                      # forces the stability shrink
        assert np.allclose(disease.integrate(p, C)["years"], YEARS)
    finally:
        config.RHO = old


def test_damage_monotone_and_bounded():
    snaps = disease.progress(PatientParams(0, 0), C)
    for f in ("q_beta", "q_tau"):
        m = [getattr(s, f).mean() for s in snaps]
        assert all(b >= a - 1e-12 for a, b in zip(m, m[1:])), f
        assert all(getattr(s, f).min() >= 0 and getattr(s, f).max() <= 1 for s in snaps)


def test_amyloid_damage_higher_at_seeds():
    p = PatientParams(0, 0)
    snap = [s for s in disease.progress(p, C) if s.year == 15][0]
    amy, _ = disease.seed_indices(p)
    rest = np.setdiff1d(np.arange(C.shape[0]), amy)
    assert snap.q_beta[amy].mean() > snap.q_beta[rest].mean()
