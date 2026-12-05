"""Unit 3: turn simulated activity into a few numbers, and score distance to healthy.

Contract:
    compute_readouts(x, healthy_amplitude=None) -> Readouts
    distance_to_healthy(r, healthy, untreated) -> float  (untreated patient ~= 1, healthy ~= 0)
    percent_restored(D_untreated, D_treated) -> float

Brief 3a-3i: Welch spectrum (2 s windows), parabolic peak refinement, log alpha power per region,
alpha centre of gravity (D's frequency term),
hyperactivity = amplitude / healthy amplitude, alpha-envelope FC (8-12 Hz 4th-order Butterworth,
filtfilt, Hilbert envelope, Pearson correlation). D's normalizers are floored at the healthy-vs-healthy
noise level of each term (config.D_TERM_FLOOR, measured by scripts/noise_floor.py) so an
early-stage patient that is barely different from healthy can't blow D up.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, hilbert, sosfiltfilt, welch

from . import config
from .types import Readouts


_ALPHA_SOS = butter(4, config.ALPHA_BAND_HZ, btype="bandpass", fs=config.FS_OUT, output="sos")


def alpha_envelope_fc(x: np.ndarray) -> np.ndarray:
    """Brief 3f: (N, n) demeaned signal -> (N, N) correlation of 8-12 Hz amplitude envelopes."""
    env = np.abs(hilbert(sosfiltfilt(_ALPHA_SOS, x, axis=1), axis=1))
    return np.corrcoef(env)


def drop_transient(x: np.ndarray) -> np.ndarray:
    k = int(config.TRANSIENT_SECONDS * config.FS_OUT)
    x = x[:, k:]
    return x - x.mean(axis=1, keepdims=True)


def _parabolic_peak(freqs: np.ndarray, psd: np.ndarray, band: np.ndarray) -> np.ndarray:
    """Brief 3c: argmax inside `band`, refined by a parabola through the peak bin and its neighbours.
    psd (M, F) -> (M,) peak frequencies. Peaks on the band edge are returned unrefined."""
    bidx = np.flatnonzero(band)
    idx = bidx[np.argmax(psd[:, band], axis=1)]
    i = np.clip(idx, 1, len(freqs) - 2)
    rows = np.arange(psd.shape[0])
    y0, y1, y2 = psd[rows, i - 1], psd[rows, i], psd[rows, i + 1]
    denom = y0 - 2 * y1 + y2
    shift = np.where(denom < 0, 0.5 * (y0 - y2) / np.where(denom < 0, denom, -1.0), 0.0)
    inside = (i == idx) & (idx > bidx[0]) & (idx < bidx[-1])
    shift = np.where(inside, np.clip(shift, -0.5, 0.5), 0.0)
    return freqs[i] + shift * (freqs[1] - freqs[0])


def compute_readouts(x: np.ndarray, healthy_amplitude: np.ndarray | None = None) -> Readouts:
    x = drop_transient(x)
    freqs, psd = welch(x, fs=config.FS_OUT, nperseg=min(config.WELCH_NPERSEG, x.shape[1]),
                       noverlap=None, axis=1)
    lo, hi = config.PEAK_SEARCH_HZ
    band = (freqs >= lo) & (freqs <= hi)
    psd_mean = psd.mean(axis=0)
    peak = float(_parabolic_peak(freqs, psd_mean[None, :], band)[0])
    peak_regions = _parabolic_peak(freqs, psd, band)
    alo, ahi = config.ALPHA_BAND_HZ
    ab = (freqs >= alo) & (freqs <= ahi)
    log_alpha = np.log(np.trapezoid(psd[:, ab], freqs[ab], axis=1) + 1e-12)
    amp = x.std(axis=1)
    hyper = amp / healthy_amplitude if healthy_amplitude is not None else np.ones_like(amp)
    fc = alpha_envelope_fc(x)
    cog = float((freqs[band] * psd_mean[band]).sum() / psd_mean[band].sum())
    return Readouts(peak_freq=peak, peak_freq_regions=peak_regions, log_alpha_power=log_alpha,
                    hyperactivity=hyper, fc=fc, freqs=freqs, psd_mean=psd_mean, cog_freq=cog)


def _freq(r: Readouts) -> float:
    """Frequency used in D: alpha centre of gravity when available (much less noisy), else the peak."""
    return r.cog_freq if r.cog_freq is not None else r.peak_freq


def _fc_similarity(a: np.ndarray, b: np.ndarray) -> float:
    iu = np.triu_indices_from(a, k=1)
    return float(np.corrcoef(a[iu], b[iu])[0, 1])


def raw_distance_terms(r: Readouts, healthy: Readouts) -> np.ndarray:
    return np.array([
        abs(_freq(r) - _freq(healthy)),
        float(np.mean(np.abs(r.log_alpha_power - healthy.log_alpha_power))),
        1.0 - _fc_similarity(r.fc, healthy.fc),
    ])


def distance_to_healthy(r: Readouts, healthy: Readouts, untreated: Readouts) -> float:
    """Brief 3g: each term divided by the same term for the untreated patient, floored at that term's
    noise level. Untreated D = 1 when every term is above its floor (all cohort stages); an early patient
    within noise of healthy scores below 1 instead of blowing up. Use D(untreated) as the percent base."""
    norm = np.maximum(raw_distance_terms(untreated, healthy), config.D_TERM_FLOOR)
    w = np.array(config.D_WEIGHTS)
    return float(np.sum(w * raw_distance_terms(r, healthy) / norm) / np.sum(w))


def percent_restored(D_untreated: float, D_treated: float) -> float:
    return 100.0 * (D_untreated - D_treated) / max(D_untreated, 1e-9)
