"""Unit 5c/5g checks: calibration and whether stimulation reaches the right place.

    python scripts\\check_stim.py

1. Steady excite raises the target's amplitude, steady calm lowers it (A = 0.25, 0.5, 1).
2. A 40 Hz plan shows up as a 40 Hz bump in the target's spectrum; 10 Hz plan for comparison.
3. Spread: top-3 connected neighbours vs the 3 least connected regions.
4. Effect on D for a year-24 patient (same noise seed as untreated), vs NOISE_FLOOR_D.
"""
from __future__ import annotations

import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.signal import welch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rewire import brain, config, regions, stim  # noqa: E402
from rewire.types import Plan, Target  # noqa: E402

TARGET = regions.indices_of(["Precuneus_L"])[0]
SEEDS = (0, 1)


def run(job):
    sign, amp, wave, seed = job
    C, D = brain.load_connectome()
    p = brain.healthy_node_params()
    plan = Plan([Target(TARGET, sign, amp, wave)]) if amp > 0 else Plan()
    p["lam"] = p["lam"] + stim.plan_to_lam_shift(plan)
    _, x = brain.simulate(C, D, p, ext_input=stim.plan_to_input(plan), noise_seed=seed)
    x = x[:, int(config.TRANSIENT_SECONDS * config.FS_OUT):]
    x = x - x.mean(1, keepdims=True)
    f, P = welch(x, fs=config.FS_OUT, nperseg=config.WELCH_NPERSEG, axis=1)
    order = [i for i in np.argsort(-C[TARGET]) if i != TARGET]
    return job, x[TARGET].std(), x[order[:3]].std(1).mean(), x[order[-3:]].std(1).mean(), \
        P[TARGET, np.argmin(abs(f - 40))], P[TARGET, np.argmin(abs(f - 10))]


def main():
    jobs = [(0, 0.0, "steady", s) for s in SEEDS]
    jobs += [(sg, a, "steady", s) for sg in (1, -1) for a in (0.25, 0.5, 1.0) for s in SEEDS]
    jobs += [(1, a, w, s) for w in ("40hz", "10hz") for a in (0.5, 1.0) for s in SEEDS]
    with Pool(7) as pool:
        res = pool.map(run, jobs)
    base = {j[3]: r for j, *r in res if j[1] == 0}
    print(f"target: {regions.names()[TARGET]}   (ratios vs no stimulation, same noise seed)")
    print("plan                 target amp   top-3 neighbours  3 weakest-linked   40Hz pow  10Hz pow")
    for key in sorted({j[:3] for j, *_ in res if j[1] > 0}, key=lambda k: (k[2], -k[0], k[1])):
        rows = [(j, r) for j, *r in res if j[:3] == key]
        rat = np.mean([[r[i] / base[j[3]][i] for i in range(5)] for j, r in rows], 0)
        name = f"{'excite' if key[0] > 0 else 'calm':6} {key[2]:6} A={key[1]:.2f}"
        print(f"{name:20} x{rat[0]:5.2f}       x{rat[1]:5.3f}           x{rat[2]:5.3f}          "
              f"x{rat[3]:8.1f}  x{rat[4]:5.2f}")

    from rewire.pipeline import build_context, evaluate
    from rewire.types import PatientParams
    ctx = build_context(PatientParams(0, 0), year=24)
    print(f"\nyear-24 patient, D (untreated = 1, noise floor {config.NOISE_FLOOR_D}):")
    for plan in (Plan([Target(TARGET, 1, 1.0)]), Plan([Target(TARGET, -1, 1.0)]),
                 Plan([Target(TARGET, 1, 1.0, "40hz")]),
                 Plan([Target(i, 1, 0.5) for i in regions.indices_of(["Precuneus_L", "Precuneus_R"])]),
                 Plan(global_amplitude=1.0 / config.N_REGIONS),
                 Plan(global_amplitude=1.0)):
        r = evaluate(ctx, plan)
        print(f"   D = {r.D:.3f}  ({r.percent_restored:+5.1f}% restored)  {plan.to_text(regions.names())}")


if __name__ == "__main__":
    main()
