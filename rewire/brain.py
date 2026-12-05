"""Unit 1: connectome + whole-brain simulation.

Contract:
    load_connectome() -> (Cmat (N,N), Dmat (N,N) in mm)
    healthy_node_params(seed) -> dict of per-region arrays
    simulate(Cmat, Dmat, node_params, ext_input, seconds, noise_seed) -> (t (n,), x (N, n)) at FS_OUT

Model: neurolib's Hopf (Stuart-Landau) network on neurolib's Dataset("hcp") (80 AAL2 cortical regions).
neurolib's HopfModel takes ONE scalar bifurcation parameter and frequency for all nodes, but the disease
needs values per region, so `_hopf_kernel` is a copy of neurolib's equations
(neurolib/models/hopf/timeIntegration.py: delayed coupling, OU noise on x and y, Euler-Maruyama,
external input added to dx/dt) with per-node parameters, plus Alexandersen et al. 2023's (Eq 2.6)
excitatory/inhibitory semi-axes a_i, b_i:
    dx/dt = x(lam - x^2/a^2 - y^2/b^2) - w*y*(a/b) + coupling + noise + ext
    dy/dt = y(lam - x^2/a^2 - y^2/b^2) + w*x*(b/a) + noise
With a = b = 1 this is exactly neurolib's Hopf. Coupling (config.COUPLING):
    "diffusive" (neurolib): K * sum_j C_ij (x_j(t - d_ij) - x_i)
    "tanh" (Alexandersen):  K * tanh(sum_j C_ij x_j(t - d_ij))
`check_against_neurolib()` shows the kernel matches HopfModel when every node gets the same values.

Units: time in ms, so w is in rad/ms (w = 2*pi*f_Hz/1000). Delays = fiber length (mm) / signalV (mm/ms).
"""
from __future__ import annotations

import logging

import numba
import numpy as np

from . import config


def load_connectome(name: str = config.CONNECTOME, conn_noise_sigma: float = 0.0,
                    seed: int = config.RNG_SEED) -> tuple[np.ndarray, np.ndarray]:
    """neurolib Dataset(name): Cmat (coupling) and Dmat (fiber lengths, mm). Diagonal zeroed, max(C) = 1.
    conn_noise_sigma > 0 multiplies edges by symmetric lognormal noise (Unit 7 cohort variation)."""
    from neurolib.utils.loadData import Dataset
    logging.disable(logging.WARNING)            # neurolib logs dataset loading at WARNING/INFO
    try:
        ds = Dataset(name)
    finally:
        logging.disable(logging.NOTSET)
    C = np.array(ds.Cmat, dtype=float)
    D = np.array(ds.Dmat, dtype=float)
    np.fill_diagonal(C, 0)
    np.fill_diagonal(D, 0)
    if conn_noise_sigma > 0:
        rng = np.random.default_rng(seed)
        noise = rng.lognormal(0, conn_noise_sigma, C.shape)
        C = C * (noise + noise.T) / 2
    C /= C.max()
    return C, D


def healthy_node_params(seed: int = config.RNG_SEED) -> dict:
    """Per-region parameters: freq_hz ~ N(10, 1) (Alexandersen), lam = bifurcation parameter,
    a/b = excitatory/inhibitory semi-axes (1 = healthy; disease.py changes them)."""
    rng = np.random.default_rng(seed)
    n = config.N_REGIONS
    return {
        "freq_hz": rng.normal(config.INTRINSIC_FREQ_HZ, config.ALPHA_SD_HZ, n),
        "lam": np.full(n, config.HOPF_A),
        "a": np.ones(n),
        "b": np.ones(n),
    }


@numba.njit(cache=True)
def _hopf_kernel(lam, w, ea, eb, C, Dndt, K, tanh_coupling, sigma, tau_ou, dt, n_steps, ext, x0, y0,
                 seed, ds_every):
    """Euler-Maruyama of the Hopf network with per-node lam, w, a (ea), b (eb). Returns x every ds_every steps.
    ext: (N, T) input added to dx/dt; T == 1 means constant, else ext[:, step]."""
    np.random.seed(seed)
    N = C.shape[0]
    buf = 1
    for i in range(N):
        for j in range(N):
            if Dndt[i, j] + 2 > buf:
                buf = Dndt[i, j] + 2
    xh = np.empty((N, buf))                     # ring buffer of past x for delayed coupling
    for i in range(N):
        xh[i, :] = x0[i]
    x = x0.copy()
    y = y0.copy()
    x_ou = np.zeros(N)
    y_ou = np.zeros(N)
    n_out = n_steps // ds_every
    out = np.empty((N, n_out))
    sqrt_dt = np.sqrt(dt)
    ext_T = ext.shape[1]
    xn = np.empty(N)
    yn = np.empty(N)
    for s in range(n_steps):
        cur = s % buf
        col = s if ext_T > 1 else 0
        for i in range(N):
            coup = 0.0
            if tanh_coupling:
                for j in range(N):
                    if C[i, j] != 0.0:
                        coup += C[i, j] * xh[j, (cur - Dndt[i, j]) % buf]
                coup = np.tanh(coup)
            else:
                for j in range(N):
                    if C[i, j] != 0.0:
                        coup += C[i, j] * (xh[j, (cur - Dndt[i, j]) % buf] - x[i])
            g = lam[i] - x[i] * x[i] / (ea[i] * ea[i]) - y[i] * y[i] / (eb[i] * eb[i])
            x_rhs = g * x[i] - w[i] * (ea[i] / eb[i]) * y[i] + K * coup + x_ou[i] + ext[i, col]
            y_rhs = g * y[i] + w[i] * (eb[i] / ea[i]) * x[i] + y_ou[i]
            xn[i] = x[i] + dt * x_rhs
            yn[i] = y[i] + dt * y_rhs
        for i in range(N):
            x[i] = xn[i]
            y[i] = yn[i]
            x_ou[i] += -x_ou[i] * dt / tau_ou + sigma * sqrt_dt * np.random.standard_normal()
            y_ou[i] += -y_ou[i] * dt / tau_ou + sigma * sqrt_dt * np.random.standard_normal()
        nxt = (s + 1) % buf
        for i in range(N):
            xh[i, nxt] = x[i]
        if (s + 1) % ds_every == 0:
            k = (s + 1) // ds_every - 1
            for i in range(N):
                out[i, k] = x[i]
    return out


def _delay_steps(Dmat: np.ndarray, dt_ms: float) -> np.ndarray:
    D = Dmat / config.SIGNAL_V_M_PER_S          # mm / (mm/ms) = ms, as neurolib computeDelayMatrix
    np.fill_diagonal(D, 0)
    return np.around(D / dt_ms).astype(np.int64)


def simulate(Cmat: np.ndarray, Dmat: np.ndarray, node_params: dict,
             ext_input: np.ndarray | None = None,
             seconds: float = config.SIM_SECONDS,
             noise_seed: int = config.RNG_SEED,
             K_gl: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Return (t, x) with x shaped (N, seconds*FS_OUT), transient NOT yet removed.

    ext_input: None, (N,) constant, or (N, n_steps) at DT_MS (see stim.plan_to_input), added to dx/dt.
    K_gl: override the global coupling (used by the 1f sweep); default config.K_GL.
    """
    n = Cmat.shape[0]
    dt = config.DT_MS
    n_steps = int(round(seconds * 1000 / dt))
    ds_every = int(round(1000 / (config.FS_OUT * dt)))
    if ext_input is None:
        ext = np.zeros((n, 1))
    else:
        ext = np.asarray(ext_input, dtype=np.float64)
        if ext.ndim == 1:
            ext = ext[:, None]
        elif ext.shape[1] < n_steps:            # pad a shorter input with zeros
            ext = np.pad(ext, ((0, 0), (0, n_steps - ext.shape[1])))
    n_ones = np.ones(n)
    lam = np.asarray(node_params["lam"], dtype=np.float64)
    ea = np.asarray(node_params.get("a", n_ones), dtype=np.float64)
    eb = np.asarray(node_params.get("b", n_ones), dtype=np.float64)
    w = 2 * np.pi * np.asarray(node_params["freq_hz"], dtype=np.float64) / 1000.0
    rng = np.random.default_rng(noise_seed)
    x0 = rng.normal(0, 0.01, n)
    y0 = rng.normal(0, 0.01, n)
    K = config.K_GL if K_gl is None else K_gl
    x = _hopf_kernel(lam, w, ea, eb, np.ascontiguousarray(Cmat, dtype=np.float64), _delay_steps(Dmat, dt),
                     float(K), config.COUPLING == "tanh", config.SIGMA_OU, config.TAU_OU_MS, dt, n_steps, ext, x0, y0,
                     int(noise_seed) % (2**32 - 1), ds_every)
    t = np.arange(x.shape[1]) / config.FS_OUT
    return t, x


def check_against_neurolib(seconds: float = 1.0) -> float:
    """Same uniform a, w, no noise: our kernel vs neurolib HopfModel. Returns max abs difference."""
    from neurolib.models.hopf import HopfModel
    C, D = load_connectome()
    n = C.shape[0]
    rng = np.random.default_rng(1)
    x0, y0 = rng.normal(0, 0.1, n), rng.normal(0, 0.1, n)
    m = HopfModel(Cmat=C, Dmat=D)
    m.params.update(duration=seconds * 1000, dt=config.DT_MS, a=0.05, w=0.0628, K_gl=0.1,
                    signalV=config.SIGNAL_V_M_PER_S, sigma_ou=0.0,
                    xs_init=x0[:, None], ys_init=y0[:, None])
    m.run()
    n_steps = int(round(seconds * 1000 / config.DT_MS))
    one = np.ones(n)
    ours = _hopf_kernel(np.full(n, 0.05), np.full(n, 0.0628), one, one, C, _delay_steps(D, config.DT_MS),
                        0.1, False, 0.0, 5.0, config.DT_MS, n_steps, np.zeros((n, 1)), x0, y0, 0, 1)
    return float(np.abs(ours - m.x[:, -n_steps:]).max())


if __name__ == "__main__":
    import time
    C, D = load_connectome()
    p = healthy_node_params()
    simulate(C, D, p, seconds=0.5)              # compile once
    t0 = time.perf_counter()
    t, x = simulate(C, D, p)
    print(f"Cmat {C.shape}, x {x.shape}, {time.perf_counter() - t0:.2f}s per sim "
          f"(K_gl={config.K_GL}, dt={config.DT_MS} ms, {config.SIM_SECONDS} s)")
