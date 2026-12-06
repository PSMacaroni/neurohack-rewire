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
    assert sum(f.name.startswith("p") for f in fig.frames) == brain3d.config.BRAIN3D_PULSE_FRAMES   # pulse animation
    toward = eff["toward_healthy"]                                    # reactivation is consistent with its rule
    assert set(eff["reactivated_regions"]) == set(np.flatnonzero(toward >= brain3d.config.BRAIN3D_REACTIVATE_MIN))


def test_tracts_table_and_state():
    t = brain3d.load_tracts()
    from rewire import tracts as tracts_mod
    assert set(t["label"]) == set(tracts_mod.TRACTS)    # one drawing (or more) per rewire/tracts.py tract, nothing else
    assert "fornix" not in set(t["tract"])               # not in the 80-region model, so not drawn
    xyz = brain3d.pathway_state(P, 0)["nodes"][["x", "y", "z"]].to_numpy()
    lo, hi = xyz.min(0) - 30, xyz.max(0) + 30          # waypoints mapped into region space land in the brain
    assert all(((w >= lo) & (w <= hi)).all() for w in t["waypoints"])
    assert (brain3d.tract_state(brain3d.pathway_state(P, 0))["status"] == "working").all()
    s18 = brain3d.tract_state(brain3d.pathway_state(P, 18)).groupby("tract")["ratio"].mean()
    assert s18["phc_cingulum"] < s18["cc_splenium"]     # medial-temporal tracts fade first (tau starts there)
    late = brain3d.tract_state(brain3d.pathway_state(P, 27))
    assert (late["status"] == "lost").all()


def test_views_tracts_memory_decline():
    s = brain3d.pathway_state(P, 21)
    mem = brain3d.memory_state(P, 21)
    assert set(mem["regions"]) == set(regions.indices_of(brain3d.config.MEMORY_REGIONS))
    assert 0 <= mem["recall"] <= mem["recall_healthy"] + 0.05
    for kw in (dict(view="memory"), dict(view="medial", highlight_tract="phc_cingulum"), dict(view="top", tracts="all"),
               dict(stim_region=PREC, color_mode="bins"), dict(surface_by="disease", tracts=["cingulum"])):
        t0 = time.perf_counter()
        fig = brain3d.figure(s, memory=mem, **kw)
        assert time.perf_counter() - t0 < 2.0 and len(fig.data) > 5
    assert len(brain3d.tracts_carrying(s, PREC)) > 0
    dec = brain3d.decline_figure(P)
    years = [str(y) for y in range(0, brain3d.config.YEARS + 1, brain3d.config.YEAR_STEP)]
    assert [f.name for f in dec.frames if "." not in f.name] == years        # one key frame per snapshot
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


def test_compare_with_healthy():
    brain3d.compare_figure(P, 24)
    t0 = time.perf_counter()
    fig = brain3d.compare_figure(P, 24, tracts="ad")
    assert time.perf_counter() - t0 < 2.0
    scenes = {getattr(t, "scene", None) for t in fig.data}
    assert {"scene", "scene2"} <= scenes
    assert fig.layout.scene.domain.x[1] <= fig.layout.scene2.domain.x[0]


def test_orbit_and_signal_flow():
    s = brain3d.pathway_state(P, 21)
    fig = brain3d.figure(s)
    names = {f.name for f in fig.frames}
    n = brain3d.config.BRAIN3D_ORBIT_FRAMES
    assert {f"o{k}" for k in range(n)} <= names and {f"s{k}" for k in range(n)} <= names
    eyes = [f.layout.scene.camera.eye for f in fig.frames if f.name.startswith("o")]
    r = [np.hypot(e.x - 0, e.y - 0) for e in eyes]
    assert np.ptp(r) < 1e-6 and len({round(e.x, 4) for e in eyes}) > n // 2     # turns, at a fixed distance
    v = brain3d.flow_speed([1.0, 0.6, 0.2])
    assert v[0] > v[1] > v[2] and v[2] < 0.1 * v[0]                             # lost tracts nearly stop
    by = {f.name: f for f in fig.frames}
    assert not np.allclose(np.asarray(by["s0"].data[0].x, float), np.asarray(by["s5"].data[0].x, float))
    dec = brain3d.decline_figure(P, orbit=True)
    years = len(range(0, brain3d.config.YEARS + 1, brain3d.config.YEAR_STEP))
    assert len(dec.frames) == years * brain3d.config.BRAIN3D_DECLINE_SUBFRAMES
    assert dec.frames[0].layout.scene.camera.eye.x != dec.frames[5].layout.scene.camera.eye.x


def test_region_card():
    c = brain3d.region_card(P, 21, PREC, reach=False)
    assert c["name"] == "Precuneus_L" and 0 <= c["amyloid"] <= 1 and 0 <= c["tau"] <= 1
    assert 0 < c["pathways_pct"] <= 100.5 and sum(c["pathways"].values()) > 0
    assert isinstance(c["memory"], bool) and c["reach"] is None
