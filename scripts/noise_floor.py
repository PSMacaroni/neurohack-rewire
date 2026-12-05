"""Unit 3i: noise floor for D.

    python scripts\\noise_floor.py

1. Healthy vs healthy with a new noise seed -> mean of each raw D term (config.D_TERM_FLOOR).
2. One untreated patient at several stages, 6 noise seeds -> SD of D (config.NOISE_FLOOR_D).
   A treatment effect smaller than ~2x this SD is not real.
3. D of a healthy brain scored against each stage = the best D any treatment could reach.
"""
from __future__ import annotations

import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rewire import brain, config, disease, readouts  # noqa: E402
from rewire.types import PatientParams  # noqa: E402

SEEDS = range(6)
STAGES = (18, 21, 24)


def run(job):
    year, seed = job
    C, D = brain.load_connectome()
    hp = brain.healthy_node_params()
    if year is None:
        W, p = C, hp
    else:
        snap = disease.snapshot_at(disease.progress(PatientParams(0, 0), C), year)
        W, p = snap.W, disease.snapshot_to_node_params(snap, hp)
    _, x = brain.simulate(W, D, p, noise_seed=seed)
    return year, seed, readouts.compute_readouts(x)


def main():
    jobs = [(None, s) for s in SEEDS] + [(y, s) for y in STAGES for s in SEEDS]
    with Pool(6) as pool:
        res = pool.map(run, jobs)
    R = {(y, s): r for y, s, r in res}
    h0 = R[(None, 0)]

    terms = np.array([readouts.raw_distance_terms(R[(None, s)], h0) for s in SEEDS if s != 0])
    floor = terms.mean(0)
    print("healthy vs healthy, raw terms [peak Hz, log-power, 1-FC corr]:")
    print("   mean", np.round(floor, 4), " sd", np.round(terms.std(0), 4))
    config.D_TERM_FLOOR = tuple(floor)

    sds = []
    for y in STAGES:
        u0 = R[(y, 0)]
        raw = readouts.raw_distance_terms(u0, h0)
        D_u = [readouts.distance_to_healthy(R[(y, s)], h0, u0) for s in SEEDS if s != 0]
        D_h = [readouts.distance_to_healthy(R[(None, s)], h0, u0) for s in SEEDS if s != 0]
        sds.append(np.std(D_u))
        print(f"year {y}: untreated raw terms {np.round(raw, 3)} (= {np.round(raw / floor, 1)} x noise)")
        print(f"   untreated D over new seeds: {np.mean(D_u):.3f} +- {np.std(D_u):.3f}   "
              f"healthy-brain D (best reachable): {np.mean(D_h):.3f} +- {np.std(D_h):.3f}")
    print(f"\nD_TERM_FLOOR = {tuple(round(float(f), 4) for f in floor)}")
    print(f"NOISE_FLOOR_D = {max(sds):.3f}   (largest SD over stages {STAGES})")


if __name__ == "__main__":
    main()
