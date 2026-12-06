"""Named-tract integrity: 1 for a healthy brain, 0 with every connection gone, every tract has real edges."""
import numpy as np

from rewire import brain, regions, tracts


def test_tract_regions_exist():
    names = set(regions.names())
    for t in tracts.TRACTS.values():
        for a, b in t["pairs"]:
            assert a in names and b in names, (a, b)


def test_integrity_bounds():
    C, _ = brain.load_connectome()
    E = tracts.tract_edges(C)
    assert all(len(e) > 0 for e in E.values())
    assert all(abs(v - 1) < 1e-12 for v in tracts.tract_integrity(C, C, E).values())
    assert all(v == 0 for v in tracts.tract_integrity(C, np.zeros_like(C), E).values())
    half = tracts.tract_integrity(C, 0.5 * C, E)
    assert all(abs(v - 0.5) < 1e-12 for v in half.values())
