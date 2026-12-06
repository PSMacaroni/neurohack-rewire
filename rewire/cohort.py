"""Unit 7: virtual patient cohort.

Contract:
    make_cohort(n, seed) -> list[PatientParams]
    split_ids(cohort, seed) -> dict(train=[ids], val=[ids], test=[ids])    split BY PATIENT (7e)
    to_frame(cohort) -> DataFrame   (save as results/cohort.parquet)

Latin hypercube sampling over the continuous knobs (7b); categorical knobs drawn uniformly.
7c sanity filter and the resumable parallel runner live in scripts/run_cohort.py.
"""
from __future__ import annotations

from dataclasses import asdict

import numpy as np
import pandas as pd
from scipy.stats import qmc

from . import config, regions
from .types import PatientParams

_KNOBS = ["rho", "c_beta", "c_tau", "gamma", "k_beta", "k_tau"]


def make_cohort(n: int = config.COHORT_SIZE, seed: int = config.RNG_SEED) -> list[PatientParams]:
    rng = np.random.default_rng(seed)
    lhs = qmc.LatinHypercube(d=len(_KNOBS), seed=seed).random(n)     # in [0,1)
    out = []
    n_amy = len(regions.AMYLOID_SEEDS)
    for i in range(n):
        scales = {k: 1 + config.VARIATION[k] * (2 * lhs[i, j] - 1) for j, k in enumerate(_KNOBS)}
        k_amy = int(rng.integers(min(8, n_amy), n_amy + 1))
        out.append(PatientParams(
            patient_id=i, seed=int(rng.integers(0, 2**31 - 1)),
            tau_seed_side=str(rng.choice(["left", "right", "both"])),
            amyloid_seed_subset=sorted(rng.choice(n_amy, size=k_amy, replace=False).tolist()),
            rho_scale=scales["rho"], c_beta_scale=scales["c_beta"], c_tau_scale=scales["c_tau"],
            gamma_scale=scales["gamma"], k_beta_scale=scales["k_beta"], k_tau_scale=scales["k_tau"],
            conn_noise_sigma=config.CONN_NOISE_SIGMA,
        ))
    return out


def split_ids(cohort: list[PatientParams], seed: int = config.RNG_SEED) -> dict[str, list[int]]:
    ids = np.array([p.patient_id for p in cohort])
    np.random.default_rng(seed).shuffle(ids)
    a = int(config.SPLIT[0] * len(ids))
    b = a + int(config.SPLIT[1] * len(ids))
    return {"train": ids[:a].tolist(), "val": ids[a:b].tolist(), "test": ids[b:].tolist()}


def to_frame(cohort: list[PatientParams]) -> pd.DataFrame:
    return pd.DataFrame([asdict(p) for p in cohort])
