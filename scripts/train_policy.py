"""Unit 8: train the surrogate policy on the cohort's train split (val split for early stopping).

    python scripts\\train_policy.py

Needs results/patients/ from scripts/run_cohort.py. Saves results/policy_surrogate.pt and prints the
validation error. Runs fine while the batch is still going (uses whatever patients are finished).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import policy  # noqa: E402


def main():
    train, val = policy.load_cohort("train"), policy.load_cohort("val")
    print(f"train {len(train)} patient-stages, val {len(val)}")
    if not train or not val:
        sys.exit("not enough cohort results yet")
    t0 = time.time()
    s = policy.SurrogatePolicy().fit(train, val)
    s.save()
    _, yva = s.rows(val)
    print(f"trained in {time.time() - t0:.0f} s, {len(s.history)} epochs; val RMSE of J {s.val_rmse:.4f} "
          f"(SD of J in val {np.std(yva):.4f}); saved {policy.SURROGATE_PATH}")


if __name__ == "__main__":
    main()
