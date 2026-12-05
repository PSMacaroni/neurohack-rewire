"""Run the whole pipeline once, end to end, on whatever is in rewire/ right now (stubs or real).

    python scripts/smoke_test.py

If this prints "SMOKE TEST OK", every unit still fits together. Run it after every change.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rewire import cohort, config, optimize, regions  # noqa: E402
from rewire.pipeline import build_context, evaluate  # noqa: E402
from rewire.types import Plan  # noqa: E402

t0 = time.time()
pts = cohort.make_cohort(n=3)
ctx = build_context(pts[0], year=config.COHORT_STAGES[-1])
print(f"context built   recall healthy={ctx.recall_healthy:.2f} untreated={ctx.recall_untreated:.2f} d={ctx.memory_d:.2f}")

none = evaluate(ctx, Plan(label="none"))
print(f"no treatment    J={none.J:.3f}  D={none.D:.3f}  (both should be ~1)")

for name, r in optimize.run_baselines(ctx).items():
    print(f"baseline {name:<13} J={r.J:.3f} D={r.D:.3f} recall={r.recall:.2f}")

scan = optimize.scan_single_regions(ctx, region_subset=list(range(10)))
print(f"scan rows       {len(scan)}  best J={scan.J.iloc[0]:.3f}")

best = optimize.best_plan(ctx, n_trials=25, scan=scan)
print(f"optimized       J={best.J:.3f}  {best.plan.to_text(regions.names())}")

assert abs(none.J - 1.0) < 0.2, "untreated J should be about 1; check objective normalization"
print(f"SMOKE TEST OK in {time.time() - t0:.1f}s")
