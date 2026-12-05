"""Field-spread check: every scalp-reachable region x (excite, calm, 10 Hz, 40 Hz) at A = 1 on the
template patient. Shows how far one target can move D, versus the noise floor.

    python scripts\\check_spread.py 24         # year; optional 2nd arg = STIM_SPREAD_MM (0 = focal)

Writes results/spread_scan_y<year>_s<spread>.csv.
"""
from __future__ import annotations

import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rewire import config, regions  # noqa: E402
from rewire.types import PatientParams, Plan, Target  # noqa: E402

CTX = None
KINDS = ((1, "steady"), (-1, "steady"), (1, "10hz"), (1, "40hz"))


def init(year, spread):
    global CTX
    config.STIM_SPREAD_MM = spread
    from rewire.pipeline import build_context
    CTX = build_context(PatientParams(0, 0), year=year)


def run(job):
    from rewire.pipeline import evaluate
    r, sign, wave = job
    res = evaluate(CTX, Plan([Target(r, sign, 1.0, wave)]))
    return r, sign, wave, res.D, res.recall


def main():
    year = int(sys.argv[1]) if len(sys.argv) > 1 else config.COHORT_STAGES[-1]
    spread = float(sys.argv[2]) if len(sys.argv) > 2 else config.STIM_SPREAD_MM
    jobs = [(r, s, w) for r in regions.allowed_regions() for s, w in KINDS]
    with Pool(7, initializer=init, initargs=(year, spread)) as pool:
        rows = pool.map(run, jobs)
    names = regions.names()
    df = pd.DataFrame(rows, columns=["region", "sign", "waveform", "D", "recall"])
    df.insert(1, "name", [names[r] for r in df.region])
    df = df.sort_values("D").reset_index(drop=True)
    out = config.RESULTS_DIR / f"spread_scan_y{year}_s{spread:g}.csv"
    df.to_csv(out, index=False, float_format="%.4f")
    thr = 1 - 2 * config.NOISE_FLOOR_D
    print(f"year {year}, spread {spread} mm: {len(df)} plans, best D {df.D.min():.3f} "
          f"({100 * (1 - df.D.min()):.1f}% restored); {(df.D < thr).sum()} plans below {thr:.3f} (2x noise floor)")
    for (s, w), g in df.groupby(["sign", "waveform"], sort=False):
        b = g.iloc[0]
        print(f"   best {('excite' if s > 0 else 'calm'):6} {w:6} D={b.D:.3f}  {b['name']:22} median {g.D.median():.3f}")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
