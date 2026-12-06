"""Write a few 3D brain explorer figures to results/figures/brain3d_*.html and print pathway status per year.

    python scripts/preview_brain3d.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from rewire import brain3d, config, regions

P = brain3d.get_patient(brain3d.TEMPLATE_ID)
OUT = config.FIG_DIR
OUT.mkdir(parents=True, exist_ok=True)


def save(make, name):
    t0 = time.perf_counter()
    fig = make()
    dt = time.perf_counter() - t0
    path = OUT / f"brain3d_{name}.html"
    fig.write_html(path, include_plotlyjs="cdn")
    print(f"wrote {path.name}: figure built in {dt:.2f} s, {path.stat().st_size // 1024} KB")


print("template patient: pathways working / weakened / lost")
for y in range(0, config.YEARS + 1, config.YEAR_STEP):
    c = brain3d.pathway_state(P, y)["counts"]
    print(f"  year {y:2d}: {c['working']:4d} / {c['weakened']:4d} / {c['lost']:4d}")

brain3d.brain_mesh()                     # load the cortex mesh once (cached), so timings are per figure
save(lambda: brain3d.figure(brain3d.pathway_state(P, 0)), "y0")
save(lambda: brain3d.figure(brain3d.pathway_state(P, 0), detail="high", color_nodes_by="lobe"), "y0_high_lobes")
s24 = brain3d.pathway_state(P, 24)
save(lambda: brain3d.figure(s24, surface_by="damage"), "y24")
save(lambda: brain3d.figure(s24, color_nodes_by="tau", edge_status=("weakened", "lost"), hemisphere="left",
                            networks=["Default mode", "Memory / temporal"]), "y24_filtered")
prec = regions.indices_of(["Precuneus_L"])[0]
save(lambda: brain3d.figure(brain3d.pathway_state(P, 21), highlight_regions=[prec], only_highlight_pathways=True,
                            focus_camera=True), "y21_precuneus")
print(brain3d.pathway_table(brain3d.pathway_state(P, 21), [prec]).head(8).to_string())

t0 = time.perf_counter()
eff = brain3d.stim_effect(P, 18, prec, +1, 1.0, "steady")
print(f"stim_effect {time.perf_counter() - t0:.1f} s: {eff['plan_text']}")
top = np.argsort(-np.abs(eff["change_pct"]))[:5]
for i in top:
    print(f"  {regions.names()[i]:22s} {eff['change_pct'][i]:+6.1f}%")
print(f"  D {eff['D_before']:.2f} -> {eff['D_after']:.2f} ({eff['percent_restored']:.0f}% restored), "
      f"recall {eff['recall_before']:.2f} -> {eff['recall_after']:.2f}")
save(lambda: brain3d.figure(brain3d.pathway_state(P, 18), stim=eff, activity=eff["treated"]), "y18_stim_precuneus")
eff24 = brain3d.stim_effect(P, 24, prec, +1, 1.0, "steady")      # pulse slows on weakened pathways
save(lambda: brain3d.figure(brain3d.pathway_state(P, 24), stim=eff24, activity=eff24["treated"]),
     "y24_stim_precuneus")
