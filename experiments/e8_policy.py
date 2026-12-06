"""E8 (brief 8d-8e): does the learned policy generalize to new patients?

Test-split patients of the overnight batch. Each method's plan is run through the simulator on the same
judge seeds (`seed + EVAL_SEED_OFFSET + k`) the optimizer's plan was scored on, paired with untreated runs:
    optimizer       per-patient search, minutes (numbers read from the cohort file)
    policy          surrogate MLP, milliseconds (results/policy_surrogate.pt, scripts/train_policy.py)
    nearest         copy the plan of the closest training patient (same stage) by damage features
    average_brain   the template patient's plan for that stage (E4), given to everyone
Metrics: regret = J(method) - J(optimizer); share of the optimizer's benefit = restored(method) /
restored(optimizer), only where the optimizer beats 2x noise; top-3 hit = optimizer's main region among the
policy's 3 best-scored regions; time per recommendation.

    python experiments\\e8_policy.py [--workers 6]
    python experiments\\e8_policy.py --split val --variants --limit 20 --out DIR   # try variants on val

--variants adds "policy_top2": the surrogate's two best distinct regions, each at the policy's strength (a third
of the optimizer's year-24 plans use 2 targets). With --out, the summary and figure go to that folder too.

Writes results/e8/<id>_y<year>.json (resumable), results/e8_summary.csv, results/figures/e8_policy.png.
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
from rewire import cohort, config, policy, regions  # noqa: E402
from rewire.types import Plan, Target  # noqa: E402

OUT = config.RESULTS_DIR / "e8"
METHODS = ["optimizer", "policy", "nearest", "average_brain"]


def template_plan(year: int) -> Plan:
    t = json.loads((config.RESULTS_DIR / f"e4_template_y{year}.json").read_text())
    return Plan([Target(**d) for d in t["targets"]], label="average_brain")


def run_one(job):
    rec, plans, ms, out_dir = job
    out = Path(out_dir) / f"p{rec['patient_id']}_y{rec['year']}.json"
    if out.exists():
        return
    from rewire.pipeline import build_context, evaluate
    p = cohort.make_cohort()[rec["patient_id"]]
    ctx = build_context(p, rec["year"])
    rows = [r for r in rec["rows"] if r["method"] == "optimized"]
    rows = [{**r, "method": "optimizer"} for r in rows]
    for name, d in plans.items():
        plan = policy.plan_from_dict(d)
        for r in rec["rows"][:config.RECHECK_SEEDS]:
            res = evaluate(ctx, plan, noise_seed=r["seed"])
            rows.append({"method": name, "seed": r["seed"], "J": res.J, "D": res.D, "recall": res.recall,
                         "percent_restored": res.percent_restored})
    out.write_text(json.dumps({"patient_id": rec["patient_id"], "year": rec["year"], "rows": rows,
                               "plans": {k: Plan(**{**v, "targets": [Target(**t) for t in v["targets"]]})
                                         .to_text(regions.names()) for k, v in plans.items()},
                               "policy_ms": ms, "optimizer_s": rec["seconds"]}, indent=1, default=float))


def main_region(d: dict) -> int | None:
    return max(d["targets"], key=lambda t: t["amplitude"])["region"] if d["targets"] else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=None, help="only the first N test patient-stages (a quick check)")
    ap.add_argument("--out", default=None, help="folder for per-patient files (default results/e8)")
    ap.add_argument("--split", default="test", choices=["test", "val"], help="val: compare variants without test")
    ap.add_argument("--variants", action="store_true", help="also score policy_top2")
    a = ap.parse_args()
    global OUT
    if a.out:
        OUT = Path(a.out)
    OUT.mkdir(parents=True, exist_ok=True)
    train, test = policy.load_cohort("train"), policy.load_cohort(a.split)
    sur = policy.SurrogatePolicy.load()
    nn = {y: policy.NearestNeighborPolicy().fit([r["features"] for r in train if r["year"] == y],
                                                [r["best"] for r in train if r["year"] == y])
          for y in {r["year"] for r in test}}
    jobs, hits = [], []
    for r in test[:a.limit]:
        f = np.array(r["features"], np.float32)
        t0 = time.perf_counter()
        pol = sur.recommend(f)
        ms = 1000 * (time.perf_counter() - t0)
        top3 = list(dict.fromkeys(pl.targets[0].region for _, pl in sur.ranked(f)))[:3]
        opt_region = main_region(r["best"])
        if opt_region is not None:
            hits.append(opt_region in top3)
        plans = {"policy": pol.to_dict(), "nearest": nn[r["year"]].recommend(f),
                 "average_brain": template_plan(r["year"]).to_dict()}
        if a.variants and len(pol.targets) == 1:
            second = next(pl.targets[0] for _, pl in sur.ranked(f) if pl.targets[0].region != pol.targets[0].region)
            plans["policy_top2"] = Plan([pol.targets[0], Target(second.region, second.sign, pol.targets[0].amplitude)],
                                        label="policy_top2").to_dict()
        jobs.append((r, plans, ms, str(OUT)))
    with Pool(a.workers) as pool:
        pool.map(run_one, jobs)

    recs = [json.loads(p.read_text()) for p in sorted(OUT.glob("p*_y*.json"))]
    long = pd.DataFrame([{"patient_id": r["patient_id"], "year": r["year"], **row} for r in recs for row in r["rows"]])
    per = long.groupby(["year", "patient_id", "method"], as_index=False)[["J", "percent_restored"]].mean()
    wide_J = per.pivot_table(index=["year", "patient_id"], columns="method", values="J")
    wide_R = per.pivot_table(index=["year", "patient_id"], columns="method", values="percent_restored")
    thr = 200 * config.NOISE_FLOOR_D
    methods = [m for m in METHODS + ["policy_top2"] if m in per.method.unique()]
    dest = OUT if a.out else config.RESULTS_DIR
    rows = []
    for year in sorted(per.year.unique()):
        J, R = wide_J.loc[year], wide_R.loc[year]
        real = R.optimizer > thr
        for m in methods:
            rows.append({"year": year, "method": m, "n": len(J), "median_J": J[m].median(),
                         "median_regret": (J[m] - J.optimizer).median(),
                         "median_restored": R[m].median(),
                         "median_share_of_optimizer": (R[m][real] / R.optimizer[real]).median() if real.any() else np.nan,
                         "n_optimizer_beats_noise": int(real.sum())})
    summ = pd.DataFrame(rows)
    summ.to_csv(dest / "e8_summary.csv", index=False, float_format="%.4f")
    print(summ.round(3).to_string(index=False))
    if hits:
        print(f"top-3 hit rate (optimizer's main region in the policy's top 3): {np.mean(hits):.0%} of {len(hits)}")
    print(f"policy: {np.median([r['policy_ms'] for r in recs]):.1f} ms per plan; optimizer: "
          f"{np.median([r['optimizer_s'] for r in recs]) / 60:.1f} min per patient-stage")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    years = sorted(per.year.unique())
    fig, axes = plt.subplots(1, len(years), figsize=(5 * len(years), 4), squeeze=False)
    colors = {"optimizer": "#7f7f7f", "policy": "#d95f02", "nearest": "#1b9e77", "average_brain": "#7570b3",
              "policy_top2": "#e7298a"}
    for ax, year in zip(axes[0], years):
        g = summ[summ.year == year]
        ax.bar(g.method, g.median_restored, color=[colors[m] for m in g.method])
        ax.axhspan(-thr, thr, color="#eeeeee", zorder=0)
        s = g.set_index("method").median_share_of_optimizer.get("policy", np.nan)
        ax.set_title(f"Year {year}: policy gets {s:.0%} of the optimizer's benefit (median)" if s == s
                     else f"Year {year}", fontsize=10)
        ax.set_ylabel("median % of healthy pattern restored")
    fig.suptitle(f"New patients ({wide_J.index.get_level_values('patient_id').nunique()} {a.split} patients): "
                 "policy in milliseconds vs optimizer in minutes", fontsize=10)
    fig.tight_layout()
    out = (OUT if a.out else config.FIG_DIR) / "e8_policy.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
