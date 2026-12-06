"""Unit 6: find the best stimulation plan for one patient at one stage.

Contract:
    scan_single_regions(ctx) -> DataFrame (region, sign, amplitude, J)       stage 1 (6b)
    best_plan(ctx, n_trials) -> TreatmentResult                              stage 1 + Optuna (6c-6d)
    baseline_plans() -> dict[name, Plan]                                     6h
    run_baselines(ctx) -> dict[name, TreatmentResult]

All trials of one patient share one noise seed (paired, 6d). best_plan then re-scores the top
RECHECK_TOP_N distinct plans on RECHECK_SEEDS fresh seeds (offset RECHECK_SEED_OFFSET, each paired with
an untreated run on the same seed) and keeps the best average: guards against a plan that won by luck.
Experiments judge on yet other seeds (EVAL_SEED_OFFSET), so this selection doesn't bias them.
6f caching: skipped; every experiment and the cohort runner save results to disk and resume.
"""
from __future__ import annotations

import optuna
import pandas as pd

from . import config, regions
from .pipeline import PatientContext, evaluate
from .types import Plan, Target, TreatmentResult

optuna.logging.set_verbosity(optuna.logging.WARNING)


def baseline_plans() -> dict[str, Plan]:
    a = config.A_MAX_STIM
    prec = regions.indices_of(regions.BASELINE_TARGETS["precuneus"])
    dlpfc = regions.indices_of(regions.BASELINE_TARGETS["dlpfc"])
    return {
        "no_treatment": Plan(label="no_treatment"),
        "global_40hz": Plan(label="global_40hz", global_amplitude=a / config.N_REGIONS),
        "precuneus": Plan([Target(i, +1, a / 2, "steady") for i in prec], label="precuneus"),
        "dlpfc": Plan([Target(dlpfc[0], +1, a, "steady")], label="dlpfc"),
    }


def run_baselines(ctx: PatientContext) -> dict[str, TreatmentResult]:
    return {name: evaluate(ctx, plan) for name, plan in baseline_plans().items()}


def scan_single_regions(ctx: PatientContext, device_mode: str = "tdcs_tms",
                        region_subset: list[int] | None = None) -> pd.DataFrame:
    rows = []
    cand = region_subset or regions.allowed_regions(device_mode)
    for r in cand:
        for sign in (+1, -1):
            for frac in config.SCAN_AMPLITUDE_FRACTIONS:
                res = evaluate(ctx, Plan([Target(r, sign, frac * config.A_MAX_STIM)], label="scan"))
                rows.append({"region": r, "sign": sign, "amplitude": frac * config.A_MAX_STIM,
                             "J": res.J, "D": res.D, "recall": res.recall})
    return pd.DataFrame(rows).sort_values("J").reset_index(drop=True)


def best_plan(ctx: PatientContext, n_trials: int = config.OPTUNA_TRIALS,
              scan: pd.DataFrame | None = None, device_mode: str = "tdcs_tms") -> TreatmentResult:
    if scan is None:
        scan = scan_single_regions(ctx, device_mode)
    top = scan.groupby("region")["J"].min().nsmallest(config.TOP_K_REGIONS).index.tolist()
    waves = list(config.WAVEFORMS)

    def make_plan(trial) -> Plan:
        tg = [Target(trial.suggest_categorical("r1", top), trial.suggest_categorical("s1", [1, -1]),
                     trial.suggest_float("A1", 0.0, config.A_MAX_STIM),
                     trial.suggest_categorical("w1", waves))]
        if trial.suggest_categorical("use2", [False, True]):
            r2 = trial.suggest_categorical("r2", top)
            if r2 != tg[0].region:
                tg.append(Target(r2, trial.suggest_categorical("s2", [1, -1]),
                                 trial.suggest_float("A2", 0.0, config.A_MAX_STIM),
                                 trial.suggest_categorical("w2", waves)))
        return Plan(tg, label="optimized")

    def objective(trial) -> float:
        return evaluate(ctx, make_plan(trial)).J

    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(
        multivariate=True, seed=ctx.patient.seed, n_startup_trials=config.OPTUNA_STARTUP))
    s0 = scan.iloc[0]   # seed the search with the best single-region plan so it can only improve on it
    study.enqueue_trial({"r1": int(s0.region), "s1": int(s0.sign), "A1": float(s0.amplitude),
                         "w1": "steady", "use2": False})
    study.optimize(objective, n_trials=n_trials)
    cands, seen = [Plan(label="optimized")], set()   # "do nothing" competes too: J > 1 plans never win
    for t in sorted((t for t in study.trials if t.value is not None), key=lambda t: t.value):
        plan = make_plan(optuna.trial.FixedTrial(t.params))
        if plan.to_text() not in seen:
            seen.add(plan.to_text())
            cands.append(plan)
        if len(cands) == config.RECHECK_TOP_N + 1:
            break
    return min((recheck(ctx, p) for p in cands), key=lambda r: r.J)


def recheck(ctx: PatientContext, plan: Plan) -> TreatmentResult:
    """6d: plan scored on RECHECK_SEEDS fresh noise seeds; J, D, recall, percent restored averaged."""
    seeds = [ctx.noise_seed + config.RECHECK_SEED_OFFSET + k for k in range(config.RECHECK_SEEDS)]
    rs = [evaluate(ctx, plan, noise_seed=s) for s in seeds]
    mean = lambda f: float(sum(getattr(r, f) for r in rs) / len(rs))  # noqa: E731
    return TreatmentResult(plan=rs[0].plan, J=mean("J"), D=mean("D"), recall=mean("recall"),
                           percent_restored=mean("percent_restored"), readouts=rs[0].readouts)
