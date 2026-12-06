"""Unit 10 checks that need no simulation: briefing templates, region names, demo bundle format.

The briefing must only say numbers that are in the bundle, always carry the disclaimer, and never say
milliamps (doses are model units).
"""
import json

import pytest

from rewire import config, regions, voice


def _bundle(targets, opt_restored=7.5, recall_untreated=0.4, recall_healthy=0.95, tau=0.5):
    n = config.N_REGIONS
    rows = [{"method": m, "seed": s, "J": j, "D": 0.9, "recall": rc, "percent_restored": pr}
            for m, j, rc, pr in (("optimized", 0.9, 0.5, opt_restored), ("no_treatment", 1.0, recall_untreated, 0.0),
                                 ("global_40hz", 1.0, recall_untreated, 0.0), ("precuneus", 1.1, recall_untreated, 1.2),
                                 ("dlpfc", 1.1, recall_untreated, 0.8))
            for s in (1, 2, 3)]
    year = {"year": 24.0, "amyloid": [0.1] * (n - 1) + [0.9], "tau": [tau] * n}
    return {"patient_id": 7, "years": [year],
            "stages": {"24": {"plan": {"targets": targets, "label": "optimized", "global_amplitude": 0.0},
                              "rows": rows, "recall_untreated": recall_untreated, "recall_healthy": recall_healthy}}}


TARGET = {"region": 79, "sign": 1, "amplitude": 0.8, "waveform": "10hz", "duty": 1.0}


def test_pretty_region():
    assert voice.pretty_region("Frontal_Mid_2_L") == "left middle frontal gyrus"
    assert voice.pretty_region("Precuneus_R") == "right precuneus"
    for name in regions.names():                      # every region gets a readable name, no underscores
        assert "_" not in voice.pretty_region(name)


@pytest.mark.parametrize("audience", voice.AUDIENCES)
def test_briefing_has_numbers_and_disclaimer(audience):
    text = voice.briefing_from_bundle(_bundle([TARGET]), 24, audience)
    if audience == "patient_es":
        assert voice.DISCLAIMER_ES in text and "8 por ciento" in text
        assert "giro temporal inferior derecho" in text and "10 hercios" in text
        return
    assert voice.DISCLAIMER in text
    assert "milliamp" not in text.replace("not milliamps", "")
    assert "7 percent" in text or "8 percent" in text        # mean of the optimized rows, rounded
    assert "inferior temporal" in text and "10 hertz" in text


@pytest.mark.parametrize("audience", voice.AUDIENCES)
def test_briefing_no_stimulation(audience):
    text = voice.briefing_from_bundle(_bundle([]), 24, audience)
    if audience == "patient_es":
        assert "no hacer nada" in text and voice.DISCLAIMER_ES in text
        return
    assert "doing nothing" in text and voice.DISCLAIMER in text


@pytest.mark.parametrize("audience", voice.AUDIENCES)
def test_briefing_device_version_never_says_milliamps(audience):
    b = _bundle([TARGET])
    b["stages"]["24"]["device"] = {"montage": [["T9", 2.0], ["T10", -2.0]], "fraction": 0.9, "spill": 0.0,
                                   "text": "anode T9, cathode T10, 2.0 mA", "kind": "pair", "rows": []}
    text = voice.briefing_from_bundle(b, 24, audience)
    assert "mA" not in text and "milliamps" not in text.replace("not milliamps", "")
    assert ("T9" in text) == (audience == "clinician")
    assert "mA" not in text


def test_briefing_skips_memory_without_deficit():
    text = voice.briefing_from_bundle(_bundle([TARGET], recall_untreated=0.94, recall_healthy=0.95), 24, "clinician")
    assert "negligible" in text and "Recall rises" not in text


def test_demo_bundles_match_app_contract():
    """Every committed bundle has what app.py reads."""
    files = sorted((config.RESULTS_DIR / "demo").glob("p*.json"))
    if not files:
        pytest.skip("no demo bundles yet (python scripts/precompute_demo.py)")
    for f in files:
        b = json.loads(f.read_text())
        assert len(b["years"]) == config.YEARS // config.YEAR_STEP + 1
        assert len(b["freqs"]) == len(b["healthy"]["spectrum"])
        for y in b["years"]:
            assert len(y["amyloid"]) == len(y["tau"]) == len(y["hyperactivity"]) == config.N_REGIONS
            assert len(y["spectrum"]) == len(b["freqs"])
        for year, st in b["stages"].items():
            methods = {r["method"] for r in st["rows"]}
            assert {"optimized", "no_treatment", "global_40hz", "precuneus", "dlpfc"} <= methods
            assert len(st["features"]) == 4 * config.N_REGIONS + 1
            assert len(st["spectrum_treated"]) == len(b["freqs"])
            for t in st["plan"]["targets"]:
                assert 0 <= t["amplitude"] <= config.A_MAX_STIM
            for a in voice.AUDIENCES:
                disc = voice.DISCLAIMER_ES if a == "patient_es" else voice.DISCLAIMER
                assert disc in voice.briefing_from_bundle(b, int(year), a)


def test_spanish_region_names_agree():
    assert voice.region_es("Temporal_Inf_L") == "el giro temporal inferior izquierdo"
    assert voice.region_es("OFClat_R") == "la corteza orbitofrontal lateral derecha"
    assert voice.region_es("Frontal_Inf_Oper_R") == "el giro frontal inferior derecho, parte opercular"
    from rewire import regions
    for n in regions.names():                       # every region has a real Spanish name
        assert "región" not in voice.region_es(n)
