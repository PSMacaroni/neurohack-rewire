"""Unit 1f-1h: sweep K_gl (and the intrinsic mean frequency), time one sim, save results/healthy.npz.

    python scripts\\tune_healthy.py            # sweep, then save healthy.npz with the config values
    python scripts\\tune_healthy.py --save-only

Pick rule: whole-brain peak in 9.5-10.5 Hz (mean over seeds), then the most structure in FC
(corr of alpha-envelope FC with the connectome). Prints a table; copy the winner into config.py.
"""
from __future__ import annotations

import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rewire import brain, config, readouts  # noqa: E402

SEEDS = (0, 1, 2)
K_GRID = (0.015, 0.02, 0.025, 0.03, 0.035)
F0_GRID = (10.0, 10.5, 11.0)


def run_one(args):
    K, f0, seed = args
    C, D = brain.load_connectome()
    p = brain.healthy_node_params(seed=seed)
    p["freq_hz"] += f0 - config.INTRINSIC_FREQ_HZ
    _, x = brain.simulate(C, D, p, noise_seed=seed, K_gl=K)
    r = readouts.compute_readouts(x)
    iu = np.triu_indices_from(C, k=1)
    return K, f0, seed, r.peak_freq, r.fc[iu].mean(), np.corrcoef(r.fc[iu], C[iu])[0, 1]


def sweep():
    jobs = [(K, f0, s) for K in K_GRID for f0 in F0_GRID for s in SEEDS]
    with Pool(min(6, len(jobs))) as pool:
        rows = pool.map(run_one, jobs)
    rows = np.array(rows)
    print(f"{'K_gl':>6} {'f0':>5} {'peak Hz':>12} {'mean FC':>8} {'SC-FC r':>8}")
    best = None
    for K in K_GRID:
        for f0 in F0_GRID:
            m = rows[(rows[:, 0] == K) & (rows[:, 1] == f0)]
            pk, fc, scfc = m[:, 3].mean(), m[:, 4].mean(), m[:, 5].mean()
            ok = 9.5 <= pk <= 10.5
            print(f"{K:6.3f} {f0:5.1f} {pk:6.2f}+-{m[:, 3].std():.2f} {fc:8.3f} {scfc:8.2f} {'ok' if ok else ''}")
            if ok and (best is None or scfc > best[2]):
                best = (K, f0, scfc)
    print("best (K_gl, f0, SC-FC r):", best)


def time_sim(n=5) -> float:
    C, D = brain.load_connectome()
    p = brain.healthy_node_params()
    brain.simulate(C, D, p, seconds=0.5)           # compile
    t0 = time.perf_counter()
    for s in range(n):
        brain.simulate(C, D, p, noise_seed=s)
    return (time.perf_counter() - t0) / n


def save_healthy(n_seeds=5):
    """1h: average readouts over noise seeds -> results/healthy.npz, plus the spectrum figure."""
    C, D = brain.load_connectome()
    p = brain.healthy_node_params()
    rs, amps = [], []
    for s in range(n_seeds):
        _, x = brain.simulate(C, D, p, noise_seed=s)
        rs.append(readouts.compute_readouts(x))
        amps.append(readouts.drop_transient(x).std(axis=1))
    peaks = [r.peak_freq for r in rs]
    out = dict(
        peak_freq=np.mean(peaks), peak_freq_sd=np.std(peaks),
        peak_freq_regions=np.mean([r.peak_freq_regions for r in rs], 0),
        log_alpha_power=np.mean([r.log_alpha_power for r in rs], 0),
        amplitude=np.mean(amps, 0), fc=np.mean([r.fc for r in rs], 0),
        freqs=rs[0].freqs, psd_mean=np.mean([r.psd_mean for r in rs], 0),
        K_gl=config.K_GL, n_seeds=n_seeds,
    )
    config.RESULTS_DIR.mkdir(exist_ok=True)
    np.savez(config.RESULTS_DIR / "healthy.npz", **out)
    iu = np.triu_indices_from(C, k=1)
    print(f"healthy.npz: peak {out['peak_freq']:.2f} +- {out['peak_freq_sd']:.2f} Hz, "
          f"mean FC {out['fc'][iu].mean():.3f}, SC-FC r {np.corrcoef(out['fc'][iu], C[iu])[0, 1]:.2f}")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    config.FIG_DIR.mkdir(parents=True, exist_ok=True)
    f = out["freqs"]
    keep = f <= 40
    fig, ax = plt.subplots(figsize=(5, 3.2))
    ax.semilogy(f[keep], out["psd_mean"][keep], color="#1f5fa8")
    ax.axvspan(*config.ALPHA_BAND_HZ, color="#1f5fa8", alpha=0.1, label="alpha 8-12 Hz")
    ax.axvline(out["peak_freq"], color="k", lw=0.8, ls="--", label=f"peak {out['peak_freq']:.2f} Hz")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Mean power (model units)")
    ax.set_title(f"Healthy brain, 80 regions, {n_seeds} noise seeds")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(config.FIG_DIR / "healthy_spectrum.png", dpi=150)


if __name__ == "__main__":
    if "--save-only" not in sys.argv:
        sweep()
    print(f"t_sim = {time_sim():.2f} s per {config.SIM_SECONDS} s simulation (dt {config.DT_MS} ms)")
    save_healthy()
