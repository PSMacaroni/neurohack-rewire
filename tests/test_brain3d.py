"""3D brain explorer: pathway status, filters, figure, networks, stimulation effect (one context, 3 sims)."""
import time

import numpy as np
import plotly.graph_objects as go

from rewire import brain3d, regions

P = brain3d.get_patient(brain3d.TEMPLATE_ID)
PREC = regions.indices_of(["Precuneus_L"])[0]


def test_pathway_state_shapes_and_status():
    s0 = brain3d.pathway_state(P, 0)
    assert len(s0["nodes"]) == 80 and len(s0["edges"]) > 1000
    assert s0["counts"] == {"working": len(s0["edges"]), "weakened": 0, "lost": 0}
    late = brain3d.pathway_state(P, 24)           # template: edges shrink from year 21 (tau arrives)
    assert late["counts"]["working"] < len(late["edges"])
    assert late["counts"]["weakened"] + late["counts"]["lost"] > 0
    assert late["nodes"]["damage"].mean() > s0["nodes"]["damage"].mean()
    assert brain3d.pathway_state(P, 24) is late   # cached


def test_filters_reduce_edges():
    s = brain3d.pathway_state(P, 24)
    all_e = brain3d.filter_edges(s, top_n_edges=None)
    assert len(all_e) == len(s["edges"])
    assert len(brain3d.filter_edges(s, top_n_edges=100)) == 100
    assert len(brain3d.filter_edges(s, edge_status=("lost",), top_n_edges=None)) == s["counts"]["lost"]
    left = brain3d.filter_edges(s, hemisphere="left", top_n_edges=None)
    assert 0 < len(left) < len(all_e)
    net = brain3d.filter_edges(s, networks=["Visual"], top_n_edges=None)
    assert 0 < len(net) < len(left)
    assert len(brain3d.filter_edges(s, min_weight=0.2, top_n_edges=None)) < len(all_e)


def test_figure_and_table():
    s = brain3d.pathway_state(P, 21)
    fig = brain3d.figure(s, highlight_regions=[PREC], only_highlight_pathways=True, focus_camera=True,
                         hemisphere="left", networks=["Default mode"])
    assert isinstance(fig, go.Figure) and len(fig.data) > 2
    t = brain3d.pathway_table(s, [PREC])
    assert len(t) > 0 and (t["region"] == "Precuneus_L").all()
    assert t["healthy weight"].is_monotonic_decreasing


def test_networks_and_lobes_use_real_regions():
    bases = {brain3d.base_name(n) for n in regions.names()}
    for groups in (brain3d.NETWORKS, brain3d.LOBES):
        listed = [b for v in groups.values() for b in v]
        assert set(listed) <= bases
        assert len(listed) == len(set(listed)) == len(bases)  # every region in exactly one group


def test_detail_figure_fast_and_deterministic():
    s = brain3d.pathway_state(P, 24)
    brain3d.figure(s)                                         # warm caches (mesh, jitter table)
    t0 = time.perf_counter()
    a = brain3d.figure(s, detail="high", color_nodes_by="lobe", surface_by="damage")
    assert time.perf_counter() - t0 < 2.0
    b = brain3d.figure(s, detail="high", color_nodes_by="lobe", surface_by="damage")
    lines = [i for i, d in enumerate(a.data) if d.type == "scatter3d" and d.mode == "lines"]
    assert lines and all(np.array_equal(a.data[i].x, b.data[i].x, equal_nan=True) for i in lines)  # seeded
    st_ = brain3d.region_states(s)
    assert set(st_) <= set(brain3d.NEURON_COLORS) and "damaged" in set(st_)


def test_stim_effect_excite_raises_target():
    eff = brain3d.stim_effect(P, 18, PREC, +1, 1.0, "steady")
    ch = eff["change_pct"]
    assert ch.shape == (80,)
    assert np.argmax(np.abs(ch)) == PREC and ch[PREC] > 10     # measured: about +40%
    fig = brain3d.figure(brain3d.pathway_state(P, 18), stim=eff)
    assert len(fig.frames) == brain3d.config.BRAIN3D_PULSE_FRAMES      # activity pulse animation
