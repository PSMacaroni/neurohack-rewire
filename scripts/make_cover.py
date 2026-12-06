"""Devpost cover image from the app screenshots -> docs/img/cover.jpg (run scripts/screenshots.py first).

    .venv/bin/python scripts/make_cover.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

IMG = Path(__file__).resolve().parents[1] / "docs" / "img"


def crop(path: Path, box):
    """box = (x0, y0, x1, y1) in pixels of the 1440x900 screenshot."""
    a = mpimg.imread(path)
    x0, y0, x1, y1 = box
    return a[y0:y1, x0:x1]


def memory_panel(fig, rect, pid: int = 46, year: int = 24):
    """Two neuron grids drawn from the demo bundle: untreated vs with the plan (green right, red wrong)."""
    import json
    import numpy as np
    from matplotlib.colors import ListedColormap
    b = json.loads((IMG.parents[1] / "results" / "demo" / f"p{pid}.json").read_text())
    mp = b.get("memory_picture")
    if not mp:
        return
    before = min(mp["years"], key=lambda y: abs(y["year"] - year))
    after = mp["treated"][str(year)]
    cmap = ListedColormap(["#0072B2", "#D55E00"])
    x0, y0, w, h = rect
    for k, (wrong, lab) in enumerate(((before["wrong"], f"Untreated: {len(before['wrong'])} of {mp['n']} wrong"),
                                      (after["wrong"], f"With the plan: {len(after['wrong'])} wrong"))):
        g = np.zeros(mp["n"])
        g[wrong] = 1
        ax = fig.add_axes([x0 + k * (w / 2 + 0.01), y0, w / 2 - 0.01, h * 0.8])
        ax.imshow(g.reshape(10, 20), cmap=cmap, vmin=0, vmax=1)
        ax.set_xticks(np.arange(-0.5, 20, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, 10, 1), minor=True)
        ax.grid(which="minor", color="#0b0e16", linewidth=1.2)
        ax.tick_params(which="both", length=0, labelbottom=False, labelleft=False)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title(lab, color="white", fontsize=12)
    fig.text(x0, y0 + h + 0.008, f"One memory, 200 model neurons (patient {pid}, year {year})", fontsize=13,
             color="#ffe066")


def main():
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor="#0b0e16")
    fig.text(0.03, 0.93, "Rewire", fontsize=40, fontweight="bold", color="white")
    fig.text(0.03, 0.875, "A simulated Alzheimer's brain that finds its own stimulation plan", fontsize=18, color="#d0d4dc")
    fig.text(0.03, 0.035, "Computer model and research demo. Model units; not medical advice.  "
             "NeuroHack Fall 2026 · Implementation & Design", fontsize=11, color="#8a90a0")
    panels = [
        ("1_3d_brain.jpg", (380, 150, 1360, 900), [0.02, 0.10, 0.50, 0.73], "Pathways working → weakened → lost"),
        ("7_device_on_head.jpg", (380, 170, 1360, 730), [0.54, 0.10, 0.44, 0.33], "The plan as real scalp electrodes"),
    ]
    for name, box, rect, label in panels:
        p = IMG / name
        if not p.exists():
            continue
        ax = fig.add_axes(rect)
        ax.imshow(crop(p, box))
        ax.set_axis_off()
        fig.text(rect[0], rect[1] + rect[3] + 0.008, label, fontsize=13, color="#ffe066")
    memory_panel(fig, [0.54, 0.50, 0.44, 0.30])
    out = IMG / "cover.jpg"
    fig.savefig(out, facecolor=fig.get_facecolor(), pil_kwargs={"quality": 88})
    print("saved", out)


if __name__ == "__main__":
    main()
