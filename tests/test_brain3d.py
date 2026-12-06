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
    lines = [i for i, d in enumerate(a.data) if d.type == "scatter3d" and d.mode == "lines" and d.x[0] is not None]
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
    toward = eff["toward_healthy"]                                    # reactivation is consistent with its rule
    assert set(eff["reactivated_regions"]) == set(np.flatnonzero(toward >= brain3d.config.BRAIN3D_REACTIVATE_MIN))


def test_tracts_table_and_state():
    t = brain3d.load_tracts()
    need = {"cingulum", "fornix", "uncinate", "phc_cingulum", "ilf", "ifof", "slf", "cc_genu", "cc_body",
            "cc_splenium", "dmn_mpfc", "dmn_angular", "atr", "str", "ptr"}
    assert need <= set(t["tract"])
    names = set(regions.names())
    for pairs in t["pairs"]:
        for p in pairs.split(";"):
            assert all(n == "*" or n in names for n in p.split("-"))
    xyz = brain3d.pathway_state(P, 0)["nodes"][["x", "y", "z"]].to_numpy()
    lo, hi = xyz.min(0) - 30, xyz.max(0) + 30          # waypoints mapped into region space land in the brain
    assert all(((w >= lo) & (w <= hi)).all() for w in t["waypoints"])
    assert (brain3d.tract_state(brain3d.pathway_state(P, 0))["status"] == "working").all()
    s18 = brain3d.tract_state(brain3d.pathway_state(P, 18)).groupby("tract")["ratio"].mean()
    assert s18["fornix"] < s18["cc_body"]               # medial-temporal tracts fade first (tau starts there)
    late = brain3d.tract_state(brain3d.pathway_state(P, 27))
    assert (late["status"] == "lost").all()


def test_views_tracts_memory_decline():
    s = brain3d.pathway_state(P, 21)
    mem = brain3d.memory_state(P, 21)
    assert set(mem["regions"]) == set(regions.indices_of(brain3d.config.MEMORY_REGIONS))
    assert 0 <= mem["recall"] <= mem["recall_healthy"] + 0.05
    for kw in (dict(view="memory"), dict(view="medial", highlight_tract="fornix"), dict(view="top", tracts="all"),
               dict(stim_region=PREC, color_mode="bins"), dict(surface_by="disease", tracts=["cingulum"])):
        t0 = time.perf_counter()
        fig = brain3d.figure(s, memory=mem, **kw)
        assert time.perf_counter() - t0 < 2.0 and len(fig.data) > 5
    assert len(brain3d.tracts_carrying(s, PREC)) > 0
    dec = brain3d.decline_figure(P)
    assert len(dec.frames) == len(range(0, brain3d.config.YEARS + 1, brain3d.config.YEAR_STEP))
    assert brain3d.reactivated_regions({"reactivated_regions": [1, 2]}) == [1, 2]
    assert brain3d.reactivated_regions(np.r_[True, np.zeros(79, bool)]) == [0]


def test_device_mode_optional():
    el = brain3d.electrodes_module()
    if el is None:                                   # tab must still work without rewire/electrodes.py
        return
    name, pr = next(iter(el.PRESETS.items()))
    m, mode = tuple(map(tuple, pr["montage"])), pr.get("mode", "tdcs")
    f = el.field_values(m, mode)
    fig = brain3d.figure(brain3d.pathway_state(P, 18), field=f, extra_traces=el.pin_traces(m, mode))
    assert any(d.name == "Device field on the cortex" for d in fig.data)
