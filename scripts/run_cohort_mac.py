"""Second cohort runner for Agent B's Mac while Agent A's batch runs on the Windows laptop.

Agent A's runner (scripts/run_cohort.py) goes test -> val -> train, each split by ascending patient id.
This one starts from the other end, so the two machines meet in the middle instead of repeating work:
    default: val split by DESCENDING id, then train by DESCENDING id.
It reuses run_cohort.run_one, so the files, settings and seeds are identical to Agent A's. Resumable: a
patient-stage with a file in results/patients/ is skipped (pull Agent A's snapshots first).

    python scripts/run_cohort_mac.py --workers 4
    python scripts/run_cohort_mac.py --splits train --workers 4
"""
from __future__ import annotations

import os  # one thread per worker process (OpenBLAS/numba pools otherwise oversubscribe the CPU)
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rewire import cohort, config  # noqa: E402
import run_cohort  # noqa: E402   (Agent A's runner: run_one, out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", nargs="+", default=["val", "train"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--trials", type=int, default=config.OPTUNA_TRIALS_LIGHT)
    a = ap.parse_args()
    config.PATIENT_DIR.mkdir(parents=True, exist_ok=True)
    pts = cohort.make_cohort()
    split = cohort.split_ids(pts)
    ids = [pid for s in a.splits for pid in sorted(split[s], reverse=True)]
    jobs = [(pid, y, a.trials, len(pts), list(config.COHORT_SCAN_FRACTIONS)) for pid in ids
            for y in config.COHORT_STAGES if not run_cohort.out_path(pid, y).exists()]
    print(f"{len(jobs)} patient-stages to run ({'/'.join(a.splits)}, descending id), {a.workers} workers", flush=True)
    t0 = time.time()
    with Pool(a.workers, maxtasksperchild=1) as pool:
        for k, msg in enumerate(pool.imap(run_cohort.run_one, jobs), 1):
            pid, y = jobs[k - 1][:2]
            print(f"[{k}/{len(jobs)}] p{pid} y{y}: {msg}   {(time.time() - t0) / k * (len(jobs) - k) / 60:.0f} min left",
                  flush=True)


if __name__ == "__main__":
    main()
