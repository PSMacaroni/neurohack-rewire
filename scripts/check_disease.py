"""Unit 2h checks: run one patient 0 -> 30 years and simulate the brain at every snapshot.

    python scripts\\check_disease.py                 # template patient, config gamma
    python scripts\\check_disease.py --gamma 0 0.02 0.2   # 2h.5 caveat check: slowing vs edge loss

Prints a table (peak Hz, hyperactivity by lobe, damage) and saves results/figures/disease_*.png.
"""
from __future__ import annotations

import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rewire import brain, config, disease, readouts, regions  # noqa: E402
from rewire.types import PatientParams  # noqa: E402

LOBES = ("frontal", "limbic", "temporal", "parietal", "occipital")


def lobe_of(name: str) -> str:
    if name.startswith(("Temporal", "Fusiform", "Heschl")):
        return "temporal"
    if name.startswith(("Parietal", "SupraMarginal", "Angular", "Precuneus", "Postcentral", "Paracentral")):
        return "parietal"
    if name.startswith(("Calcarine", "Cuneus", "Lingual", "Occipital")):
        return "occipital"
    if name.startswith(("Cingulate", "Insula")):
        return "limbic"
    return "frontal"


def sim_snapshot(args):
    gamma, i, seeds = args
    config.GAMMA_EDGE = gamma
    C, D = brain.load_connectome()
    snap = disease.progress(PatientParams(0, 0), C)[i]
    hp = brain.healthy_node_params()
    npar = disease.snapshot_to_node_params(snap, hp)
    healthy_amp = np.load(config.RESULTS_DIR / "healthy.npz")["amplitude"]
    out = []
    for s in seeds:
        _, x = brain.simulate(snap.W, D, npar, noise_seed=s)
        r = readouts.compute_readouts(x, healthy_amplitude=healthy_amp)
        out.append((r.peak_freq, r.peak_freq_regions, r.hyperactivity, r.log_alpha_power))
    return gamma, snap, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gamma", type=float, nargs="+", default=[config.GAMMA_EDGE])
    ap.add_argument("--seeds", type=int, default=2)
    args = ap.parse_args()
    names = regions.names()
    lobe = np.array([lobe_of(n) for n in names])
    n_snap = config.YEARS // config.YEAR_STEP + 1
    jobs = [(g, i, tuple(range(args.seeds))) for g in args.gamma for i in range(n_snap)]
    with Pool(6) as pool:
        res = pool.map(sim_snapshot, jobs)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    config.FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for g in args.gamma:
        rows = [(s, o) for gg, s, o in res if gg == g]
        years = np.array([s.year for s, _ in rows])
        peak = np.array([np.mean([o[0] for o in out]) for _, out in rows])
        hyper = np.array([np.mean([o[2] for o in out], 0) for _, out in rows])     # (T, N)
        print(f"\n=== gamma = {g} ===")
        print("year  peakHz  " + " ".join(f"{l[:5]:>6}" for l in LOBES) + "   q_beta q_tau  a_mean  W_left")
        C0 = rows[0][0].W.sum()
        for (s, _), y, pk, h in zip(rows, years, peak, hyper):
            lob = " ".join(f"{h[lobe == l].mean():6.2f}" for l in LOBES)
            print(f"{y:4.0f}  {pk:6.2f}  {lob}   {s.q_beta.mean():6.2f} {s.q_tau.mean():5.2f}  "
                  f"{s.a.mean():6.2f}  {s.W.sum() / C0:6.2f}")
        axes[0].plot(years, peak, marker="o", label=f"gamma {g}")
        if g == args.gamma[0]:
            for l in LOBES:
                axes[1].plot(years, hyper[:, lobe == l].mean(1), marker=".", label=l)
            axes[2].plot(years, [s.q_beta.mean() for s, _ in rows], label="amyloid damage")
            axes[2].plot(years, [s.q_tau.mean() for s, _ in rows], label="tau damage")
    axes[0].set(xlabel="Years", ylabel="Whole-brain peak (Hz)", title="Alpha peak")
    axes[1].axhline(1, color="k", lw=0.6, ls="--")
    axes[1].set(xlabel="Years", ylabel="Amplitude / healthy", title=f"Activity by lobe (gamma {args.gamma[0]})")
    axes[2].set(xlabel="Years", ylabel="Mean damage (0-1)", title="Damage")
    for ax in axes:
        ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(config.FIG_DIR / "disease_progression.png", dpi=150)
    print(f"\nsaved {config.FIG_DIR / 'disease_progression.png'}")


if __name__ == "__main__":
    main()
