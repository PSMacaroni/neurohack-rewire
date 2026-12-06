"""The Treat tab's 3D device view: builds, shows pins and targets, and every drawn point sits inside the scene."""
import numpy as np

from rewire import device_view
from rewire.types import Target


def test_device_figure_builds():
    fig = device_view.device_figure([("T9", 2.0), ("T10", -2.0)], [Target(79, 1, 0.6, "10hz")])
    names = [tr.name for tr in fig.data]
    assert "anode" in names and "cathode" in names and "plan targets" in names
    sc = fig.layout.scene
    lo = np.array([sc.xaxis.range[0], sc.yaxis.range[0], sc.zaxis.range[0]])
    hi = np.array([sc.xaxis.range[1], sc.yaxis.range[1], sc.zaxis.range[1]])
    for tr in fig.data:
        if tr.type in ("scatter3d", "mesh3d"):
            p = np.column_stack([tr.x, tr.y, tr.z]).astype(float)
            assert (p >= lo - 1e-6).all() and (p <= hi + 1e-6).all(), tr.name
