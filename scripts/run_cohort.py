"""Unit 7d: run the optimizer over the cohort, one patient-stage per core. Resumable: finished
(and dropped) patient-stages are skipped, so Ctrl+C and rerun is safe.

    python scripts\\run_cohort.py --n 10 --trials 20      # quick check first
    python scripts\\run_cohort.py                         # overnight: 200 patients x COHORT_STAGES

Writes results/cohort.parquet (knobs per patient) and one JSON per (patient, year) to results/patients/.
7c sanity filter: a patient-stage is dropped (JSON with "dropped": reason) if the simulation blew up
or the untreated brain is within noise of healthy (D_untreated < SANITY_MIN_D_UNTREATED).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import cohort, config  # noqa: E402


def out_path(pid: int, year: int) -> Path:
    config.PATIENT_DIR.mkdir(parents=True, exist_ok=True)  # git stash/rebase deletes the folder while it is empty
    return config.PATIENT_DIR / f"p{pid:04d}_y{year}.json"


def run_one(job) -> str:
    pid, year, trials, n, scan_fracs = job
    if out_path(pid, year).exists():        # the other machine's runner did it (pulled from GitHub meanwhile)
        return "skip: already done"
    config.SCAN_AMPLITUDE_FRACTIONS = tuple(scan_fracs)
    from rewire import optimize, policy
    from rewire.pipeline import build_context
    t0 = time.time()
    p = cohort.make_cohort(n=n)[pid]
    rec = {"patient_id": pid, "year": year}
    try:
        ctx = build_context(p, year)
        u = ctx.untreated
        if not (math.isfinite(u.peak_freq) and math.isfinite(ctx.D_untreated)):
            rec["dropped"] = "simulation not finite"
        elif ctx.D_untreated < config.SANITY_MIN_D_UNTREATED:
            rec["dropped"] = f"within noise of healthy (D_untreated {ctx.D_untreated:.3f})"
    except FloatingPointError as e:
        rec["dropped"] = f"simulation error: {e}"
    if "dropped" not in rec:
        scan = optimize.scan_single_regions(ctx)
        best = optimize.best_plan(ctx, n_trials=trials, scan=scan)
        base = optimize.run_baselines(ctx)
        from rewire.pipeline import evaluate
        judge = [p.seed + config.EVAL_SEED_OFFSET + k for k in range(config.RECHECK_SEEDS)]
        rows = [{"method": name, "seed": sd, **{f: getattr(r, f) for f in ("J", "D", "recall", "percent_restored")}}
                for name, plan in {"optimized": best.plan, **optimize.baseline_plans()}.items()
                for sd in judge for r in [evaluate(ctx, plan, noise_seed=sd)]]
        rec.update({"best": best.plan.to_dict(), "plan_text": best.plan.to_text(),
                    "J": best.J, "D": best.D, "recall": best.recall,
                    "percent_restored": best.percent_restored, "memory_d": ctx.memory_d,
                    "D_untreated": ctx.D_untreated, "recall_untreated": ctx.recall_untreated,
                    "recall_healthy": ctx.recall_healthy,
                    "baselines": {k: {"J": v.J, "D": v.D, "recall": v.recall,
                                      "percent_restored": v.percent_restored} for k, v in base.items()},
                    "scan_top": scan.head(30).to_dict("records"),
                    "scan": scan[["region", "sign", "amplitude", "J", "D", "recall"]].to_dict("list"),  # 8b rows
                    "features": policy.patient_features(ctx).tolist(),                                   # 8a inputs
                    "rows": rows})          # E3 format: every method on judge seeds the optimizer never saw
    rec["seconds"] = round(time.time() - t0, 1)
    out_path(pid, year).write_text(json.dumps(rec, indent=1, default=float))
    return rec.get("dropped") or f"J={rec['J']:.3f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=config.COHORT_SIZE)
    ap.add_argument("--trials", type=int, default=config.OPTUNA_TRIALS_LIGHT)
    ap.add_argument("--years", type=int, nargs="+", default=list(config.COHORT_STAGES))
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--scan-fracs", type=float, nargs="+", default=list(config.COHORT_SCAN_FRACTIONS))
    a = ap.parse_args()

    config.PATIENT_DIR.mkdir(parents=True, exist_ok=True)
    pts = cohort.make_cohort(n=a.n)
    cohort.to_frame(pts).to_parquet(config.RESULTS_DIR / "cohort.parquet", index=False)
    # test patients first (E3/E4/E8 need all of them), then val, then train; patient by patient
    order = {pid: k for k, name in enumerate(("test", "val", "train")) for pid in cohort.split_ids(pts)[name]}
    pts = sorted(pts, key=lambda p: (order[p.patient_id], p.patient_id))
    jobs = [(p.patient_id, y, a.trials, a.n, a.scan_fracs) for p in pts for y in a.years
            if not out_path(p.patient_id, y).exists()]
    print(f"{len(jobs)} patient-stages to run ({a.n * len(a.years) - len(jobs)} already done), "
          f"{a.workers} workers", flush=True)
    t0, dropped = time.time(), 0
    with Pool(a.workers) as pool:
        for k, msg in enumerate(pool.imap_unordered(run_one, jobs), 1):
            dropped += not msg.startswith(("J=", "skip"))
            eta = (time.time() - t0) / k * (len(jobs) - k) / 60
            print(f"[{k}/{len(jobs)}] {msg}   dropped so far {dropped}   ETA {eta:.0f} min", flush=True)
    print(f"done in {(time.time() - t0) / 60:.0f} min; dropped {dropped} of {len(jobs)}")


if __name__ == "__main__":
    main()
