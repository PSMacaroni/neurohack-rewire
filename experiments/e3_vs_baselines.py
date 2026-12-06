"""E3 (headline): does a personalized plan beat one-size-fits-all?

For each test patient and stage: single-region scan (6b) -> Optuna plan (6c) -> re-score the optimized
plan and the 4 baselines on RECHECK_SEEDS fresh noise seeds, each paired with an untreated run on the
same seed. The optimizer picked its plan on the search seed, so scoring it there would flatter it;
the fresh seeds are the honest comparison. Paired Wilcoxon on J (optimized vs each of the 4 baselines), Bonferroni x4.

    python experiments\\e3_vs_baselines.py                 # 5 test patients, stages 18 and 24
    python experiments\\e3_vs_baselines.py --n 30 --trials 150
    python experiments\\e3_vs_baselines.py --plot-only     # redo stats + figure from saved results

Per job writes results/e3/p<id>_y<year>.json and results/e3/scan_p<id>_y<year>.csv (E2 reads these).
Resumable: finished jobs are skipped. Figure: results/figures/e3_vs_baselines.png, table: results/e3_summary.csv.
Simulated patients only; p-values measure differences inside the model.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import cohort, config, regions  # noqa: E402

OUT = config.RESULTS_DIR / "e3"
METHODS = ["optimized", "no_treatment", "global_40hz", "precuneus", "dlpfc"]
BASELINES = METHODS[1:]          # all 4 baselines, no treatment included (brief 6h)


def fresh_seeds(patient_seed: int) -> list[int]:
    return [patient_seed + config.EVAL_SEED_OFFSET + k for k in range(config.RECHECK_SEEDS)]


def run_job(job):
    pid, year, trials = job
    out = OUT / f"p{pid}_y{year}.json"
    if out.exists():
        return out
    from rewire import optimize
    from rewire.pipeline import build_context, evaluate
    t0 = time.time()
    patient = cohort.make_cohort()[pid]
    ctx = build_context(patient, year=year)
    scan = optimize.scan_single_regions(ctx)
    scan.assign(name=[regions.names()[r] for r in scan.region]).to_csv(
        OUT / f"scan_p{pid}_y{year}.csv", index=False, float_format="%.4f")
    best = optimize.best_plan(ctx, n_trials=trials, scan=scan)
    plans = {"optimized": best.plan, **optimize.baseline_plans()}
    rows = []
    for name, plan in plans.items():
        for s in fresh_seeds(patient.seed):
            r = evaluate(ctx, plan, noise_seed=s)
            rows.append({"method": name, "seed": s, "J": r.J, "D": r.D, "recall": r.recall,
                         "percent_restored": r.percent_restored})
    rec = {"patient_id": pid, "year": year, "memory_d": ctx.memory_d,
           "recall_untreated": ctx.recall_untreated, "recall_healthy": ctx.recall_healthy,
           "search_J": best.J, "plan": best.plan.to_text(regions.names()),
           "plan_targets": [vars(t) for t in best.plan.targets], "rows": rows,
           "seconds": round(time.time() - t0, 1)}
    out.write_text(json.dumps(rec, indent=1, default=float))
    print(f"p{pid} y{year}: {rec['plan']}  ({rec['seconds']} s)", flush=True)
    return out


def load(from_cohort: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    if from_cohort:     # overnight batch: test-split patients only (never used to train the policy)
        test = set(cohort.split_ids(cohort.make_cohort())["test"])
        recs = [r for r in (json.loads(p.read_text()) for p in sorted(config.PATIENT_DIR.glob("p*_y*.json")))
                if r["patient_id"] in test and "rows" in r]
        for r in recs:
            r.setdefault("plan", r["plan_text"])
            r.setdefault("search_J", r["J"])
    else:
        recs = [json.loads(p.read_text()) for p in sorted(OUT.glob("p*_y*.json"))]
    long = pd.DataFrame([{"patient_id": r["patient_id"], "year": r["year"], **row}
                         for r in recs for row in r["rows"]])
    per = long.groupby(["year", "patient_id", "method"], as_index=False)[
        ["J", "D", "recall", "percent_restored"]].mean()           # mean over fresh seeds
    plans = pd.DataFrame([{k: r[k] for k in ("patient_id", "year", "plan", "memory_d", "search_J")}
                          for r in recs])
    return per, plans


def stats(per: pd.DataFrame) -> pd.DataFrame:
    from scipy.stats import wilcoxon
    rows = []
    for year, g in per.groupby("year"):
        w = g.pivot(index="patient_id", columns="method", values="percent_restored")
        wj = g.pivot(index="patient_id", columns="method", values="J")
        for m in METHODS:
            q = w[m].quantile([0.25, 0.5, 0.75])
            row = {"year": year, "method": m, "n": len(w), "median_restored": q[0.5],
                   "iqr_low": q[0.25], "iqr_high": q[0.75], "median_J": wj[m].median()}
            if m in BASELINES:
                diff = wj[m] - wj["optimized"]                   # > 0 means optimized is better
                p = wilcoxon(diff).pvalue if len(diff) > 1 and np.any(diff != 0) else 1.0
                row.update(opt_better_in=int((diff > 0).sum()), p_bonferroni=min(1.0, p * len(BASELINES)))
            rows.append(row)
    return pd.DataFrame(rows)


def plot(per: pd.DataFrame, summ: pd.DataFrame, tag: str = ""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    years = sorted(per.year.unique())
    fig, axes = plt.subplots(1, len(years), figsize=(5.5 * len(years), 4.2), squeeze=False)
    colors = ["#d95f02"] + ["#9e9e9e"] * (len(METHODS) - 1)          # ours = orange on every chart
    for ax, year in zip(axes[0], years):
        g = per[per.year == year]
        data = [g[g.method == m].percent_restored.to_numpy() for m in METHODS]
        bp = ax.boxplot(data, patch_artist=True, widths=0.6)
        for patch, c in zip(bp["boxes"], colors):
            patch.set_facecolor(c)
        for k, d in enumerate(data):
            ax.scatter(np.full(len(d), k + 1) + np.linspace(-0.12, 0.12, len(d)), d, s=12, c="k", zorder=3)
        ax.axhline(0, c="k", lw=0.6)
        ax.axhspan(-200 * config.NOISE_FLOOR_D, 200 * config.NOISE_FLOOR_D, color="#eeeeee", zorder=0)
        ax.set_xticks(range(1, len(METHODS) + 1), ["personalized", "none", "40 Hz all", "precuneus", "DLPFC"])
        s = summ[(summ.year == year) & (summ.method == "optimized")].iloc[0]
        best_base = summ[(summ.year == year) & summ.method.isin(BASELINES)].median_restored.max()
        ax.set_title(f"Year {year}: personalized restores {s.median_restored:.1f}% (median)\n"
                     f"vs {best_base:.1f}% for the best fixed plan", fontsize=10)
        ax.set_ylabel("% of healthy pattern restored (fresh noise seeds)")
    fig.suptitle(f"Personalized vs one-size-fits-all, {per.patient_id.nunique()} simulated patients "
                 f"(grey band: within 2x noise)", fontsize=10)
    fig.tight_layout()
    out = config.FIG_DIR / f"e3_vs_baselines{tag}.png"
    fig.savefig(out, dpi=150)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--years", type=int, nargs="+", default=list(config.COHORT_STAGES))
    ap.add_argument("--trials", type=int, default=config.OPTUNA_TRIALS)
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--plot-only", action="store_true")
    ap.add_argument("--from-cohort", action="store_true", help="stats + figure from the overnight batch's test patients")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if not (a.plot_only or a.from_cohort):
        test = cohort.split_ids(cohort.make_cohort())["test"][:a.n]
        jobs = [(pid, y, a.trials) for y in a.years for pid in test]
        with Pool(min(a.workers, len(jobs))) as pool:
            list(pool.imap_unordered(run_job, jobs))
    per, plans = load(a.from_cohort)
    summ = stats(per)
    tag = "_cohort" if a.from_cohort else ""
    summ.to_csv(config.RESULTS_DIR / f"e3_summary{tag}.csv", index=False, float_format="%.4f")
    print(summ.round(3).to_string(index=False))
    print(plans.sort_values(["year", "patient_id"]).to_string(index=False))
    print(f"saved {plot(per, summ, tag)}")


if __name__ == "__main__":
    main()
