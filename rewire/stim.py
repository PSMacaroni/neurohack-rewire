"""Unit 5: stimulation plans -> per-region input arrays.

Contract:
    plan_to_input(plan, n_regions, seconds) -> (N, n_steps) array added to each region's dx/dt
    enforce_dose_cap(plan) -> plan     (scales amplitudes so total <= A_MAX_STIM)

PLACEHOLDER(Unit5): steady and sine waveforms are implemented; check them with brief 5g.
Still to do: 5c calibrate A_MAX_STIM, 5e spillover (stretch), duty cycling, device-mode checks.
NOTE: neurolib may want the input at DT_MS resolution; the stub brain only uses the mean.
"""
from __future__ import annotations

import numpy as np

from . import config
from .types import Plan


def enforce_dose_cap(plan: Plan) -> Plan:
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
        u += (plan.global_amplitude * np.sin(2 * np.pi * 40.0 * t)).astype(np.float32)
    for tg in enforce_dose_cap(plan).targets:
        f = config.WAVEFORMS[tg.waveform]
        if f == 0:
            wave = np.full(n_steps, tg.sign * tg.amplitude)
        else:
            wave = tg.amplitude * np.sin(2 * np.pi * f * t)   # sign only flips phase: ignored
        if tg.duty < 1.0:                                     # TODO(5a): real duty/closed-loop timing
            wave[int(tg.duty * n_steps):] = 0
        u[tg.region] += wave.astype(np.float32)
    return u


def input_for_stub(plan: Plan, n_regions: int = config.N_REGIONS) -> np.ndarray:
    """Cheap per-region mean input (N,), used by the STUB brain. Steady waves count by sign,
    oscillating waves count as +0.3 x amplitude (our guess, stub only)."""
    m = np.zeros(n_regions)
    for tg in plan.targets:
        m[tg.region] += tg.sign * tg.amplitude if tg.waveform == "steady" else 0.3 * tg.amplitude
    if plan.global_amplitude > 0:
        m += 0.3 * plan.global_amplitude
    return m
