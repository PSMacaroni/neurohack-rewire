"""E5: do hubs matter?

For each scalp-reachable region: its hub score (strength = sum of its healthy connectome weights) vs
(a) how often the optimizer picks it as a patient's main target, and (b) its stage-1 benefit: the mean over
patients of the best D improvement any single plan on that region gives in the scan (1 - D, best sign and
strength). Spearman r per stage (Luppi et al. found r = 0.434 between degree and benefit).

    python experiments\\e5_hubs.py

Reads results/patients/ (overnight batch). Writes results/e5_hubs.csv, results/figures/e5_hubs.png.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import brain, config, regions  # noqa: E402


def load() -> list[dict]:
    recs = (json.loads(p.read_text()) for p in sorted(config.PATIENT_DIR.glob("p*_y*.json")))
    return [r for r in recs if "scan" in r]


def main():
    recs = load()
    if not recs:
        sys.exit("no cohort results yet")
    C, _ = brain.load_connectome()
    strength = C.sum(1)
    names = regions.names()
    allowed = regions.allowed_regions()
    rows = []
    for year in sorted({r["year"] for r in recs}):
        rs = [r for r in recs if r["year"] == year]
        picks = pd.Series([max(r["best"]["targets"], key=lambda t: t["amplitude"])["region"]
                           for r in rs if r["best"]["targets"]]).value_counts()
        gain = pd.concat([pd.DataFrame(r["scan"]).assign(gain=lambda d: 1 - d.D).groupby("region").gain.max()
                          for r in rs], axis=1).mean(axis=1)
        for i in allowed:
            rows.append({"year": year, "region": i, "name": names[i], "strength": strength[i],
                         "times_picked": int(picks.get(i, 0)), "mean_best_D_gain": gain.get(i, np.nan),
                         "n_patients": len(rs)})
    df = pd.DataFrame(rows)
    df.to_csv(config.RESULTS_DIR / "e5_hubs.csv", index=False, float_format="%.4f")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    years = sorted(df.year.unique())
    fig, axes = plt.subplots(1, len(years), figsize=(5.5 * len(years), 4.2), squeeze=False)
    for ax, year in zip(axes[0], years):
        g = df[df.year == year]
        r_gain = spearmanr(g.strength, g.mean_best_D_gain, nan_policy="omit").statistic
        r_pick = spearmanr(g.strength, g.times_picked).statistic
        ax.scatter(g.strength, 100 * g.mean_best_D_gain, s=12 + 8 * g.times_picked, c="#d95f02", alpha=0.7)
        for _, row in g.nlargest(4, "mean_best_D_gain").iterrows():
            ax.annotate(row["name"], (row.strength, 100 * row.mean_best_D_gain), fontsize=7)
        ax.set(xlabel="hub score (connection strength)", ylabel="mean best D improvement, % (single target)",
               title=f"Year {year}: hub vs benefit r = {r_gain:.2f}, hub vs picked r = {r_pick:.2f}\n"
                     f"(Spearman; dot size = times picked; {g.n_patients.iloc[0]} patients)")
        ax.title.set_fontsize(9)
        print(f"year {year}: Spearman hub score vs benefit {r_gain:.3f}, vs times picked {r_pick:.3f} "
              f"({g.n_patients.iloc[0]} patients)")
    fig.tight_layout()
    out = config.FIG_DIR / "e5_hubs.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
