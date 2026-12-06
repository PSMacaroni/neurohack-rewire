"""3D brain pathway explorer: which pathways work at a disease stage, and what stimulating a region does.

Contract:
    pathway_state(patient, year) -> dict      no brain simulation (disease ODE only, ~1-3 s first time, cached)
    activity_state(patient, year, plan=None) -> dict   one brain simulation per (patient, year, plan), cached
    stim_effect(patient, year, region, sign, amplitude, waveform) -> dict   treated vs untreated, same noise seed
    figure(state, ...) -> plotly Figure        the 3D scene
    pathway_table(state, regions) -> DataFrame the highlighted regions' pathways
    streamlit_tab(st)                          the whole UI, call inside a Streamlit tab

Pathway = an edge of the patient's healthy connectome (brain.load_connectome, as build_context builds it);
its status compares the disease snapshot's W at that year with the healthy weight (config EDGE_*_RATIO).
Caches are keyed on patient_id, so a PatientParams must keep its cohort id (template = -1).
Strengths are model units, not milliamps. This is a computer model, not medical advice.

What is simulated vs drawn: the simulation has 80 cortical regions and their connection weights. The cortex
surface (fsaverage5, cached in data/brain_mesh.npz), the curved fibre bundles and the "neuron" point clouds
around each region are visual detail only: they are not extra simulated neurons or tracts.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from . import brain, config, disease, pipeline, regions
from .types import PatientParams, Plan, Target

BG = "#0c0f14"                     # matches the app card colour (rewire/ui.py TOKENS["card"])
STATUS_COLORS = {"working": "#2ee6d6", "weakened": "#ffb020", "lost": "#ff4040",
                 "reactivated": config.BRAIN3D_COLOR_REACTIVATED}
STATUS_WORDS = {"working": "Working (80%+ of healthy)", "weakened": "Weakened (40-80%)",
                "lost": "Lost (under 40%; tracts dashed)"}
TRACT_WORDS = {"working": "working (80%+ of healthy)", "weakened": "weakened (40-80%)",
               "lost": "lost (under 40%, dashed)", "reactivated": "reactivated by stimulation"}
NEURON_COLORS = {"healthy": "#8fd3ff", "hyperactive": "#ff5a36", "quiet": "#7b6cff", "damaged": "#8c7b6b"}
NEURON_WORDS = {"healthy": "Tissue: healthy", "hyperactive": "Tissue: overactive",
                "quiet": "Tissue: quiet", "damaged": "Tissue: damaged"}
MEMORY_COLOR = "#ff4fd8"
RAMP = [[r, c] for r, c in config.BRAIN3D_RAMP]


def _desat(c: str, f: float = config.BRAIN3D_RAMP_DESAT, grey=(120, 128, 140)) -> str:
    rgb = [int(c[k:k + 2], 16) for k in (1, 3, 5)]
    return "rgb({:.0f},{:.0f},{:.0f})".format(*[(1 - f) * v + f * g for v, g in zip(rgb, grey)])


RAMP_BG = [[r, _desat(c)] for r, c in RAMP]            # background pathways: the same ramp, a little greyer
# cortex tint: the warm part of the ramp by region health (1 - damage), cool grey-blue glass when healthy
def _mix(c1: str, c2: str, f: float) -> str:
    a, b = ([int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in (c1, c2))
    return "#" + "".join(f"{round((1 - f) * x + f * y):02x}" for x, y in zip(a, b))


CORTEX_RAMP = [[r, _mix(config.BRAIN3D_CORTEX_HEALTHY, c, config.BRAIN3D_CORTEX_TINT)] for r, c in RAMP if r < 0.9]     + [[1.0, config.BRAIN3D_CORTEX_HEALTHY]]
LOBE_COLORS = {"Frontal": "#4e9af1", "Parietal": "#f1c40f", "Temporal": "#2ecc71", "Occipital": "#e67e22",
               "Cingulate": "#e84393", "Insula": "#00cec9"}
# Lobes as AAL2 base names (our grouping; orbitofrontal and medial frontal counted as frontal)
LOBES = {
    "Frontal": ["Precentral", "Frontal_Sup_2", "Frontal_Mid_2", "Frontal_Inf_Oper", "Frontal_Inf_Tri",
                "Frontal_Inf_Orb_2", "Rolandic_Oper", "Supp_Motor_Area", "Olfactory", "Frontal_Sup_Medial",
                "Frontal_Med_Orb", "Rectus", "OFCmed", "OFCant", "OFCpost", "OFClat", "Paracentral_Lobule"],
    "Parietal": ["Postcentral", "Parietal_Sup", "Parietal_Inf", "SupraMarginal", "Angular", "Precuneus"],
    "Temporal": ["Heschl", "Temporal_Sup", "Temporal_Pole_Sup", "Temporal_Mid", "Temporal_Pole_Mid",
                 "Temporal_Inf", "Fusiform"],
    "Occipital": ["Calcarine", "Cuneus", "Lingual", "Occipital_Sup", "Occipital_Mid", "Occipital_Inf"],
    "Cingulate": ["Cingulate_Ant", "Cingulate_Mid", "Cingulate_Post"],
    "Insula": ["Insula"],
}

# Functional networks as AAL2 base names (region name without _L/_R). (our grouping)
NETWORKS = {
    "Default mode": ["Precuneus", "Cingulate_Post", "Angular", "Frontal_Sup_Medial", "Cingulate_Ant",
                     "Frontal_Med_Orb"],
    "Memory / temporal": ["Temporal_Inf", "Temporal_Mid", "Fusiform", "Temporal_Pole_Sup", "Temporal_Pole_Mid"],
    "Frontal executive": ["Frontal_Sup_2", "Frontal_Mid_2", "Frontal_Inf_Oper", "Frontal_Inf_Tri",
                          "Frontal_Inf_Orb_2", "Parietal_Sup", "Parietal_Inf", "SupraMarginal"],
    "Visual": ["Calcarine", "Cuneus", "Lingual", "Occipital_Sup", "Occipital_Mid", "Occipital_Inf"],
    "Sensorimotor": ["Precentral", "Postcentral", "Supp_Motor_Area", "Paracentral_Lobule", "Rolandic_Oper"],
    "Auditory / language": ["Heschl", "Temporal_Sup"],
    "Salience": ["Insula", "Cingulate_Mid"],
    "Orbitofrontal": ["OFCmed", "OFCant", "OFCpost", "OFClat", "Olfactory", "Rectus"],
}

COLOR_METRICS = {   # key -> (label, colorscale, cmin, cmax, cmid)
    "damage": ("Damage (0-1)", "YlOrRd", 0.0, 1.0, None),
    "tau": ("Tau damage (0-1)", "Purples", 0.0, 1.0, None),
    "amyloid": ("Amyloid damage (0-1)", "Oranges", 0.0, 1.0, None),
    "activity": ("Amplitude vs healthy (%)", "RdBu_r", None, None, 0.0),
}

_STATE: dict = {}
_CTX: dict = {}
_ACT: dict = {}
_STIM: dict = {}


def base_name(name: str) -> str:
    return name.rsplit("_", 1)[0]


def network_of(name: str) -> str:
    b = base_name(name)
    return next((k for k, v in NETWORKS.items() if b in v), "Other")


def lobe_of(name: str) -> str:
    b = base_name(name)
    return next((k for k, v in LOBES.items() if b in v), "Other")


# ---------- patients ----------
TEMPLATE_ID = -1


@lru_cache(maxsize=1)
def _cohort():
    from . import cohort
    return cohort.make_cohort()


def get_patient(patient_id: int) -> PatientParams:
    """Cohort patient by id; -1 = template patient."""
    return PatientParams(patient_id=TEMPLATE_ID, seed=0) if patient_id == TEMPLATE_ID else _cohort()[patient_id]


def demo_patient_ids() -> list[int]:
    return sorted(int(p.stem[1:]) for p in (config.RESULTS_DIR / "demo").glob("p*.json"))


# ---------- states ----------
def _progress(patient: PatientParams):
    key = ("prog", patient.patient_id)
    if key not in _STATE:
        C, _ = brain.load_connectome(conn_noise_sigma=patient.conn_noise_sigma, seed=patient.seed)
        _STATE[key] = (C, disease.progress(patient, C))
    return _STATE[key]


def pathway_state(patient: PatientParams, year: float) -> dict:
    """Nodes and edges at one disease stage. No brain simulation."""
    key = (patient.patient_id, float(year))
    if key in _STATE:
        return _STATE[key]
    C, snaps = _progress(patient)
    snap = disease.snapshot_at(snaps, year)
    t = regions.load_region_table()
    wb, wt = config.NODE_DAMAGE_WEIGHTS
    nodes = pd.DataFrame({
        "index": t["index"].astype(int), "name": t["name"], "hemisphere": t["hemisphere"],
        "network": [network_of(n) for n in t["name"]],
        "x": t["x"], "y": t["y"], "z": t["z"],
        "q_beta": snap.q_beta, "q_tau": snap.q_tau, "a": snap.a, "b": snap.b,
        "damage": wb * snap.q_beta + wt * snap.q_tau,
        "strength": C.sum(1),
    })
    i, j = np.nonzero(np.triu(C, 1) > 0)
    wh, wn = C[i, j], snap.W[i, j]
    ratio = wn / wh
    status = np.where(ratio >= config.EDGE_WORKING_RATIO, "working",
                      np.where(ratio >= config.EDGE_LOST_RATIO, "weakened", "lost"))
    edges = pd.DataFrame({"i": i, "j": j, "w_healthy": wh, "w_now": wn, "ratio": ratio, "status": status})
    state = {"patient_id": patient.patient_id, "year": snap.year, "nodes": nodes, "edges": edges,
             "C": C, "W": snap.W, "counts": {s: int((status == s).sum()) for s in STATUS_WORDS}}
    _STATE[key] = state
    return state


def _context(patient: PatientParams, year: float) -> pipeline.PatientContext:
    key = (patient.patient_id, float(year))
    if key not in _CTX:
        if len(_CTX) >= 6:                      # ponytail: crude bound, each context holds a few MB
            _CTX.pop(next(iter(_CTX)))
        _CTX[key] = pipeline.build_context(patient, year)
    return _CTX[key]


def _activity_from(ctx, r) -> dict:
    amp = np.asarray(r.hyperactivity, float)
    status = np.where(amp >= config.HYPERACTIVE_RATIO, "hyperactive",
                      np.where(amp <= config.QUIET_RATIO, "quiet", "normal"))
    return {"amplitude_ratio": amp, "log_alpha_change": r.log_alpha_power - ctx.healthy.log_alpha_power,
            "peak_freq": np.asarray(r.peak_freq_regions, float), "status": status,
            "peak_freq_global": float(r.peak_freq), "healthy_peak_freq": float(ctx.healthy.peak_freq)}


def activity_state(patient: PatientParams, year: float, plan: Plan | None = None) -> dict:
    """Per-region activity vs healthy: untreated if plan is None, else with the plan (one extra simulation)."""
    key = (patient.patient_id, float(year), repr(plan))
    if key not in _ACT:
        ctx = _context(patient, year)
        r = ctx.untreated if plan is None else pipeline.evaluate(ctx, plan).readouts
        _ACT[key] = _activity_from(ctx, r)
    return _ACT[key]


def stim_effect(patient: PatientParams, year: float, region: int, sign: int, amplitude: float,
                waveform: str = "steady") -> dict:
    """Stimulate one region; treated vs untreated on the same noise seed (evaluate pairs them)."""
    key = (patient.patient_id, float(year), int(region), int(sign), float(amplitude), waveform)
    if key in _STIM:
        return _STIM[key]
    ctx = _context(patient, year)
    plan = Plan([Target(int(region), int(sign), float(amplitude), waveform)], label="explorer")
    res = pipeline.evaluate(ctx, plan)
    change = res.readouts.hyperactivity / ctx.untreated.hyperactivity
    # reactivation: amplitude moved back toward healthy (1), paired on the same noise seed. The alpha-envelope
    # FC is not used: it is noise-dominated per 10 s run (config.D_TERM_FLOOR, LAB_NOTEBOOK 3i).
    toward = np.abs(ctx.untreated.hyperactivity - 1) - np.abs(res.readouts.hyperactivity - 1)
    out = {"region": int(region), "sign": int(sign), "amplitude": float(amplitude), "waveform": waveform,
           "plan_text": plan.to_text(regions.names()),
           "amp_change": change,                     # treated / untreated amplitude per region
           "change_pct": 100 * (change - 1),
           "D_before": float(ctx.D_untreated), "D_after": float(res.D),
           "percent_restored": float(res.percent_restored),
           "recall_before": float(ctx.recall_untreated), "recall_after": float(res.recall),
           "recall_healthy": float(ctx.recall_healthy),
           "toward_healthy": toward,
           "reactivated_regions": np.flatnonzero(toward >= config.BRAIN3D_REACTIVATE_MIN).tolist(),
           "treated": _activity_from(ctx, res.readouts), "untreated": _activity_from(ctx, ctx.untreated)}
    _STIM[key] = out
    return out


# ---------- filtering ----------
def filter_edges(state: dict, edge_status=("working", "weakened", "lost"), hemisphere: str = "both",
                 networks=None, min_weight: float = config.BRAIN3D_MIN_WEIGHT,
                 top_n_edges: int | None = None) -> pd.DataFrame:
    """hemisphere: both | left | right (both ends there) | between (crosses the midline).
    networks: both ends inside the chosen networks. top_n_edges: strongest healthy weights kept."""
    e, nodes = state["edges"], state["nodes"]
    hem = nodes["hemisphere"].to_numpy()
    keep = e["status"].isin(edge_status) & (e["w_healthy"] >= min_weight)
    hi, hj = hem[e["i"]], hem[e["j"]]
    if hemisphere in ("left", "right"):
        h = hemisphere[0].upper()
        keep &= (hi == h) & (hj == h)
    elif hemisphere == "between":
        keep &= hi != hj
    if networks:
        inn = nodes["network"].isin(networks).to_numpy()
        keep &= inn[e["i"]] & inn[e["j"]]
    e = e[keep].sort_values("w_healthy", ascending=False)
    return e.head(top_n_edges) if top_n_edges else e


def pathway_table(state: dict, regions_: list[int] | tuple = (), edge_status=("working", "weakened", "lost"),
                  min_weight: float = 0.0) -> pd.DataFrame:
    """Pathways of the given region indices: one row per (region, partner), strongest first."""
    e, nodes = state["edges"], state["nodes"]
    names = nodes["name"].to_numpy()
    rows = []
    for r in regions_:
        sub = e[((e["i"] == r) | (e["j"] == r)) & e["status"].isin(edge_status) & (e["w_healthy"] >= min_weight)]
        partner = np.where(sub["i"] == r, sub["j"], sub["i"])
        rows.append(pd.DataFrame({
            "region": names[r], "partner": names[partner], "partner network": nodes["network"].to_numpy()[partner],
            "healthy weight": sub["w_healthy"].to_numpy(), "now": sub["w_now"].to_numpy(),
            "now / healthy": sub["ratio"].to_numpy(), "status": sub["status"].to_numpy()}))
    if not rows:
        return pd.DataFrame(columns=["region", "partner", "partner network", "healthy weight", "now",
                                     "now / healthy", "status"])
    return pd.concat(rows).sort_values("healthy weight", ascending=False).reset_index(drop=True)


# ---------- visual detail (not simulated: the model has 80 regions) ----------
MESH_FILE = config.DATA_DIR / "brain_mesh.npz"


def build_brain_mesh(path=MESH_FILE) -> None:
    """One-off: fsaverage5 pial surface (nilearn ships it offline), mapped into region-table units with
    config.BRAIN3D_MESH_FIT, plus each vertex's nearest region and sulcal depth. Saved so the app needs no nilearn."""
    from nilearn import datasets, surface
    from scipy.spatial import cKDTree
    fs = datasets.fetch_surf_fsaverage("fsaverage5")
    vs, fs_, sulc, off = [], [], [], 0
    for h in ("left", "right"):
        m = surface.load_surf_mesh(fs[f"pial_{h}"])
        vs.append(m.coordinates)
        fs_.append(m.faces + off)
        off += len(m.coordinates)
        sulc.append(surface.load_surf_data(fs[f"sulc_{h}"]))
    V = np.vstack(vs)
    xyz = regions.load_region_table()[["x", "y", "z"]].to_numpy(float)
    mni_mid, region_mid = (V.max(0) + V.min(0)) / 2, (xyz.max(0) + xyz.min(0)) / 2
    V = (V - mni_mid) * np.array(config.BRAIN3D_MESH_FIT) + region_mid
    _, nearest = cKDTree(xyz).query(V)
    np.savez_compressed(path, vertices=V.astype(np.float32), faces=np.vstack(fs_).astype(np.int32),
                        nearest=nearest.astype(np.int16), sulc=np.concatenate(sulc).astype(np.float32),
                        mni_mid=mni_mid, region_mid=region_mid, n_left=np.array(len(vs[0])))


@lru_cache(maxsize=1)
def brain_mesh():
    """dict(vertices, faces, nearest, sulc) or None (then a convex shell is drawn instead)."""
    if not MESH_FILE.exists():
        try:
            build_brain_mesh()
        except Exception:                       # no nilearn / no data: fall back to the convex shell
            return None
    with np.load(MESH_FILE) as f:
        return {k: f[k] for k in f.files}


@lru_cache(maxsize=1)
def _jitter_table():
    """Fixed per-(i, j, fibre) offsets so a bundle looks the same whatever the filters. Seeded."""
    n, k = config.N_REGIONS, max(config.BRAIN3D_DETAIL_SUBFIBRES.values())
    rng = np.random.default_rng(config.BRAIN3D_SEED)
    ctrl = rng.normal(0, config.BRAIN3D_FIBRE_JITTER, (n, n, k, 3))
    ends = rng.normal(0, config.BRAIN3D_ENDPOINT_JITTER, (n, n, k, 2, 3))
    ctrl[:, :, 0], ends[:, :, 0] = 0, 0            # fibre 0 = the pathway itself
    return ctrl, ends


@lru_cache(maxsize=4)
def _neuron_offsets(n_per_region: int):
    rng = np.random.default_rng(config.BRAIN3D_SEED + 1)
    return rng.normal(0, config.BRAIN3D_NEURON_RADIUS, (config.N_REGIONS, n_per_region, 3))


def _bezier(A, C, B, t):
    """A, C, B (n, 3); t (T,) -> (n, T, 3) quadratic Bezier points."""
    t = t[None, :, None]
    return (1 - t) ** 2 * A[:, None] + 2 * t * (1 - t) * C[:, None] + t ** 2 * B[:, None]


def _control(A, B, centre):
    M = (A + B) / 2
    return M + config.BRAIN3D_FIBRE_BOW * (centre - M)


def _fibres(e: pd.DataFrame, xyz, centre, n_sub: int, values=None):
    """Curved fibres (bowing toward the brain centre), strongest pathways split into up to n_sub jittered
    sub-fibres. Returns points (m, 3) with NaN rows between fibres, for one Scatter3d trace; with `values`
    (one per edge) also returns the matching per-point values (for a per-point colour ramp)."""
    i, j, w = e["i"].to_numpy(), e["j"].to_numpy(), e["w_healthy"].to_numpy()
    k = 1 + np.round((n_sub - 1) * np.sqrt(w / w.max())).astype(int) if len(w) else np.zeros(0, int)
    ii, jj = np.repeat(i, k), np.repeat(j, k)
    ff = np.concatenate([np.arange(x) for x in k]) if len(k) else np.zeros(0, int)
    ctrl, ends = _jitter_table()
    A = xyz[ii] + ends[ii, jj, ff, 0]
    B = xyz[jj] + ends[ii, jj, ff, 1]
    C = _control(xyz[ii], xyz[jj], centre) + ctrl[ii, jj, ff]
    P = _bezier(A, C, B, np.linspace(0, 1, config.BRAIN3D_CURVE_POINTS))
    P = np.concatenate([P, np.full((len(P), 1, 3), np.nan)], axis=1)
    P = P.reshape(-1, 3).astype(np.float32)        # float32 halves the figure payload
    if values is None:
        return P
    return P, np.repeat(np.repeat(np.asarray(values, float), k), config.BRAIN3D_CURVE_POINTS + 1)


def _edge_traces(e: pd.DataFrame, xyz, centre, names, n_sub, width_mult=1.0, opacity_mult=1.0, prefix="",
                 showlegend=True, color=None, label=None, color_mode=config.BRAIN3D_COLOR_MODE):
    """One line trace per (status, weight third) plus one hover-marker trace at the fibre midpoints.
    color/label: draw every edge in one colour (used for 'reactivated'). color_mode "ramp": one trace per weight
    third, each point coloured continuously by its pathway's now/healthy ratio."""
    traces = []
    if e.empty:
        return traces
    q = np.quantile(e["w_healthy"], [1 / 3, 2 / 3]) if len(e) > 2 else [np.inf, np.inf]
    bins = np.digitize(e["w_healthy"], q)
    if color is None and color_mode == "ramp":
        for b, (wd, op) in enumerate(zip(config.BRAIN3D_EDGE_WIDTHS, config.BRAIN3D_EDGE_OPACITY)):
            sub = e[bins == b]
            if sub.empty:
                continue
            P, v = _fibres(sub, xyz, centre, n_sub, sub["ratio"])
            traces.append(go.Scatter3d(
                x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="lines", hoverinfo="skip", connectgaps=False,
                line=dict(color=v, colorscale=RAMP_BG, cmin=0, cmax=1, width=wd * width_mult),
                opacity=min(1.0, op * opacity_mult), showlegend=False, name=f"{prefix}pathways"))
        if showlegend:
            traces += [_legend_line(f"{STATUS_WORDS[s]} ({int((e['status'] == s).sum())})", STATUS_COLORS[s])
                       for s in STATUS_WORDS]
        groups = []
    else:
        groups = [(None, color, label)] if color else [(s, STATUS_COLORS[s], STATUS_WORDS[s]) for s in STATUS_WORDS]
    for s, col, words in groups:
        first = showlegend
        for b, (wd, op) in enumerate(zip(config.BRAIN3D_EDGE_WIDTHS, config.BRAIN3D_EDGE_OPACITY)):
            m = bins == b if s is None else (e["status"] == s).to_numpy() & (bins == b)
            sub = e[m]
            if sub.empty:
                continue
            P = _fibres(sub, xyz, centre, n_sub)
            n_all = len(e) if s is None else int((e["status"] == s).sum())
            traces.append(go.Scatter3d(
                x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="lines", line=dict(color=col, width=wd * width_mult),
                opacity=min(1.0, op * opacity_mult), hoverinfo="skip", connectgaps=False,
                name=f"{prefix}{words} ({n_all})", legendgroup=prefix + str(s), showlegend=first))
            first = False
    i, j = e["i"].to_numpy(), e["j"].to_numpy()
    mid = _bezier(xyz[i], _control(xyz[i], xyz[j], centre), xyz[j], np.array([0.5]))[:, 0]
    txt = [f"{names[a]} - {names[b]}<br>healthy {wh:.3f}, now {wn:.3f} ({100 * r:.0f}%), {s}"
           for a, b, wh, wn, r, s in zip(i, j, e["w_healthy"], e["w_now"], e["ratio"], e["status"])]
    traces.append(go.Scatter3d(x=mid[:, 0], y=mid[:, 1], z=mid[:, 2], mode="markers", hoverinfo="text",
                               hovertext=txt, marker=dict(size=4, color="#ffffff"), opacity=0.01,
                               showlegend=False, name=prefix + "pathway info"))
    return traces


def region_states(state: dict, activity: dict | None = None) -> np.ndarray:
    """healthy / hyperactive / quiet / damaged per region (damage wins; activity only if given)."""
    out = np.full(len(state["nodes"]), "healthy", dtype=object)
    if activity is not None:
        out[activity["status"] == "hyperactive"] = "hyperactive"
        out[activity["status"] == "quiet"] = "quiet"
    out[state["nodes"]["damage"].to_numpy() >= config.BRAIN3D_DAMAGED] = "damaged"
    return out


def disease_colors(state: dict) -> list[str]:
    """Region colour: healthy -> amyloid colour by q_beta, then -> tau colour by q_tau."""
    h, a, t = (np.array([int(c[k:k + 2], 16) for k in (1, 3, 5)], float) for c in
               (config.BRAIN3D_COLOR_HEALTHY, config.BRAIN3D_COLOR_AMYLOID, config.BRAIN3D_COLOR_TAU))
    qb = state["nodes"]["q_beta"].to_numpy()[:, None]
    qt = state["nodes"]["q_tau"].to_numpy()[:, None]
    c = (h * (1 - qb) + a * qb) * (1 - qt) + t * qt
    return [f"rgb({r:.0f},{g:.0f},{b:.0f})" for r, g, b in c]


# ---------- linking the other models (read-only: no optimizations, no contract changes) ----------
def memory_state(patient: PatientParams, year: float) -> dict:
    """Regions the Hopfield memory reads (config.MEMORY_REGIONS) and recall untreated vs healthy at this stage,
    computed as pipeline.build_context does, without any brain simulation."""
    from . import memory
    key = ("mem", patient.patient_id, float(year))
    if key not in _STATE:
        _, snaps = _progress(patient)
        snap = disease.snapshot_at(snaps, year)
        d = memory.memory_damage(snap)
        mem = memory.HopfieldMemory(seed=patient.seed)
        _STATE[key] = {"regions": regions.indices_of(config.MEMORY_REGIONS), "damage": d,
                       "recall": mem.recall_score(d, 1.0, patient.seed),
                       "recall_healthy": mem.recall_score(0.0, 1.0, patient.seed)}
    return _STATE[key]


@lru_cache(maxsize=16)
def _demo_json(patient_id: int):
    import json
    p = config.RESULTS_DIR / "demo" / f"p{patient_id}.json"
    return json.loads(p.read_text()) if p.exists() else None


def activity_at(patient: PatientParams, year: float) -> dict | None:
    """Precomputed per-region amplitude vs healthy from results/demo, or None (then use activity_state,
    which runs one simulation)."""
    d = _demo_json(patient.patient_id)
    if not d or not d.get("years"):
        return None
    y = min(d["years"], key=lambda r: abs(r["year"] - year))
    amp = np.asarray(y["hyperactivity"], float)
    status = np.where(amp >= config.HYPERACTIVE_RATIO, "hyperactive",
                      np.where(amp <= config.QUIET_RATIO, "quiet", "normal"))
    nan = np.full(len(amp), np.nan)
    return {"amplitude_ratio": amp, "status": status, "peak_freq": nan, "log_alpha_change": nan,
            "peak_freq_global": float(y.get("peak_hz", np.nan)), "source": "precomputed"}


def precomputed_stage(patient: PatientParams, year: float) -> dict | None:
    """Optimizer results already saved for this patient and stage (results/demo), or None:
    {'plan': plan dict, 'methods': DataFrame (method, D, percent_restored, recall), 'scan': single-region scan}."""
    d = _demo_json(patient.patient_id)
    st_ = (d or {}).get("stages", {}).get(str(int(round(year))))
    if not st_:
        return None
    rows = pd.DataFrame(st_["rows"]).groupby("method")[["D", "percent_restored", "recall"]].mean()
    return {"plan": st_["plan"], "methods": rows.reset_index().sort_values("D"),
            "scan": pd.DataFrame(st_.get("scan_top", [])),
            "recall_untreated": st_.get("recall_untreated"), "recall_healthy": st_.get("recall_healthy")}


def reactivated_regions(result) -> list[int]:
    """Regions whose activity moved back toward healthy. Accepts a stim_effect() dict, or a device-model result
    (dict with 'reactivated_regions' / 'regions', or a per-region bool/score array)."""
    if result is None:
        return []
    if isinstance(result, dict):
        for k in ("reactivated_regions", "regions_reactivated", "regions", "reactivated"):
            if k in result:
                return _reactivated_set(result[k])
        return []
    return _reactivated_set(result)


def _reactivated_edges(result, state) -> pd.DataFrame | None:
    """Pathways a device result marks as reactivated (electrodes.reactivation: 'pathways' with i, j, reactivated),
    as rows of state['edges']; None if the result has no pathway list."""
    pw = result.get("pathways") if isinstance(result, dict) else None
    if not isinstance(pw, pd.DataFrame) or "reactivated" not in pw:
        return None
    pw = pw[pw["reactivated"].astype(bool)]
    key = set(zip(np.minimum(pw["i"], pw["j"]), np.maximum(pw["i"], pw["j"])))
    e = state["edges"]
    return e[[(a, b) in key for a, b in zip(e["i"], e["j"])]]


def _reactivated_set(x) -> list[int]:
    a = np.asarray(x)
    if a.dtype == bool and a.shape == (config.N_REGIONS,):
        return np.flatnonzero(a).tolist()
    if a.dtype.kind == "f" and a.shape == (config.N_REGIONS,):
        return np.flatnonzero(a >= config.BRAIN3D_REACTIVATE_MIN).tolist()
    return [int(i) for i in a.ravel()]


# ---------- named white-matter tracts (anatomical drawings tied to the simulated connections) ----------
TRACT_FILE = config.DATA_DIR / "tracts.csv"


@lru_cache(maxsize=1)
def load_tracts() -> pd.DataFrame:
    """data/tracts.csv (drawings only, keyed to rewire/tracts.py names) plus waypoints mapped from MNI mm into
    region-table units (the same fit as the cortex). Which edges a tract stands for comes from rewire/tracts.py."""
    t = pd.read_csv(TRACT_FILE)
    t["label"] = t["tracts_py_name"]
    mesh = brain_mesh()
    if mesh is not None:
        mni_mid, reg_mid = mesh["mni_mid"], mesh["region_mid"]
    else:                                        # the values the mesh build stores
        xyz = regions.load_region_table()[["x", "y", "z"]].to_numpy(float)
        mni_mid, reg_mid = np.array([0.53, -17.77, 15.41]), (xyz.max(0) + xyz.min(0)) / 2
    fit = np.array(config.BRAIN3D_MESH_FIT)
    t["waypoints"] = [(np.array([[float(v) for v in p.split()] for p in w.split(";")]) - mni_mid) * fit + reg_mid
                      for w in t["waypoints_mni"]]
    t["ad_relevant"] = t["ad_relevant"].astype(bool)
    return t


def tract_names(ad_only: bool = False) -> list[str]:
    t = load_tracts()
    return list(dict.fromkeys(t.loc[t["ad_relevant"] | (not ad_only), "tract"]))


def tract_label(tract: str) -> str:
    t = load_tracts()
    return t.loc[(t["tract"] == tract) | (t["tract_id"] == tract), "label"].iloc[0]


def tract_state(state: dict) -> pd.DataFrame:
    """Per drawn tract: integrity (damaged / healthy weight) from rewire/tracts.py over that tract's edges on the
    drawing's side (both sides for midline tracts), at this year."""
    if "tracts" in state:
        return state["tracts"]
    from . import tracts as tracts_mod
    C, W = state["C"], state["W"]
    edges = tracts_mod.tract_edges(C)
    hemi = state["nodes"]["hemisphere"].to_numpy()
    t = load_tracts().copy()
    ratios, ends = [], []
    for name, side in zip(t["tracts_py_name"], t["hemisphere"]):
        e = [(i, j) for i, j in edges[name] if side == "M" or (hemi[i] == side and hemi[j] == side)] or edges[name]
        ratios.append(tracts_mod.tract_integrity(C, W, {name: e})[name])
        ends.append(sorted({k for ij in e for k in ij}))
    t["ratio"] = ratios
    t["pct"] = 100 * t["ratio"]
    t["status"] = np.where(t["ratio"] >= config.EDGE_WORKING_RATIO, "working",
                           np.where(t["ratio"] >= config.EDGE_LOST_RATIO, "weakened", "lost"))
    t["regions"] = ends
    state["tracts"] = t
    return t


def tracts_carrying(state: dict, region: int | None = None, field=None) -> pd.DataFrame:
    """Tracts with an end region the stimulation reaches: field weight >= BRAIN3D_STIM_TRACT_REACH, using
    stim.spread_matrix()[region], or a per-region field (normalised to its max) from a device model."""
    from . import stim as stim_mod
    if field is not None:
        f = np.asarray(field, float)
        w = f / max(f.max(), 1e-12)
    else:
        w = stim_mod.spread_matrix()[region]
    reach = set(np.flatnonzero(w >= config.BRAIN3D_STIM_TRACT_REACH).tolist())
    t = tract_state(state)
    return t[[bool(reach & set(r)) for r in t["regions"]]]


def _select_tracts(state, tracts) -> pd.DataFrame:
    t = tract_state(state)
    if tracts is None or (isinstance(tracts, str) and tracts == "none"):
        return t.iloc[0:0]
    if isinstance(tracts, str) and tracts in ("ad", "all"):
        return t[t["ad_relevant"]] if tracts == "ad" else t
    tracts = {tracts} if isinstance(tracts, str) else set(tracts)
    return t[t["tract"].isin(tracts) | t["tract_id"].isin(tracts)]


@lru_cache(maxsize=256)
def _tract_geometry(tract_id: str, n_fibres: int):
    """(fibres with NaN separators (m, 3) float32, centreline (S, 3)): smooth splines through jittered waypoints,
    seeded per tract so a bundle always looks the same."""
    import zlib
    from scipy.interpolate import make_interp_spline
    W = load_tracts().set_index("tract_id").loc[tract_id, "waypoints"]
    s = np.linspace(0, 1, config.BRAIN3D_TRACT_POINTS)

    def spline(P):
        u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        return make_interp_spline(u / u[-1], P, k=min(3, len(P) - 1))(s)

    rng = np.random.default_rng([config.BRAIN3D_SEED, zlib.crc32(tract_id.encode())])
    centre = spline(W)
    fibres = [spline(W + rng.normal(0, config.BRAIN3D_TRACT_RADIUS, W.shape)) for _ in range(n_fibres)]
    P = np.concatenate([np.vstack([f, np.full((1, 3), np.nan)]) for f in fibres])
    return P.astype(np.float32), centre


def _tract_hover(r, status) -> str:
    import textwrap

    def wrap(s):
        return "<br>".join(textwrap.wrap(str(s), 60))
    side = {"L": "left", "R": "right", "M": "both sides"}[r["hemisphere"]]
    extra = "<br><b>Reactivated by the stimulation</b>" if status == "reactivated" else ""
    return (f"<b>{r['label']}</b> ({side})<br>{wrap(r['function'])}<br><b>Now {r['pct']:.0f}% of healthy "
            f"strength: {r['status']}</b>{extra}<br>Alzheimer's: {wrap(r['ad_note'])}<br><i>{r['source']}</i>")


def ramp_color(ratio: float) -> str:
    from plotly.colors import sample_colorscale
    return sample_colorscale(RAMP, [float(np.clip(ratio, 0, 1))])[0]


def _tract_style(status: str, mult: float = 1.0, ratio: float | None = None,
                 color_mode: str = config.BRAIN3D_COLOR_MODE) -> dict:
    """Glow + core line style. Ramp mode colours by ratio (reactivated stays green); opacity follows the status bin."""
    op = config.BRAIN3D_TRACT_OPACITY.get(status, 0.95) * mult
    col = ramp_color(ratio) if (color_mode == "ramp" and ratio is not None and status != "reactivated") \
        else STATUS_COLORS[status]
    return dict(core=dict(color=col, width=config.BRAIN3D_TRACT_CORE_WIDTH,
                          dash="dash" if status == "lost" else "solid"),
                halo=dict(color=col, width=config.BRAIN3D_TRACT_HALO_WIDTH),
                core_op=min(1.0, op), halo_op=min(1.0, config.BRAIN3D_TRACT_HALO_OPACITY * op / 0.95))


def _tract_traces(t: pd.DataFrame, n_fibres: int, focus: set | None = None, dim: float = 1.0,
                  reactivated: set | None = None, color_mode: str = config.BRAIN3D_COLOR_MODE, brain_centre=None):
    """Two traces per tract (glow halo + fibre bundle) and one hover-card marker trace for all tracts.
    focus: tract names/ids at full strength while the rest are dimmed by `dim`. reactivated: tract ids drawn green."""
    traces, stats = [], []
    for _, r in t.iterrows():
        P, centre = _tract_geometry(r["tract_id"], n_fibres)
        on = focus is None or r["tract"] in focus or r["tract_id"] in focus
        s = "reactivated" if reactivated and r["tract_id"] in reactivated else r["status"]
        stats.append(s)
        sty = _tract_style(s, 1.0 if on else dim, r["ratio"], color_mode)
        traces.append(go.Scatter3d(x=centre[:, 0], y=centre[:, 1], z=centre[:, 2], mode="lines", line=sty["halo"],
                                   opacity=sty["halo_op"], hoverinfo="skip", showlegend=False,
                                   name=f"{r['tract_id']} glow"))
        traces.append(go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="lines", line=sty["core"],
                                   opacity=sty["core_op"], hoverinfo="skip", showlegend=False, connectgaps=False,
                                   name=r["tract_id"]))
    if len(t):
        mids = np.array([_tract_geometry(tid, n_fibres)[1][config.BRAIN3D_TRACT_POINTS // 2] for tid in t["tract_id"]])
        traces.append(go.Scatter3d(
            x=mids[:, 0], y=mids[:, 1], z=mids[:, 2], mode="markers", hoverinfo="text",
            hovertext=[_tract_hover(r, s) for (_, r), s in zip(t.iterrows(), stats)], name="tract info",
            marker=dict(size=5, color=[STATUS_COLORS[s] if (s == "reactivated" or color_mode != "ramp")
                                       else ramp_color(x) for s, x in zip(stats, t["ratio"])], symbol="diamond",
                        line=dict(color="white", width=1)), showlegend=False,
            hoverlabel=dict(bgcolor="#0e1726", font=dict(color="#e6f7ff", size=12))))
        traces.append(_tract_labels(t, n_fibres, focus, brain_centre))
    return traces


def _tract_labels(t: pd.DataFrame, n_fibres: int, focus=None, centre=None):
    """One small name per tract (left or midline drawing, the side the preset views face), pushed a little
    outward from its midpoint so it does not sit on the bundle."""
    pts, txt = [], []
    for name, g in t.groupby("tract", sort=False):
        if focus is not None and not (name in focus or set(g["tract_id"]) & focus):
            continue
        r = g[g["hemisphere"] != "R"].iloc[0] if (g["hemisphere"] != "R").any() else g.iloc[0]
        cl = _tract_geometry(r["tract_id"], n_fibres)[1]
        cand = cl[len(cl) // 5: -len(cl) // 5]
        if centre is not None:
            d = cand - centre
            cand = cand + config.BRAIN3D_TRACT_LABEL_OFFSET * d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-9)
        # the point along the tract farthest from the labels already placed, so names do not pile up
        k = np.argmax(np.min(np.linalg.norm(cand[:, None] - np.array(pts)[None], axis=2), axis=1)) if pts             else len(cand) // 2
        pts.append(cand[k])
        txt.append(r["label"])
    P = np.array(pts).reshape(-1, 3)
    return go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="text", text=txt, hoverinfo="skip",
                        textfont=dict(color="rgba(230,247,255,0.92)", size=11), showlegend=False,
                        name="tract names")


def _ramp_bar(at, top=False):
    """Invisible one-point trace that carries the horizontal '% of healthy' colour bar for the ramp."""
    return go.Scatter3d(x=[at[0]], y=[at[1]], z=[at[2]], mode="markers", hoverinfo="skip", showlegend=False,
                        name="ramp", marker=dict(size=0.1, opacity=0, color=[100], colorscale=RAMP, cmin=0, cmax=100,
                                                 showscale=True, colorbar=dict(
            orientation="h", x=0.995, xanchor="right", y=0.985 if top else 0.015, yanchor="top" if top else "bottom",
            len=0.3, thickness=9, tickvals=[0, 40, 80, 100], ticksuffix="%", tickfont=dict(size=9),
            title=dict(text="strength, % of healthy", side="top", font=dict(size=10)))))


def _status_legend(e: pd.DataFrame | None, tracts_shown: bool, react: bool, color_mode: str):
    """One legend set shared by pathways and tracts (counts are background pathways)."""
    out = []
    for s in STATUS_WORDS:
        n = f" {int((e['status'] == s).sum())}" if e is not None and len(e) else ""
        col = ramp_color({"working": 1.0, "weakened": 0.6, "lost": 0.2}[s]) if color_mode == "ramp" \
            else STATUS_COLORS[s]
        out.append(_legend_line(f"{STATUS_WORDS[s]}{' ·' + n + ' pathways' if n else ''}", col,
                                "dash" if s == "lost" and tracts_shown else "solid"))
    if react:
        out.append(_legend_line("Reactivated by stimulation", STATUS_COLORS["reactivated"]))
    return out


def _node_glow(xyz, marker):
    """A bigger, faint copy of the region markers under them: regions read as glowing spheres."""
    k, op = config.BRAIN3D_NODE_GLOW
    m = {a: b for a, b in marker.items() if a not in ("colorbar", "line", "opacity", "size")}
    return go.Scatter3d(x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="markers", hoverinfo="skip", showlegend=False,
                        name="region glow", marker=dict(m, size=np.asarray(marker["size"]) * k, opacity=op,
                                                       line=dict(width=0)))


# ---------- drawing helpers ----------
def _surface_trace(mesh, nodes, surface_by, left_only=False):
    V, F = mesh["vertices"], mesh["faces"]
    if left_only:
        F = F[(F < int(mesh["n_left"])).all(1)]
    if surface_by == "damage":
        inten, scale, lo, hi = nodes["damage"].to_numpy()[mesh["nearest"]], "YlOrRd", 0.0, 1.0
    elif surface_by == "disease":
        inten, scale, lo, hi = _disease_intensity(nodes, mesh), CORTEX_RAMP, 0.0, 1.0
    else:
        inten, scale, lo, hi = -mesh["sulc"], [[0, "#2c3a50"], [1, config.BRAIN3D_CORTEX_HEALTHY]], None, None
    return go.Mesh3d(x=V[:, 0], y=V[:, 1], z=V[:, 2], i=F[:, 0], j=F[:, 1], k=F[:, 2], intensity=inten,
                     colorscale=scale, cmin=lo, cmax=hi, showscale=False, opacity=config.BRAIN3D_SURFACE_OPACITY,
                     hoverinfo="skip", name="cortex", flatshading=False,
                     lighting=dict(ambient=0.35, diffuse=0.6, specular=0.6, roughness=0.3, fresnel=0.9),
                     lightposition=dict(x=-1500, y=1200, z=2500))


def _disease_intensity(nodes, mesh):
    """Per-vertex health (1 - amyloid/tau damage) of the nearest region: glass at 1, warming yellow -> red."""
    return (1 - nodes["damage"].to_numpy())[mesh["nearest"]].astype(np.float32)


def _glow_trace(mesh, w, left_only=False, name="Stimulation field on the cortex", min_w=config.STIM_SPREAD_MIN):
    """Glow on the cortex: w = per-vertex field weight 0..1, drawn where >= min_w."""
    F = mesh["faces"]
    keep = w[F].max(1) >= min_w
    if left_only:
        keep &= (F < int(mesh["n_left"])).all(1)
    F = F[keep]
    V = mesh["vertices"]
    return go.Mesh3d(x=V[:, 0], y=V[:, 1], z=V[:, 2], i=F[:, 0], j=F[:, 1], k=F[:, 2], intensity=w,
                     colorscale=[[0, "#5a1a00"], [0.5, "#ff8c00"], [1, "#fff6a0"]], cmin=0, cmax=1,
                     showscale=False, opacity=config.BRAIN3D_GLOW_OPACITY, hoverinfo="skip", name=name,
                     showlegend=True, lighting=dict(ambient=0.9, diffuse=0.3))


def _region_glow(mesh, xyz, region):
    """The same Gaussian as stim.spread_matrix, evaluated at each cortex vertex."""
    return np.exp(-((mesh["vertices"] - xyz[region]) ** 2).sum(1) / (2 * config.STIM_SPREAD_MM ** 2))


def _camera_on(box_mid, box_half, xyz_mean, focus, eye_dir=None, zoom=config.BRAIN3D_FOCUS_ZOOM) -> dict:
    """Camera looking at `focus`. The scene cube spans about [-0.5, 0.5] per axis (aspectmode cube, equal
    ranges), so data -> scene by (p - mid) / (2 * half). eye_dir: view direction (default: from the brain centre
    out through the focus point)."""
    c = (focus - box_mid) / (2 * box_half)
    d = focus - xyz_mean if eye_dir is None else np.asarray(eye_dir, float)
    d = d / (np.linalg.norm(d) + 1e-9)
    eye = c + d * zoom
    return dict(center=dict(x=c[0], y=c[1], z=c[2]), eye=dict(x=eye[0], y=eye[1], z=eye[2]))


def _view_camera(view: str) -> dict:
    x, y, z = np.array(config.BRAIN3D_VIEWS[view]) * config.BRAIN3D_VIEW_ZOOM
    cam = dict(eye=dict(x=x, y=y, z=z))
    if view == "top":
        cam["up"] = dict(x=0, y=1, z=0)
    return cam


def _pulse(state, stim, xyz, centre, edge_status):
    """Points travelling from the stimulated region along its pathways: full speed on working ones,
    slower on weakened ones, none on lost ones. Returns (working (n, F, 3), weakened (m, F, 3))."""
    r, e = stim["region"], state["edges"]
    e = e[((e["i"] == r) | (e["j"] == r)) & e["status"].isin([s for s in ("working", "weakened") if s in edge_status])]
    e = e.sort_values("w_healthy", ascending=False).head(config.BRAIN3D_PULSE_MAX_EDGES)
    F = config.BRAIN3D_PULSE_FRAMES
    out = []
    for s, speed in (("working", 1.0), ("weakened", config.BRAIN3D_PULSE_WEAK_SPEED)):
        sub = e[e["status"] == s]
        other = np.where(sub["i"] == r, sub["j"], sub["i"])
        A, B = xyz[np.full(len(other), r)], xyz[other]
        out.append(_bezier(A, _control(A, B, centre), B, np.linspace(0, speed, F)))
    return out


def _legend_dot(name, color, symbol="circle", size=8):
    return go.Scatter3d(x=[None], y=[None], z=[None], mode="markers", name=name,
                        marker=dict(size=size, color=color, symbol=symbol))


def _legend_line(name, color, dash="solid"):
    return go.Scatter3d(x=[None], y=[None], z=[None], mode="lines", name=name,
                        line=dict(color=color, width=6, dash=dash))


def _layout(fig, box, cam, title, height, menus=(), sliders=()):
    """Each axis spans the brain's own extent (equal units), so the brain fills the scene; the camera maths in
    _camera_on still holds because scene units = data / (2 * largest half-extent)."""
    axis = dict(visible=False, showbackground=False)
    mid, halves = box.mean(0), (box[1] - box[0]) / 2 * 1.02
    scene = dict(xaxis=dict(axis, range=[mid[0] - halves[0], mid[0] + halves[0]]),
                 yaxis=dict(axis, range=[mid[1] - halves[1], mid[1] + halves[1]]),
                 zaxis=dict(axis, range=[mid[2] - halves[2], mid[2] + halves[2]]),
                 aspectmode="manual", aspectratio=dict(zip("xyz", halves / halves.max())), bgcolor=BG, camera=cam)
    low = 0.15 if sliders else 0.09 if menus else 0.01          # sit above the Play buttons / year slider
    fig.update_layout(scene=scene, paper_bgcolor=BG, font=dict(color="#e6e6e6"), height=height,
                      margin=dict(l=0, r=0, t=36, b=0), title=dict(text=title, x=0.01, font=dict(size=14)),
                      legend=dict(x=0.005, y=low, xanchor="left", yanchor="bottom", bgcolor="rgba(5,8,16,0.45)",
                                  font=dict(size=10, color="#e6e6e6"), itemsizing="constant", itemwidth=30,
                                  tracegroupgap=0, groupclick="toggleitem"),
                      updatemenus=list(menus), sliders=list(sliders), uirevision="brain3d")
    return fig


def _box(mesh, xyz, centre):
    if mesh is not None:
        return np.vstack([mesh["vertices"].min(0), mesh["vertices"].max(0)])
    h = centre + (xyz - centre) * config.BRAIN3D_HULL_SCALE
    return np.vstack([h.min(0), h.max(0)])


def _hull_trace(xyz, centre):
    h = centre + (xyz - centre) * config.BRAIN3D_HULL_SCALE
    return go.Mesh3d(x=h[:, 0], y=h[:, 1], z=h[:, 2], alphahull=0, color="#d0d4dc", opacity=0.07,
                     hoverinfo="skip", name="brain")


def _title(state, extra=""):
    who = f"patient p{state['patient_id']}" if state["patient_id"] >= 0 else "template patient"
    return f"Model brain, {who}, year {state['year']:.0f}{extra}"


# ---------- signal flow along tracts, camera orbit ----------
def flow_speed(ratio) -> np.ndarray:
    """Fraction of a tract a signal particle moves per frame: fast when working, slow when weakened, almost
    stopped when lost (speed ~ ratio squared: 100% -> 1, 60% -> 0.36, 20% -> 0.04 of the full speed)."""
    return config.BRAIN3D_FLOW_STEP * np.clip(np.asarray(ratio, float), 0, 1) ** 2


def _flow_start(t: pd.DataFrame) -> np.ndarray:
    """(tracts, particles) starting phases: evenly spaced, with a seeded offset per tract."""
    import zlib
    n = config.BRAIN3D_FLOW_PARTICLES
    off = np.array([np.random.default_rng([config.BRAIN3D_SEED, zlib.crc32(tid.encode())]).random()
                    for tid in t["tract_id"]])
    return (np.arange(n)[None] / n + off[:, None]) % 1.0


def _flow_points(t: pd.DataFrame, n_tf: int, phase: np.ndarray) -> np.ndarray:
    """Particle positions on each tract's centreline at the given phases (0..1 along the tract)."""
    out = []
    for tid, ph in zip(t["tract_id"], phase):
        cl = _tract_geometry(tid, n_tf)[1]
        u = ph * (len(cl) - 1)
        i0 = np.minimum(np.floor(u).astype(int), len(cl) - 2)
        f = (u - i0)[:, None]
        out.append(cl[i0] * (1 - f) + cl[i0 + 1] * f)
    return np.vstack(out).astype(np.float32) if out else np.zeros((0, 3), np.float32)


def _flow_marker(ratios: np.ndarray) -> dict:
    """Particle colour on the ramp, faded toward the background and smaller as the tract weakens."""
    from plotly.colors import sample_colorscale, unlabel_rgb
    r = np.repeat(np.clip(np.asarray(ratios, float), 0, 1), config.BRAIN3D_FLOW_PARTICLES)
    bg = np.array([int(BG[k:k + 2], 16) for k in (1, 3, 5)], float)
    cols = []
    for x, c in zip(r, sample_colorscale(RAMP, list(r))):
        rgb = np.array(unlabel_rgb(c), float)
        a = 0.55 + 0.45 * x                                  # brightness
        w = (1 - a) * bg + a * (0.2 * rgb + 0.8 * 255)        # bright core: ramp colour pushed toward white
        cols.append("rgb({:.0f},{:.0f},{:.0f})".format(*w))
    lo, hi = config.BRAIN3D_FLOW_SIZE
    return dict(size=lo + (hi - lo) * r, color=cols, line=dict(width=0))


def _flow_trace(t: pd.DataFrame, n_tf: int) -> go.Scatter3d:
    P = _flow_points(t, n_tf, _flow_start(t))
    return go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="markers", hoverinfo="skip", showlegend=False,
                        name="signals along tracts", marker=_flow_marker(t["ratio"].to_numpy()))


def _orbit_eye(cam: dict, k: int, n: int) -> dict:
    """The camera eye turned k/n of a full circle about the vertical axis through the camera's centre."""
    c = cam.get("center", dict(x=0, y=0, z=0))
    e = cam["eye"]
    a = 2 * np.pi * k / n
    dx, dy = e["x"] - c["x"], e["y"] - c["y"]
    return dict(x=c["x"] + dx * np.cos(a) - dy * np.sin(a), y=c["y"] + dx * np.sin(a) + dy * np.cos(a), z=e["z"])


def _anim(names, ms=None):
    return [list(names), dict(frame=dict(duration=ms or config.BRAIN3D_ORBIT_MS, redraw=True), mode="immediate",
                              transition=dict(duration=0), fromcurrent=False)]


# ---------- the main figure ----------
def figure(state: dict, *, activity: dict | None = None, stim: dict | None = None, color_nodes_by: str = "disease",
           edge_status=("working", "weakened", "lost"), hemisphere: str = "both", networks=None,
           min_weight: float = config.BRAIN3D_MIN_WEIGHT, top_n_edges: int | None = None,
           detail: str = config.BRAIN3D_DEFAULT_DETAIL, highlight_regions=(), only_highlight_pathways: bool = False,
           focus_camera: bool = False, show_hull: bool = True, surface_by: str = "plain",
           show_neurons: bool = True, animate_pulse: bool = True, height: int = 750,
           tracts="ad", highlight_tract: str | None = None, view: str = "three_quarter",
           memory: dict | None = None, stim_region: int | None = None, field=None, reactivation=None,
           extra_traces=(), color_mode: str = config.BRAIN3D_COLOR_MODE, orbit: bool = True) -> go.Figure:
    """3D scene. orbit: add 'Orbit' and 'Signals' buttons (camera turns 360 degrees; particles flow along the
    named tracts, fast and bright when working, slow and dim when weakened, nearly stopped when lost).
    top_n_edges: None = the detail level's count, 0 = all. color_nodes_by: disease (amyloid then tau colours) |
    damage | tau | amyloid | activity | lobe. surface_by: plain | damage | disease (amyloid, then tau glow).
    tracts: "ad" (Alzheimer's tracts), "all", "none", or tract names / ids from data/tracts.csv.
    highlight_tract: one tract name or id; everything else is dimmed and the camera zooms to it.
    view: three_quarter | lateral | medial | top | front | memory (medial and memory show the left half).
    memory: memory_state(...) rings the memory regions. stim_region: show one region's field spread (no result
    needed). stim: stim_effect(...) result (regions coloured by its effect, reactivated pathways, pulse).
    field: per-region field strength from a device model, drawn as a glow. reactivation: regions moved back
    toward healthy (see reactivated_regions); defaults to the stim result's. extra_traces: e.g. electrode pins.
    color_mode: "ramp" (continuous by now/healthy, shows the early 1-5% losses) or "bins" (three status colours).
    The cortex surface, tract paths, fibre curves and neuron clouds are drawing detail; the model has 80 regions."""
    nodes = state["nodes"]
    names = nodes["name"].to_numpy()
    xyz = nodes[["x", "y", "z"]].to_numpy(float)
    centre = xyz.mean(0)
    n_sub = config.BRAIN3D_DETAIL_SUBFIBRES[detail]
    n_tf = config.BRAIN3D_TRACT_FIBRES[detail]
    top_n = config.BRAIN3D_DETAIL_EDGES[detail] if top_n_edges is None else (top_n_edges or None)
    left_only = view in ("medial", "memory")
    if left_only:
        hemisphere = "left"
    hem = nodes["hemisphere"].to_numpy()
    vis = hem == "L" if left_only else np.ones(len(nodes), bool)
    hl = [int(r) for r in highlight_regions]
    if stim is not None and stim["region"] not in hl:
        hl.append(stim["region"])
    glow_region = stim["region"] if stim is not None else stim_region
    react_src = reactivation if reactivation is not None else stim
    react = set(reactivated_regions(react_src))
    react_edges = _reactivated_edges(react_src, state)
    traces = []

    mesh = brain_mesh() if show_hull else None
    if mesh is not None:
        traces.append(_surface_trace(mesh, nodes, surface_by, left_only))
        if field is not None:
            f = np.asarray(field, float)
            traces.append(_glow_trace(mesh, (f / max(f.max(), 1e-12))[mesh["nearest"]], left_only,
                                      "Device field on the cortex", config.BRAIN3D_DEVICE_GLOW_MIN))
        elif glow_region is not None:
            traces.append(_glow_trace(mesh, _region_glow(mesh, xyz, int(glow_region)), left_only))
    elif show_hull:
        traces.append(_hull_trace(xyz, centre))
    box = _box(mesh, xyz, centre)

    # which tracts to draw, and which to emphasise
    tsel = _select_tracts(state, tracts)
    focus_tracts, dim = None, 1.0
    carry = None
    if field is not None:
        carry = tracts_carrying(state, field=field)
    elif glow_region is not None:
        carry = tracts_carrying(state, int(glow_region))
    if highlight_tract:
        focus_tracts, dim = {highlight_tract}, config.BRAIN3D_DIM_OTHERS
        add = _select_tracts(state, [highlight_tract])
        tsel = pd.concat([tsel, add[~add["tract_id"].isin(tsel["tract_id"])]])
    elif carry is not None and len(carry):
        focus_tracts, dim = set(carry["tract_id"]), 0.35
        tsel = pd.concat([tsel, carry[~carry["tract_id"].isin(tsel["tract_id"])]])
    if hemisphere in ("left", "right"):              # the hemisphere filter applies to the named tracts too
        tsel = tsel[tsel["hemisphere"] != ("R" if hemisphere == "left" else "L")]
    react_tracts = {tid for tid, rr in zip(tsel["tract_id"], tsel["regions"])
                    if react and len(react & set(rr)) * 2 >= len(rr)}

    # background region-to-region fibres (dimmer when tracts are shown)
    bg = config.BRAIN3D_BACKGROUND_DIM if len(tsel) else config.BRAIN3D_BACKGROUND_SOLO
    if highlight_tract:
        bg = config.BRAIN3D_DIM_OTHERS
    elif hl:
        bg *= 0.5
    e = None
    if not (only_highlight_pathways and hl):
        e = filter_edges(state, edge_status, hemisphere, networks, min_weight, top_n)
        traces += _edge_traces(e, xyz, centre, names, n_sub, opacity_mult=bg, color_mode=color_mode,
                               showlegend=False)
    if hl:
        eh = state["edges"]
        eh = eh[(eh["i"].isin(hl) | eh["j"].isin(hl)) & eh["status"].isin(edge_status)
                & (eh["w_healthy"] >= min_weight)].sort_values("w_healthy", ascending=False)
        if left_only:
            eh = eh[(hem[eh["i"]] == "L") & (hem[eh["j"]] == "L")]
        traces += _edge_traces(eh.head(max(top_n or len(eh), 40 * len(hl))), xyz, centre, names, n_sub,
                               width_mult=2.0, opacity_mult=5.0, prefix="selected: ", showlegend=False,
                               color_mode=color_mode)
    if react or (react_edges is not None and len(react_edges)):
        er = state["edges"]
        er = er[er["i"].isin(react) & er["j"].isin(react)] if react_edges is None else react_edges
        er = er.sort_values("w_healthy", ascending=False)
        if left_only:
            er = er[(hem[er["i"]] == "L") & (hem[er["j"]] == "L")]
        n_react = len(er)
        traces += _edge_traces(er.head(config.BRAIN3D_REACTIVATED_MAX_EDGES), xyz, centre, names, n_sub,
                               width_mult=2.2, opacity_mult=6.0, color=STATUS_COLORS["reactivated"],
                               label=f"Reactivated pathways (strongest {min(n_react, config.BRAIN3D_REACTIVATED_MAX_EDGES)}"
                                     f" of {n_react})")
    traces += _tract_traces(tsel, n_tf, focus_tracts, dim, react_tracts, color_mode, centre)
    flow_idx = None
    if len(tsel):
        flow_idx = len(traces)
        traces.append(_flow_trace(tsel, n_tf))

    # neuron clouds: decoration around each region centre, coloured by the region's state
    if show_neurons:
        n_per = config.BRAIN3D_DETAIL_NEURONS[detail]
        cloud = xyz[:, None] + _neuron_offsets(n_per)
        st_ = region_states(state, stim["treated"] if stim is not None else activity)
        for s, col in NEURON_COLORS.items():
            m = (st_ == s) & vis
            if m.any():
                P = cloud[m].reshape(-1, 3)
                traces.append(go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="markers", hoverinfo="skip",
                                           marker=dict(size=1.8, color=col, opacity=0.55), showlegend=s != "healthy",
                                           name=NEURON_WORDS[s], legendgroup="neurons_" + s))

    # region markers
    marker = dict(opacity=1.0, line=dict(width=0))

    def cbar(label):
        return dict(title=dict(text=label, side="right"), thickness=14, len=0.55, x=1.0)
    if stim is not None:
        val = stim["change_pct"]
        m = max(np.abs(val).max(), 1e-6)
        marker.update(color=val[vis], colorscale="RdBu_r", cmin=-m, cmax=m,
                      colorbar=cbar("Amplitude change from stim (%)"))
    elif color_nodes_by == "lobe":
        marker["color"] = [LOBE_COLORS[lobe_of(n)] for n in names[vis]]
        traces += [_legend_dot(f"{lobe} lobe", col) for lobe, col in LOBE_COLORS.items()]
    elif color_nodes_by == "disease":
        marker["color"] = [c for c, v in zip(disease_colors(state), vis) if v]
        traces += [_legend_dot("Region: healthy", config.BRAIN3D_COLOR_HEALTHY),
                   _legend_dot("Region: amyloid", config.BRAIN3D_COLOR_AMYLOID),
                   _legend_dot("Region: tau (later)", config.BRAIN3D_COLOR_TAU)]
    else:
        label, scale, cmin, cmax, cmid = COLOR_METRICS[color_nodes_by]
        if color_nodes_by == "activity":
            if activity is None:
                raise ValueError("color_nodes_by='activity' needs activity=activity_state(...) or activity_at(...)")
            val = 100 * (activity["amplitude_ratio"] - 1)
            m = max(np.abs(val).max(), 1e-6)
            cmin, cmax = -m, m
        else:
            val = nodes[{"damage": "damage", "tau": "q_tau", "amyloid": "q_beta"}[color_nodes_by]].to_numpy()
        marker.update(color=val[vis], colorscale=scale, cmin=cmin, cmax=cmax, cmid=cmid, colorbar=cbar(label))
    if stim is not None:
        size = 6 + 20 * np.abs(stim["change_pct"]) / max(np.abs(stim["change_pct"]).max(), 1e-6)
    else:
        size = 5 + 13 * nodes["strength"].to_numpy() / nodes["strength"].max()     # hub strength
    marker["size"] = size[vis]

    mem_set = set(memory["regions"]) if memory else set()
    hover = []
    for k, r in nodes.iterrows():
        if not vis[k]:
            continue
        s = (f"<b>{r['name']}</b> ({lobe_of(r['name'])}, {r['network']})<br>damage {r['damage']:.2f} "
             f"(amyloid {r['q_beta']:.2f}, tau {r['q_tau']:.2f})")
        if activity is not None:
            s += f"<br>amplitude {100 * activity['amplitude_ratio'][k]:.0f}% of healthy ({activity['status'][k]})"
            if np.isfinite(activity["peak_freq"][k]):
                s += f", peak {activity['peak_freq'][k]:.1f} Hz"
        if k in mem_set:
            s += "<br>used by the memory (recall) model"
        if stim is not None:
            s += f"<br>stim effect {stim['change_pct'][k]:+.1f}%"
        if k in react:
            s += "<br><b>reactivated: activity moved back toward healthy</b>"
        hover.append(s)
    traces.append(_node_glow(xyz[vis], marker))
    traces.append(go.Scatter3d(x=xyz[vis, 0], y=xyz[vis, 1], z=xyz[vis, 2], mode="markers", name="regions",
                               hoverinfo="text", hovertext=hover, marker=marker, showlegend=False))

    def rings(idx, color, width, pad, name, text=False):
        idx = np.array([i for i in idx if vis[i]], int)
        if len(idx):
            traces.append(go.Scatter3d(
                x=xyz[idx, 0], y=xyz[idx, 1], z=xyz[idx, 2], mode="markers+text" if text else "markers",
                text=names[idx] if text else None, textposition="top center",
                textfont=dict(color="white", size=12), hoverinfo="skip", name=name,
                marker=dict(size=size[idx] + pad, color="rgba(0,0,0,0)", line=dict(color=color, width=width))))

    if networks:
        dimmed = np.flatnonzero(~nodes["network"].isin(networks).to_numpy())
        idx = np.array([i for i in dimmed if vis[i]], int)
        if len(idx):
            traces.append(go.Scatter3d(x=xyz[idx, 0], y=xyz[idx, 1], z=xyz[idx, 2], mode="markers", showlegend=False,
                                       marker=dict(size=size[idx] + 1, color="rgba(20,22,30,0.7)"), hoverinfo="skip"))
    if react:
        rings(sorted(react), STATUS_COLORS["reactivated"], 3, 6, "Region reactivated")
    if mem_set:
        rings(sorted(mem_set), MEMORY_COLOR, 3, 8, "Memory regions (recall model)")
    if hl:
        rings(hl, "white", 4, 10, "Selected regions", text=True)
    if glow_region is not None and stim is None and field is None:
        r = int(glow_region)
        traces.append(go.Scatter3d(x=[xyz[r, 0]], y=[xyz[r, 1]], z=[xyz[r, 2]], mode="markers", hoverinfo="text",
                                   hovertext=[f"stimulation target: {names[r]}"], name="Stimulation target",
                                   marker=dict(symbol="diamond", size=14, color="#ffff00",
                                               line=dict(color="black", width=2))))
    traces += _status_legend(e, len(tsel) > 0, bool(react_tracts), color_mode)
    if color_mode == "ramp":
        traces.append(_ramp_bar(centre))
    traces += list(extra_traces)

    frames, menus = [], []
    if stim is not None:
        r = stim["region"]
        traces.append(go.Scatter3d(
            x=[xyz[r, 0]], y=[xyz[r, 1]], z=[xyz[r, 2]], mode="markers", hoverinfo="text",
            hovertext=[f"stimulated: {names[r]}<br>{stim['plan_text']}"],
            marker=dict(symbol="diamond", size=16, color="#ffff00", line=dict(color="black", width=2)),
            name=f"Stimulated region ({'excite' if stim['sign'] > 0 else 'calm'})"))
        if animate_pulse:
            pw, pk = _pulse(state, stim, xyz, centre, edge_status)
            styles = (dict(size=6, color="#fffbe0", opacity=1.0), dict(size=4, color="#f5a623", opacity=0.6))
            n0 = len(traces)
            for P, mk, nm in zip((pw, pk), styles, ("Signal pulse (working pathway)",
                                                    "Signal pulse (weakened pathway, slower)")):
                traces.append(go.Scatter3d(x=P[:, 0, 0], y=P[:, 0, 1], z=P[:, 0, 2], mode="markers", marker=mk,
                                           hoverinfo="skip", name=nm))
            frames = [go.Frame(name=f"p{f}", traces=[n0, n0 + 1], data=[
                go.Scatter3d(x=P[:, f, 0], y=P[:, f, 1], z=P[:, f, 2]) for P in (pw, pk)])
                for f in range(config.BRAIN3D_PULSE_FRAMES)]
            menus = [dict(label="Play pulse", method="animate",
                          args=_anim([f"p{f}" for f in range(config.BRAIN3D_PULSE_FRAMES)], 70))]

    # camera
    mid, half = box.mean(0), (box[1] - box[0]).max() / 2 * 1.02
    cam = _view_camera(view)
    ht = _select_tracts(state, [highlight_tract]) if highlight_tract else None
    if ht is not None and left_only:
        ht = ht[ht["hemisphere"] != "R"]
    if ht is not None and len(ht):
        pts = np.vstack([_tract_geometry(tid, n_tf)[1] for tid in ht["tract_id"]])
        cam = _camera_on(mid, half, centre, pts.mean(0), eye_dir=list(cam["eye"].values()))
    elif view == "memory":
        mem_idx = [i for i in regions.indices_of(config.MEMORY_REGIONS) if vis[i]]
        cam = _camera_on(mid, half, centre, (xyz[mem_idx].mean(0) + centre) / 2, eye_dir=config.BRAIN3D_VIEWS["memory"],
                         zoom=config.BRAIN3D_MEMORY_ZOOM)
    elif focus_camera and hl:
        cam = _camera_on(mid, half, centre, xyz[hl].mean(0))
    if orbit:
        n = config.BRAIN3D_ORBIT_FRAMES
        speed = flow_speed(tsel["ratio"].to_numpy())[:, None] if flow_idx is not None else None
        start = _flow_start(tsel) if flow_idx is not None else None
        for kind in ("o", "s"):                     # o: orbit + signals; s: signals only, camera still
            for k in range(n):
                data, idx = [], []
                if flow_idx is not None:
                    P = _flow_points(tsel, n_tf, (start + speed * k) % 1.0)
                    data, idx = [go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2])], [flow_idx]
                lay = dict(scene=dict(camera=dict(cam, eye=_orbit_eye(cam, k, n)))) if kind == "o" else None
                frames.append(go.Frame(name=f"{kind}{k}", data=data, traces=idx, layout=lay))
        menus = [dict(label="Orbit", method="animate", args=_anim([f"o{k}" for k in range(n)] + ["o0"]))] \
            + ([dict(label="Signals", method="animate", args=_anim([f"s{k}" for k in range(n)]))]
               if flow_idx is not None else []) + menus
    if menus:
        menus = [dict(type="buttons", direction="right", x=0.01, y=0.02, xanchor="left", yanchor="bottom",
                      showactive=False, buttons=menus, bgcolor="#1b2433", font=dict(color="#e6e6e6"))]
    extra = f": {stim['plan_text']}" if stim is not None else ""
    return _layout(go.Figure(traces, frames=frames), box, cam, _title(state, extra), height, menus)


# ---------- disease decline animation ----------
_DECLINE: dict = {}


def decline_figure(patient: PatientParams, *, tracts="ad", detail: str = "low", height: int = 750,
                   color_mode: str = config.BRAIN3D_COLOR_MODE, orbit: bool = False) -> go.Figure:
    """Animated 0-30 years, one frame per disease snapshot (no brain simulation; cached per patient):
    the glass cortex warms from grey-blue as amyloid and tau build up; regions turn amber, then purple;
    neuron dots show the overactive phase (precomputed activity, demo patients only) and then damage;
    pathways and tracts fade continuously by now/healthy (the medial-temporal ones first)."""
    key = (patient.patient_id, repr(tracts), detail, height, color_mode, orbit)
    if key in _DECLINE:
        return _DECLINE[key]
    years = list(range(0, config.YEARS + 1, config.YEAR_STEP))
    states = [pathway_state(patient, y) for y in years]
    acts = [activity_at(patient, y) for y in years]
    s0 = states[0]
    nodes = s0["nodes"]
    xyz = nodes[["x", "y", "z"]].to_numpy(float)
    centre = xyz.mean(0)
    mesh = brain_mesh()
    traces = [_surface_trace(mesh, nodes, "disease")] if mesh is not None else [_hull_trace(xyz, centre)]
    surf_idx = 0
    e = filter_edges(s0, top_n_edges=config.BRAIN3D_DETAIL_EDGES[detail])
    P, _ = _fibres(e, xyz, centre, config.BRAIN3D_DETAIL_SUBFIBRES[detail], e["ratio"])
    w = e["w_healthy"].to_numpy()                 # same repeat count as _fibres
    reps = 1 + np.round((config.BRAIN3D_DETAIL_SUBFIBRES[detail] - 1) * np.sqrt(w / w.max())).astype(int)
    pos = e.index.to_numpy()                       # edge rows are in the same order every year (same connectome)

    def bg_line(s):
        if color_mode == "ramp":
            r = s["edges"]["ratio"].to_numpy()[pos]
            v = np.repeat(np.repeat(r, reps), config.BRAIN3D_CURVE_POINTS + 1).astype(np.float32)
            return dict(color=v, colorscale=RAMP_BG, cmin=0, cmax=1, width=1.2)
        st_ = s["edges"]["status"].to_numpy()[pos]
        return dict(color=STATUS_COLORS[pd.Series(st_).value_counts().idxmax()], width=1.2)

    bg_idx = len(traces)
    traces.append(go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="lines", hoverinfo="skip",
                               line=bg_line(s0), opacity=0.13, name="Background pathways", showlegend=False))
    n_tf = config.BRAIN3D_TRACT_FIBRES[detail]
    t0 = _select_tracts(s0, tracts)
    tract_idx = []
    for _, r in t0.iterrows():
        Pt, cl = _tract_geometry(r["tract_id"], n_tf)
        sty = _tract_style(r["status"], ratio=r["ratio"], color_mode=color_mode)
        tract_idx.append(len(traces))
        traces.append(go.Scatter3d(x=cl[:, 0], y=cl[:, 1], z=cl[:, 2], mode="lines", line=sty["halo"],
                                   opacity=sty["halo_op"], hoverinfo="skip", showlegend=False))
        traces.append(go.Scatter3d(x=Pt[:, 0], y=Pt[:, 1], z=Pt[:, 2], mode="lines", line=sty["core"],
                                   opacity=sty["core_op"], hoverinfo="skip", showlegend=False, connectgaps=False))
    flow_idx = None
    if len(t0):
        traces.append(_tract_labels(t0, n_tf, centre=centre))
        flow_idx = len(traces)
        traces.append(_flow_trace(t0, n_tf))
    n_per = config.BRAIN3D_DETAIL_NEURONS[detail]
    cloud = (xyz[:, None] + _neuron_offsets(n_per)).reshape(-1, 3)

    codes = {k: i for i, k in enumerate(NEURON_COLORS)}
    cols = list(NEURON_COLORS.values())
    nscale = [[j / len(cols) + d, c] for j, c in enumerate(cols) for d in (0, 1 / len(cols))]
    nscale[-1][0] = 1.0

    def neuron_colors(s, act):       # numeric codes + a stepped colourscale: much faster than colour strings
        return np.repeat([codes[v] for v in region_states(s, act)], n_per).astype(np.float32)

    def node_size(act):
        base = 5 + 13 * nodes["strength"].to_numpy() / nodes["strength"].max()
        return base if act is None else base * np.clip(act["amplitude_ratio"], 0.4, 2.0)

    neuron_idx = len(traces)
    traces.append(go.Scatter3d(x=cloud[:, 0], y=cloud[:, 1], z=cloud[:, 2], mode="markers", hoverinfo="skip",
                               marker=dict(size=1.8, color=neuron_colors(s0, acts[0]), opacity=0.55,
                                           colorscale=nscale, cmin=-0.5, cmax=len(cols) - 0.5),
                               showlegend=False))
    glow_k, glow_op = config.BRAIN3D_NODE_GLOW
    glow_idx = len(traces)
    traces.append(go.Scatter3d(x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="markers", hoverinfo="skip",
                               marker=dict(size=node_size(acts[0]) * glow_k, color=disease_colors(s0), opacity=glow_op,
                                           line=dict(width=0)), showlegend=False))
    node_idx = len(traces)
    traces.append(go.Scatter3d(x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="markers", hoverinfo="text",
                               hovertext=list(nodes["name"]),
                               marker=dict(size=node_size(acts[0]), color=disease_colors(s0), line=dict(width=0)),
                               showlegend=False))
    traces += [_legend_dot("Region: healthy", config.BRAIN3D_COLOR_HEALTHY),
               _legend_dot("Region: amyloid", config.BRAIN3D_COLOR_AMYLOID),
               _legend_dot("Region: tau (later)", config.BRAIN3D_COLOR_TAU)]
    if any(a is not None for a in acts):
        traces += [_legend_dot("Tissue: overactive (bigger = louder)", NEURON_COLORS["hyperactive"], size=5),
                   _legend_dot("Tissue: quiet", NEURON_COLORS["quiet"], size=5)]
    traces += [_legend_dot("Tissue: damaged", NEURON_COLORS["damaged"], size=5)]
    traces += _status_legend(None, len(t0) > 0, False, color_mode)
    if color_mode == "ramp":
        traces.append(_ramp_bar(centre, top=True))

    frames = []
    sub = config.BRAIN3D_DECLINE_SUBFRAMES
    cam0 = _view_camera("three_quarter")
    phase = _flow_start(t0) if flow_idx is not None else None
    for yi, (y, s, act) in enumerate(zip(years, states, acts)):
        ts = _select_tracts(s, tracts).set_index("tract_id").loc[t0["tract_id"]]
        data, idx = [], []
        if mesh is not None:
            data.append(go.Mesh3d(intensity=_disease_intensity(s["nodes"], mesh)))
            idx.append(surf_idx)
        data.append(go.Scatter3d(line=bg_line(s)))
        idx.append(bg_idx)
        for k, (_, r) in zip(tract_idx, ts.iterrows()):
            sty = _tract_style(r["status"], ratio=r["ratio"], color_mode=color_mode)
            data += [go.Scatter3d(line=sty["halo"], opacity=sty["halo_op"]),
                     go.Scatter3d(line=sty["core"], opacity=sty["core_op"])]
            idx += [k, k + 1]
        data += [go.Scatter3d(marker=dict(size=1.8, color=neuron_colors(s, act), opacity=0.55, colorscale=nscale,
                                          cmin=-0.5, cmax=len(cols) - 0.5)),
                 go.Scatter3d(marker=dict(size=node_size(act) * glow_k, color=disease_colors(s), opacity=glow_op)),
                 go.Scatter3d(marker=dict(size=node_size(act), color=disease_colors(s)))]
        idx += [neuron_idx, glow_idx, node_idx]
        nd = s["nodes"]
        stage = ("healthy" if nd["q_beta"].max() < 0.05 else
                 "amyloid building" if nd["q_tau"].max() < 0.1 else "tau spreading")
        worst = ts.sort_values("ratio").iloc[0] if len(ts) else None
        extra = f" ({stage}); weakest tract: {worst['label']} {worst['pct']:.0f}%" if worst is not None else f" ({stage})"
        for j in range(sub):                # sub-frames: signals keep flowing (and the camera turns) between snapshots
            g = yi * sub + j
            d, ix = (list(data), list(idx)) if j == 0 else ([], [])
            if flow_idx is not None:
                r = ts["ratio"].to_numpy()
                P = _flow_points(t0, n_tf, phase)
                d.append(go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2], marker=_flow_marker(r)))
                ix.append(flow_idx)
                phase = (phase + flow_speed(r)[:, None]) % 1.0
            lay = dict(title=dict(text=_title(s, extra))) if j == 0 else {}
            if orbit:
                lay["scene"] = dict(camera=dict(cam0, eye=_orbit_eye(cam0, g, len(years) * sub)))
            frames.append(go.Frame(name=str(y) if j == 0 else f"{y}.{j}", data=d, traces=ix, layout=lay or None))
    anim = dict(frame=dict(duration=900 // sub, redraw=True), transition=dict(duration=0), fromcurrent=True)
    menus = [dict(type="buttons", x=0.01, y=0.02, xanchor="left", yanchor="bottom", showactive=False,
                  buttons=[dict(label="Play decline", method="animate", args=[None, anim]),
                           dict(label="Pause", method="animate",
                                args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])]
    sliders = [dict(active=0, x=0.18, len=0.78, y=0.02, currentvalue=dict(prefix="Year "),
                    steps=[dict(label=str(y), method="animate",
                                args=[[str(y)], dict(mode="immediate", frame=dict(duration=0, redraw=True))])
                           for y in years])]
    fig = go.Figure(traces, frames=frames)
    _layout(fig, _box(mesh, xyz, centre), cam0, frames[0].layout.title.text, height, menus, sliders)
    _DECLINE[key] = fig
    return fig


# ---------- side by side with healthy; one region's numbers ----------
# Keeps the two scenes' cameras together in a saved HTML file (write_html(post_script=COMPARE_LINK_JS)).
COMPARE_LINK_JS = """
var gd = document.getElementById('{plot_id}'); var busy = false;
gd.on('plotly_relayout', function (e) {
  if (busy) return;
  var k = Object.keys(e).find(function (x) { return x.indexOf('camera') >= 0; });
  if (!k) return;
  var src = k.indexOf('scene2') === 0 ? 'scene2' : 'scene', dst = src === 'scene' ? 'scene2' : 'scene';
  var u = {}; u[dst + '.camera'] = gd.layout[src].camera; busy = true;
  Plotly.relayout(gd, u).then(function () { busy = false; });
});
"""


def compare_figure(patient: PatientParams, year: float, *, height: int = 620, **kw) -> go.Figure:
    """Two scenes side by side: the same patient at year 0 (before the disease) and at `year`, same view and
    settings (kw go to figure(); no animation). Plotly can't link 3D cameras, so both start on the same preset;
    in a saved HTML file add COMPARE_LINK_JS to turn them together."""
    from plotly.subplots import make_subplots
    kw = dict(kw, orbit=False, height=height)
    kw.pop("stim", None)
    a, b = figure(pathway_state(patient, 0), **kw), figure(pathway_state(patient, year), **kw)
    fig = make_subplots(rows=1, cols=2, specs=[[{"type": "scene"}, {"type": "scene"}]], horizontal_spacing=0.0,
                        subplot_titles=("Year 0: before the disease", f"Year {year:.0f}: this patient now"))
    for tr in a.data:
        tr.showlegend = False
        if getattr(tr, "marker", None) is not None and getattr(tr.marker, "showscale", None):
            tr.marker.showscale = False
        fig.add_trace(tr, row=1, col=1)
    for tr in b.data:
        fig.add_trace(tr, row=1, col=2)
    fig.update_layout(b.layout)
    fig.update_layout(scene=a.layout.scene, scene2=dict(b.layout.scene.to_plotly_json(), domain=dict(x=[0.5, 1])),
                      title=dict(text=""), margin=dict(t=30), updatemenus=[],
                      uirevision="brain3d_compare")
    fig.layout.scene.domain = dict(x=[0, 0.5])
    for sc in (fig.layout.scene, fig.layout.scene2):  # each scene is half as wide: move the eye out so nothing is cropped
        cam = sc.camera.to_plotly_json()
        c = cam.get("center", dict(x=0, y=0, z=0))
        cam["eye"] = {k: float(c[k] + config.BRAIN3D_COMPARE_ZOOM_OUT * (v - c[k])) for k, v in cam["eye"].items()}
        sc.camera = cam
    fig.update_layout(legend=dict(orientation="h", x=0, xanchor="left", y=0, yanchor="top",   # one strip under both
                                  bgcolor="rgba(0,0,0,0)"), margin=dict(t=30, b=70))       # brains, clear of the bar
    for ann in fig.layout.annotations:
        ann.font = dict(size=13, color="#e6e6e6")
    return fig


_REACH: dict = {}


def scalp_reach(region: int):
    """Best scalp montage for exciting this one region at full model strength (electrodes.plan_to_montage,
    cached). None if the device model is missing."""
    el = electrodes_module()
    if el is None or not hasattr(el, "plan_to_montage"):
        return None
    if region not in _REACH:
        plan = Plan(targets=[Target(region=int(region), sign=1, amplitude=config.A_MAX_STIM)], label="single")
        _REACH[region] = el.plan_to_montage(plan)
    return _REACH[region]


def region_card(patient: PatientParams, year: float, region: int, reach: bool = True) -> dict:
    """One region's numbers at this stage: amyloid, tau, activity vs healthy (precomputed demo runs only),
    its pathways' strength as % of healthy, whether the memory model reads it, and how well scalp
    electrodes can reach it."""
    state = pathway_state(patient, year)
    r = state["nodes"].iloc[region]
    e = state["edges"]
    mine = e[(e["i"] == region) | (e["j"] == region)]
    act = activity_at(patient, year)
    out = {"name": r["name"], "amyloid": float(r["q_beta"]), "tau": float(r["q_tau"]),
           "activity_pct": None if act is None else float(100 * act["amplitude_ratio"][region]),
           "pathways_pct": float(100 * mine["ratio"].mean()) if len(mine) else float("nan"),
           "pathways": {k: int((mine["status"] == k).sum()) for k in STATUS_WORDS},
           "memory": region in set(regions.indices_of(config.MEMORY_REGIONS)),
           "scalp_focusable": region in set(regions.allowed_regions("tdcs_tms")), "reach": None}
    if reach:
        out["reach"] = scalp_reach(region)
    return out


def _region_panel(st, patient, year, region):
    c = region_card(patient, year, region, reach=False)
    st.markdown(f"**{c['name']}** ({lobe_of(c['name'])}, {network_of(c['name'])})")
    st.metric("Amyloid", f"{c['amyloid']:.2f}")
    st.metric("Tau", f"{c['tau']:.2f}")
    st.metric("Activity vs healthy", "not run" if c["activity_pct"] is None else f"{c['activity_pct']:.0f}%")
    st.metric("Its pathways", f"{c['pathways_pct']:.0f}% of healthy")
    st.caption(f"{c['pathways']['working']} working, {c['pathways']['weakened']} weakened, "
               f"{c['pathways']['lost']} lost. " + ("Read by the memory model. " if c["memory"] else ""))
    if not c["scalp_focusable"]:
        st.caption("Scalp devices can't focus here (deep region in our model); a deep lead could.")
    elif st.checkbox("Can scalp electrodes reach it?", False, key=f"b3d_reach_{region}"):
        with st.spinner("Searching montages (one-off)..."):
            r = scalp_reach(region)
        if r is None:
            st.caption("Device model not available.")
        else:
            st.caption(f"Best montage: {r['text']}; reaches {100 * r['fraction']:.0f}% of the intended strength. "
                       "Illustrative mapping of the simulated field to a device setting, not a dose.")


# ---------- device model (rewire/electrodes.py, built separately; optional) ----------
def electrodes_module():
    """rewire.electrodes if it exists and has the expected functions, else None."""
    try:
        from . import electrodes
    except ImportError:
        return None
    need = ("pin_traces", "field_values", "montage_to_plan")
    return electrodes if all(hasattr(electrodes, f) for f in need) else None


# ---------- Streamlit ----------
COLOR_CHOICES = {"disease": "Disease stage (amyloid, then tau)", "amyloid": "Amyloid", "tau": "Tau",
                 "damage": "Combined damage", "activity": "Brain activity vs healthy", "lobe": "Lobe"}
VIEW_CHOICES = {"three_quarter": "3/4 view", "lateral": "Side (lateral)", "medial": "Inside (medial)",
                "top": "Top", "front": "Front", "memory": "Memory circuit"}


def streamlit_tab(st, patient_id: int | None = None, year: float | None = None) -> None:
    """Whole explorer UI. In app.py:  with tab: brain3d.streamlit_tab(st)  or  streamlit_tab(st, 46, 24).
    patient_id / year only set the widgets' initial values (None: first demo patient, year 21)."""
    names = regions.names()
    st.subheader("3D brain: pathways, tracts and what stimulation reaches")
    st.caption("A computer model, not this person's scan. The simulation has 80 cortical regions and the "
               "connections between them. The named tracts are anatomical drawings whose colour comes from the "
               "simulated connections they stand for; they are not tractography of this patient. The cortex, "
               "fibre curves and neuron dots are drawing detail, not extra simulated neurons. Strengths are "
               "model units, not milliamps. Nothing here is medical advice.")
    ids = demo_patient_ids()
    c1, c2, c3 = st.columns([1, 2, 1])
    options = [TEMPLATE_ID] + ids
    if patient_id is not None and patient_id not in options:
        options.append(int(patient_id))                 # any cohort patient works; demo ones have saved results
    start = options.index(patient_id) if patient_id in options else (1 if ids else 0)
    pid = c1.selectbox("Patient", options, index=start, key="b3d_patient",
                       format_func=lambda i: "template" if i == TEMPLATE_ID else f"p{i}")
    y0 = 21 if year is None else int(np.clip(round(year / config.YEAR_STEP) * config.YEAR_STEP, 0, config.YEARS))
    year = c2.slider("Years since disease onset", 0, config.YEARS, y0, config.YEAR_STEP, key="b3d_year")
    view = c3.selectbox("View", list(VIEW_CHOICES), key="b3d_view", format_func=VIEW_CHOICES.get)
    patient = get_patient(pid)
    with st.spinner("Spreading the disease (once per patient)..."):
        for y in range(0, config.YEARS + 1, config.YEAR_STEP):      # every snapshot, so the slider is instant
            pathway_state(patient, y)
        state = pathway_state(patient, year)
        mem = memory_state(patient, year)

    all_tracts, ad_tracts = tract_names(), tract_names(ad_only=True)
    if "b3d_tracts" not in st.session_state:
        st.session_state["b3d_tracts"] = ad_tracts
    d1, d2, d3 = st.columns([1, 2, 1])
    color_by = d1.selectbox("Colour regions by", list(COLOR_CHOICES), key="b3d_color", format_func=COLOR_CHOICES.get)
    chosen = d2.multiselect("Major tracts", all_tracts, key="b3d_tracts", format_func=tract_label)
    b1, b2, b3 = d2.columns(3)
    b1.button("Alzheimer's tracts", key="b3d_t_ad", on_click=lambda: st.session_state.update(b3d_tracts=ad_tracts))
    b2.button("All tracts", key="b3d_t_all", on_click=lambda: st.session_state.update(b3d_tracts=all_tracts))
    b3.button("No tracts", key="b3d_t_none", on_click=lambda: st.session_state.update(b3d_tracts=[]))
    one = d3.selectbox("Highlight one tract", [None] + all_tracts, key="b3d_one",
                       format_func=lambda t: "none" if t is None else tract_label(t))
    top = st.container()            # the plot goes here, right under the main controls (filled further down)

    cnt = state["counts"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Pathways working", cnt["working"])
    m2.metric("Weakened", cnt["weakened"])
    m3.metric("Lost", cnt["lost"])
    m4.metric("Recall (model)", f"{100 * mem['recall']:.0f}%",
              f"{100 * (mem['recall'] - mem['recall_healthy']):+.0f} pts vs healthy")

    with st.expander("Background pathways and looks", expanded=False):
        f1, f2 = st.columns(2)
        status = [s for s in ("working", "weakened", "lost") if f1.checkbox(f"Show {s}", True, key=f"b3d_s_{s}")]
        hemi = f1.radio("Hemisphere", ["both", "left", "right", "between"], horizontal=True, key="b3d_hemi")
        detail = f1.select_slider("Detail", list(config.BRAIN3D_DETAIL_EDGES), config.BRAIN3D_DEFAULT_DETAIL,
                                  key="b3d_detail")
        surf = f1.radio("Cortex surface", ["disease", "plain", "damage"], horizontal=True, key="b3d_surf",
                        format_func={"disease": "glows amyloid, then tau", "plain": "clear glass",
                                     "damage": "damage heat map"}.get)
        cmode = f1.radio("Pathway colours", ["ramp", "bins"], horizontal=True, key="b3d_cmode",
                         format_func={"ramp": "smooth (by % of healthy)", "bins": "three bins"}.get)
        neurons = f1.checkbox("Neuron dots around regions", True, key="b3d_neurons")
        nets = f2.multiselect("Only these networks (both ends inside)", list(NETWORKS), key="b3d_nets")
        top_n = f2.slider("Background pathways shown", 50, 3200, config.BRAIN3D_DETAIL_EDGES[detail], 50,
                          key=f"b3d_topn_{detail}")          # new key per level -> resets to that level's count
        min_w = f2.slider("Minimum healthy weight", 0.0, 0.5, float(config.BRAIN3D_MIN_WEIGHT), 0.01, key="b3d_minw")
        show_mem = f2.checkbox("Ring the memory regions", True, key="b3d_mem")

    h1, h2, h3 = st.columns([3, 1, 1])
    hl = h1.multiselect("Highlight regions", list(range(len(names))), key="b3d_hl", format_func=lambda i: names[i])
    only = h2.checkbox("Only theirs", False, key="b3d_only", help="Show only the highlighted regions' pathways")
    focus = h3.checkbox("Focus camera", False, key="b3d_focus")

    stim, stim_region, field, reactivation, extra, device_note = None, None, None, None, [], None
    with st.expander("Experiment: stimulate one region", expanded=False):
        st.caption("Choosing a region shows its field spread on the cortex and the tracts it reaches (no "
                   "simulation). 'Stimulate' runs one simulation (a few seconds) with and without stimulation on "
                   "the same noise. Strength is in model units (0-1).")
        deep = st.checkbox("Deep (DBS) mode: allow regions scalp devices can't focus on", False, key="b3d_deep")
        allowed = regions.allowed_regions("dbs" if deep else "tdcs_tms")
        e1, e2, e3, e4 = st.columns([3, 1, 1, 1])
        region = e1.selectbox("Region", allowed, key="b3d_stim_region", format_func=lambda i: names[i])
        sign = e2.radio("Action", [1, -1], key="b3d_sign", format_func=lambda s: "excite" if s > 0 else "calm")
        amp = e3.slider("Strength", 0.0, 1.0, 0.5, 0.05, key="b3d_amp")
        wave = e4.selectbox("Waveform", list(config.WAVEFORMS), key="b3d_wave")
        if st.checkbox("Show this region's field on the brain", False, key="b3d_preview"):   # off: the expander body runs even when closed
            stim_region = region
        pre = precomputed_stage(patient, year)
        if pre is not None:
            st.write("Already computed for this patient and stage (from the optimizer run, not re-run here):")
            tbl = pre["methods"].rename(columns={"percent_restored": "% restored"}).round(3)
            st.dataframe(tbl, hide_index=True, width="stretch")
            sc = pre["scan"]
            if len(sc) and (sc["region"] == region).any():
                r0 = sc[sc["region"] == region].iloc[0]
                st.caption(f"Saved single-region scan for {names[region]}: D {r0['D']:.2f}, "
                           f"{r0['percent_restored']:.0f}% restored, recall {r0['recall']:.2f}.")
        if st.button("Stimulate", key="b3d_go"):
            with st.spinner("Simulating..."):
                st.session_state["b3d_stim"] = (pid, year, stim_effect(patient, year, region, sign, amp, wave))
        saved = st.session_state.get("b3d_stim")
        if saved is not None and saved[:2] == (pid, year):     # a result from another patient/year is stale
            stim = saved[2]
            if st.button("Clear experiment", key="b3d_clear"):
                del st.session_state["b3d_stim"]
                stim = None

    el = electrodes_module()
    with st.expander("Device: scalp electrodes or a deep (DBS) lead", expanded=False):
        st.caption("Research model, not medical advice. mA and V/m here are an illustrative mapping of the simulated "
                   "field to a device setting, not a dose; inside the model, strengths are model units.")
        if el is None:
            st.info("The electrode / device model (rewire/electrodes.py) is not available in this build.")
        else:
            try:
                device_note, field, extra, reactivation = _device_panel(st, el, patient, year, pid)
            except (AttributeError, TypeError, KeyError, ValueError) as err:
                st.warning(f"Device model error: {err}")
                field, extra, reactivation = None, [], None

    activity = stim["treated"] if stim is not None else activity_at(patient, year)   # precomputed: instant
    if activity is None and color_by == "activity":
        with st.spinner("Simulating brain activity (one run)..."):
            activity = activity_state(patient, year)

    common = dict(edge_status=tuple(status), hemisphere=hemi, networks=nets or None, min_weight=min_w,
                  top_n_edges=top_n, detail=detail, surface_by=surf, show_neurons=neurons, tracts=chosen or "none",
                  highlight_tract=one, view=view, color_mode=cmode)
    compare = top.toggle("Compare with healthy (the same patient at year 0, side by side)", False, key="b3d_compare")
    plot_col, card_col = top.columns([4, 1]) if hl else (top.container(), None)
    with plot_col:
        if compare:
            cnodes = color_by if color_by in ("disease", "lobe", "damage", "tau", "amyloid") else "disease"
            st.plotly_chart(compare_figure(patient, year, color_nodes_by=cnodes, highlight_regions=hl,
                                           memory=mem if show_mem else None, **common), width="stretch")
            st.caption("Left: the same model brain before the disease. Right: now. Both start on the same view; "
                       "turn each one by dragging.")
        else:
            fig = figure(state, activity=activity, stim=stim, color_nodes_by=color_by if stim is None else "disease",
                         highlight_regions=hl, only_highlight_pathways=only, focus_camera=focus,
                         memory=mem if show_mem else None, stim_region=stim_region, field=field,
                         reactivation=reactivation, extra_traces=extra, **common)
            st.plotly_chart(fig, width="stretch")
    if card_col is not None:
        with card_col:
            pick = hl[0] if len(hl) == 1 else st.selectbox("Region numbers", hl, key="b3d_card",
                                                            format_func=lambda i: names[i])
            _region_panel(st, patient, year, pick)
    top.caption(f"Colour = strength as % of healthy, the same scale on tracts, background pathways and the cortex "
               f"tint: :blue-background[cyan 100%] → :green-background[green 96%] → :orange-background[yellow-orange "
               f"88-70%] → :red-background[red 0%] (lost tracts are dashed). The named tracts are bright with a glow; "
               f"the thin faint lines underneath are the other simulated connections. The glass cortex is grey-blue "
               f"when healthy and warms as amyloid and tau build up. Bright green: reactivated (the stimulation "
               f"moved its regions' activity back toward healthy). Pink rings: the regions the memory model reads ({', '.join(config.MEMORY_REGIONS)}); "
               f"model recall here is {100 * mem['recall']:.0f}% vs {100 * mem['recall_healthy']:.0f}% healthy. "
               f"Hover a diamond on a tract for what it does and its Alzheimer's note. 'Orbit' turns the camera "
               f"once around the brain; 'Signals' shows particles flowing along the named tracts: fast and bright "
               f"when a tract works, slow and dim when weakened, nearly stopped when lost (a drawing of the "
               f"simulated strength, not measured traffic).")
    if device_note:
        st.caption(device_note)

    if stim is not None:
        a, b, c = st.columns(3)
        a.metric("Distance to healthy (D)", f"{stim['D_after']:.2f}", f"{stim['D_after'] - stim['D_before']:+.2f}",
                 delta_color="inverse")
        b.metric("% restored", f"{stim['percent_restored']:.0f}%")
        c.metric("Memory recall", f"{stim['recall_after']:.2f}", f"{stim['recall_after'] - stim['recall_before']:+.2f}")
        carry = tracts_carrying(state, stim["region"])
        if len(carry):
            st.write("Tracts this stimulation reaches: " + ", ".join(
                f"{r['label']} ({r['hemisphere']})" for _, r in carry.iterrows()))
        order = np.argsort(-np.abs(stim["change_pct"]))[:10]
        st.write("Regions the stimulation moved most")
        st.dataframe(pd.DataFrame({"region": [names[i] for i in order],
                                   "network": [network_of(names[i]) for i in order],
                                   "amplitude change %": np.round(stim["change_pct"][order], 1),
                                   "reactivated": [i in set(stim["reactivated_regions"]) for i in order]}),
                     hide_index=True, width="stretch")
    elif stim_region is not None:
        carry = tracts_carrying(state, stim_region)
        if len(carry):
            st.caption(f"A stimulation at {names[stim_region]} would reach: " + ", ".join(
                f"{r['label']} ({r['hemisphere']})" for _, r in carry.iterrows()) + ".")

    tt = tract_state(state)
    tt = tt[tt["tract"].isin(chosen)] if chosen else tt.iloc[0:0]
    if len(tt):
        st.write("Major tracts at this stage")
        st.dataframe(pd.DataFrame({"tract": tt["label"], "side": tt["hemisphere"],
                                   "% of healthy": tt["pct"].round(0), "status": tt["status"],
                                   "Alzheimer's note": tt["ad_note"], "source": tt["source"]}),
                     hide_index=True, width="stretch")
    if hl:
        st.write("Pathways of the highlighted regions")
        st.dataframe(pathway_table(state, hl, tuple(status)).round(3), hide_index=True, width="stretch")

    with st.expander("Play the decline: years 0 to 30", expanded=False):
        st.caption("Amyloid comes first (regions turn amber and the glass cortex warms), then, for demo patients, "
                   "the overactive phase (red tissue dots, bigger regions), then tau spreads from the medial temporal "
                   "lobe (purple regions) and the tracts fade from cyan through yellow to red, the parahippocampal "
                   "cingulum and inferior longitudinal tracts first. Built from the saved disease snapshots (no simulation); press Play.")
        k1, k2 = st.columns(2)
        show = k1.checkbox("Show the animation", False, key="b3d_decline")
        turn = k2.checkbox("Orbit the camera while it plays", True, key="b3d_decline_orbit")
        if show:
            st.plotly_chart(decline_figure(patient, tracts=chosen or "ad", color_mode=cmode, orbit=turn),
                            width="stretch")


def _device_panel(st, el, patient, year, pid):
    """Device mode on top of rewire/electrodes.py (built separately). Returns (note, field, pin traces, result)."""
    presets = dict(getattr(el, "PRESETS", {}) or {})
    sites = el.electrode_table()["name"].tolist() if hasattr(el, "electrode_table") else []
    modes = (["preset"] if presets else []) + (["custom"] if sites else [])
    if not modes:
        st.info("The device model has no presets or 10-20 sites yet.")
        return None, None, [], None
    # Streamlit runs a collapsed expander's body too, so without this the default preset's field and pins were
    # drawn on every view (the amber slab over the frontal lobe). Off until the user asks for it.
    if not st.toggle("Show a device on the brain", False, key="b3d_dev_show"):
        return None, None, [], None
    choice = st.radio("Montage", modes, horizontal=True, key="b3d_dev_mode",
                      format_func=lambda m: "preset from studies" if m == "preset" else "place anode and cathode")
    if choice == "preset":
        name = st.selectbox("Preset", list(presets), key="b3d_dev_preset", format_func=lambda k: k.replace("_", " "))
        pr = presets[name]
        montage, waveform, mode = tuple(map(tuple, pr["montage"])), pr.get("waveform", "steady"), pr.get("mode", "tdcs")
        if pr.get("note"):
            st.caption(pr["note"])
    else:
        g1, g2, g3, g4 = st.columns(4)
        anode = g1.selectbox("Anode (+)", sites, index=sites.index("F3") if "F3" in sites else 0, key="b3d_dev_anode")
        rest = [x for x in sites if x != anode]
        cathode = g2.selectbox("Cathode (-)", rest, index=rest.index("Fp2") if "Fp2" in rest else 0,
                               key="b3d_dev_cathode")
        cap = float(getattr(config, "DEVICE_MAX_MA", config.BRAIN3D_DEVICE_MAX_MA))
        ma = g3.slider("Current, mA (illustrative, not a dose)", 0.1, cap, min(2.0, cap), 0.1, key="b3d_dev_ma",
                       help="Illustrative mapping of the simulated field to a device setting, not a dose.")
        waveform = g4.selectbox("Waveform", list(config.WAVEFORMS), key="b3d_dev_wave",
                                format_func={"steady": "steady (tDCS)", "10hz": "10 Hz (tACS)",
                                             "40hz": "40 Hz (tACS)"}.get)
        montage, mode = ((anode, ma), (cathode, -ma)), "tdcs"
    if hasattr(el, "validate"):
        el.validate(montage, mode)                       # plain ValueError if a real device couldn't do it
    field = np.asarray(el.field_values(montage, mode), float)
    pins = list(el.pin_traces(montage, mode))
    plan = el.montage_to_plan(montage, waveform, mode)
    st.caption("In the model this becomes: " + plan.to_text(regions.names()))
    result = None
    key = (pid, year, montage, waveform, mode)
    if hasattr(el, "reactivation") and st.button("Stimulate with this device (one simulation)", key="b3d_dev_go"):
        with st.spinner("Simulating..."):
            st.session_state["b3d_dev_result"] = (key, el.reactivation(_context(patient, year), montage, waveform, mode))
    saved = st.session_state.get("b3d_dev_result")
    note = ("Pins on the scalp (red anode, blue cathode) or the DBS lead. The glow on the cortex is the device "
            "model's estimated field. mA and V/m are an illustrative mapping of the simulated field to a device "
            "setting, not a dose. Research model, not medical advice.")
    if saved is not None and saved[0] == key:
        result = saved[1]
        a, b, c, d, e = st.columns(5)
        a.metric("Distance to healthy (D)", f"{result['D_after']:.2f}", f"{result['D_after'] - result['D_before']:+.2f}",
                 delta_color="inverse")
        b.metric("% restored", f"{result['percent_restored']:.0f}%")
        c.metric("Memory recall", f"{result['recall_after']:.2f}",
                 f"{result['recall_after'] - result['recall_before']:+.2f}")
        d.metric("Regions reactivated", len(reactivated_regions(result)), help="Region activity moved back toward "
                 "healthy: the steadier measure.")
        e.metric("Pathways reactivated", f"{result.get('n_reactivated', 0)}",
                 f"{result.get('n_worsened', 0)} worsened", delta_color="off",
                 help="Pathway FC from one 10 s run is noisy: compare reactivated with worsened.")
        note += (f" Bright green: {len(reactivated_regions(result))} regions (steadier, by activity) and "
                 f"{result.get('n_reactivated', 0)} pathways moved back toward healthy, while "
                 f"{result.get('n_worsened', 0)} pathways moved away. Pathway counts use a noisy measure (one 10 s "
                 "run): read them as indicative.")
    return note, field, pins, result
