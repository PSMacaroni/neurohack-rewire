"""E6: does the best move change with disease stage? (de Haan's "calm hubs early" idea)

From the overnight batch: per stage, the share of patients whose plan excites, calms, mixes, or gives no
stimulation, the most common main targets and rhythms, and per patient how the plan moves from year 18 to 24.

    python experiments\\e6_stage_shift.py

Writes results/e6_stage_shift.csv (per patient-stage), results/e6_transitions.csv, results/figures/e6_stage_shift.png.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import config, regions  # noqa: E402


def move(targets: list[dict]) -> str:
    signs = {t["sign"] for t in targets}
    return "none" if not targets else "mixed" if len(signs) > 1 else "excite" if 1 in signs else "calm"


def main():
    recs = [json.loads(p.read_text()) for p in sorted(config.PATIENT_DIR.glob("p*_y*.json"))]
    recs = [r for r in recs if "best" in r]
    if not recs:
        sys.exit("no cohort results yet")
    names = regions.names()
    rows = []
    for r in recs:
        t = r["best"]["targets"]
        main_t = max(t, key=lambda x: x["amplitude"]) if t else None
        rows.append({"patient_id": r["patient_id"], "year": r["year"], "move": move(t), "n_targets": len(t),
                     "main_target": names[main_t["region"]] if main_t else "none",
                     "waveform": main_t["waveform"] if main_t else "none", "J": r["J"],
                     "percent_restored": r["percent_restored"]})
    df = pd.DataFrame(rows).sort_values(["patient_id", "year"])
    df.to_csv(config.RESULTS_DIR / "e6_stage_shift.csv", index=False, float_format="%.4f")
    share = pd.crosstab(df.year, df.move, normalize="index")
    print("share of plans by move:\n", share.round(2).to_string())
    for year, g in df.groupby("year"):
        print(f"year {year}: top targets {g.main_target.value_counts().head(5).to_dict()}; "
              f"rhythms {g.waveform.value_counts().to_dict()}")
    years = sorted(df.year.unique())
    if len(years) == 2:
        w = df.pivot(index="patient_id", columns="year", values="move").dropna()
        tr = pd.crosstab(w[years[0]], w[years[1]]).rename_axis(index=f"year {years[0]}", columns=f"year {years[1]}")
        tr.to_csv(config.RESULTS_DIR / "e6_transitions.csv")
        print(f"moves from year {years[0]} to {years[1]} (rows -> columns), {len(w)} patients:\n{tr.to_string()}")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    order = [m for m in ("excite", "calm", "mixed", "none") if m in share.columns]
    colors = {"excite": "#d95f02", "calm": "#1b9e77", "mixed": "#7570b3", "none": "#bdbdbd"}
    fig, ax = plt.subplots(figsize=(5, 4))
    bottom = 0
    for m in order:
        ax.bar([str(y) for y in share.index], 100 * share[m], bottom=bottom, color=colors[m], label=m)
        bottom = bottom + 100 * share[m]
    ax.set(xlabel="disease year", ylabel="% of patients", title="Best move by stage")
    ax.legend(fontsize=8)
    fig.tight_layout()
    out = config.FIG_DIR / "e6_stage_shift.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
