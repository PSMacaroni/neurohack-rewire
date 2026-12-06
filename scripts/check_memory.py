"""Unit 4h: the two memory curves. Recall vs damage d, and recall vs compensation c at three damage levels.

    python scripts\\check_memory.py

Writes results/figures/memory_curves.png and results/memory_curves.csv.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rewire import config, memory  # noqa: E402

SEEDS = (0, 1, 2)


def main():
    rows = []
    for s in SEEDS:
        m = memory.HopfieldMemory(seed=s)
        for d in np.linspace(0, 1, 11):
            rows.append(("damage", s, d, 1.0, m.recall_score(d, 1.0, s)))
        for d in (0.3, 0.5, 0.7):
            for f in np.linspace(0, 1, 6):
                c = 1 + f * (1 / (1 - config.HOP_LAMBDA * d) - 1)
                rows.append(("compensation", s, d, c, m.recall_score(d, c, s)))
    df = pd.DataFrame(rows, columns=["curve", "seed", "d", "c", "recall"])
    df.to_csv(config.RESULTS_DIR / "memory_curves.csv", index=False, float_format="%.4f")

    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    g = df[df.curve == "damage"].groupby("d").recall
    ax[0].errorbar(g.mean().index, g.mean(), g.std(), marker="o", capsize=3)
    ax[0].set(xlabel="memory-region tau damage d", ylabel="recall (overlap)", ylim=(0, 1),
              title="Recall falls as damage grows")
    for d, gd in df[df.curve == "compensation"].groupby("d"):
        gm = gd.groupby("c").recall.mean()
        ax[1].plot(gm.index, gm, marker="o", label=f"d = {d:.1f}")
    ax[1].axhline(df[(df.curve == "damage") & (df.d == 0)].recall.mean(), ls="--", c="gray", label="healthy")
    ax[1].set(xlabel="compensation c (surviving synapses scaled up)", ylabel="recall", ylim=(0, 1),
              title="Compensation brings recall partly back")
    ax[1].legend()
    fig.tight_layout()
    out = config.RESULTS_DIR / "figures" / "memory_curves.png"
    fig.savefig(out, dpi=150)
    print(df[df.curve == "damage"].groupby("d").recall.mean().round(2).to_string())
    print(f"saved {out}")


if __name__ == "__main__":
    main()
