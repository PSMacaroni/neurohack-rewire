"""Write 3D brain explorer figures to results/figures/brain3d_*.html, print pathway and tract status per year,
and time each figure build.

    python scripts/preview_brain3d.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from rewire import brain3d, config, regions

OUT = config.FIG_DIR
OUT.mkdir(parents=True, exist_ok=True)
T = brain3d.get_patient(brain3d.TEMPLATE_ID)
DEMO = brain3d.get_patient(brain3d.demo_patient_ids()[0]) if brain3d.demo_patient_ids() else T


def save(make, name, **html):
    t0 = time.perf_counter()
    fig = make()
    dt = time.perf_counter() - t0
    path = OUT / f"brain3d_{name}.html"
    fig.write_html(path, include_plotlyjs="cdn", auto_play=False, **html)
    print(f"wrote {path.name}: figure built in {dt:.2f} s, {path.stat().st_size // 1024} KB")


print("template patient: pathways working / weakened / lost")
for y in range(0, config.YEARS + 1, config.YEAR_STEP):
    c = brain3d.pathway_state(T, y)["counts"]
    print(f"  year {y:2d}: {c['working']:4d} / {c['weakened']:4d} / {c['lost']:4d}")
print("template patient: tract strength, % of healthy (mean of both sides)")
tr = {y: brain3d.tract_state(brain3d.pathway_state(T, y)).groupby("tract")["pct"].mean()
      for y in range(0, config.YEARS + 1, config.YEAR_STEP)}
for t in tr[0].index:
    print(f"  {t:13s} " + " ".join(f"{tr[y][t]:5.1f}" for y in tr))
m = brain3d.memory_state(T, 24)
print(f"memory regions {config.MEMORY_REGIONS}; recall at year 24: {m['recall']:.2f} vs healthy {m['recall_healthy']:.2f}")

brain3d.brain_mesh()                     # load the cortex mesh once (cached), so timings are per figure
for y in range(0, config.YEARS + 1, config.YEAR_STEP):
    brain3d.pathway_state(DEMO, y)        # the tab precomputes every snapshot too
prec = regions.indices_of(["Precuneus_L"])[0]
s21 = brain3d.pathway_state(T, 21)
save(lambda: brain3d.figure(brain3d.pathway_state(T, 0)), "y0")
save(lambda: brain3d.figure(brain3d.pathway_state(T, 0), detail="high", color_nodes_by="lobe", tracts="all"),
     "y0_high_lobes_all_tracts")
save(lambda: brain3d.figure(brain3d.pathway_state(DEMO, 18), surface_by="disease",
                            activity=brain3d.activity_at(DEMO, 18), memory=brain3d.memory_state(DEMO, 18)),
     "demo_y18_amyloid_hyperactive")
save(lambda: brain3d.figure(brain3d.pathway_state(DEMO, 24), surface_by="disease",
                            memory=brain3d.memory_state(DEMO, 24)), "demo_y24")
save(lambda: brain3d.figure(brain3d.pathway_state(T, 24), color_nodes_by="tau", edge_status=("weakened", "lost"),
                            hemisphere="left", networks=["Default mode", "Memory / temporal"], color_mode="bins"),
     "y24_filtered_bins")
save(lambda: brain3d.figure(s21, view="memory", memory=brain3d.memory_state(T, 21),
                            tracts=["phc_cingulum", "cingulum", "dmn"]), "y21_memory_circuit")
save(lambda: brain3d.figure(s21, highlight_tract="uncinate"), "y21_highlight_uncinate")
save(lambda: brain3d.figure(s21, highlight_regions=[prec], only_highlight_pathways=True, focus_camera=True),
     "y21_precuneus")
save(lambda: brain3d.figure(s21, stim_region=prec, view="lateral"), "y21_field_preview_precuneus")
print(brain3d.pathway_table(s21, [prec]).head(5).to_string())

t0 = time.perf_counter()
eff = brain3d.stim_effect(T, 18, prec, +1, 1.0, "steady")
print(f"stim_effect {time.perf_counter() - t0:.1f} s: {eff['plan_text']}")
for i in np.argsort(-np.abs(eff["change_pct"]))[:5]:
    print(f"  {regions.names()[i]:22s} {eff['change_pct'][i]:+6.1f}%")
print(f"  D {eff['D_before']:.2f} -> {eff['D_after']:.2f} ({eff['percent_restored']:.0f}% restored), "
      f"recall {eff['recall_before']:.2f} -> {eff['recall_after']:.2f}, "
      f"reactivated regions: {[regions.names()[i] for i in eff['reactivated_regions']]}")
save(lambda: brain3d.figure(brain3d.pathway_state(T, 18), stim=eff), "y18_stim_precuneus")
save(lambda: brain3d.decline_figure(DEMO), "decline_demo")
save(lambda: brain3d.compare_figure(DEMO, 24, surface_by="disease", memory=brain3d.memory_state(DEMO, 24)),
     "compare_y24", post_script=brain3d.COMPARE_LINK_JS)       # the two cameras turn together in the HTML file
save(lambda: brain3d.decline_figure(DEMO, orbit=True), "orbit_decline")
