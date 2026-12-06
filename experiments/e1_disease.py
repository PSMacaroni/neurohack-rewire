"""E1: does our disease model behave like the paper (Alexandersen et al. 2023)?

One template patient, years 0 -> 30, an untreated brain simulation at every 3-year snapshot (several noise
seeds), plus held-out cohort patients as thin lines to show the spread between patients. Expected from the
paper: amyloid first, then tau; activity rises (hyperactivity) and then collapses; the alpha rhythm slows.

    python experiments/e1_disease.py                 # template x 3 seeds + 8 test patients (~120 sims)
    python experiments/e1_disease.py --workers 2 --patients 0

Outputs: results/e1_disease.csv (one row per patient, seed, year), results/figures/e1_disease.png.
"""
from __future__ import annotations

import os  # one thread per worker process: OpenBLAS/numba pools otherwise spin ~17 threads each
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import brain, cohort, config, disease, memory, readouts  # noqa: E402
from rewire.types import PatientParams  # noqa: E402

TEMPLATE = -1      # patient_id used in the CSV for the template patient (PatientParams(0, 0), no variation)


def run_patient(job) -> list[dict]:
    pid, seeds = job
    p = PatientParams(0, 0) if pid == TEMPLATE else cohort.make_cohort()[pid]
    C, D = brain.load_connectome(conn_noise_sigma=p.conn_noise_sigma, seed=p.seed)
    hp = brain.healthy_node_params(seed=p.seed)
    mem = memory.HopfieldMemory(seed=p.seed)
    rows = []
    for s in seeds:
        _, x = brain.simulate(C, D, hp, noise_seed=s)
        healthy_amp = readouts.drop_transient(x).std(axis=1)
        for snap in disease.progress(p, C):
            _, x = brain.simulate(snap.W, D, disease.snapshot_to_node_params(snap, hp), noise_seed=s)
            r = readouts.compute_readouts(x, healthy_amplitude=healthy_amp)
            d = memory.memory_damage(snap)
            rows.append({"patient_id": pid, "seed": s, "year": snap.year, "peak_hz": r.peak_freq,
                         "cog_hz": r.cog_freq, "hyperactivity": float(np.mean(r.hyperactivity)),
                         "hyper_max": float(np.max(r.hyperactivity)), "amyloid": float(snap.q_beta.mean()),
                         "tau": float(snap.q_tau.mean()), "edges_left": float(snap.W.sum() / C.sum()),
                         "memory_d": d, "recall": mem.recall_score(d, 1.0, p.seed)})
    return rows


def plot(df: pd.DataFrame) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = df[df.patient_id == TEMPLATE].groupby("year").agg(["mean", "std"])
    others = df[df.patient_id != TEMPLATE]
    yrs = t.index.to_numpy()
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))

    def band(a, col, color, label):
        m, s = t[col]["mean"].to_numpy(), t[col]["std"].fillna(0).to_numpy()
        a.plot(yrs, m, "-o", color=color, lw=2.2, ms=4, label=label, zorder=3)
        a.fill_between(yrs, m - s, m + s, color=color, alpha=0.2, lw=0)

    def thin(a, col, color):
        for _, g in others.groupby("patient_id"):
            a.plot(g.year, g[col], color=color, lw=0.8, alpha=0.35, zorder=1)

    thin(ax[0], "cog_hz", "#7570b3")
    band(ax[0], "cog_hz", "#7570b3", "alpha centre of gravity")
    band(ax[0], "peak_hz", "#1b9e77", "spectral peak (drops to theta once alpha fades)")
    f0, f30 = t["cog_hz"]["mean"].iloc[0], t["cog_hz"]["mean"].iloc[-1]
    ax[0].set_title(f"The alpha rhythm slows: {f0:.1f} Hz → {f30:.1f} Hz", fontsize=10)
    ax[0].set_ylabel("Hz")

    thin(ax[1], "hyperactivity", "#d95f02")
    band(ax[1], "hyperactivity", "#d95f02", "mean activity / healthy")
    ax[1].axhline(1, c="k", lw=0.6)
    hm = t["hyperactivity"]["mean"]
    ax[1].set_title(f"Activity rises to x{hm.max():.1f} (year {hm.idxmax():.0f}), then collapses to x{hm.iloc[-1]:.1f}",
                    fontsize=10)
    ax[1].set_ylabel("mean amplitude vs healthy (1 = healthy)")

    band(ax[2], "amyloid", "#e7298a", "amyloid damage (mean)")
    band(ax[2], "tau", "#66a61e", "tau damage (mean)")
    band(ax[2], "recall", "#e6ab02", "memory recall")
    thin(ax[2], "recall", "#e6ab02")
    yr_a = yrs[np.argmax(t["amyloid"]["mean"].to_numpy() > 0.2)]
    tau = t["tau"]["mean"].to_numpy()
    yr_t = yrs[np.argmax(tau > 0.2)] if (tau > 0.2).any() else np.nan
    ax[2].set_title(f"Amyloid first (year {yr_a:.0f}), tau later (year {yr_t:.0f}), then memory falls",
                    fontsize=10)
    ax[2].set_ylim(-0.02, 1.02)
    for a in ax:
        a.set_xlabel("disease year")
        a.legend(fontsize=8, loc="best")
    n = others.patient_id.nunique()
    fig.suptitle(f"E1: simulated disease course. Thick: template patient (mean ± SD over "
                 f"{df[df.patient_id == TEMPLATE].seed.nunique()} noise seeds); thin: {n} held-out cohort patients",
                 fontsize=10)
    fig.tight_layout()
    out = config.FIG_DIR / "e1_disease.png"
    fig.savefig(out, dpi=150)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--patients", type=int, default=8, help="held-out cohort patients shown as thin lines")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--plot-only", action="store_true")
    a = ap.parse_args()
    csv = config.RESULTS_DIR / "e1_disease.csv"
    if not a.plot_only:
        test = cohort.split_ids(cohort.make_cohort())["test"][:a.patients]
        jobs = [(TEMPLATE, (s,)) for s in range(a.seeds)] + [(pid, (cohort.make_cohort()[pid].seed,)) for pid in test]
        with Pool(min(a.workers, len(jobs))) as pool:
            rows = [r for rs in pool.map(run_patient, jobs) for r in rs]
        pd.DataFrame(rows).to_csv(csv, index=False, float_format="%.4f")
    df = pd.read_csv(csv)
    print(df[df.patient_id == TEMPLATE].groupby("year")[["cog_hz", "peak_hz", "hyperactivity", "amyloid", "tau",
                                                         "recall"]].mean().round(3).to_string())
    print(f"saved {plot(df)}")


if __name__ == "__main__":
    main()
