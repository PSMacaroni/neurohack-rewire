"""E9: could a real device do this? The optimizer's plan -> the best real montage -> back to a plan -> simulator.

For each patient-stage in results/patients (test split by default, --all for every file):
    1. plan_to_montage(best, "tdcs"): every electrode pair / HD 4x1 ring at <= 2 mA (rewire/electrodes.py)
    2. if tDCS reaches < DBS_FALLBACK of the intended amplitude, also plan_to_montage(best, "dbs")
    3. montage_to_plan(montage) and evaluate it on the optimizer's own judge seeds (rows method == "optimized"),
       each paired with the untreated run on the same seed. Optimizer numbers are read from the file.
Share of benefit = device % restored / optimizer % restored, only where the optimizer beats 2x NOISE_FLOOR_D
(as E8). Patient-stages whose best plan is "no stimulation" are skipped and counted.
mA and V/m only map the plan onto a device; the model runs in model units. Not medical advice.

    python experiments\\e9_device.py [--all] [--workers 2] [--limit N]

Writes results/e9/p<id>_y<year>.json (resumable), results/e9_summary.csv, results/figures/e9_device.png.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import cohort, config, electrodes, regions  # noqa: E402
from rewire.types import Plan, Target  # noqa: E402

OUT = config.RESULTS_DIR / "e9"
DBS_FALLBACK = 0.3          # tDCS fraction below this -> also try a DBS lead (our choice)


def _plan(d: dict) -> Plan:
    return Plan([Target(**t) for t in d["targets"]], label=d.get("label", "optimized"),
                global_amplitude=d.get("global_amplitude", 0.0))


def run_one(path: str) -> None:
    rec = json.loads(Path(path).read_text())
    out = OUT / f"p{rec['patient_id']}_y{rec['year']}.json"
    if out.exists():
        return
    from rewire.pipeline import build_context, evaluate
    best = _plan(rec["best"])
    opt = [r for r in rec["rows"] if r["method"] == "optimized"]
    ctx = build_context(cohort.make_cohort()[rec["patient_id"]], rec["year"])
    names = regions.names()
    devices = {"tdcs": electrodes.plan_to_montage(best, "tdcs")}
    if devices["tdcs"]["fraction"] < DBS_FALLBACK:
        devices["dbs"] = electrodes.plan_to_montage(best, "dbs")
    rows = [{**{k: r[k] for k in ("seed", "J", "D", "recall", "percent_restored")}, "method": "optimizer"} for r in opt]
    info = {}
    for mode, m in devices.items():
        for r in opt:
            res = evaluate(ctx, m["plan"], noise_seed=r["seed"])
            rows.append({"method": mode, "seed": r["seed"], "J": res.J, "D": res.D, "recall": res.recall,
                         "percent_restored": res.percent_restored})
        info[mode] = {"montage": m["montage"], "text": m["text"], "kind": m["kind"], "fraction": m["fraction"],
                      "spill": m["spill"], "waveform_note": m.get("waveform_note", ""),
                      "plan_text": m["plan"].to_text(names)}
    out.write_text(json.dumps({"patient_id": rec["patient_id"], "year": rec["year"],
                               "optimizer_plan": best.to_text(names), "devices": info, "rows": rows},
                              indent=1, default=float))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="every patient file, not just the test split")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit", type=int, default=None, help="at most this many patient-stages (quick test)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    test = set(cohort.split_ids(cohort.make_cohort())["test"])
    jobs, n_empty, n_dropped = [], 0, 0
    for p in sorted(config.PATIENT_DIR.glob("p*_y*.json")):
        r = json.loads(p.read_text())
        if not a.all and r.get("patient_id") not in test:
            continue
        if "best" not in r or not any(x["method"] == "optimized" for x in r.get("rows", [])):
            n_dropped += 1
            continue
        if not r["best"]["targets"] and not r["best"].get("global_amplitude"):
            n_empty += 1
            continue
        jobs.append(str(p))
    jobs = jobs[:a.limit] if a.limit else jobs
    print(f"{len(jobs)} patient-stages to check; skipped {n_empty} with 'no stimulation' as best, "
          f"{n_dropped} without optimizer results")
    with Pool(min(a.workers, max(1, len(jobs)))) as pool:
        pool.map(run_one, jobs)

    recs = [json.loads(p.read_text()) for p in sorted(OUT.glob("p*_y*.json"))]
    if not recs:
        print("no results yet")
        return
    long = pd.DataFrame([{"patient_id": r["patient_id"], "year": r["year"], **row} for r in recs for row in r["rows"]])
    per = long.groupby(["year", "patient_id", "method"], as_index=False)[["J", "D", "recall", "percent_restored"]].mean()
    wide = per.pivot_table(index=["year", "patient_id"], columns="method", values="percent_restored")
    thr = 200 * config.NOISE_FLOOR_D                     # 2x noise floor of D, in percent
    pat = pd.DataFrame([{"year": r["year"], "patient_id": r["patient_id"],
                         "tdcs_fraction": r["devices"]["tdcs"]["fraction"],
                         "tdcs_montage": r["devices"]["tdcs"]["text"], "tdcs_kind": r["devices"]["tdcs"]["kind"],
                         "needs_dbs": "dbs" in r["devices"],
                         "dbs_fraction": r["devices"].get("dbs", {}).get("fraction", np.nan),
                         "dbs_montage": r["devices"].get("dbs", {}).get("text", "")} for r in recs])
    pat = pat.merge(per.pivot_table(index=["year", "patient_id"], columns="method", values=["J", "D", "recall"])
                    .pipe(lambda d: d.set_axis([f"{v}_{m}" for v, m in d.columns], axis=1)).reset_index(),
                    on=["year", "patient_id"])
    pat = pat.merge(wide.add_prefix("restored_").reset_index(), on=["year", "patient_id"])
    pat["share_tdcs"] = np.where(pat.restored_optimizer > thr, pat.restored_tdcs / pat.restored_optimizer, np.nan)
    pat.to_csv(config.RESULTS_DIR / "e9_patients.csv", index=False, float_format="%.4f")

    rows = []
    for year, g in pat.groupby("year"):
        top = Counter(g.tdcs_montage).most_common(3)
        rows.append({"year": year, "n": len(g), "median_tdcs_fraction": g.tdcs_fraction.median(),
                     "pct_scalp_reachable": 100 * (~g.needs_dbs).mean(), "pct_needs_dbs": 100 * g.needs_dbs.mean(),
                     "median_restored_optimizer": g.restored_optimizer.median(),
                     "median_restored_tdcs": g.restored_tdcs.median(),
                     "median_J_optimizer": g.J_optimizer.median(), "median_J_tdcs": g.J_tdcs.median(),
                     "median_recall_optimizer": g.recall_optimizer.median(), "median_recall_tdcs": g.recall_tdcs.median(),
                     "median_share_of_benefit_tdcs": g.share_tdcs.median(),
                     "n_optimizer_beats_noise": int(g.share_tdcs.notna().sum()),
                     "top_montages": "; ".join(f"{t} (x{c})" for t, c in top)})
    summ = pd.DataFrame(rows)
    summ.to_csv(config.RESULTS_DIR / "e9_summary.csv", index=False, float_format="%.4f")
    with pd.option_context("display.width", 200, "display.max_colwidth", 80):
        print(summ.round(3).T.to_string())

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 4.4), gridspec_kw={"width_ratios": [1, 1.3]})
    colors = {18: "#1b9e77", 24: "#d95f02"}
    for year, g in pat.groupby("year"):
        ax.scatter(g.restored_optimizer, g.restored_tdcs, s=40, color=colors.get(year, "#555"),
                   marker="o", label=f"year {year}: scalp device", edgecolor="white")
        d = g[g.needs_dbs]
        if len(d):
            ax.scatter(d.restored_optimizer, d.restored_dbs, s=40, color=colors.get(year, "#555"), marker="^",
                       label=f"year {year}: DBS lead", edgecolor="white")
    lim = [min(0, np.nanmin(pat.filter(like="restored_").values)) - 1, np.nanmax(pat.filter(like="restored_").values) + 1]
    ax.plot(lim, lim, color="#999", lw=1, ls="--", label="device = optimizer")
    ax.axhspan(-thr, thr, color="#eeeeee", zorder=0)
    ax.set_xlim(lim), ax.set_ylim(lim)
    ax.set_xlabel("optimizer plan: % of healthy pattern restored")
    ax.set_ylabel("best real montage: % restored")
    ax.set_title("Could a real device do it? (grey band = noise)", fontsize=10)
    ax.legend(fontsize=8, frameon=False)
    cnt = Counter(pat.tdcs_montage).most_common(10)[::-1]
    bx.barh([c[0] for c in cnt], [c[1] for c in cnt], color="#7570b3")
    bx.set_xlabel("patient-stages")
    bx.set_title("Most common scalp montages (<= 2 mA)", fontsize=10)
    bx.tick_params(axis="y", labelsize=8)
    fig.suptitle(f"E9: optimizer plans mapped to real electrodes ({len(pat)} patient-stages; model units, "
                 "not medical advice)", fontsize=10)
    fig.tight_layout()
    out = config.FIG_DIR / "e9_device.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
