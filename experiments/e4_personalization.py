"""E4: how often does a patient's best target differ from the average brain's?

Average brain = the template patient (no individual variation: all disease rates x1, all 12 amyloid seeds,
both tau seeds, template connectome). Its plan is optimized once per stage with the same search as E3 and
cached in results/e4_template_y<year>.json. Each patient's personalized plan (E3 files, or the overnight
batch with --from-cohort) is compared with it on the main target (first region, by strength) and on the
move (excite vs calm). Also reported ignoring the side (Temporal_Inf_L vs _R count as the same area),
because a left/right swap is a weaker kind of "different". Mirrors Luppi et al.'s "9 of 10 patients get a different best target".

    python experiments\\e4_personalization.py
    python experiments\\e4_personalization.py --from-cohort      # test patients of the overnight batch

Writes results/e4_personalization[_cohort].csv and prints the counts.
"""
from __future__ import annotations

import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import cohort, config, regions  # noqa: E402
from rewire.types import PatientParams  # noqa: E402

TEMPLATE = PatientParams(patient_id=-1, seed=config.RNG_SEED)


def template_path(year: int) -> Path:
    return config.RESULTS_DIR / f"e4_template_y{year}.json"


def optimize_template(year: int) -> None:
    if template_path(year).exists():
        return
    from rewire import optimize
    from rewire.pipeline import build_context
    ctx = build_context(TEMPLATE, year=year)
    best = optimize.best_plan(ctx, n_trials=config.OPTUNA_TRIALS)
    template_path(year).write_text(json.dumps(
        {"year": year, "plan": best.plan.to_text(regions.names()),
         "targets": [vars(t) for t in best.plan.targets], "J": best.J, "D": best.D}, indent=1, default=float))
    print(f"template y{year}: {best.plan.to_text(regions.names())}", flush=True)


def main_target(targets: list[dict]) -> tuple[str, str]:
    """(region name, move) of the strongest target, or ("none", "none")."""
    if not targets:
        return "none", "none"
    t = max(targets, key=lambda t: t["amplitude"])
    return regions.names()[t["region"]], "excite" if t["sign"] > 0 else "calm"


def area(name: str) -> str:
    """Region without its side: Temporal_Inf_L and Temporal_Inf_R are the same area."""
    return name[:-2] if name.endswith(("_L", "_R")) else name


def patient_plans(from_cohort: bool) -> list[dict]:
    if from_cohort:
        test = set(cohort.split_ids(cohort.make_cohort())["test"])
        recs = [json.loads(p.read_text()) for p in sorted(config.PATIENT_DIR.glob("p*_y*.json"))]
        return [{"patient_id": r["patient_id"], "year": r["year"], "targets": r["best"]["targets"]}
                for r in recs if r["patient_id"] in test and "best" in r]
    recs = [json.loads(p.read_text()) for p in sorted((config.RESULTS_DIR / "e3").glob("p*_y*.json"))]
    return [{"patient_id": r["patient_id"], "year": r["year"], "targets": r["plan_targets"]} for r in recs]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-cohort", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    plans = patient_plans(a.from_cohort)
    years = sorted({p["year"] for p in plans})
    with Pool(min(a.workers, len(years))) as pool:
        pool.map(optimize_template, years)
    rows = []
    for p in plans:
        t = json.loads(template_path(p["year"]).read_text())
        (reg, move), (treg, tmove) = main_target(p["targets"]), main_target(t["targets"])
        rows.append({"patient_id": p["patient_id"], "year": p["year"], "target": reg, "move": move,
                     "template_target": treg, "template_move": tmove,
                     "different_target": reg != treg, "different_area": area(reg) != area(treg),
                     "different_move": move != tmove})
    df = pd.DataFrame(rows).sort_values(["year", "patient_id"])
    tag = "_cohort" if a.from_cohort else ""
    df.to_csv(config.RESULTS_DIR / f"e4_personalization{tag}.csv", index=False)
    print(df.to_string(index=False))
    for year, g in df.groupby("year"):
        print(f"year {year}: {int(g.different_target.sum())} of {len(g)} patients get a different main target "
              f"than the average brain ({g.template_target.iloc[0]}, {g.template_move.iloc[0]}); "
              f"{int(g.different_area.sum())} a different area ignoring side; {int(g.different_move.sum())} a different move")


if __name__ == "__main__":
    main()
