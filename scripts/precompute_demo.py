"""Unit 10a: bundle everything the demo shows into results/demo/p<id>.json, so app.py only reads files.

    python scripts/precompute_demo.py                  # every patient that has E3 or cohort results
    python scripts/precompute_demo.py --ids 32 56      # just these patients
    python scripts/precompute_demo.py --voice          # also make the ElevenLabs clips (needs .env)
    python scripts/precompute_demo.py --voice-only --voice-ids 46 14 --voice-years 24   # just the demo clips
    python scripts/precompute_demo.py --ids 32 --quick # DEV ONLY: no saved plan yet -> light search here

Plan sources, best first: results/patients/p<id:04d>_y<year>.json (overnight cohort, 60 trials),
results/e3/p<id>_y<year>.json (E3, 150 trials), --quick (scan at 0.25 + QUICK_TRIALS; marked in the app).
Per patient this runs ~16 simulations (one per disease year, plus treated runs at each stage): ~30 s.
The bundles are small (~70 KB) and committed, so the demo works on a clone without the gitignored cohort.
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import brain, cohort, config, disease, memory, readouts, regions  # noqa: E402
from rewire.types import Plan, Target  # noqa: E402

OUT = config.RESULTS_DIR / "demo"
E3_DIR = config.RESULTS_DIR / "e3"
SPEC_MAX_HZ = 45.0            # keep the spectrum up to here (covers alpha and 40 Hz stimulation)
QUICK_TRIALS = 12             # --quick only


def plan_from_dict(d: dict) -> Plan:
    return Plan([Target(**t) for t in d.get("targets", [])], label=d.get("label", "optimized"),
                global_amplitude=d.get("global_amplitude", 0.0))


def find_plan(pid: int, year: int) -> tuple[str, Plan, list[dict]] | None:
    """(source, plan, judge-seed rows) from the best saved result, or None."""
    p = config.PATIENT_DIR / f"p{pid:04d}_y{year}.json"
    if p.exists():
        r = json.loads(p.read_text())
        if "best" in r and "rows" in r:
            return "cohort", plan_from_dict(r["best"]), r["rows"]
    p = E3_DIR / f"p{pid}_y{year}.json"
    if p.exists():
        r = json.loads(p.read_text())
        return "e3", Plan([Target(**t) for t in r["plan_targets"]], label="optimized"), r["rows"]
    return None


def quick_plan(ctx) -> tuple[str, Plan, list[dict]]:
    from rewire import optimize
    from rewire.pipeline import evaluate
    config.SCAN_AMPLITUDE_FRACTIONS = config.COHORT_SCAN_FRACTIONS
    best = optimize.best_plan(ctx, n_trials=QUICK_TRIALS)
    judge = [ctx.patient.seed + config.EVAL_SEED_OFFSET + k for k in range(config.RECHECK_SEEDS)]
    rows = [{"method": name, "seed": sd, **{f: getattr(r, f) for f in ("J", "D", "recall", "percent_restored")}}
            for name, plan in {"optimized": best.plan, **optimize.baseline_plans()}.items()
            for sd in judge for r in [evaluate(ctx, plan, noise_seed=sd)]]
    return "quick", best.plan, rows


def load_scan(pid: int, year: int):
    """The single-region scan behind the plan (cohort file's `scan`, else E3's scan CSV), or None."""
    import pandas as pd
    p = config.PATIENT_DIR / f"p{pid:04d}_y{year}.json"
    if p.exists():
        r = json.loads(p.read_text())
        if "scan" in r:
            return pd.DataFrame(r["scan"])
    p = E3_DIR / f"scan_p{pid}_y{year}.csv"
    return pd.read_csv(p) if p.exists() else None


def scan_top(scan, ctx, k: int = 12) -> list[dict]:
    """Best strength per region and sign, J recomputed under today's weights (D and recall don't depend on
    them), top k regions. This is the 'why this target?' view: the evidence the search started from."""
    from rewire.pipeline import objective_J
    scan = scan.copy()
    scan["J"] = [objective_J(r.D, Plan([Target(int(r.region), int(r.sign), float(r.amplitude))]), r.recall, ctx)
                 for r in scan.itertuples()]
    best = scan.sort_values("J").groupby("region", as_index=False).first().nsmallest(k, "J")
    return [{"region": int(r.region), "sign": int(r.sign), "amplitude": float(r.amplitude), "J": float(r.J),
             "D": float(r.D), "recall": float(r.recall),
             "percent_restored": float(readouts.percent_restored(ctx.D_untreated, r.D))} for r in best.itertuples()]


def device_version(plan: Plan, ctx, seed: int) -> dict | None:
    """The plan as a real scalp montage (Agent A's rewire/electrodes.py), scored on the same judge seeds.
    mA only maps a device onto the model; nothing here is a dose. None if there's no plan or no device model."""
    if not plan.targets:
        return None
    try:
        from rewire import electrodes
        from rewire.pipeline import evaluate
        dev = electrodes.plan_to_montage(plan)
    except Exception as e:                            # device model missing or broken: bundle without it
        print(f"  device version skipped ({type(e).__name__}: {e})")
        return None
    dplan = dev["plan"]
    judge = [seed + config.EVAL_SEED_OFFSET + k for k in range(config.RECHECK_SEEDS)]
    rows = [{"method": "device", "seed": sd, **{f: getattr(r, f) for f in ("J", "D", "recall", "percent_restored")}}
            for sd in judge for r in [evaluate(ctx, dplan, noise_seed=sd)]] if dplan.targets else []
    return {"montage": [[n, float(mA)] for n, mA in dev["montage"]], "text": dev["text"], "kind": dev["kind"],
            "fraction": float(dev["fraction"]), "spill": float(dev["spill"]), "plan": dplan.to_dict(), "rows": rows}


def spectrum(r) -> list[float]:
    keep = r.freqs <= SPEC_MAX_HZ
    return np.round(np.log10(r.psd_mean[keep] + 1e-12), 4).tolist()


def build(job) -> str:
    pid, quick = job
    from rewire import policy
    from rewire.pipeline import build_context, evaluate, healthy_reference
    t0 = time.time()
    p = cohort.make_cohort()[pid]
    C, Dm = brain.load_connectome(conn_noise_sigma=p.conn_noise_sigma, seed=p.seed)
    hp = brain.healthy_node_params(seed=p.seed)
    healthy, amp = healthy_reference(C, Dm, hp, p.seed, key=(p.seed, p.conn_noise_sigma))
    mem = memory.HopfieldMemory(seed=p.seed)
    years = []
    for snap in disease.progress(p, C):               # one untreated brain per disease year, 0..30
        _, x = brain.simulate(snap.W, Dm, disease.snapshot_to_node_params(snap, hp), noise_seed=p.seed)
        r = readouts.compute_readouts(x, healthy_amplitude=amp)
        d = memory.memory_damage(snap)
        years.append({"year": snap.year, "amyloid": np.round(snap.q_beta, 4).tolist(),
                      "tau": np.round(snap.q_tau, 4).tolist(), "peak_hz": r.peak_freq, "cog_hz": r.cog_freq,
                      "hyperactivity": np.round(r.hyperactivity, 4).tolist(),
                      "memory_d": d, "recall": mem.recall_score(d, 1.0, p.seed), "spectrum": spectrum(r)})
    stages = {}
    for year in config.COHORT_STAGES:
        ctx = build_context(p, year)
        found = find_plan(pid, year) or (quick_plan(ctx) if quick else None)
        if found is None:
            continue
        source, plan, rows = found
        treated = evaluate(ctx, plan)                  # search seed: for the spectrum picture only
        stages[str(year)] = {
            "source": source, "plan": plan.to_dict(), "rows": rows,
            "memory_d": ctx.memory_d, "recall_untreated": ctx.recall_untreated,
            "recall_healthy": ctx.recall_healthy, "peak_untreated": ctx.untreated.peak_freq,
            "peak_treated": treated.readouts.peak_freq,
            "spectrum_untreated": spectrum(ctx.untreated), "spectrum_treated": spectrum(treated.readouts),
            "features": np.round(policy.patient_features(ctx), 5).tolist(),
        }
        scan = load_scan(pid, year)
        if scan is not None:
            stages[str(year)]["scan_top"] = scan_top(scan, ctx)
        device = device_version(plan, ctx, p.seed)
        if device:
            stages[str(year)]["device"] = device
        if policy.SURROGATE_PATH.exists():             # learned policy's plan, scored on the same judge seeds
            pplan = policy.recommend(np.asarray(stages[str(year)]["features"], np.float32))
            judge = [p.seed + config.EVAL_SEED_OFFSET + k for k in range(config.RECHECK_SEEDS)]
            stages[str(year)]["policy"] = {
                "plan": pplan.to_dict(), "model_mtime": policy.SURROGATE_PATH.stat().st_mtime,
                "rows": [{"method": "policy", "seed": sd, **{f: getattr(r, f) for f in
                                                              ("J", "D", "recall", "percent_restored")}}
                         for sd in judge for r in [evaluate(ctx, pplan, noise_seed=sd)]]}
    if not stages:
        return f"p{pid}: no saved plan (run E3 / the cohort first, or --quick for dev)"
    rec = {"patient_id": pid, "seed": p.seed, "tau_seed_side": p.tau_seed_side,
           "freqs": np.round(healthy.freqs[healthy.freqs <= SPEC_MAX_HZ], 3).tolist(),
           "healthy": {"peak_hz": healthy.peak_freq, "cog_hz": healthy.cog_freq, "spectrum": spectrum(healthy),
                       "recall": mem.recall_score(0.0, 1.0, p.seed)},
           "years": years, "stages": stages, "tracts": tract_series(p), "memory_picture": memory_pictures(p, stages), "seconds": round(time.time() - t0, 1)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"p{pid}.json").write_text(json.dumps(rec, separators=(",", ":"), default=float))
    return f"p{pid}: stages {list(stages)} from {sorted({s['source'] for s in stages.values()})} ({rec['seconds']} s)"


def saved_ids() -> list[int]:
    ids = {int(f.stem.split("_")[0][1:]) for f in E3_DIR.glob("p*_y*.json")}
    test = set(cohort.split_ids(cohort.make_cohort())["test"])    # cohort: show held-out patients only
    ids |= {int(f.stem.split("_")[0][1:]) for f in config.PATIENT_DIR.glob("p*_y*.json")} & test
    return sorted(ids)


def tract_series(p) -> dict:
    """Named-tract integrity (damaged / healthy weight) at every disease snapshot. Disease ODE only, ~3 s."""
    from rewire import tracts
    C, _ = brain.load_connectome(conn_noise_sigma=p.conn_noise_sigma, seed=p.seed)
    edges = tracts.tract_edges(C)
    snaps = disease.progress(p, C)
    per = [tracts.tract_integrity(C, s.W, edges) for s in snaps]
    return {"years": [s.year for s in snaps], "names": list(per[0]),
            "integrity": {n: [round(x[n], 4) for x in per] for n in per[0]},
            "edges": {n: len(e) for n, e in edges.items()}, "missing": tracts.MISSING}


def memory_pictures(p, stages: dict) -> dict:
    """One typical stored memory, neuron by neuron: which neurons recall wrongly at every disease year, and at
    each treatment stage with the plan's compensation. Same random stream as memory.recall_score."""
    from rewire import memory, memory_view
    from rewire.types import Plan as _P, Target as _T
    C, _ = brain.load_connectome(conn_noise_sigma=p.conn_noise_sigma, seed=p.seed)
    snaps = disease.progress(p, C)
    mem = memory.HopfieldMemory(seed=p.seed)
    d24 = memory.memory_damage(disease.snapshot_at(snaps, max(config.COHORT_STAGES)))
    k = memory_view.typical_pattern(mem, d24, p.seed)
    out = {"pattern": k, "n": mem.n, "stored": mem.patterns[k].astype(int).tolist(), "years": [], "treated": {}}
    for s in snaps:
        r = memory_view.recall_state(mem, memory.memory_damage(s), 1.0, p.seed, k)
        out["years"].append({"year": s.year, "wrong": r["wrong"], "overlap": round(r["overlap"], 3)})
    for y, st in stages.items():
        plan = _P([_T(**t) for t in st["plan"]["targets"]])
        snap = disease.snapshot_at(snaps, float(y))
        d = memory.memory_damage(snap)
        c = memory.compensation_from_plan(plan, snap.W, d) if plan.targets else 1.0
        r = memory_view.recall_state(mem, d, c, p.seed, k)
        out["treated"][y] = {"wrong": r["wrong"], "overlap": round(r["overlap"], 3), "compensation": round(float(c), 3)}
    return out


def add_tracts(path: str) -> str:
    f = Path(path)
    rec = json.loads(f.read_text())
    p = cohort.make_cohort()[rec["patient_id"]]
    rec["tracts"] = tract_series(p)
    rec["memory_picture"] = memory_pictures(p, rec["stages"])
    f.write_text(json.dumps(rec, separators=(",", ":"), default=float))
    return f"{f.stem}: tracts and memory picture added"


def make_voice(ids: list[int] | None = None, years: list[int] | None = None, budget: int = 8000):
    """Pre-generate briefings (both audiences) so the demo never waits on the network. ElevenLabs bills per
    character (free tier ~10k/month), so this lists the cost first, skips clips already cached, and stops
    before `budget` new characters. Order: the patients in `ids` first, in that order."""
    from rewire import voice
    bundles = {json.loads(f.read_text())["patient_id"]: json.loads(f.read_text()) for f in OUT.glob("p*.json")}
    order = [i for i in (ids or []) if i in bundles] + ([] if ids else sorted(bundles))
    todo = [(pid, int(y), a, voice.briefing_from_bundle(bundles[pid], int(y), a))
            for pid in order for y in bundles[pid]["stages"] if not years or int(y) in years for a in voice.AUDIENCES]
    todo = [t for t in todo if voice.cached_audio(t[3], t[2]) is None]
    if voice.cached_audio(voice.INTRO, "clinician") is None:          # the sidebar's spoken introduction first
        todo.insert(0, (-1, 0, "clinician", voice.INTRO))
    print(f"{len(todo)} clips to make, {sum(len(t[3]) for t in todo)} characters (budget {budget})")
    used = 0
    for pid, year, audience, text in todo:
        if used + len(text) > budget:
            print(f"stopping: next clip would pass the budget ({used} used). Raise --voice-budget to make more.")
            return
        try:
            path = voice.synthesize(text, audience=audience)
            used += len(text)
            print(f"p{pid} y{year} {audience}: {path.name} ({len(text)} chars)")
        except Exception as e:                       # keep the text; the app shows it anyway
            print(f"p{pid} y{year} {audience}: voice failed ({type(e).__name__}: {e})")
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", type=int, nargs="+")
    ap.add_argument("--quick", action="store_true", help="dev only: light search when no saved plan exists")
    ap.add_argument("--voice", action="store_true", help="also generate ElevenLabs clips for every bundle")
    ap.add_argument("--voice-only", action="store_true")
    ap.add_argument("--tracts-only", action="store_true", help="add named-tract integrity and the memory picture to existing bundles (fast, no brain sims)")
    ap.add_argument("--voice-ids", type=int, nargs="+", help="make clips for these patients only (in this order)")
    ap.add_argument("--voice-years", type=int, nargs="+", help="make clips for these stages only, e.g. 24")
    ap.add_argument("--voice-budget", type=int, default=8000, help="max new characters sent to ElevenLabs")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.tracts_only:
        with Pool(min(a.workers, 4)) as pool:
            for msg in pool.imap_unordered(add_tracts, [str(f) for f in sorted(OUT.glob("p*.json"))]):
                print(msg, flush=True)
        return
    if not a.voice_only:
        ids = a.ids or saved_ids()
        if not ids:
            sys.exit("No E3 or cohort results found. Pass --ids (and --quick for a dev-only plan).")
        with Pool(min(a.workers, len(ids))) as pool:
            for msg in pool.imap_unordered(build, [(i, a.quick) for i in ids]):
                print(msg, flush=True)
    if a.voice or a.voice_only:
        make_voice(a.voice_ids, a.voice_years, a.voice_budget)


if __name__ == "__main__":
    main()
