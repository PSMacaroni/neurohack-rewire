"""Device model: scalp electrodes (tDCS / tACS) or a DBS lead -> electric field per region -> stimulation Plan.

Contract:
    field(montage, mode="tdcs") -> (abs_E, radial)         (N,) V/m each; radial > 0 = current flowing into cortex
    field_values(montage, mode="tdcs") -> (N,) |E|          for the 3D brain glow
    montage_to_plan(montage, waveform="steady", mode="tdcs") -> Plan
    plan_to_montage(plan, mode="tdcs") -> dict(montage, fraction, spill, text, kind, waveform_note, plan)
    reactivation(ctx, montage, waveform="steady", mode="tdcs") -> dict   one evaluate(), cached; never optimizes
    pin_traces(montage, mode="tdcs") -> list of plotly traces (pins on the scalp, in the brain3d frame)
    to_region_frame(xyz_mni) / from_region_frame(xyz)       MNI mm <-> region-table units (inverse of brain3d's mesh fit)
    PRESETS                                                  named montages from the AD literature

A montage is a list of (electrode, mA). tDCS/tACS: 10-10 names from data/electrodes_1020.csv (FieldTrip
standard_1020, MNI head), currents sum to zero, injected current (sum of positives) <= DEVICE_MAX_MA.
tACS = mode "tdcs" with waveform "10hz" / "40hz"; mA is then the peak current. DBS: one contact, named by a
deep region of the table (the 80 regions are cortex only, so "fornix-like" = Fusiform, our hippocampal proxy).

Field model (simple on purpose): each electrode is a point current source in an infinite medium,
E = I (r - r_k) / (4 pi sigma (|r - r_k|^2 + s^2)^1.5), s = ELECTRODE_SOFTENING_MM for pad size and skull
(our guess). One global scale is set so the calibration preset (F3 anode, Fp2 return, 2 mA) gives
ELECTRODE_CAL_V_PER_M at the cortex (99th percentile over the pial mesh), inside Caulfield et al. 2022's
0.2-0.55 V/m. The sign uses the radial component at the region centre (normal = from the head centre, a
sphere fitted to the electrodes): inward current (under the anode) excites, outward (under the cathode)
calms. Medial cortex really faces sideways, so its sign is rough. DBS: field ~ exp(-d / DBS_FALLOFF_MM),
expressed on the same scale (E_REF at full current); not a real V/m.

Field -> model: amplitude = A_MAX_STIM * min(1, |E| / ELECTRODE_E_REF). Only regions >= 0.6 of the peak
field count (Luppi et al. 2026), at most ELECTRODE_MAX_TARGETS, and in tDCS mode only scalp-reachable ones.
stim.py then adds its own spread (STIM_SPREAD_MM) and dose cap, as for every plan.
mA and V/m only map a device onto the model; strengths in the model are model units. Not medical advice.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from . import config, regions
from .types import Plan, Target

ELECTRODE_FILE = config.DATA_DIR / "electrodes_1020.csv"

PRESETS = {
    "dlpfc_f3_fp2": dict(
        montage=(("F3", 2.0), ("Fp2", -2.0)), waveform="steady", mode="tdcs",
        note="Left DLPFC anode (F3), right supraorbital return (Fp2): the standard DLPFC montage "
             "(Nitsche et al. 2008, Brain Stimul). Luppi et al. 2026's usual personalized pick was DLPFC."),
    "left_temporoparietal": dict(
        montage=(("TP7", 2.0), ("Fp2", -2.0)), waveform="steady", mode="tdcs",
        note="Left temporoparietal anode, right supraorbital return, close to Boggio et al. 2009 (JNNP, "
             "temporal anode) and Ferrucci et al. 2008 (Neurology, temporoparietal; their extracephalic "
             "return can't be modelled here). Exact sites: our choice."),
    "precuneus_aimed": dict(
        montage=(("POz", 2.0), ("Fpz", -2.0)), waveform="steady", mode="tdcs",
        note="Aimed at the precuneus, the target of Koch et al. 2022 (Brain). They used neuronavigated rTMS, "
             "a different device; this tDCS stand-in is our choice."),
    "gamma_40hz_tacs": dict(
        montage=(("T7", 2.0), ("T8", -2.0)), waveform="40hz", mode="tdcs",
        note="Bilateral temporal 40 Hz tACS, close to Sprugnoli et al. 2021 (Alzheimers Res Ther). Gamma idea "
             "as in the HOPE trial (sensory 40 Hz, not tACS). Sites: our choice."),
    "dbs_fornix": dict(
        montage=(("Fusiform_L", 3.0),), waveform="steady", mode="dbs",
        note="Fornix DBS as in the ADvance trial (Lozano et al. 2016, J Alzheimers Dis; bilateral, 130 Hz). "
             "Our regions are cortex only: one lead at Fusiform_L (hippocampal proxy), steady excite. Our choice."),
}


# ---------- coordinates ----------
@lru_cache(maxsize=1)
def electrode_table() -> pd.DataFrame:
    return pd.read_csv(ELECTRODE_FILE, comment="#")


@lru_cache(maxsize=1)
def _mesh_fit():
    from . import brain3d                      # lazy: brain3d may import this module
    m = brain3d.brain_mesh()
    if m is None:
        raise RuntimeError("data/brain_mesh.npz is missing; run brain3d.build_brain_mesh() once")
    return np.asarray(m["mni_mid"], float), np.asarray(m["region_mid"], float), np.array(config.BRAIN3D_MESH_FIT)


def to_region_frame(xyz_mni) -> np.ndarray:
    """MNI mm -> region-table units (the frame brain3d draws in)."""
    mni_mid, region_mid, fit = _mesh_fit()
    return (np.asarray(xyz_mni, float) - mni_mid) * fit + region_mid


def from_region_frame(xyz) -> np.ndarray:
    mni_mid, region_mid, fit = _mesh_fit()
    return (np.asarray(xyz, float) - region_mid) / fit + mni_mid


@lru_cache(maxsize=1)
def region_mni() -> np.ndarray:
    return from_region_frame(regions.load_region_table()[["x", "y", "z"]].to_numpy(float))


@lru_cache(maxsize=1)
def _pial_mni() -> np.ndarray:
    from . import brain3d
    return from_region_frame(brain3d.brain_mesh()["vertices"])


@lru_cache(maxsize=1)
def head_centre() -> np.ndarray:
    """Least-squares sphere through the electrode positions (MNI mm). Radius ~99 mm."""
    E = electrode_table()[["x", "y", "z"]].to_numpy(float)
    s = np.linalg.lstsq(np.c_[2 * E, np.ones(len(E))], (E ** 2).sum(1), rcond=None)[0]
    return s[:3]


def add_cortical_projection() -> pd.DataFrame:
    """One-off: write cortex_x/y/z (nearest pial vertex, MNI) and nearest_region into the electrode CSV."""
    from scipy.spatial import cKDTree
    head = [ln for ln in ELECTRODE_FILE.read_text().splitlines() if ln.startswith("#")]
    t = electrode_table()[["name", "x", "y", "z"]].copy()
    V = _pial_mni()
    _, vi = cKDTree(V).query(t[["x", "y", "z"]].to_numpy(float))
    t[["cortex_x", "cortex_y", "cortex_z"]] = V[vi].round(1)
    _, ri = cKDTree(region_mni()).query(V[vi])
    t["nearest_region"] = np.array(regions.names())[ri]
    ELECTRODE_FILE.write_text("\n".join(head) + "\n" + t.to_csv(index=False, lineterminator="\n"))
    electrode_table.cache_clear()
    return t


# ---------- field ----------
def _raw_unit_field(points: np.ndarray, src: np.ndarray) -> np.ndarray:
    """(P, 3) field in V/m at points (mm) from 1 mA at each source (S, 3) mm -> (S, P, 3). Uncalibrated."""
    d = (points[None] - src[:, None]) / 1000.0
    r2 = (d ** 2).sum(-1, keepdims=True) + (config.ELECTRODE_SOFTENING_MM / 1000.0) ** 2
    return 1e-3 * d / (4 * np.pi * config.ELECTRODE_SIGMA * r2 ** 1.5)


def _electrode_index(name: str) -> int:
    names = electrode_table()["name"].tolist()
    if name not in names:
        raise ValueError(f"Unknown electrode {name!r}. Use 10-10 names from data/electrodes_1020.csv")
    return names.index(name)


@lru_cache(maxsize=1)
def calibration() -> dict:
    """Global scale so the calibration preset hits ELECTRODE_CAL_V_PER_M on the cortex."""
    E = electrode_table()[["x", "y", "z"]].to_numpy(float)
    mont = PRESETS[config.ELECTRODE_CAL_PRESET]["montage"]
    try:
        pts = _pial_mni()
    except Exception:                          # no mesh: calibrate on region centres instead
        pts = region_mni()
    raw = sum(I * _raw_unit_field(pts, E[[_electrode_index(n)]])[0] for n, I in mont)
    p99 = float(np.percentile(np.linalg.norm(raw, axis=1), 99))
    return {"scale": config.ELECTRODE_CAL_V_PER_M / p99, "raw_p99_v_per_m": p99}


@lru_cache(maxsize=1)
def unit_fields() -> np.ndarray:
    """(n_electrodes, N, 3) calibrated field at each region centre from +1 mA at each electrode, V/m."""
    E = electrode_table()[["x", "y", "z"]].to_numpy(float)
    return calibration()["scale"] * _raw_unit_field(region_mni(), E)


@lru_cache(maxsize=1)
def _normals() -> np.ndarray:
    v = region_mni() - head_centre()
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def _key(montage) -> tuple:
    return tuple((str(n), float(I)) for n, I in montage)


def validate(montage, mode: str = "tdcs") -> tuple:
    """Raises ValueError with a plain message if a real device couldn't deliver this montage."""
    m = _key(montage)
    if mode == "dbs":
        t = regions.load_region_table()
        if len(m) != 1:
            raise ValueError("DBS montage is one lead: [(deep_region_name, mA)]")
        (name, I), = m
        row = t[t["name"] == name]
        if row.empty or not bool(row["deep"].iloc[0]):
            raise ValueError(f"DBS lead must sit in a deep region of the table, got {name!r}")
        if abs(I) > config.DBS_MAX_MA + 1e-9:
            raise ValueError(f"DBS current {abs(I):.2f} mA is over the {config.DBS_MAX_MA} mA cap")
        return m
    if mode != "tdcs":
        raise ValueError(f"mode must be 'tdcs' or 'dbs', got {mode!r}")
    for n, _ in m:
        _electrode_index(n)
    cur = np.array([I for _, I in m])
    if len(m) < 2 or (cur > 0).sum() == 0 or (cur < 0).sum() == 0:
        raise ValueError("A scalp montage needs at least one anode (+mA) and one cathode (-mA)")
    if abs(cur.sum()) > 1e-6:
        raise ValueError(f"Currents must sum to zero (current in = current out), got {cur.sum():+.3f} mA")
    if cur[cur > 0].sum() > config.DEVICE_MAX_MA + 1e-9:
        raise ValueError(f"Injected current {cur[cur > 0].sum():.2f} mA is over the {config.DEVICE_MAX_MA} mA cap")
    return m


@lru_cache(maxsize=256)
def _field_cached(m: tuple, mode: str) -> tuple[np.ndarray, np.ndarray]:
    if mode == "dbs":
        (name, I), = m
        R = region_mni()
        d = np.linalg.norm(R - R[regions.indices_of([name])[0]], axis=1)
        e = config.ELECTRODE_E_REF * abs(I) / config.DBS_MAX_MA * np.exp(-d / config.DBS_FALLOFF_MM)
        return e, np.sign(I) * e
    G = unit_fields()
    Ev = sum(I * G[_electrode_index(n)] for n, I in m)
    return np.linalg.norm(Ev, axis=1), -(Ev * _normals()).sum(1)


def field(montage, mode: str = "tdcs") -> tuple[np.ndarray, np.ndarray]:
    """(|E|, radial) per region, V/m. radial > 0: current into the cortex (excites); < 0: out of it (calms)."""
    absE, rad = _field_cached(validate(montage, mode), mode)
    return absE.copy(), rad.copy()                           # copies: callers can't corrupt the cache


def field_values(montage, mode: str = "tdcs") -> np.ndarray:
    return field(montage, mode)[0]


# ---------- montage <-> plan ----------
def montage_text(montage, mode: str = "tdcs") -> str:
    m = _key(montage)
    if mode == "dbs":
        return f"DBS lead at {m[0][0].replace('_', ' ')}, {abs(m[0][1]):.1f} mA"
    an = [n for n, I in m if I > 0]
    ca = [n for n, I in m if I < 0]
    return f"anode {', '.join(an)}, cathode {', '.join(ca)}, {sum(I for _, I in m if I > 0):.1f} mA"


def _amplitude(absE: np.ndarray) -> np.ndarray:
    return config.A_MAX_STIM * np.minimum(1.0, absE / config.ELECTRODE_E_REF)


def montage_to_plan(montage, waveform: str = "steady", mode: str = "tdcs") -> Plan:
    """Device montage -> Plan the simulator runs (regions >= Luppi's 0.6 of peak, strongest first)."""
    if waveform not in config.WAVEFORMS:
        raise ValueError(f"waveform must be one of {list(config.WAVEFORMS)}")
    absE, rad = field(montage, mode)
    keep = absE >= config.ELECTRODE_FOCUS_FRACTION * absE.max()
    if mode == "tdcs":
        keep &= np.isin(np.arange(len(keep)), regions.allowed_regions("tdcs_tms"))
    order = [i for i in np.argsort(-absE) if keep[i]][:config.ELECTRODE_MAX_TARGETS]
    amp = _amplitude(absE)
    osc = config.WAVEFORMS[waveform] > 0                     # alternating current: sign only flips phase
    targets = [Target(int(i), 1 if osc or rad[i] >= 0 else -1, float(amp[i]), waveform)
               for i in order if amp[i] > 0]
    return Plan(targets, label=f"device: {montage_text(montage, mode)}")


@lru_cache(maxsize=1)
def _candidates() -> list[tuple]:
    """Unit-current montages to search: every anode-cathode pair, and HD 4x1 rings of both polarities."""
    t = electrode_table()
    names = t["name"].tolist()
    out = [((a, 1.0), (c, -1.0)) for a in names for c in names if a != c]
    E = t[["x", "y", "z"]].to_numpy(float)
    k = config.ELECTRODE_RING_SIZE
    for i, n in enumerate(names):
        ring = np.argsort(np.linalg.norm(E - E[i], axis=1))[1:k + 1]
        for s in (1.0, -1.0):
            out.append(((n, s),) + tuple((names[j], -s / k) for j in ring))
    return out


def plan_to_montage(plan: Plan, mode: str = "tdcs") -> dict:
    """Best real montage for a plan at <= the device cap: every electrode pair and HD 4x1 ring, at each
    ELECTRODE_SEARCH_MA. A target counts only if montage_to_plan would keep it (>= 0.6 of peak, strongest K,
    scalp-reachable) with the right sign (sign ignored for 10/40 Hz). Score = mean fraction of intended
    amplitude reached - SPILL_WEIGHT * spill, spill = summed amplitude of the off-target regions the plan
    would also stimulate. A device runs one rhythm: the strongest target's waveform. Targets with another
    waveform count as 0 reached, and waveform_note says what was dropped ("" if nothing).
    Returns montage, fraction (0..1), spill, plain text, kind, waveform_note and the resulting Plan."""
    tg = [t for t in plan.targets if t.amplitude > 0]
    if not tg:
        raise ValueError("Plan has no targets to reach")
    wf = max(tg, key=lambda x: x.amplitude).waveform
    match = np.array([x.waveform == wf for x in tg])
    label = {"steady": "steady", "10hz": "10 Hz", "40hz": "40 Hz"}
    dropped = sorted({label[x.waveform] for x in tg if x.waveform != wf})
    note = (f"device runs one rhythm: {' and '.join(dropped)} part of the plan not delivered" if dropped else "")
    if mode == "dbs":
        t = regions.load_region_table()
        deep = t.index[t["deep"].astype(bool)].to_numpy()
        R = region_mni()
        main = max(tg, key=lambda x: x.amplitude)
        lead = int(deep[np.argmin(np.linalg.norm(R[deep] - R[main.region], axis=1))])
        mA = config.DBS_MAX_MA * min(1.0, main.amplitude / config.A_MAX_STIM) * main.sign
        mont = [(t["name"].iloc[lead], round(float(mA), 2))]
        absE, rad = field(mont, "dbs")
        amp = _amplitude(absE)
        frac = float(np.mean([min(1.0, amp[x.region] / x.amplitude) * (np.sign(rad[x.region]) == x.sign) * m
                              for x, m in zip(tg, match)]))
        others = np.setdiff1d(np.arange(len(amp)), [x.region for x in tg])
        return {"montage": mont, "fraction": frac, "spill": float(amp[others].mean() / config.A_MAX_STIM),
                "text": montage_text(mont, "dbs"), "kind": "dbs", "waveform_note": note,
                "plan": montage_to_plan(mont, wf, "dbs")}
    cands = _candidates()
    G = unit_fields()
    idx = {n: i for i, n in enumerate(electrode_table()["name"])}
    W = np.zeros((len(cands), len(idx)))
    for c, m in enumerate(cands):
        for n, I in m:
            W[c, idx[n]] = I
    Ev = np.einsum("ce,end->cnd", W, G)                       # (C, N, 3) at 1 mA injected
    absE1, rad1 = np.linalg.norm(Ev, axis=2), -(Ev * _normals()[None]).sum(2)
    ti = np.array([x.region for x in tg])
    want = np.array([x.amplitude for x in tg])
    sgn = np.array([x.sign for x in tg])
    osc = config.WAVEFORMS[wf] > 0
    allowed = np.zeros(absE1.shape[1], bool)
    allowed[regions.allowed_regions("tdcs_tms")] = True
    is_t = np.isin(np.arange(absE1.shape[1]), ti)
    # which regions montage_to_plan would keep: allowed, >= focus fraction of the peak, strongest K
    elig = allowed[None] & (absE1 >= config.ELECTRODE_FOCUS_FRACTION * absE1.max(1, keepdims=True))
    top = np.argsort(-np.where(elig, absE1, -1.0), axis=1)[:, :config.ELECTRODE_MAX_TARGETS]
    inplan = np.zeros_like(elig)
    np.put_along_axis(inplan, top, True, axis=1)
    inplan &= elig
    ok = inplan[:, ti] & (True if osc else (np.sign(rad1[:, ti]) == sgn)) & match[None]
    best = (-np.inf, None)
    for mA in config.ELECTRODE_SEARCH_MA:
        amp = _amplitude(mA * absE1)
        frac = (np.minimum(1.0, amp[:, ti] / want) * ok).mean(1)
        spill = (amp * (inplan & ~is_t[None])).sum(1) / config.A_MAX_STIM
        score = frac - config.ELECTRODE_SPILL_WEIGHT * spill
        c = int(np.argmax(score))
        if score[c] > best[0] + 1e-12:
            best = (score[c], (c, mA, float(frac[c]), float(spill[c])))
    c, mA, frac, spill = best[1]
    if frac <= 0:
        return {"montage": [], "fraction": 0.0, "spill": 0.0, "kind": "none", "plan": Plan([], label="device: none"),
                "waveform_note": note,
                "text": "no scalp montage at <= {:.1f} mA reaches these targets".format(config.DEVICE_MAX_MA)}
    mont = [(n, round(I * mA, 3)) for n, I in cands[c]]
    return {"montage": mont, "fraction": frac, "spill": spill, "text": montage_text(mont),
            "kind": "pair" if len(mont) == 2 else "hd_4x1", "waveform_note": note,
            "plan": montage_to_plan(mont, wf, "tdcs")}


# ---------- what it does to the brain ----------
_REACT: dict = {}


def reactivation(ctx, montage, waveform: str = "steady", mode: str = "tdcs") -> dict:
    """Run the montage's plan once on a patient (evaluate pairs treated/untreated on the same noise seed).
    A pathway (structural edge) is "reactivated" if its alpha-envelope FC moves >= ELECTRODE_FC_REACTIVATE_MIN
    closer to healthy; a region if its amplitude moves >= ELECTRODE_AMP_REACTIVATE_MIN closer to healthy.
    Per-run FC is noisy (readouts 3i: healthy vs healthy 1 - r = 0.96), so read pathway counts as indicative.
    Cached per (patient, year, seed, montage, waveform, mode); never runs an optimizer."""
    from . import pipeline
    m = validate(montage, mode)
    p = ctx.patient
    key = (p.patient_id, p.seed, p.conn_noise_sigma, float(ctx.year), ctx.noise_seed, m, waveform, mode)
    if key in _REACT:
        return _REACT[key]
    plan = montage_to_plan(m, waveform, mode)
    res = pipeline.evaluate(ctx, plan)
    names = regions.names()
    fh, f0, f1 = ctx.healthy.fc, ctx.untreated.fc, res.readouts.fc
    i, j = np.nonzero(np.triu(ctx.Cmat, 1) > 0)
    gain = np.abs(f0[i, j] - fh[i, j]) - np.abs(f1[i, j] - fh[i, j])
    tset = {t.region for t in plan.targets}
    pw = pd.DataFrame({"i": i, "j": j, "from": [names[a] for a in i], "to": [names[b] for b in j],
                       "w_healthy": ctx.Cmat[i, j], "w_now": ctx.snapshot.W[i, j],
                       "fc_healthy": fh[i, j], "fc_before": f0[i, j], "fc_after": f1[i, j],
                       "toward_healthy": gain, "reactivated": gain >= config.ELECTRODE_FC_REACTIVATE_MIN,
                       "touches_target": [a in tset or b in tset for a, b in zip(i, j)]}
                      ).sort_values("toward_healthy", ascending=False, ignore_index=True)
    a0, a1 = ctx.untreated.hyperactivity, res.readouts.hyperactivity
    ra = np.abs(a0 - 1) - np.abs(a1 - 1)
    out = {"plan": res.plan, "plan_text": res.plan.to_text(names), "montage_text": montage_text(m, mode),
           "field": field(m, mode)[0],
           "D_before": float(ctx.D_untreated), "D_after": float(res.D),
           "percent_restored": float(res.percent_restored),
           "recall_before": float(ctx.recall_untreated), "recall_after": float(res.recall),
           "recall_healthy": float(ctx.recall_healthy),
           "amp_before": a0, "amp_after": a1,
           "regions_reactivated": np.flatnonzero(ra >= config.ELECTRODE_AMP_REACTIVATE_MIN),
           "pathways": pw, "n_pathways": len(pw), "n_reactivated": int(pw["reactivated"].sum()),
           "n_worsened": int((pw["toward_healthy"] <= -config.ELECTRODE_FC_REACTIVATE_MIN).sum())}
    if len(_REACT) >= 32:                      # ponytail: crude bound, FIFO
        _REACT.pop(next(iter(_REACT)))
    _REACT[key] = out
    return out


# ---------- 3D drawing ----------
def pin_traces(montage, mode: str = "tdcs") -> list:
    """Electrode pins for brain3d's scene (region-table frame): anode red, cathode blue, size by mA,
    a cone showing the current direction. DBS: a lead line down to its contact region."""
    import plotly.graph_objects as go
    m = validate(montage, mode)
    if mode == "dbs":
        (name, I), = m
        tip = regions.load_region_table().set_index("name").loc[name, ["x", "y", "z"]].to_numpy(float)
        top = tip + np.array([0.0, 0.0, 140.0])
        return [go.Scatter3d(x=[top[0], tip[0]], y=[top[1], tip[1]], z=[top[2], tip[2]], mode="lines+markers+text",
                             line=dict(color="#c0c0c0", width=6), marker=dict(size=[2, 9], color="#e74c3c"),
                             text=["", f"DBS {abs(I):.1f} mA"], textfont=dict(color="white"),
                             name="DBS lead", hoverinfo="text")]
    t = electrode_table().set_index("name")
    out = []
    for label, color, pick in (("anode", "#e74c3c", lambda I: I > 0), ("cathode", "#3498db", lambda I: I < 0)):
        sel = [(n, I) for n, I in m if pick(I)]
        if not sel:
            continue
        nm = [n for n, _ in sel]
        cur = np.array([abs(I) for _, I in sel])
        cx = to_region_frame(t.loc[nm, ["cortex_x", "cortex_y", "cortex_z"]].to_numpy(float))
        sc = to_region_frame(t.loc[nm, ["x", "y", "z"]].to_numpy(float))
        out_dir = (sc - cx) / np.linalg.norm(sc - cx, axis=1, keepdims=True)
        pin = cx + config.ELECTRODE_PIN_OFFSET * out_dir
        flow = -out_dir if label == "anode" else out_dir      # current goes in under the anode, out under the cathode
        out.append(go.Scatter3d(x=pin[:, 0], y=pin[:, 1], z=pin[:, 2], mode="markers+text", name=label,
                                marker=dict(size=8 + 6 * cur / config.DEVICE_MAX_MA, color=color,
                                            line=dict(color="white", width=1)),
                                text=[f"{n} {I:+.2g} mA" for n, I in sel], textposition="top center",
                                textfont=dict(color=color), hoverinfo="text"))
        out.append(go.Cone(x=pin[:, 0], y=pin[:, 1], z=pin[:, 2], u=flow[:, 0], v=flow[:, 1], w=flow[:, 2],
                           sizemode="absolute", sizeref=6, anchor="tail", showscale=False,
                           colorscale=[[0, color], [1, color]], name=f"{label} current", hoverinfo="skip"))
    return out
