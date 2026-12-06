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
# The app's design tokens (rewire/ui.py TOKENS): void page, frost text, steel-mist captions, signal-blue accent.
VOID, FROST, MIST, SIGNAL, WARM = "#060709", "#e0ebfd", "#8795ad", "#4a80e8", "#ff8a4c"


def label(fig, x, y, text):
    fig.text(x, y, text.upper(), fontsize=11, color="#7fa7f0", family="monospace")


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
    cmap = ListedColormap([SIGNAL, WARM])
    x0, y0, w, h = rect
    for k, (wrong, lab) in enumerate(((before["wrong"], f"Untreated: {len(before['wrong'])} of {mp['n']} wrong"),
                                      (after["wrong"], f"With the plan: {len(after['wrong'])} wrong"))):
        g = np.zeros(mp["n"])
        g[wrong] = 1
        ax = fig.add_axes([x0 + k * (w / 2 + 0.01), y0, w / 2 - 0.01, h * 0.8])
        ax.imshow(g.reshape(10, 20), cmap=cmap, vmin=0, vmax=1)
        ax.set_xticks(np.arange(-0.5, 20, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, 10, 1), minor=True)
        ax.grid(which="minor", color=VOID, linewidth=1.2)
        ax.tick_params(which="both", length=0, labelbottom=False, labelleft=False)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title(lab, color=FROST, fontsize=11.5, family="monospace")
    label(fig, x0, y0 + h + 0.012, f"One memory, 200 model neurons · patient {pid}, year {year}")


def main():
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor=VOID)
    fig.text(0.03, 0.905, "Rewire", fontsize=44, fontweight="semibold", color=FROST)
    fig.text(0.03, 0.855, "A simulated Alzheimer's brain that finds its own stimulation plan", fontsize=18, color=MIST)
    fig.text(0.97, 0.93, "80 REGIONS · HCP CONNECTOME · 200 SIMULATED PATIENTS", fontsize=10, color=MIST,
             family="monospace", ha="right")
    fig.text(0.97, 0.905, "PERSONALIZED > EVERY FIXED PLAN · 30/30 HELD-OUT (YEAR 24)", fontsize=10, color=MIST,
             family="monospace", ha="right")
    fig.text(0.03, 0.035, "Computer model and research demo. Model units; not medical advice.   "
             "NeuroHack Fall 2026 · Implementation & Design", fontsize=11, color=MIST)
    # (file, crop box in pixels or None, axes rect, label)
    panels = [
        ("8_healthy_vs_year24.jpg", (0, 0, 958, 495), [0.02, 0.16, 0.58, 0.535], "The same brain: year 0 vs year 24"),
        ("7_device_on_head.jpg", (380, 170, 1360, 730), [0.63, 0.10, 0.35, 0.33], "The plan as real scalp electrodes"),
    ]
    for name, box, rect, text in panels:
        p = IMG / name
        if not p.exists():
            continue
        ax = fig.add_axes(rect)
        ax.imshow(crop(p, box))
        ax.set_axis_off()
        label(fig, rect[0] + 0.005, rect[1] + rect[3] + 0.012, text)
    memory_panel(fig, [0.63, 0.53, 0.35, 0.26])
    out = IMG / "cover.jpg"
    fig.savefig(out, facecolor=fig.get_facecolor(), pil_kwargs={"quality": 90})
    print("saved", out)


if __name__ == "__main__":
    main()
