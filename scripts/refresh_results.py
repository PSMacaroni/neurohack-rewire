"""One command to refresh every result and the demo from the latest cohort files (Agent B, the demo laptop).

    .venv/bin/python scripts/refresh_results.py              # everything below, in order
    .venv/bin/python scripts/refresh_results.py --skip e9 shots

Steps (each logged to results/refresh_logs/<step>.log; a failing step is reported and the rest still run):
    pull      git pull --rebase --autostash
    e3        experiments/e3_vs_baselines.py --from-cohort      (headline, test split)
    e4        experiments/e4_personalization.py --from-cohort
    e5        experiments/e5_hubs.py
    e6        experiments/e6_stage_shift.py
    e9        experiments/e9_device.py --workers 2              (resumable; ~10 sims per new patient-stage)
    policy    scripts/train_policy.py                           (only with --with-policy)
    e8        experiments/e8_policy.py --workers 2              (only with --with-policy; simulates each method)
    bundles   scripts/precompute_demo.py --workers 2            (every test-split patient with cohort results)
    apptest   headless check that every tab renders without an exception
    shots     scripts/screenshots.py + scripts/make_cover.py    (needs the app on http://localhost:8501)
It does not commit: look at the outputs, then commit them with an AI_LOG line.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
ENV = {**os.environ, **{v: "1" for v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                                          "VECLIB_MAXIMUM_THREADS", "NUMBA_NUM_THREADS")}}
APPTEST = ("from streamlit.testing.v1 import AppTest; "
           "at = AppTest.from_file('app.py', default_timeout=600).run(); "
           "ex = [e.value for e in at.exception]; print('exceptions:', ex); raise SystemExit(1 if ex else 0)")
STEPS = [
    ("pull", ["git", "pull", "--rebase", "--autostash"]),
    ("e3", [PY, "experiments/e3_vs_baselines.py", "--from-cohort"]),
    ("e3mem", [PY, "experiments/e3_memory.py"]),
    ("e4", [PY, "experiments/e4_personalization.py", "--from-cohort"]),
    ("e5", [PY, "experiments/e5_hubs.py"]),
    ("e6", [PY, "experiments/e6_stage_shift.py"]),
    ("e9", [PY, "experiments/e9_device.py", "--workers", "2"]),
    ("policy", [PY, "scripts/train_policy.py"]),                                # opt-in: --with-policy
    ("e8", [PY, "experiments/e8_policy.py", "--workers", "2"]),                  # opt-in: --with-policy
    ("bundles", [PY, "scripts/precompute_demo.py", "--workers", "2"]),
    ("apptest", [PY, "-c", APPTEST]),
    ("shots", [PY, "scripts/screenshots.py"]),
    ("cover", [PY, "scripts/make_cover.py"]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", nargs="*", default=[])
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--with-policy", action="store_true", help="also retrain the policy and rerun E8 (slow)")
    a = ap.parse_args()
    logs = ROOT / "results" / "refresh_logs"
    logs.mkdir(parents=True, exist_ok=True)
    failed, ran = [], []
    for name, cmd in STEPS:
        if name in a.skip or (a.only and name not in a.only):
            continue
        if name in ("policy", "e8") and not (a.with_policy or name in a.only):
            continue
        if name == "e8" and "policy" in ran and (ROOT / "results" / "e8").exists():
            # E8 skips patient-stages it already scored: after retraining, move the old policy's results aside
            (ROOT / "results" / "e8").rename(ROOT / "results" / f"e8_before_{time.strftime('%H%M%S')}")
        t0 = time.time()
        env = {**ENV, "REWIRE_ALL_TABS": "1"} if name == "apptest" else ENV
        with open(logs / f"{name}.log", "w") as log:
            rc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        tail = (logs / f"{name}.log").read_text().strip().splitlines()[-1:] or [""]
        print(f"{'ok  ' if rc == 0 else 'FAIL'} {name:8s} {time.time() - t0:6.0f} s   {tail[0][:110]}", flush=True)
        ran.append(name)
        if rc:
            failed.append(name)
    print("all steps ok" if not failed else f"failed: {', '.join(failed)} (see results/refresh_logs/)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
