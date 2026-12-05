"""Unit 1 science checks: our per-region kernel is neurolib's Hopf, and the region table is AAL2."""
from rewire import brain, regions


def test_kernel_matches_neurolib():
    assert brain.check_against_neurolib(seconds=0.5) < 1e-9


def test_region_table_has_seeds():
    names = regions.names()
    assert len(names) == 80 and names[0] == "Precentral_L"
    for nm in regions.AMYLOID_SEEDS + regions.TAU_SEEDS["both"]:
        assert nm in names


def test_constant_input_shapes_agree():
    import numpy as np
    C, D = brain.load_connectome()
    p = brain.healthy_node_params()
    v = np.zeros(C.shape[0]); v[0] = 0.01
    _, x1 = brain.simulate(C, D, p, ext_input=v, seconds=1, noise_seed=3)
    _, x2 = brain.simulate(C, D, p, ext_input=v[:, None], seconds=1, noise_seed=3)
    assert np.allclose(x1, x2)
