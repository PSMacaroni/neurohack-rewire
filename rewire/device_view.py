"""3D view of a device montage on the brain: electrode pins on the scalp and the field each region gets.

Contract:
    device_figure(montage, targets=(), mode="tdcs", height=560) -> plotly Figure

Builds on Agent A's pieces: brain3d.brain_mesh() (fsaverage5 cortex in the region-table frame, each vertex's
nearest region), electrodes.field_values(montage) (|E| per region, V/m on the calibrated scale) and
electrodes.pin_traces(montage) (pins + current-direction cones). No simulation: one field calculation (~0.4 s).
The field is an illustrative mapping of a device onto the model, not a dose. Not medical advice.
"""
from __future__ import annotations

from rewire import config

import numpy as np

from . import brain3d, electrodes, regions, voice

FIELD_SCALE = [[0.0, "#3a4256"], [0.3, "#6a3d9a"], [0.65, "#e8590c"], [1.0, "#ffe066"]]   # slate -> violet -> orange -> yellow


def device_figure(montage, targets=(), mode: str = "tdcs", height: int = 560):
    import plotly.graph_objects as go
    field = np.asarray(electrodes.field_values(montage, mode), float)        # (N,) |E| per region
    fmax = float(field.max()) or 1.0
    t = regions.load_region_table()
    xyz = t[["x", "y", "z"]].to_numpy(float)
    names = [voice.pretty_region(n) for n in t["name"]]
    traces = []
    mesh = brain3d.brain_mesh()
    if mesh is not None:
        V, F = mesh["vertices"], mesh["faces"]
        traces.append(go.Mesh3d(x=V[:, 0], y=V[:, 1], z=V[:, 2], i=F[:, 0], j=F[:, 1], k=F[:, 2],
                                intensity=field[mesh["nearest"]], cmin=0, cmax=fmax, colorscale=FIELD_SCALE,
                                opacity=0.5, flatshading=False, hoverinfo="skip", name="cortex",
                                colorbar=dict(title=dict(text="field, V/m<br>(illustrative)", font=dict(color="#e6e6e6", size=12)),
                                              tickfont=dict(color="#e6e6e6"), x=0.86, len=0.7, thickness=14),
                                lighting=dict(ambient=0.55, diffuse=0.6, specular=0.2, roughness=0.7)))
    traces.append(go.Scatter3d(
        x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="markers", name="regions",
        marker=dict(size=3 + 9 * field / fmax, color=field, cmin=0, cmax=fmax, colorscale=FIELD_SCALE,
                    line=dict(color="#222", width=0.5)),
        text=[f"{n}: {e:.2f} V/m" for n, e in zip(names, field)], hoverinfo="text"))
    tg = [x.region for x in targets]
    if tg:
        traces.append(go.Scatter3d(
            x=xyz[tg, 0], y=xyz[tg, 1], z=xyz[tg, 2], mode="markers+text", name="plan targets",
            marker=dict(size=16, color="rgba(0,0,0,0)", line=dict(color="#7CFC00", width=4)),
            text=[f"{k + 1}" for k in range(len(tg))], textfont=dict(color="#7CFC00", size=14),
            hovertext=[names[r] for r in tg], hoverinfo="text"))
    traces += electrodes.pin_traces(montage, mode)
    axis = dict(visible=False, showbackground=False)
    pts = [xyz] + [np.column_stack([tr.x, tr.y, tr.z]).astype(float) for tr in traces
                   if getattr(tr, "x", None) is not None and tr.type in ("mesh3d", "scatter3d")]
    allp = np.vstack(pts)
    lo, hi = allp.min(0) - 8, allp.max(0) + 8                                  # surface, regions and pins all inside
    fig = go.Figure(traces)
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=30, b=0), paper_bgcolor="#0c0f14",
        font=dict(color="#e6e6e6"),
        title=dict(text=f"{electrodes.montage_text(montage, mode)}: where the current goes",
                   font=dict(size=13, color="#e6e6e6")),
        legend=dict(x=0.01, y=0.95, bgcolor="rgba(0,0,0,0.35)", font=dict(size=11, color="#e6e6e6")),
        scene=dict(xaxis=dict(axis, range=[lo[0], hi[0]]), yaxis=dict(axis, range=[lo[1], hi[1]]),
                   zaxis=dict(axis, range=[lo[2], hi[2]]), aspectmode="data", bgcolor="#0c0f14",
                   camera=dict(eye=dict(zip("xyz", (v * config.DEVICE_VIEW_ZOOM_OUT for v in config.DEVICE_VIEW_EYE))))))   # front-left: both temporal sides, forehead
    return fig
