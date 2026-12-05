"""Unit 5: stimulation plans -> what the brain model receives.

Contract:
    plan_to_input(plan, n_regions, seconds) -> (N, n_steps) array added to each region's dx/dt
                                               (oscillating targets 10/40 Hz + global 40 Hz only)
    plan_to_lam_shift(plan, n_regions) -> (N,) shift of each region's excitability lam (steady targets)
    enforce_dose_cap(plan) -> plan     (scales amplitudes so total <= A_MAX_STIM)

Two routes, because a Hopf oscillator is symmetric under x -> -x: a steady push on x lowers the
amplitude whatever its sign (measured: +0.01 and -0.01 both give x0.6), so "excite" vs "calm" would mean
nothing. So:
  steady (tDCS-like): lam_i += sign * A * STIM_LAM_GAIN. Anodal raises excitability, cathodal lowers it,
      like Luppi et al.'s firing-threshold shift (7 -> 5 / 9).
  10 / 40 Hz (tACS-like): A * STIM_OSC_GAIN * sin(2 pi f t) added to dx/dt; sign only flips phase.
Amplitude A is in model units 0..A_MAX_STIM = 1. Gains are calibrated (5c, scripts/check_stim.py) so
A = 1 changes the target region's own amplitude by about 50%.
Field spread (5e): a scalp electrode or coil reaches a patch of cortex, not one atlas region, so each
target also drives nearby regions with weight exp(-d^2 / 2 sigma^2), d = distance between region
centres (mm, data/regions.csv), sigma = STIM_SPREAD_MM; weights under STIM_SPREAD_MIN are dropped.
Still to do: device-mode checks.
"""
from __future__ import annotations

import copy
from functools import lru_cache

import numpy as np

from . import config
from .types import Plan


@lru_cache(maxsize=1)
def spread_matrix() -> np.ndarray:
    """(N, N): row i = how strongly a target at region i reaches every region (1 at i itself)."""
    from .regions import load_region_table
    xyz = load_region_table()[["x", "y", "z"]].to_numpy(float)
    d2 = ((xyz[:, None] - xyz[None]) ** 2).sum(-1)
    w = np.exp(-d2 / (2 * config.STIM_SPREAD_MM ** 2)) if config.STIM_SPREAD_MM > 0 else np.eye(len(xyz))
    w[w < config.STIM_SPREAD_MIN] = 0.0
    return w


def enforce_dose_cap(plan: Plan) -> Plan:
    """Returns a copy with amplitudes scaled so their sum <= A_MAX_STIM. Never changes the caller's plan."""
    plan = copy.deepcopy(plan)
    total = plan.total_dose()
    if total > config.A_MAX_STIM and total > 0:
        scale = config.A_MAX_STIM / total
        for t in plan.targets:
            t.amplitude *= scale
    return plan


def plan_to_input(plan: Plan, n_regions: int = config.N_REGIONS,
                  seconds: float = config.SIM_SECONDS, dt_ms: float = config.DT_MS) -> np.ndarray:
    n_steps = int(seconds * 1000 / dt_ms)
    t = np.arange(n_steps) * dt_ms / 1000.0
    u = np.zeros((n_regions, n_steps), dtype=np.float32)
    if plan.global_amplitude > 0:
        u += (config.STIM_OSC_GAIN * plan.global_amplitude * np.sin(2 * np.pi * 40.0 * t)).astype(np.float32)
    for tg in enforce_dose_cap(plan).targets:
        f = config.WAVEFORMS[tg.waveform]
        if f == 0:
            continue                                          # steady -> plan_to_lam_shift
        wave = config.STIM_OSC_GAIN * tg.amplitude * np.sin(2 * np.pi * f * t)  # sign only flips phase
        if tg.duty < 1.0:                     # on for the first `duty` of the analysed window (after transient)
            t0 = int(config.TRANSIENT_SECONDS * 1000 / dt_ms)
            on = np.zeros(n_steps, bool)
            on[t0:t0 + int(tg.duty * (n_steps - t0))] = True
            wave[~on] = 0
        w = spread_matrix()[tg.region]
        for j in np.flatnonzero(w):
            u[j] += (w[j] * wave).astype(np.float32)
    return u


def plan_to_lam_shift(plan: Plan, n_regions: int = config.N_REGIONS) -> np.ndarray:
    """Steady targets -> (N,) excitability shift. Duty < 1 scales the shift by duty.
    ponytail: duty is a time-average here, not on/off switching; make lam time-varying if timing matters."""
    shift = np.zeros(n_regions)
    for tg in enforce_dose_cap(plan).targets:
        if config.WAVEFORMS[tg.waveform] == 0:
            shift += tg.sign * tg.amplitude * tg.duty * config.STIM_LAM_GAIN * spread_matrix()[tg.region]
    return shift


def input_for_stub(plan: Plan, n_regions: int = config.N_REGIONS) -> np.ndarray:
    """Cheap per-region mean input (N,), used by the STUB brain. Steady waves count by sign,
    oscillating waves count as +0.3 x amplitude (our guess, stub only)."""
    m = np.zeros(n_regions)
    for tg in plan.targets:
        m[tg.region] += tg.sign * tg.amplitude if tg.waveform == "steady" else 0.3 * tg.amplitude
    if plan.global_amplitude > 0:
        m += 0.3 * plan.global_amplitude
    return m
