"""Device model checks (rewire/electrodes.py). One brain context, one evaluate; the rest is geometry."""
import numpy as np
import pytest

from rewire import config, electrodes as el, regions
from rewire.types import Plan, PatientParams, Target


def test_current_balance_and_cap():
    with pytest.raises(ValueError, match="sum to zero"):
        el.validate([("F3", 2.0), ("Fp2", -1.0)])
    with pytest.raises(ValueError, match="cap"):
        el.validate([("F3", 3.0), ("Fp2", -3.0)])
    with pytest.raises(ValueError, match="Unknown electrode"):
        el.validate([("XX9", 1.0), ("Fp2", -1.0)])
    with pytest.raises(ValueError, match="deep region"):
        el.validate([("Frontal_Mid_2_L", 1.0)], mode="dbs")
    el.validate([("F3", 1.0), ("F4", 1.0), ("Fp2", -2.0)])        # two anodes sharing 2 mA is fine


def test_field_falls_with_distance_and_depth():
    absE, _ = el.field([("C3", 2.0), ("C4", -2.0)])
    R = el.region_mni()
    E = el.electrode_table().set_index("name").loc[["C3", "C4"], ["x", "y", "z"]].to_numpy()
    d = np.linalg.norm(R[:, None] - E[None], axis=2).min(1)
    assert np.corrcoef(np.argsort(np.argsort(d)), np.argsort(np.argsort(absE)))[0, 1] < -0.5
    deep = regions.load_region_table()["deep"].to_numpy(bool)
    assert absE[deep].mean() < absE[~deep].mean()


def test_anode_excites_cathode_calms():
    _, rad = el.field([("C3", 2.0), ("C4", -2.0)])
    left, right = regions.indices_of(["Precentral_L", "Precentral_R"])
    assert rad[left] > 0 > rad[right]


def test_calibration_in_caulfield_range():
    p = el.PRESETS[config.ELECTRODE_CAL_PRESET]
    absE, _ = el.field(p["montage"])
    assert 0.2 <= absE.max() <= 0.55                               # region centres
    assert np.isclose(el.calibration()["scale"] * el.calibration()["raw_p99_v_per_m"], config.ELECTRODE_CAL_V_PER_M)


def test_presets_make_plans():
    for name, p in el.PRESETS.items():
        plan = el.montage_to_plan(p["montage"], p["waveform"], p["mode"])
        assert 1 <= plan.n_targets() <= config.ELECTRODE_MAX_TARGETS, name
        assert plan.label.startswith("device: ")
        if p["mode"] == "tdcs":
            assert {t.region for t in plan.targets} <= set(regions.allowed_regions("tdcs_tms"))
        else:
            assert plan.n_targets() == 1


def test_plan_to_montage_picks_nearby_anode():
    i = regions.indices_of(["Parietal_Inf_L"])[0]
    r = el.plan_to_montage(Plan([Target(i, 1, 1.0)]))
    anode = max(r["montage"], key=lambda x: x[1])[0]
    t = el.electrode_table()
    d = np.linalg.norm(t[["x", "y", "z"]].to_numpy() - el.region_mni()[i], axis=1)
    assert anode in t["name"].to_numpy()[np.argsort(d)[:4]]
    assert r["fraction"] > 0.5 and i in {t.region for t in r["plan"].targets}


def test_pins_and_field_values():
    m = el.PRESETS["left_temporoparietal"]["montage"]
    assert el.field_values(m).shape == (config.N_REGIONS,)
    assert len(el.pin_traces(m)) == 4 and len(el.pin_traces(el.PRESETS["dbs_fornix"]["montage"], "dbs")) == 1


def test_reactivation_runs_one_evaluate():
    from rewire.pipeline import build_context
    ctx = build_context(PatientParams(patient_id=-1, seed=0), 24)
    out = el.reactivation(ctx, el.PRESETS["left_temporoparietal"]["montage"])
    assert np.isfinite(out["D_after"]) and 0 <= out["recall_after"] <= 1
    assert out["n_pathways"] == len(out["pathways"]) > 0
    assert el.reactivation(ctx, el.PRESETS["left_temporoparietal"]["montage"]) is out   # cached


def test_mixed_waveform_plan_keeps_one_rhythm():
    i, j = regions.indices_of(["Temporal_Inf_L", "Temporal_Mid_L"])
    single = el.plan_to_montage(Plan([Target(i, 1, 0.6)]))
    mixed = el.plan_to_montage(Plan([Target(i, 1, 0.6), Target(j, 1, 0.4, "10hz")]))
    assert single["waveform_note"] == "" and "10 Hz" in mixed["waveform_note"]
    assert mixed["fraction"] <= 0.5 + 1e-9                         # the 10 Hz target counts as 0 reached
    assert all(t.waveform == "steady" for t in mixed["plan"].targets)
