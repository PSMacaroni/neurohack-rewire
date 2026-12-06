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

STATUS_COLORS = {"working": "#2ecc71", "weakened": "#f5a623", "lost": "#e74c3c"}
NEURON_COLORS = {"healthy": "#8fd3ff", "hyperactive": "#ff5a36", "quiet": "#7b6cff", "damaged": "#8c7b6b"}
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
             "counts": {s: int((status == s).sum()) for s in STATUS_COLORS}}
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
    out = {"region": int(region), "sign": int(sign), "amplitude": float(amplitude), "waveform": waveform,
           "plan_text": plan.to_text(regions.names()),
           "amp_change": change,                     # treated / untreated amplitude per region
           "change_pct": 100 * (change - 1),
           "D_before": float(ctx.D_untreated), "D_after": float(res.D),
           "percent_restored": float(res.percent_restored),
           "recall_before": float(ctx.recall_untreated), "recall_after": float(res.recall),
           "recall_healthy": float(ctx.recall_healthy),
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
    V = (V - (V.max(0) + V.min(0)) / 2) * np.array(config.BRAIN3D_MESH_FIT) + (xyz.max(0) + xyz.min(0)) / 2
    _, nearest = cKDTree(xyz).query(V)
    np.savez_compressed(path, vertices=V.astype(np.float32), faces=np.vstack(fs_).astype(np.int32),
                        nearest=nearest.astype(np.int16), sulc=np.concatenate(sulc).astype(np.float32))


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


def _fibres(e: pd.DataFrame, xyz, centre, n_sub: int) -> np.ndarray:
    """Curved fibres (bowing toward the brain centre), strongest pathways split into up to n_sub jittered
    sub-fibres. Returns points (m, 3) with NaN rows between fibres, for one Scatter3d trace."""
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
    return P.reshape(-1, 3).astype(np.float32)     # float32 halves the figure payload


def _edge_traces(e: pd.DataFrame, xyz, centre, names, n_sub, width_mult=1.0, opacity_mult=1.0, prefix=""):
    """One line trace per (status, weight third) plus one hover-marker trace at the fibre midpoints."""
    traces = []
    if e.empty:
        return traces
    q = np.quantile(e["w_healthy"], [1 / 3, 2 / 3]) if len(e) > 2 else [np.inf, np.inf]
    bins = np.digitize(e["w_healthy"], q)
    for s, col in STATUS_COLORS.items():
        first = True
        for b, (wd, op) in enumerate(zip(config.BRAIN3D_EDGE_WIDTHS, config.BRAIN3D_EDGE_OPACITY)):
            sub = e[(e["status"] == s).to_numpy() & (bins == b)]
            if sub.empty:
                continue
            P = _fibres(sub, xyz, centre, n_sub)
            traces.append(go.Scatter3d(
                x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="lines", line=dict(color=col, width=wd * width_mult),
                opacity=min(1.0, op * opacity_mult), hoverinfo="skip", connectgaps=False,
                name=f"{prefix}{s} ({(e['status'] == s).sum()})", legendgroup=prefix + s, showlegend=first))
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
    """healthy / hyperactive / quiet / damaged per region (damage wins; activity only if simulated)."""
    out = np.full(len(state["nodes"]), "healthy", dtype=object)
    if activity is not None:
        out[activity["status"] == "hyperactive"] = "hyperactive"
        out[activity["status"] == "quiet"] = "quiet"
    out[state["nodes"]["damage"].to_numpy() >= config.BRAIN3D_DAMAGED] = "damaged"
    return out


def _surface_trace(mesh, nodes, surface_by):
    V, F = mesh["vertices"], mesh["faces"]
    if surface_by == "damage":
        inten, scale, lo, hi = nodes["damage"].to_numpy()[mesh["nearest"]], "YlOrRd", 0.0, 1.0
    else:
        inten, scale, lo, hi = -mesh["sulc"], [[0, "#5a6070"], [1, "#e8ecf4"]], None, None
    return go.Mesh3d(x=V[:, 0], y=V[:, 1], z=V[:, 2], i=F[:, 0], j=F[:, 1], k=F[:, 2], intensity=inten,
                     colorscale=scale, cmin=lo, cmax=hi, showscale=False, opacity=config.BRAIN3D_SURFACE_OPACITY,
                     hoverinfo="skip", name="cortex", flatshading=False,
                     lighting=dict(ambient=0.55, diffuse=0.6, specular=0.25, roughness=0.6, fresnel=0.4),
                     lightposition=dict(x=-1000, y=1000, z=2000))


def _camera_on(box_mid, box_half, xyz_mean, focus) -> dict:
    """Camera looking at `focus` from outside the brain on its side. The scene cube spans about [-0.5, 0.5]
    per axis (aspectmode cube, equal ranges), so data -> scene by (p - mid) / (2 * half)."""
    c = (focus - box_mid) / (2 * box_half)
    d = focus - xyz_mean
    d = d / (np.linalg.norm(d) + 1e-9)
    eye = c + d * config.BRAIN3D_FOCUS_ZOOM
    return dict(center=dict(x=c[0], y=c[1], z=c[2]), eye=dict(x=eye[0], y=eye[1], z=eye[2]))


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


def figure(state: dict, *, activity: dict | None = None, stim: dict | None = None, color_nodes_by: str = "damage",
           edge_status=("working", "weakened", "lost"), hemisphere: str = "both", networks=None,
           min_weight: float = config.BRAIN3D_MIN_WEIGHT, top_n_edges: int | None = None,
           detail: str = config.BRAIN3D_DEFAULT_DETAIL, highlight_regions=(), only_highlight_pathways: bool = False,
           focus_camera: bool = False, show_hull: bool = True, surface_by: str = "plain",
           show_neurons: bool = True, animate_pulse: bool = True, height: int = 750) -> go.Figure:
    """3D scene. top_n_edges None = the detail level's count, 0 = all. color_nodes_by: damage | tau | amyloid |
    activity | lobe. surface_by: plain (sulcal shading) | damage (nearest region's damage).
    The cortex surface, fibre curves and neuron clouds are drawing detail; the model itself has 80 regions."""
    nodes = state["nodes"]
    names = nodes["name"].to_numpy()
    xyz = nodes[["x", "y", "z"]].to_numpy(float)
    centre = xyz.mean(0)
    n_sub = config.BRAIN3D_DETAIL_SUBFIBRES[detail]
    top_n = config.BRAIN3D_DETAIL_EDGES[detail] if top_n_edges is None else (top_n_edges or None)
    hl = [int(r) for r in highlight_regions]
    if stim is not None and stim["region"] not in hl:
        hl.append(stim["region"])
    traces = []

    mesh = brain_mesh() if show_hull else None
    if mesh is not None:
        traces.append(_surface_trace(mesh, nodes, surface_by))
        box = np.vstack([mesh["vertices"].min(0), mesh["vertices"].max(0)])
    else:
        h = centre + (xyz - centre) * config.BRAIN3D_HULL_SCALE
        if show_hull:
            traces.append(go.Mesh3d(x=h[:, 0], y=h[:, 1], z=h[:, 2], alphahull=0, color="#d0d4dc", opacity=0.07,
                                    hoverinfo="skip", name="brain"))
        box = np.vstack([h.min(0), h.max(0)])

    if not (only_highlight_pathways and hl):
        e = filter_edges(state, edge_status, hemisphere, networks, min_weight, top_n)
        traces += _edge_traces(e, xyz, centre, names, n_sub, opacity_mult=0.5 if hl else 1.0)
    if hl:
        eh = state["edges"]
        eh = eh[(eh["i"].isin(hl) | eh["j"].isin(hl)) & eh["status"].isin(edge_status)
                & (eh["w_healthy"] >= min_weight)].sort_values("w_healthy", ascending=False)
        traces += _edge_traces(eh.head(max(top_n or len(eh), 40 * len(hl))), xyz, centre, names, n_sub,
                               width_mult=2.0, opacity_mult=2.0, prefix="selected: ")

    # neuron clouds: decoration around each region centre, coloured by the region's state
    if show_neurons:
        n_per = config.BRAIN3D_DETAIL_NEURONS[detail]
        cloud = xyz[:, None] + _neuron_offsets(n_per)
        st_ = region_states(state, stim["treated"] if stim is not None else activity)
        for s, col in NEURON_COLORS.items():
            m = st_ == s
            if not m.any():
                continue
            P = cloud[m].reshape(-1, 3)
            traces.append(go.Scatter3d(x=P[:, 0], y=P[:, 1], z=P[:, 2], mode="markers", hoverinfo="skip",
                                       marker=dict(size=1.8, color=col, opacity=0.55),
                                       name=f"neurons: {s}", legendgroup="neurons_" + s))

    # region markers
    marker = dict(opacity=1.0, line=dict(width=0))
    if stim is not None:
        val = stim["change_pct"]
        m = max(np.abs(val).max(), 1e-6)
        marker.update(color=val, colorscale="RdBu_r", cmin=-m, cmax=m,
                      colorbar=dict(title=dict(text="Amplitude change from stim (%)", side="right"),
                                    thickness=14, len=0.6, x=1.0))
    elif color_nodes_by == "lobe":
        marker.update(color=[LOBE_COLORS[lobe_of(n)] for n in names])
        for lobe, col in LOBE_COLORS.items():          # legend entries
            traces.append(go.Scatter3d(x=[None], y=[None], z=[None], mode="markers", name=lobe,
                                       marker=dict(size=8, color=col)))
    else:
        label, scale, cmin, cmax, cmid = COLOR_METRICS[color_nodes_by]
        if color_nodes_by == "activity":
            if activity is None:
                raise ValueError("color_nodes_by='activity' needs activity=activity_state(...)")
            val = 100 * (activity["amplitude_ratio"] - 1)
            m = max(np.abs(val).max(), 1e-6)
            cmin, cmax = -m, m
        else:
            val = nodes[{"damage": "damage", "tau": "q_tau", "amyloid": "q_beta"}[color_nodes_by]].to_numpy()
        marker.update(color=val, colorscale=scale, cmin=cmin, cmax=cmax, cmid=cmid,
                      colorbar=dict(title=dict(text=label, side="right"), thickness=14, len=0.6, x=1.0))
    if stim is not None:
        size = 6 + 20 * np.abs(stim["change_pct"]) / max(np.abs(stim["change_pct"]).max(), 1e-6)
    else:
        size = 5 + 13 * nodes["strength"].to_numpy() / nodes["strength"].max()     # hub strength
    marker["size"] = size

    hover = []
    for k, r in nodes.iterrows():
        s = (f"<b>{r['name']}</b> ({lobe_of(r['name'])}, {r['network']})<br>damage {r['damage']:.2f} "
             f"(amyloid {r['q_beta']:.2f}, tau {r['q_tau']:.2f})")
        if activity is not None:
            s += (f"<br>amplitude {100 * activity['amplitude_ratio'][k]:.0f}% of healthy "
                  f"({activity['status'][k]}), peak {activity['peak_freq'][k]:.1f} Hz")
        if stim is not None:
            s += f"<br>stim effect {stim['change_pct'][k]:+.1f}%"
        hover.append(s)
    traces.append(go.Scatter3d(x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="markers", name="regions",
                               hoverinfo="text", hovertext=hover, marker=marker, showlegend=False))

    in_net = nodes["network"].isin(networks).to_numpy() if networks else np.ones(len(nodes), bool)
    if networks and (~in_net).any():          # dim regions outside the chosen networks
        traces.append(go.Scatter3d(x=xyz[~in_net, 0], y=xyz[~in_net, 1], z=xyz[~in_net, 2], mode="markers",
                                   marker=dict(size=size[~in_net] + 1, color="rgba(20,22,30,0.7)"),
                                   hoverinfo="skip", showlegend=False))
    if hl:
        sel = np.array(hl)
        traces.append(go.Scatter3d(
            x=xyz[sel, 0], y=xyz[sel, 1], z=xyz[sel, 2], mode="markers+text", text=names[sel],
            textposition="top center", textfont=dict(color="white", size=12), hoverinfo="skip",
            marker=dict(size=size[sel] + 10, color="rgba(0,0,0,0)", line=dict(color="white", width=4)),
            name="selected", showlegend=False))
    frames, menus = [], []
    if stim is not None:
        r = stim["region"]
        traces.append(go.Scatter3d(
            x=[xyz[r, 0]], y=[xyz[r, 1]], z=[xyz[r, 2]], mode="markers", hoverinfo="text",
            hovertext=[f"stimulated: {names[r]}<br>{stim['plan_text']}"],
            marker=dict(symbol="diamond", size=16, color="#ffff00", line=dict(color="black", width=2)),
            name=f"stimulated ({'excite' if stim['sign'] > 0 else 'calm'})"))
        if animate_pulse:
            pw, pk = _pulse(state, stim, xyz, centre, edge_status)
            styles = (dict(size=6, color="#fffbe0", opacity=1.0), dict(size=4, color="#f5a623", opacity=0.6))
            n0 = len(traces)
            for P, mk, nm in zip((pw, pk), styles, ("pulse (working)", "pulse (weakened)")):
                traces.append(go.Scatter3d(x=P[:, 0, 0], y=P[:, 0, 1], z=P[:, 0, 2], mode="markers", marker=mk,
                                           hoverinfo="skip", name=nm))
            frames = [go.Frame(name=str(f), traces=[n0, n0 + 1], data=[
                go.Scatter3d(x=P[:, f, 0], y=P[:, f, 1], z=P[:, f, 2]) for P in (pw, pk)])
                for f in range(config.BRAIN3D_PULSE_FRAMES)]
            menus = [dict(type="buttons", x=0.01, y=0.02, xanchor="left", yanchor="bottom", showactive=False,
                          buttons=[dict(label="Play pulse", method="animate",
                                        args=[None, dict(frame=dict(duration=70, redraw=True), fromcurrent=False,
                                                         transition=dict(duration=0))])])]

    axis = dict(visible=False, showbackground=False)
    box_mid = box.mean(0)
    box_half = (box[1] - box[0]).max() / 2 * 1.02
    scene = dict(xaxis=dict(axis, range=[box_mid[0] - box_half, box_mid[0] + box_half]),
                 yaxis=dict(axis, range=[box_mid[1] - box_half, box_mid[1] + box_half]),
                 zaxis=dict(axis, range=[box_mid[2] - box_half, box_mid[2] + box_half]),
                 aspectmode="cube", bgcolor="#05070d")
    if focus_camera and hl:
        scene["camera"] = _camera_on(box_mid, box_half, centre, xyz[hl].mean(0))
    else:
        scene["camera"] = dict(eye=dict(x=-1.15, y=0.55, z=0.4))
    title = f"Patient {state['patient_id'] if state['patient_id'] >= 0 else 'template'}, year {state['year']:.0f}"
    if stim is not None:
        title += f": {stim['plan_text']}"
    fig = go.Figure(traces, frames=frames)
    fig.update_layout(scene=scene, paper_bgcolor="#05070d", font=dict(color="#e6e6e6"), height=height,
                      margin=dict(l=0, r=0, t=40, b=0), title=dict(text=title, x=0.01, font=dict(size=14)),
                      legend=dict(x=0.01, y=0.95, bgcolor="rgba(0,0,0,0.35)", font=dict(size=11, color="#e6e6e6"),
                                  itemsizing="constant"),
                      updatemenus=menus, uirevision="brain3d")
    return fig


# ---------- Streamlit ----------
def streamlit_tab(st, patient_id: int | None = None, year: float | None = None) -> None:
    """Whole explorer UI. In app.py:  with tab: brain3d.streamlit_tab(st, patient_id, year)
    patient_id / year only set the first view (e.g. the app's sidebar patient); the tab's own controls still work.
    (Defaults added by Agent B while Agent A was out of usage; Agent A's queued item.)"""
    names = regions.names()
    st.subheader("3D brain: which pathways still work")
    st.caption("A computer model of an Alzheimer's brain. The simulation has 80 cortical regions; the cortex "
               "surface, curved fibre bundles and neuron dots are drawing detail, not extra simulated neurons. "
               "Stimulation strengths are model units, not milliamps. Nothing here is medical advice.")
    ids = demo_patient_ids()
    c1, c2, c3 = st.columns([1, 2, 1])
    options = [TEMPLATE_ID] + ids
    pid = c1.selectbox("Patient", options, key="b3d_patient", index=options.index(patient_id) if patient_id in options else 0,
                       format_func=lambda i: "template" if i == TEMPLATE_ID else f"p{i}")
    y0 = 21 if year is None else int(round(year / config.YEAR_STEP) * config.YEAR_STEP)
    year = c2.slider("Years since disease onset", 0, config.YEARS, y0, config.YEAR_STEP, key="b3d_year")
    color_by = c3.selectbox("Colour regions by", list(COLOR_METRICS) + ["lobe"], key="b3d_color",
                            format_func=lambda k: k + (" (runs a simulation)" if k == "activity" else ""))
    patient = get_patient(pid)
    with st.spinner("Spreading the disease..."):
        state = pathway_state(patient, year)
    cnt = state["counts"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Working pathways", cnt["working"])
    m2.metric("Weakened", cnt["weakened"])
    m3.metric("Lost", cnt["lost"])

    with st.expander("Pathway filters", expanded=False):
        f1, f2 = st.columns(2)
        status = [s for s in STATUS_COLORS if f1.checkbox(f"Show {s}", True, key=f"b3d_s_{s}")]
        hemi = f1.radio("Hemisphere", ["both", "left", "right", "between"], horizontal=True, key="b3d_hemi")
        nets = f2.multiselect("Only these networks (both ends inside)", list(NETWORKS), key="b3d_nets")
        detail = f1.select_slider("Detail", list(config.BRAIN3D_DETAIL_EDGES), config.BRAIN3D_DEFAULT_DETAIL,
                                  key="b3d_detail")
        top_n = f2.slider("Strongest pathways shown", 50, 3200, config.BRAIN3D_DETAIL_EDGES[detail], 50,
                          key=f"b3d_topn_{detail}")          # new key per level -> resets to that level's count
        surf = f1.radio("Cortex surface", ["plain", "damage"], horizontal=True, key="b3d_surf",
                        format_func=lambda k: "glass" if k == "plain" else "tinted by damage")
        neurons = f1.checkbox("Neuron dots around regions", True, key="b3d_neurons")
        min_w = f2.slider("Minimum healthy weight", 0.0, 0.5, float(config.BRAIN3D_MIN_WEIGHT), 0.01, key="b3d_minw")

    h1, h2, h3 = st.columns([3, 1, 1])
    hl = h1.multiselect("Highlight regions", list(range(len(names))), key="b3d_hl", format_func=lambda i: names[i])
    only = h2.checkbox("Only their pathways", False, key="b3d_only")
    focus = h3.checkbox("Focus camera", False, key="b3d_focus")

    stim = None
    with st.expander("Experiment: stimulate a region", expanded=False):
        st.caption("Runs one simulation (a few seconds) with and without stimulation on the same noise, and shows "
                   "what changed. Strength is in model units (0-1).")
        deep = st.checkbox("Deep (DBS) mode: allow regions scalp devices can't focus on", False, key="b3d_deep")
        allowed = regions.allowed_regions("dbs" if deep else "tdcs_tms")
        e1, e2, e3, e4 = st.columns([3, 1, 1, 1])
        region = e1.selectbox("Region", allowed, key="b3d_stim_region", format_func=lambda i: names[i])
        sign = e2.radio("Action", [1, -1], key="b3d_sign", format_func=lambda s: "excite" if s > 0 else "calm")
        amp = e3.slider("Strength", 0.0, 1.0, 0.5, 0.05, key="b3d_amp")
        wave = e4.selectbox("Waveform", list(config.WAVEFORMS), key="b3d_wave")
        if st.button("Stimulate", key="b3d_go"):
            with st.spinner("Simulating..."):
                st.session_state["b3d_stim"] = (pid, year, stim_effect(patient, year, region, sign, amp, wave))
        saved = st.session_state.get("b3d_stim")
        if saved is not None and saved[:2] == (pid, year):     # a result from another patient/year is stale
            stim = saved[2]
            if st.button("Clear experiment", key="b3d_clear"):
                del st.session_state["b3d_stim"]
                stim = None

    activity = None
    if color_by == "activity" or stim is not None:
        with st.spinner("Simulating brain activity..."):
            activity = stim["treated"] if stim is not None else activity_state(patient, year)

    fig = figure(state, activity=activity, stim=stim, color_nodes_by=color_by, edge_status=tuple(status),
                 hemisphere=hemi, networks=nets or None, min_weight=min_w, top_n_edges=top_n, detail=detail,
                 highlight_regions=hl, only_highlight_pathways=only, focus_camera=focus, surface_by=surf,
                 show_neurons=neurons)
    st.plotly_chart(fig, width="stretch")
    st.caption("Green: pathway at 80%+ of healthy strength. Amber: 40-80%. Red: under 40%. Thicker, brighter "
               "bundles = stronger healthy connection. Big spheres = hub regions (or how much the stimulation moved "
               "them). Neuron dots: blue healthy, red hyperactive, violet quiet, brown damaged. After a stimulation, "
               "press Play pulse to watch the signal spread (slower on weakened pathways, none on lost ones).")

    if stim is not None:
        a, b, c = st.columns(3)
        a.metric("Distance to healthy (D)", f"{stim['D_after']:.2f}", f"{stim['D_after'] - stim['D_before']:+.2f}",
                 delta_color="inverse")
        b.metric("% restored", f"{stim['percent_restored']:.0f}%")
        c.metric("Memory recall", f"{stim['recall_after']:.2f}", f"{stim['recall_after'] - stim['recall_before']:+.2f}")
        order = np.argsort(-np.abs(stim["change_pct"]))[:10]
        st.write("Regions the stimulation moved most")
        st.dataframe(pd.DataFrame({"region": [names[i] for i in order],
                                   "network": [network_of(names[i]) for i in order],
                                   "amplitude change %": np.round(stim["change_pct"][order], 1)}),
                     hide_index=True, width="stretch")
    if hl:
        st.write("Pathways of the highlighted regions")
        st.dataframe(pathway_table(state, hl, tuple(status)).round(3), hide_index=True, width="stretch")
