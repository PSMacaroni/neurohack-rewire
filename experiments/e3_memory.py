"""E3 companion: what the plans do for MEMORY, and the overall score J, on the held-out cohort patients.

E3's figure shows % of the healthy rhythm restored. At year 24, after tau reaches the memory regions, the plans
win mainly by restoring recall, which that figure can't show. This one uses the same files and the same judge
seeds (rows of results/patients/*.json, test split): per method, recall and J, mean over judge seeds per patient.

    python experiments/e3_memory.py

Writes results/e3_memory_cohort.csv and results/figures/e3_memory_cohort.png. Analysis only, no simulation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import cohort, config  # noqa: E402

METHODS = ["optimized", "no_treatment", "global_40hz", "precuneus", "dlpfc"]
LABELS = ["personalized", "none", "40 Hz all", "precuneus", "DLPFC"]


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    test = set(cohort.split_ids(cohort.make_cohort())["test"])
    recs = [r for r in (json.loads(p.read_text()) for p in sorted(config.PATIENT_DIR.glob("p*_y*.json")))
            if r.get("patient_id") in test and "rows" in r]
    long = pd.DataFrame([{"patient_id": r["patient_id"], "year": r["year"], **row} for r in recs for row in r["rows"]])
    per = long.groupby(["year", "patient_id", "method"], as_index=False)[["J", "recall", "percent_restored"]].mean()
    meta = pd.DataFrame([{"patient_id": r["patient_id"], "year": r["year"], "recall_healthy": r["recall_healthy"],
                          "recall_untreated": r["recall_untreated"]} for r in recs])
    return per, meta


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy.stats import wilcoxon
    per, meta = load()
    rows = []
    for year, g in per.groupby("year"):
        w = g.pivot(index="patient_id", columns="method", values="recall")
        wj = g.pivot(index="patient_id", columns="method", values="J")
        for m in METHODS:
            d = w["optimized"] - w[m] if m != "optimized" else None
            p = wilcoxon(d).pvalue if d is not None and len(d) > 1 and np.any(d != 0) else np.nan
            rows.append({"year": year, "method": m, "n": len(w), "median_recall": w[m].median(),
                         "median_J": wj[m].median(),
                         "opt_recall_higher_in": int((d > 0).sum()) if d is not None else np.nan,
                         "p_recall_bonferroni": min(1.0, p * 4) if d is not None and not np.isnan(p) else np.nan})
    summ = pd.DataFrame(rows)
    summ.to_csv(config.RESULTS_DIR / "e3_memory_cohort.csv", index=False, float_format="%.4f")
    print(summ.round(4).to_string(index=False))

    years = sorted(per.year.unique())
    fig, axes = plt.subplots(2, len(years), figsize=(5.6 * len(years), 7.4), squeeze=False)
    colors = ["#d95f02"] + ["#9e9e9e"] * (len(METHODS) - 1)
    for k, year in enumerate(years):
        g = per[per.year == year]
        mh = meta[meta.year == year].recall_healthy.median()
        for row, (col, ylab) in enumerate((("recall", "memory recall (0-1)"), ("J", "score J (1 = untreated; lower is better)"))):
            ax = axes[row][k]
            data = [g[g.method == m][col].to_numpy() for m in METHODS]
            bp = ax.boxplot(data, patch_artist=True, widths=0.6)
            for patch, c in zip(bp["boxes"], colors):
                patch.set_facecolor(c)
            for j, d in enumerate(data):
                ax.scatter(np.full(len(d), j + 1) + np.linspace(-0.12, 0.12, len(d)), d, s=10, c="k", zorder=3)
            ax.set_xticks(range(1, len(METHODS) + 1), LABELS)
            ax.set_ylabel(ylab)
            if col == "recall":
                ax.axhline(mh, c="#1b9e77", ls="--", lw=1, label=f"healthy ({mh:.2f})")
                ax.legend(fontsize=8, loc="lower right")
                s = summ[(summ.year == year)]
                o = s[s.method == "optimized"].median_recall.iloc[0]
                u = s[s.method == "no_treatment"].median_recall.iloc[0]
                ax.set_title(f"Year {year}: recall {u:.2f} untreated → {o:.2f} personalized (median)", fontsize=10)
            else:
                ax.axhline(1, c="k", lw=0.6)
                s = summ[(summ.year == year)]
                ax.set_title(f"Year {year}: J {s[s.method == 'optimized'].median_J.iloc[0]:.2f} personalized vs "
                             f"≥ {s[s.method != 'optimized'].median_J.min():.2f} for any fixed plan", fontsize=10)
    fig.suptitle(f"E3 companion: memory and overall score, {per.patient_id.nunique()} held-out cohort patients "
                 "(judge seeds the optimizer never saw)", fontsize=10)
    fig.tight_layout()
    out = config.FIG_DIR / "e3_memory_cohort.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
