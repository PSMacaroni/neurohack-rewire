"""Unit 5 checks: field spread, steady -> lam shift, oscillating -> input, sign asymmetry."""
import numpy as np

from rewire import brain, config, regions, stim
from rewire.types import Plan, Target

PREC = regions.indices_of(["Precuneus_L"])[0]
PREC_R = regions.indices_of(["Precuneus_R"])[0]
FAR = regions.indices_of(["Temporal_Pole_Mid_R"])[0]


def _plan(wave="steady", sign=1, amp=1.0, duty=1.0, region=PREC):
    return Plan([Target(region, sign, amp, wave, duty)])


def test_spread_matrix():
    """Shape, unit diagonal, symmetry, range, 2-20 neighbours per row, near vs far."""
    w = stim.spread_matrix()
    assert w.shape == (80, 80)
    assert np.allclose(np.diag(w), 1) and np.allclose(w, w.T)
    assert w.min() >= 0 and w.max() <= 1
    nz = (w > 0).sum(1)
    assert nz.min() >= 2 and nz.max() <= 20
    assert w[PREC, PREC_R] > 0 and w[PREC, FAR] == 0


def test_lam_shift():
    """Steady excite/calm signs, 40 Hz gives none, duty halves, dose cap holds."""
    g = config.STIM_LAM_GAIN
    assert np.isclose(stim.plan_to_lam_shift(_plan())[PREC], g)
    assert np.isclose(stim.plan_to_lam_shift(_plan(sign=-1))[PREC], -g)
    assert not stim.plan_to_lam_shift(_plan("40hz")).any()
    assert np.isclose(stim.plan_to_lam_shift(_plan(duty=0.5))[PREC], g / 2)
    two = Plan([Target(PREC, 1, 1.0), Target(PREC_R, 1, 1.0)])
    assert two.total_dose() > config.A_MAX_STIM            # precondition
    assert stim.enforce_dose_cap(two).total_dose() <= config.A_MAX_STIM + 1e-9


def test_plan_to_input():
    """Steady -> zeros; 40 Hz -> target + neighbours only, row dominated by 40 Hz."""
    assert not stim.plan_to_input(_plan(), seconds=1).any()
    u = stim.plan_to_input(_plan("40hz"), seconds=1)
    assert u.shape == (80, int(1000 / config.DT_MS))
    assert u[PREC].any() and u[PREC_R].any() and not u[FAR].any()
    spec = np.abs(np.fft.rfft(u[PREC]))
    freqs = np.fft.rfftfreq(u.shape[1], config.DT_MS / 1000)
    assert abs(freqs[spec.argmax()] - 40) < 1


def test_sign_asymmetry_in_model():
    """Healthy brain: excite > none > calm in target amplitude (same noise seed)."""
    C, D = brain.load_connectome()
    base = brain.healthy_node_params()
    std = {}
    for name, plan in [("excite", _plan()), ("none", Plan()), ("calm", _plan(sign=-1))]:
        p = dict(base, lam=base["lam"] + stim.plan_to_lam_shift(plan))
        _, x = brain.simulate(C, D, p, None, seconds=4, noise_seed=1)
        std[name] = x[PREC, config.FS_OUT:].std()
    assert std["excite"] > std["none"] > std["calm"], std
