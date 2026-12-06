"""E7: is the headline robust to the constants we guessed?

Change one guessed constant at a time, re-optimize the same held-out test patients, and score the plan
and the 4 baselines on the judge seeds (seed + EVAL_SEED_OFFSET + k) exactly like E3. Questions:
  1. Does the personalized plan still beat every fixed plan?          (opt_better_in, p)
  2. Does the recommended region change?                               (same_region_as_base)
  3. How much does the size of the effect move?                        (median % restored)

Sensitivity (our guesses in rewire/config.py, each x0.5 and x2 unless noted):
  penalty weights LAMBDA_E, LAMBDA_S, LAMBDA_R   (search objective only: brain physics unchanged)
  STIM_SPREAD_MM 0 (focal), 10, 40               (field spread)
  STIM_LAM_GAIN, STIM_OSC_GAIN                   (how hard steady / rhythmic stimulation pushes a region)
  HOP_KAPPA                                      (memory compensation per unit of stimulation reach)
  GAMMA_EDGE                                     (disease: how fast damaged regions lose connections; brief E7)
Ablations (does each piece earn its place?):
  no_memory_term (LAMBDA_R = 0), no_sparsity (LAMBDA_S = 0), steady_only (no 10/40 Hz rhythms),
  scan_only (best single region from the scan, no Bayesian search; still competes with "no stimulation")

Conditions that leave the brain physics alone (weights, waveform set, scan-only) reuse the base condition's
single-region scan: its D and recall don't change, so J is recomputed with pipeline.objective_J under the
condition's weights (no new simulations).
Search settings match the cohort runner (scan at strength 0.25, OPTUNA_TRIALS_LIGHT trials), so "base" here
is the reference, not the 150-trial E3 numbers.

    python experiments/e7_ablations.py                      # 10 test patients, all conditions (~3 h on 8 cores)
    python experiments/e7_ablations.py --n 3 --only base spread_0     # quick look
    python experiments/e7_ablations.py --plot-only          # stats + figure from results/e7/

Resumable: finished jobs (results/e7/<cond>_p<id>_y<year>.json) are skipped.
Outputs: results/e7/, results/e7_summary.csv, results/figures/e7_sensitivity.png. Simulated patients only.
"""
from __future__ import annotations

import os  # one thread per worker process: OpenBLAS/numba pools otherwise spin ~17 threads each
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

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

OUT = Path(os.environ.get("E7_OUT", config.RESULTS_DIR / "e7"))   # E7_OUT: scratch dir for test runs
METHODS = ["optimized", "no_treatment", "global_40hz", "precuneus", "dlpfc"]
BASELINES = METHODS[1:]
SCAN_REUSABLE = {"LAMBDA_E", "LAMBDA_S", "LAMBDA_R", "WAVEFORMS", "_SCAN_ONLY"}   # physics unchanged


def conditions() -> dict[str, dict]:
    c = {"base": {}}
    for k, short in (("LAMBDA_E", "lamE"), ("LAMBDA_S", "lamS"), ("LAMBDA_R", "lamR"),
                     ("STIM_LAM_GAIN", "steadygain"), ("STIM_OSC_GAIN", "rhythmgain"), ("HOP_KAPPA", "kappa")):
        v = getattr(config, k)
        c[f"{short}_x0.5"] = {k: v * 0.5}
        c[f"{short}_x2"] = {k: v * 2}
    for mm in (0.0, 10.0, 40.0):
        c[f"spread_{mm:g}mm"] = {"STIM_SPREAD_MM": mm}
    c["gamma_x0.5"] = {"GAMMA_EDGE": config.GAMMA_EDGE * 0.5}
    c["gamma_x2"] = {"GAMMA_EDGE": config.GAMMA_EDGE * 2}
    c["no_memory_term"] = {"LAMBDA_R": 0.0}
    c["no_sparsity"] = {"LAMBDA_S": 0.0}
    c["steady_only"] = {"WAVEFORMS": {"steady": 0.0}}
    c["scan_only"] = {"_SCAN_ONLY": True}
    return c


LABELS = {"base": "reference", "spread_0mm": "focal (no spread)", "spread_10mm": "spread 10 mm",
          "spread_40mm": "spread 40 mm", "gamma_x0.5": "disease edge loss x0.5", "gamma_x2": "disease edge loss x2",
          "no_memory_term": "ABLATION: no memory term", "no_sparsity": "ABLATION: no target-count penalty",
          "steady_only": "ABLATION: steady only (no 10/40 Hz)", "scan_only": "ABLATION: scan only (no Bayesian search)"}
for _k, _w in (("lamE", "dose penalty"), ("lamS", "target-count penalty"), ("lamR", "memory weight"),
               ("steadygain", "steady stim gain"), ("rhythmgain", "rhythmic stim gain"), ("kappa", "memory compensation")):
    LABELS[f"{_k}_x0.5"], LABELS[f"{_k}_x2"] = f"{_w} x0.5", f"{_w} x2"


FROZEN = ("LAMBDA_E", "LAMBDA_S", "LAMBDA_R", "STIM_LAM_GAIN", "STIM_OSC_GAIN", "STIM_SPREAD_MM", "HOP_KAPPA",
          "GAMMA_EDGE", "WAVEFORMS", "RECALL_DEFICIT_FLOOR", "A_MAX_STIM")


def frozen_base() -> dict:
    """Every constant E7 touches, read once at launch. Each job sets all of them (then its one change), so a
    config.py edit during an overnight run can't mix two baselines."""
    return {k: getattr(config, k) for k in FROZEN}


def is_penalty_only(over: dict) -> bool:
    """True if the condition keeps the brain physics: it can reuse the base scan."""
    return bool(over) and set(over) <= SCAN_REUSABLE


def judge_seeds(patient_seed: int) -> list[int]:
    return [patient_seed + config.EVAL_SEED_OFFSET + k for k in range(config.RECHECK_SEEDS)]


def out_path(cond: str, pid: int, year: int) -> Path:
    return OUT / f"{cond}_p{pid}_y{year}.json"


def scan_path(pid: int, year: int) -> Path:
    return OUT / f"scan_base_p{pid}_y{year}.csv"


def run_job(job) -> str:
    cond, over, pid, year, trials, base = job
    out = out_path(cond, pid, year)
    if out.exists():
        return f"{cond} p{pid} y{year}: done before"
    for k, v in {**base, **over}.items():           # this worker process only (maxtasksperchild=1)
        if not k.startswith("_"):
            setattr(config, k, v)
    config.SCAN_AMPLITUDE_FRACTIONS = config.COHORT_SCAN_FRACTIONS
    from rewire import optimize, stim
    from rewire.pipeline import build_context, evaluate, objective_J
    from rewire.types import Plan, Target
    stim.spread_matrix.cache_clear()
    t0 = time.time()
    patient = cohort.make_cohort()[pid]
    ctx = build_context(patient, year=year)
    if is_penalty_only(over):                       # same physics as base: re-weight the base scan
        scan = pd.read_csv(scan_path(pid, year))
        scan["J"] = [objective_J(r.D, Plan([Target(int(r.region), int(r.sign), float(r.amplitude))]), r.recall, ctx)
                     for r in scan.itertuples()]
        scan = scan.sort_values("J").reset_index(drop=True)
    else:
        scan = optimize.scan_single_regions(ctx)
        if cond == "base":
            scan.to_csv(scan_path(pid, year), index=False, float_format="%.5f")
    if over.get("_SCAN_ONLY"):                     # ablation: top scan plan vs no stimulation, same recheck
        s0 = scan.iloc[0]
        cands = [Plan(label="optimized"), Plan([Target(int(s0.region), int(s0.sign), float(s0.amplitude))],
                                               label="optimized")]
        best = min((optimize.recheck(ctx, p) for p in cands), key=lambda r: r.J)
    else:
        best = optimize.best_plan(ctx, n_trials=trials, scan=scan)
    rows = [{"method": name, "seed": s, "J": r.J, "D": r.D, "recall": r.recall, "percent_restored": r.percent_restored}
            for name, plan in {"optimized": best.plan, **optimize.baseline_plans()}.items()
            for s in judge_seeds(patient.seed) for r in [evaluate(ctx, plan, noise_seed=s)]]
    top = scan.groupby("region")["J"].min().nsmallest(5)
    rec = {"condition": cond, "overrides": {k: v for k, v in over.items()}, "base_config": base, "patient_id": pid, "year": year, "memory_d": ctx.memory_d,
           "D_untreated": ctx.D_untreated, "plan": best.plan.to_text(regions.names()),
           "plan_targets": [vars(t) for t in best.plan.targets], "search_J": best.J,
           "scan_top5": [{"region": int(r), "name": regions.names()[r], "J": float(j)} for r, j in top.items()],
           "rows": rows, "seconds": round(time.time() - t0, 1)}
    out.write_text(json.dumps(rec, indent=1, default=float))
    return f"{cond} p{pid} y{year}: {rec['plan']} ({rec['seconds']} s)"


# ---------- analysis ----------
def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    recs = [json.loads(p.read_text()) for p in sorted(OUT.glob("*_p*_y*.json"))]
    long = pd.DataFrame([{"condition": r["condition"], "patient_id": r["patient_id"], "year": r["year"], **row}
                         for r in recs for row in r["rows"]])
    per = long.groupby(["condition", "year", "patient_id", "method"], as_index=False)[
        ["J", "D", "recall", "percent_restored"]].mean()
    plans = pd.DataFrame([{"condition": r["condition"], "patient_id": r["patient_id"], "year": r["year"],
                           "plan": r["plan"], "n_targets": len(r["plan_targets"]),
                           "first_region": r["plan_targets"][0]["region"] if r["plan_targets"] else -1,
                           "regions": tuple(sorted(t["region"] for t in r["plan_targets"])),
                           "areas": tuple(sorted({regions.names()[t["region"]][:-2] for t in r["plan_targets"]}))}
                          for r in recs])
    return per, plans


def stats(per: pd.DataFrame, plans: pd.DataFrame) -> pd.DataFrame:
    from scipy.stats import wilcoxon
    base_regions = plans[plans.condition == "base"].set_index(["year", "patient_id"])["regions"]
    base_areas = plans[plans.condition == "base"].set_index(["year", "patient_id"])["areas"]   # side ignored
    order = list(conditions())
    rows = []
    for (cond, year), g in per.groupby(["condition", "year"]):
        w = g.pivot(index="patient_id", columns="method", values="percent_restored")
        wj = g.pivot(index="patient_id", columns="method", values="J")
        if "optimized" not in w:
            continue
        best_base = wj[BASELINES].min(axis=1)                     # the best fixed plan for each patient
        diff = best_base - wj["optimized"]                         # > 0: personalized better than all 4
        p = wilcoxon(diff).pvalue if len(diff) > 1 and np.any(diff != 0) else 1.0
        pl = plans[(plans.condition == cond) & (plans.year == year)].set_index("patient_id")
        same = [pl.regions.get(i) == base_regions.get((year, i)) for i in pl.index if (year, i) in base_regions]
        same_area = [pl.areas.get(i) == base_areas.get((year, i)) for i in pl.index if (year, i) in base_areas]
        rows.append({"condition": cond, "label": LABELS.get(cond, cond), "year": year, "n": len(w),
                     "median_restored_opt": w["optimized"].median(),
                     "iqr_low": w["optimized"].quantile(0.25), "iqr_high": w["optimized"].quantile(0.75),
                     "median_restored_best_fixed": w[BASELINES].max(axis=1).median(),
                     "median_J_opt": wj["optimized"].median(), "median_J_best_fixed": best_base.median(),
                     "opt_beats_all_fixed_in": int((diff > 0).sum()), "p_vs_best_fixed": p,
                     "no_stimulation_plans": int((pl.n_targets == 0).sum()),
                     "same_targets_as_reference": int(sum(same)) if cond != "base" else np.nan,
                     "same_area_as_reference": int(sum(same_area)) if cond != "base" else np.nan})
    s = pd.DataFrame(rows)
    s["_o"] = s.condition.map({c: i for i, c in enumerate(order)})
    return s.sort_values(["year", "_o"]).drop(columns="_o").reset_index(drop=True)


def plot(summ: pd.DataFrame) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    years = sorted(summ.year.unique())
    order = [c for c in conditions() if c in set(summ.condition)]
    ypos = {c: len(order) - 1 - k for k, c in enumerate(order)}           # reference on top
    band = 200 * config.NOISE_FLOOR_D
    fig, axes = plt.subplots(1, len(years), figsize=(6.4 * len(years) + 2.4, 0.42 * len(order) + 2.2),
                             sharey=True, squeeze=False)
    for ax, year in zip(axes[0], years):
        s = summ[summ.year == year]
        y = np.array([ypos[c] for c in s.condition])
        ax.axvspan(-band, band, color="#eeeeee", zorder=0)
        ax.axvline(0, c="k", lw=0.6)
        ref = s[s.condition == "base"]
        if len(ref):
            ax.axvline(ref.median_restored_opt.iloc[0], c="#d95f02", ls=":", lw=1)
        ax.hlines(y, s.iqr_low, s.iqr_high, color="#d95f02", lw=2, alpha=0.45)
        ax.scatter(s.median_restored_opt, y, c="#d95f02", s=42, zorder=3, label="personalized (median, IQR)")
        ax.scatter(s.median_restored_best_fixed, y, c="#616161", marker="s", s=30, zorder=3,
                   label="best fixed plan for each patient (median)")
        x_txt = ax.get_xlim()[1]
        for r, yy in zip(s.itertuples(), y):
            txt = f"{r.opt_beats_all_fixed_in}/{r.n} win"
            if r.condition != "base":
                txt += f" · same area {int(r.same_area_as_reference)}/{r.n}"
            ax.text(x_txt, yy, "  " + txt, va="center", fontsize=7.5, color="#444")
        ax.set_title(f"Year {year}", fontsize=10)
        ax.set_xlabel("% of healthy rhythm pattern restored (judge seeds)")
        for k in range(len(order)):
            if k % 2 == 0:
                ax.axhspan(k - 0.5, k + 0.5, color="#f7f7f7", zorder=-1)
    axes[0][0].set_yticks(list(ypos.values()), [LABELS.get(c, c) for c in ypos], fontsize=8.5)
    axes[0][0].set_ylim(-0.6, len(order) - 0.4)
    h, l = axes[0][0].get_legend_handles_labels()
    n = int(summ.n.max())
    parts = []                                               # per year, over conditions with all n patients
    for year in sorted(summ.year.unique()):
        full = summ[(summ.year == year) & (summ.n == n)]
        if not len(full):
            continue
        lo, hi = int(full.opt_beats_all_fixed_in.min()), int(full.opt_beats_all_fixed_in.max())
        wl = full.loc[full.opt_beats_all_fixed_in.idxmin()]
        rng = f"{lo}/{n}" if lo == hi else f"{lo}-{hi} of {n}"
        parts.append(f"year {year}: wins in {rng}" + (f" (lowest: {LABELS.get(wl.condition, wl.condition)})"
                                                     if lo < hi else " under every change"))
    partial = int((summ.n < n).sum())
    head = ("E7: one guessed constant changed at a time; personalized vs every fixed plan, " + "; ".join(parts)
            + (f".  {partial} row(s) still running, shown with their n" if partial else ""))
    fig.suptitle(head + "\n'win' = lower J than all 4 fixed plans; 'same area' = same target regions as the reference, "
                 "left/right ignored; grey band: within 2x run-to-run noise\nBlank year-18 rows: not run (stimulation-physics and "
                 "memory constants were tested at year 24 only, for time; the memory weight has no effect at year 18)",
                 fontsize=9.5)
    fig.legend(h, l, loc="lower center", fontsize=8, ncol=2, bbox_to_anchor=(0.5, 0.0), frameon=False)
    fig.tight_layout(rect=(0, 0.05, 0.93, 0.93))
    out = config.FIG_DIR / "e7_sensitivity.png"
    fig.savefig(out, dpi=150)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10, help="number of test-split patients")
    ap.add_argument("--trials", type=int, default=config.OPTUNA_TRIALS_LIGHT)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--only", nargs="+", help="condition names to run")
    ap.add_argument("--plot-only", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if not a.plot_only:
        conds = {k: v for k, v in conditions().items() if not a.only or k in a.only or k == "base"}
        test = cohort.split_ids(cohort.make_cohort())["test"][:a.n]
        # year 18: the optimizer says "no stimulation" there, so only the objective weights can change that
        # LAMBDA_R only acts through the recall term, which is 0 at year 18 (no memory deficit yet, RECALL_DEFICIT_FLOOR):
        # those year-18 runs would just repeat the reference, so they're skipped.
        memory_only = lambda o: bool(o) and set(o) <= {"LAMBDA_R"}                             # noqa: E731
        years = lambda c, o: ((24,) if memory_only(o) else (18, 24)) if (c == "base" or is_penalty_only(o)) \
            else (24,)                                                                           # noqa: E731
        base = frozen_base()
        (OUT / "base_config.json").write_text(json.dumps(base, indent=1)) if not (OUT / "base_config.json").exists() else None
        saved = json.loads((OUT / "base_config.json").read_text())
        if saved != json.loads(json.dumps(base)):
            sys.exit(f"config.py changed since this E7 run started ({OUT / 'base_config.json'}). Finish it with the "
                     "saved values (restore them in config.py) or move results/e7 aside and start over.")
        phase1 = [("base", {}, pid, y, a.trials, base) for pid in test for y in (18, 24)]
        phase2 = [(c, o, pid, y, a.trials, base) for c, o in conds.items() if c != "base"
                  for pid in test for y in years(c, o)]
        phase2.sort(key=lambda j: is_penalty_only(j[1]))          # physics jobs first: they're the long ones
        todo = [j for j in phase1 + phase2 if not out_path(j[0], j[2], j[3]).exists()]
        print(f"E7: {len(todo)} jobs to run ({len(phase1) + len(phase2) - len(todo)} done), {a.workers} workers",
              flush=True)
        t0 = time.time()
        k = 0
        for phase in (phase1, phase2):                             # base scans must exist before penalty jobs
            jobs = [j for j in phase if not out_path(j[0], j[2], j[3]).exists()]
            if not jobs:
                continue
            with Pool(min(a.workers, len(jobs)), maxtasksperchild=1) as pool:
                for msg in pool.imap_unordered(run_job, jobs):
                    k += 1
                    eta = (time.time() - t0) / k * (len(todo) - k) / 60
                    print(f"[{k}/{len(todo)}] {msg}   ETA {eta:.0f} min", flush=True)
    if not any(OUT.glob("*_p*_y*.json")):
        sys.exit(f"No E7 results in {OUT} yet.")
    per, plans = load()
    summ = stats(per, plans)
    summ.to_csv(config.RESULTS_DIR / "e7_summary.csv", index=False, float_format="%.4f")
    print(summ.round(3).to_string(index=False))
    print(f"saved {plot(summ)}")


if __name__ == "__main__":
    main()
