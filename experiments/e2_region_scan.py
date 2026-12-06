"""E2: where does stimulation help at all?

Reads the single-region scans E3 saved (results/e3/scan_p<id>_y<year>.csv: every scalp-reachable region,
excite and calm, 3 amplitudes, scored by J; untreated J = 1, lower is better). Plots the best J per
region, excite vs calm, for one patient per stage, and counts across all scanned patients how often
each region is in the top 5.

    python experiments\\e2_region_scan.py              # first scanned patient
    python experiments\\e2_region_scan.py --patient 12

Writes results/figures/e2_region_scan.png and results/e2_top_regions.csv.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import config  # noqa: E402

SCANS = config.RESULTS_DIR / "e3"
SHOW = 15


def load_scans() -> pd.DataFrame:
    frames = []
    for p in sorted(SCANS.glob("scan_p*_y*.csv")):
        pid, year = p.stem[len("scan_p"):].split("_y")
        frames.append(pd.read_csv(p).assign(patient_id=int(pid), year=int(year)))
    if not frames:
        sys.exit("no scans yet: run experiments/e3_vs_baselines.py first")
    return pd.concat(frames, ignore_index=True)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ap = argparse.ArgumentParser()
    ap.add_argument("--patient", type=int, default=None)
    a = ap.parse_args()
    df = load_scans()
    pid = a.patient if a.patient is not None else int(df.patient_id.min())
    years = sorted(df.year.unique())

    fig, axes = plt.subplots(1, len(years), figsize=(6 * len(years), 5), squeeze=False)
    for ax, year in zip(axes[0], years):
        g = df[(df.patient_id == pid) & (df.year == year)]
        best = g.groupby(["name", "sign"]).J.min().unstack("sign")
        order = best.min(axis=1).nsmallest(SHOW).index[::-1]
        y = range(len(order))
        ax.barh([i + 0.2 for i in y], best.loc[order, 1] - 1, height=0.4, color="#d95f02", label="excite")
        ax.barh([i - 0.2 for i in y], best.loc[order, -1] - 1, height=0.4, color="#1b9e77", label="calm")
        ax.set_yticks(list(y), order, fontsize=8)
        ax.axvline(0, c="k", lw=0.6)
        ax.axvspan(-2 * config.NOISE_FLOOR_D, 2 * config.NOISE_FLOOR_D, color="#eeeeee", zorder=0)
        top, gain = best.min(axis=1).idxmin(), best.min(axis=1).min() - 1
        head = f"best single target is {top}" if gain < 0 else "no single target beats no treatment"
        ax.set_title(f"Year {year}: {head}\n(patient {pid}; left = better)", fontsize=10)
        ax.set_xlabel("change in score J vs no treatment (best of 3 strengths)")
        ax.legend(loc="lower left", fontsize=8)
    fig.suptitle("Where one target helps: top 15 regions; grey band = within 2x noise", fontsize=10)
    fig.tight_layout()
    out = config.FIG_DIR / "e2_region_scan.png"
    fig.savefig(out, dpi=150)

    per = df.groupby(["year", "patient_id", "name", "sign"], as_index=False).J.min()
    per["rank"] = per.groupby(["year", "patient_id"]).J.rank(method="first")
    top5 = (per[per["rank"] <= 5].assign(move=lambda d: d.sign.map({1: "excite", -1: "calm"}))
            .groupby(["year", "name", "move"]).size().rename("patients_in_top5").reset_index()
            .sort_values(["year", "patients_in_top5"], ascending=[True, False]))
    top5.to_csv(config.RESULTS_DIR / "e2_top_regions.csv", index=False)
    n = per.groupby("year").patient_id.nunique().to_dict()
    for year, g in top5.groupby("year"):
        print(f"year {year} ({n[year]} patients), most common top-5 targets:")
        print(g.head(6).to_string(index=False))
    print(f"saved {out}")


if __name__ == "__main__":
    main()
