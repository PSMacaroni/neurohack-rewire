"""Unit 3: turn simulated activity into a few numbers, and score distance to healthy.

Contract:
    compute_readouts(x, healthy_amplitude=None) -> Readouts
    distance_to_healthy(r, healthy, untreated) -> float  (untreated patient ~= 1, healthy ~= 0)
    percent_restored(D_untreated, D_treated) -> float

PLACEHOLDER(Unit3): simplified versions so the pipeline runs. To finish per brief:
  3c parabolic peak refinement, 3f band-pass + Hilbert-envelope FC (currently raw correlation),
  3i noise floor -> config.NOISE_FLOOR_D.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import welch

from . import config
from .types import Readouts


def drop_transient(x: np.ndarray) -> np.ndarray:
    k = int(config.TRANSIENT_SECONDS * config.FS_OUT)
    x = x[:, k:]
    return x - x.mean(axis=1, keepdims=True)


def compute_readouts(x: np.ndarray, healthy_amplitude: np.ndarray | None = None) -> Readouts:
    x = drop_transient(x)
    freqs, psd = welch(x, fs=config.FS_OUT, nperseg=min(config.WELCH_NPERSEG, x.shape[1]),
                       noverlap=None, axis=1)
    lo, hi = config.PEAK_SEARCH_HZ
    band = (freqs >= lo) & (freqs <= hi)
    psd_mean = psd.mean(axis=0)
    peak = float(freqs[band][np.argmax(psd_mean[band])])          # TODO(3c): parabolic refinement
    peak_regions = freqs[band][np.argmax(psd[:, band], axis=1)]
    alo, ahi = config.ALPHA_BAND_HZ
    ab = (freqs >= alo) & (freqs <= ahi)
    log_alpha = np.log(np.trapezoid(psd[:, ab], freqs[ab], axis=1) + 1e-12)
    amp = x.std(axis=1)
    hyper = amp / healthy_amplitude if healthy_amplitude is not None else np.ones_like(amp)
    fc = np.corrcoef(x)                                           # TODO(3f): alpha envelope FC
    return Readouts(peak_freq=peak, peak_freq_regions=peak_regions, log_alpha_power=log_alpha,
                    hyperactivity=hyper, fc=fc, freqs=freqs, psd_mean=psd_mean)


def _fc_similarity(a: np.ndarray, b: np.ndarray) -> float:
    iu = np.triu_indices_from(a, k=1)
    return float(np.corrcoef(a[iu], b[iu])[0, 1])


def raw_distance_terms(r: Readouts, healthy: Readouts) -> np.ndarray:
    return np.array([
        abs(r.peak_freq - healthy.peak_freq),
        float(np.mean(np.abs(r.log_alpha_power - healthy.log_alpha_power))),
        1.0 - _fc_similarity(r.fc, healthy.fc),
    ])


def distance_to_healthy(r: Readouts, healthy: Readouts, untreated: Readouts) -> float:
    """Brief 3g: each term divided by the same term for the untreated patient."""
    terms = raw_distance_terms(r, healthy)
    norm = raw_distance_terms(untreated, healthy)
    w = np.array(config.D_WEIGHTS)
    return float(np.sum(w * terms / np.maximum(norm, 1e-9)))


def percent_restored(D_untreated: float, D_treated: float) -> float:
    return 100.0 * (D_untreated - D_treated) / max(D_untreated, 1e-9)
