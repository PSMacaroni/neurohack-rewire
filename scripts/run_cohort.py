"""Unit 7d: run the optimizer over the cohort. Resumable: finished patients are skipped.

    python scripts/run_cohort.py --n 200 --trials 60
    python scripts/run_cohort.py --n 10 --trials 20      # quick check first

Writes one JSON per (patient, year) to results/patients/. Safe to Ctrl+C and rerun.
TODO(7d): parallelize with joblib.Parallel(n_jobs=-1) once one patient is known to be fast enough.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rewire import cohort, config, optimize  # noqa: E402
from rewire.pipeline import build_context  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=config.COHORT_SIZE)
ap.add_argument("--trials", type=int, default=config.OPTUNA_TRIALS_LIGHT)
args = ap.parse_args()

config.PATIENT_DIR.mkdir(parents=True, exist_ok=True)
pts = cohort.make_cohort(n=args.n)
cohort.to_frame(pts).to_csv(config.RESULTS_DIR / "cohort.csv", index=False)

for p in pts:
    for year in config.COHORT_STAGES:
        out = config.PATIENT_DIR / f"p{p.patient_id:04d}_y{year}.json"
        if out.exists():
            continue
        t0 = time.time()
        ctx = build_context(p, year)
        scan = optimize.scan_single_regions(ctx)
        best = optimize.best_plan(ctx, n_trials=args.trials, scan=scan)
        base = optimize.run_baselines(ctx)
        rec = {"patient_id": p.patient_id, "year": year, "best": best.plan.to_dict(),
               "J": best.J, "D": best.D, "recall": best.recall,
               "recall_untreated": ctx.recall_untreated, "recall_healthy": ctx.recall_healthy,
               "baselines": {k: {"J": v.J, "D": v.D, "recall": v.recall} for k, v in base.items()},
               "scan_top": scan.head(30).to_dict("records"), "seconds": time.time() - t0}
        out.write_text(json.dumps(rec, indent=1))
        print(f"patient {p.patient_id} year {year}: J={best.J:.3f} ({time.time() - t0:.0f}s)")
