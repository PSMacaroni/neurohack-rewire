"""Unit 2: amyloid/tau spread + damage -> model parameters (Alexandersen et al. 2023).

Contract:
    progress(patient, Cmat) -> list[Snapshot]     one per YEAR_STEP from 0..YEARS
    snapshot_to_node_params(snap, healthy_params) -> node_params for brain.simulate

Two clocks: disease in YEARS (cheap Euler ODE, dt = DISEASE_DT_YEARS), brain activity in ms
(brain.simulate runs only at the snapshots). Nothing here knows about milliseconds.

Per region i (u amyloid, v tau, T = toxic; L = D - W, the graph Laplacian of the current weights):
    du/dt  = -rho L u  + k0 - k1 u - k2 u uT
    duT/dt = -rho L uT - k1T uT + k2 u uT
    dv/dt  = -rho L v  + k3 - k4 v - k5 v vT - k6 uT v vT
    dvT/dt = -rho L vT - k4T vT + k5 v vT + k6 uT v vT
    dq_beta/dt = k_beta uT (1 - q_beta)        dq_tau/dt = k_tau vT (1 - q_tau)
    da/dt = [c_beta q_beta (a_max - a) - c_tau q_tau] (a - a_min)
    db/dt = -c_beta2 q_beta (b - b_min)
    dw_ij/dt = -gamma (q_tau_i + q_tau_j) w_ij      (paper: additive; ours multiplicative, see config)
a, b are the excitatory/inhibitory semi-axes of each region's Hopf oscillator (brain.py).
Fallback: raj_diffusion (brief 2i).
"""
from __future__ import annotations

import numpy as np

from . import config, regions
from .types import PatientParams, Snapshot


def laplacian(W: np.ndarray) -> np.ndarray:
    return np.diag(W.sum(axis=1)) - W


def raj_diffusion(W: np.ndarray, seed_idx: list[int], rho: float, years: float,
                  dt: float = config.DISEASE_DT_YEARS) -> np.ndarray:
    """Fallback 2i: dx/dt = -rho L x, returns cumulative load per region (N,)."""
    L = laplacian(W)
    x = np.zeros(W.shape[0])
    x[seed_idx] = 1.0
    cum = np.zeros_like(x)
    for _ in range(int(years / dt)):
        x = x - dt * rho * (L @ x)
        cum += x * dt
    return cum


def seed_indices(patient: PatientParams) -> tuple[list[int], list[int]]:
    """(amyloid seed indices, tau seed indices) for this patient."""
    tau_idx = regions.indices_of(regions.TAU_SEEDS[patient.tau_seed_side])
    amy_names = regions.AMYLOID_SEEDS
    if patient.amyloid_seed_subset:
        amy_names = [amy_names[i] for i in patient.amyloid_seed_subset if i < len(amy_names)]
    return regions.indices_of(amy_names), tau_idx


def integrate(patient: PatientParams, Cmat: np.ndarray, years: float = config.YEARS,
              dt: float = config.DISEASE_DT_YEARS, record_every: float = config.YEAR_STEP) -> dict:
    """Euler in years. Returns arrays sampled every `record_every` years:
    years (T,), uT, vT, q_beta, q_tau, a, b (T, N), W (T, N, N)."""
    c = config
    rho = c.RHO * patient.rho_scale
    c_beta, c_beta2 = c.C_BETA * patient.c_beta_scale, c.C_BETA2 * patient.c_beta_scale
    c_tau = c.C_TAU * patient.c_tau_scale
    gamma = c.GAMMA_EDGE * patient.gamma_scale
    k_beta, k_tau = c.K_BETA_DAMAGE * patient.k_beta_scale, c.K_TAU_DAMAGE * patient.k_tau_scale

    n = Cmat.shape[0]
    W = Cmat.copy()
    L = laplacian(W)
    lam_max = np.linalg.eigvalsh(L)[-1]
    if rho * lam_max * dt > 0.5:                    # 2f stability rule
        dt = 0.5 / (rho * lam_max)
    u = np.full(n, c.HET_K0 / c.HET_K1)
    v = np.full(n, c.HET_K3 / c.HET_K4)
    uT, vT = np.zeros(n), np.zeros(n)
    amy_idx, tau_idx = seed_indices(patient)
    uT[amy_idx] += c.SEED_TOTAL / len(amy_idx)
    vT[tau_idx] += c.SEED_TOTAL / len(tau_idx)
    qb, qt = np.zeros(n), np.zeros(n)
    a, b = np.ones(n), np.ones(n)

    rec = {k: [] for k in ("years", "uT", "vT", "q_beta", "q_tau", "a", "b", "W")}

    def record(year):
        for k, val in (("years", year), ("uT", uT), ("vT", vT), ("q_beta", qb), ("q_tau", qt),
                       ("a", a), ("b", b), ("W", W)):
            rec[k].append(np.copy(val))

    every = max(1, int(np.ceil(record_every / dt - 1e-9)))   # integer steps per snapshot
    dt = record_every / every                                # so dt always divides record_every
    n_steps = int(round(years / dt))
    record(0.0)
    for s in range(1, n_steps + 1):
        du = -rho * (L @ u) + c.HET_K0 - c.HET_K1 * u - c.HET_K2 * u * uT
        duT = -rho * (L @ uT) - c.HET_K1T * uT + c.HET_K2 * u * uT
        conv = c.HET_K5 * v * vT + c.HET_K6 * uT * v * vT
        dv = -rho * (L @ v) + c.HET_K3 - c.HET_K4 * v - conv
        dvT = -rho * (L @ vT) - c.HET_K4T * vT + conv
        dqb = k_beta * uT * (1 - qb)
        dqt = k_tau * vT * (1 - qt)
        da = (c_beta * qb * (c.A_MAX - a) - c_tau * qt) * (a - c.A_MIN)
        db = -c_beta2 * qb * (b - c.B_MIN)
        dW = -gamma * (qt[:, None] + qt[None, :]) * W
        u, uT = u + dt * du, np.maximum(uT + dt * duT, 0)
        v, vT = v + dt * dv, np.maximum(vT + dt * dvT, 0)
        qb, qt = np.clip(qb + dt * dqb, 0, 1), np.clip(qt + dt * dqt, 0, 1)
        a = np.clip(a + dt * da, c.A_MIN, c.A_MAX)
        b = np.clip(b + dt * db, c.B_MIN, 1.0)
        if gamma > 0:
            W = np.maximum(W + dt * dW, 0)
            L = laplacian(W)
        if s % every == 0:
            record(s * dt)
    return {k: np.array(val) for k, val in rec.items()}


def progress(patient: PatientParams, Cmat: np.ndarray) -> list[Snapshot]:
    """Brief 2a-2f: one Snapshot every YEAR_STEP years from 0 to YEARS."""
    r = integrate(patient, Cmat)
    return [Snapshot(year=float(y), q_beta=r["q_beta"][i], q_tau=r["q_tau"][i], a=r["a"][i],
                     b=r["b"][i], W=r["W"][i]) for i, y in enumerate(r["years"])]


def snapshot_to_node_params(snap: Snapshot, healthy_params: dict) -> dict:
    """Damage enters the brain as Alexandersen's own a, b semi-axes (no extra mapping); W via snap.W."""
    p = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in healthy_params.items()}
    p["a"] = snap.a.copy()
    p["b"] = snap.b.copy()
    return p


def snapshot_at(snaps: list[Snapshot], year: float) -> Snapshot:
    return min(snaps, key=lambda s: abs(s.year - year))
