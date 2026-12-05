"""Shared data shapes. These are the contracts between lanes: change them only as a team.

Array shape conventions (N = number of regions, 80):
    activity      (N, n_samples)   at config.FS_OUT
    per-region    (N,)
    connectivity  (N, N)
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

import numpy as np


@dataclass
class Target:
    region: int                 # index into the region table
    sign: int = 1               # +1 excite, -1 calm
    amplitude: float = 0.0      # model units, 0..config.A_MAX_STIM
    waveform: str = "steady"    # "steady" | "10hz" | "40hz"
    duty: float = 1.0           # fraction of the window that stimulation is on


@dataclass
class Plan:
    targets: list[Target] = field(default_factory=list)
    label: str = "custom"       # e.g. "optimized", "global_40hz", "precuneus"
    global_amplitude: float = 0.0  # only for the global-40Hz baseline (every region)

    def total_dose(self) -> float:
        return float(sum(t.amplitude for t in self.targets))

    def n_targets(self) -> int:
        return len(self.targets)

    def to_text(self, region_names: Optional[list[str]] = None) -> str:
        if self.global_amplitude > 0:
            return f"Whole-brain 40 Hz stimulation at {self.global_amplitude:.2f} per region."
        if not self.targets:
            return "No stimulation."
        parts = []
        for t in self.targets:
            name = region_names[t.region] if region_names else f"region {t.region}"
            verb = "excite" if t.sign > 0 else "calm"
            wave = {"steady": "steady", "10hz": "at 10 Hz", "40hz": "at 40 Hz"}[t.waveform]
            parts.append(f"{verb} {name.replace('_', ' ')} ({wave}, strength {t.amplitude:.2f})")
        return "; ".join(parts).capitalize() + "."

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PatientParams:
    patient_id: int
    seed: int
    tau_seed_side: str = "both"            # "left" | "right" | "both"
    amyloid_seed_subset: list[int] = field(default_factory=list)  # indices into the 12 amyloid seeds
    rho_scale: float = 1.0
    c_beta_scale: float = 1.0
    c_tau_scale: float = 1.0
    gamma_scale: float = 1.0
    k_beta_scale: float = 1.0
    k_tau_scale: float = 1.0
    conn_noise_sigma: float = 0.0          # 0 = the template connectome


@dataclass
class Snapshot:
    year: float
    q_beta: np.ndarray     # (N,) amyloid damage 0..1
    q_tau: np.ndarray      # (N,) tau damage 0..1
    a: np.ndarray          # (N,) excitation
    b: np.ndarray          # (N,) inhibition
    W: np.ndarray          # (N, N) damaged connectome


@dataclass
class Readouts:
    peak_freq: float                    # whole-brain alpha peak, Hz
    peak_freq_regions: np.ndarray       # (N,)
    log_alpha_power: np.ndarray         # (N,)
    hyperactivity: np.ndarray           # (N,) amplitude / healthy amplitude (1 = healthy)
    fc: np.ndarray                      # (N, N) alpha-envelope correlation
    freqs: Optional[np.ndarray] = None  # spectrum axis, for plots
    psd_mean: Optional[np.ndarray] = None
    cog_freq: Optional[float] = None    # alpha centre of gravity, 4-14 Hz (Klimesch). ~10x less noisy than the
                                        # peak per run (SD 0.03 vs 0.25+ Hz), so D's frequency term uses it


@dataclass
class TreatmentResult:
    plan: Plan
    J: float
    D: float
    recall: float
    percent_restored: float
    readouts: Optional[Readouts] = None
