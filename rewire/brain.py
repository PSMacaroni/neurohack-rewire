"""Unit 1: connectome + whole-brain simulation.

Contract:
    load_connectome() -> (Cmat (N,N), Dmat (N,N) in mm)
    healthy_node_params(seed) -> dict of per-region arrays
    simulate(Cmat, Dmat, node_params, ext_input, seconds, noise_seed) -> (t (n,), x (N, n)) at FS_OUT

STUB(Unit1): everything below returns fake but correctly shaped data so other lanes can work.
Replace with neurolib HopfModel (brief 1a-1h). Keep the signatures.
"""
from __future__ import annotations

import numpy as np

from . import config


def load_connectome(name: str = config.CONNECTOME, conn_noise_sigma: float = 0.0,
                    seed: int = config.RNG_SEED) -> tuple[np.ndarray, np.ndarray]:
    """TODO(Unit1a): from neurolib.utils.loadData import Dataset; ds = Dataset(name)
    Cmat = ds.Cmat, Dmat = ds.Dmat; zero diagonal; normalize max to 1.
    conn_noise_sigma > 0 -> multiply edges by symmetric lognormal noise (Unit 7)."""
    rng = np.random.default_rng(seed)
    n = config.N_REGIONS
    C = rng.random((n, n)) ** 4                      # STUB: sparse-ish random weights
    C = (C + C.T) / 2
    np.fill_diagonal(C, 0)
    if conn_noise_sigma > 0:
        noise = rng.lognormal(0, conn_noise_sigma, (n, n))
        C = C * (noise + noise.T) / 2
    C /= C.max()
    D = 20 + 100 * rng.random((n, n))
    D = (D + D.T) / 2
    np.fill_diagonal(D, 0)
    return C, D


def healthy_node_params(seed: int = config.RNG_SEED) -> dict:
    """Per-region parameters for the healthy brain. TODO(Unit1d): real Hopf params."""
    rng = np.random.default_rng(seed)
    n = config.N_REGIONS
    freqs = rng.normal(config.ALPHA_TARGET_HZ, config.ALPHA_SD_HZ, n)
    return {
        "freq_hz": freqs,
        "a": np.full(n, config.HOPF_A),        # bifurcation parameter
        "excitability": np.ones(n),            # 1 = healthy; disease mapping (1e) changes this
    }


def simulate(Cmat: np.ndarray, Dmat: np.ndarray, node_params: dict,
             ext_input: np.ndarray | None = None,
             seconds: float = config.SIM_SECONDS,
             noise_seed: int = config.RNG_SEED) -> tuple[np.ndarray, np.ndarray]:
    """Return (t, x) with x shaped (N, seconds*FS_OUT), transient NOT yet removed.

    ext_input: (N, n_steps_at_DT) or None. See stim.plan_to_input.
    STUB: noisy sines whose amplitude follows excitability and the mean stimulation input,
    and whose frequency slows when excitability drops. Fake, but it reacts to inputs.
    """
    rng = np.random.default_rng(noise_seed)
    n = Cmat.shape[0]
    n_samp = int(seconds * config.FS_OUT)
    t = np.arange(n_samp) / config.FS_OUT
    exc = node_params.get("excitability", np.ones(n))
    stim_mean = np.zeros(n)
    if ext_input is not None:
        stim_mean = ext_input.mean(axis=1) if ext_input.ndim == 2 else ext_input
    drive = np.clip(exc + 0.5 * stim_mean + 0.1 * (Cmat @ exc) / max(Cmat.sum(1).mean(), 1e-9), 0.05, None)
    f = node_params["freq_hz"] * (0.8 + 0.2 * np.clip(drive, 0, 1.5))
    phase = rng.uniform(0, 2 * np.pi, n)
    x = drive[:, None] * np.sin(2 * np.pi * f[:, None] * t[None, :] + phase[:, None])
    x += config.SIGMA_OU * 10 * rng.standard_normal((n, n_samp))
    return t, x


if __name__ == "__main__":
    import time
    C, D = load_connectome()
    p = healthy_node_params()
    t0 = time.perf_counter()
    t, x = simulate(C, D, p)
    print(f"Cmat {C.shape}, x {x.shape}, {time.perf_counter() - t0:.2f}s per sim (STUB)")
