"""Unit 2: amyloid/tau spread + damage -> model parameters.

Contract:
    progress(patient, Cmat) -> list[Snapshot]     one per YEAR_STEP from 0..YEARS
    snapshot_to_node_params(snap, healthy_params) -> node_params for brain.simulate

Two clocks: disease in YEARS (cheap ODE), brain activity in ms (only at snapshots).

STUB(Unit2): damage below is a fake smooth ramp from the seed regions outward.
Replace with the heterodimer model (brief 2a-2h). Fallback: raj_diffusion (2i).
"""
from __future__ import annotations

import numpy as np

from . import config, regions
from .types import PatientParams, Snapshot


def laplacian(W: np.ndarray) -> np.ndarray:
    return np.diag(W.sum(axis=1)) - W


def raj_diffusion(W: np.ndarray, seed_idx: list[int], rho: float, years: float,
                  dt: float = config.DISEASE_DT_YEARS) -> np.ndarray:
    """Fallback 2i: dx/dt = -rho L x, returns cumulative load per region (N,). Real, small, tested."""
    L = laplacian(W)
    x = np.zeros(W.shape[0])
    x[seed_idx] = 1.0
    cum = np.zeros_like(x)
    for _ in range(int(years / dt)):
        x = x - dt * rho * (L @ x)
        cum += x * dt
    return cum


def progress(patient: PatientParams, Cmat: np.ndarray) -> list[Snapshot]:
    """TODO(Unit2b-2f): integrate beta, beta~, tau, tau~ with Euler in years, apply damage rules
    (q_beta, q_tau, a, b, W) and record a Snapshot every YEAR_STEP years."""
    n = Cmat.shape[0]
    tau_idx = regions.indices_of(regions.TAU_SEEDS[patient.tau_seed_side])
    amy_names = regions.AMYLOID_SEEDS
    if patient.amyloid_seed_subset:
        amy_names = [amy_names[i] for i in patient.amyloid_seed_subset if i < len(amy_names)]
    amy_idx = regions.indices_of(amy_names)

    # STUB: distance-from-seed via diffusion, then a sigmoid ramp in time
    tau_reach = raj_diffusion(Cmat, tau_idx, rho=config.RHO * patient.rho_scale, years=5)
    amy_reach = raj_diffusion(Cmat, amy_idx, rho=config.RHO * patient.rho_scale, years=5)
    tau_reach /= tau_reach.max() + 1e-12
    amy_reach /= amy_reach.max() + 1e-12

    snaps = []
    for year in range(0, config.YEARS + 1, config.YEAR_STEP):
        s = year / config.YEARS
        q_beta = np.clip(1 / (1 + np.exp(-12 * (s * 1.4 - (1 - amy_reach) * 0.8 - 0.2))), 0, 1)
        q_tau = np.clip(1 / (1 + np.exp(-12 * (s - (1 - tau_reach) * 0.7 - 0.3))), 0, 1)
        a = np.clip(1 + config.C_BETA * q_beta * 0.6 - config.C_TAU * q_tau * 0.4,
                    config.A_MIN, config.A_MAX)
        b = np.clip(1 - config.C_BETA2 * q_beta, config.B_MIN, None)
        W = Cmat * (1 - config.GAMMA_EDGE * patient.gamma_scale *
                    (q_tau[:, None] + q_tau[None, :]) / 2).clip(0, 1)
        snaps.append(Snapshot(year=float(year), q_beta=q_beta, q_tau=q_tau, a=a, b=b, W=W))
    return snaps


def snapshot_to_node_params(snap: Snapshot, healthy_params: dict) -> dict:
    """TODO(Unit1e): map (a, b) onto the node model. Current rule (our guess): excitability = a - b + 1
    relative to healthy (a=b=1 -> 1). For Wilson-Cowan, map a, b to E/I input gains instead."""
    p = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in healthy_params.items()}
    p["excitability"] = np.clip(snap.a - snap.b + 1.0, 0.05, 3.0)
    return p


def snapshot_at(snaps: list[Snapshot], year: float) -> Snapshot:
    return min(snaps, key=lambda s: abs(s.year - year))
