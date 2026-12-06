"""Named white-matter pathways that Alzheimer's damages, as groups of connectome edges between our regions.

Contract:
    TRACTS                                   {name: dict(pairs=[(region, region), ...], note=str)}
    tract_edges(C) -> {name: [(i, j), ...]}  only pairs with a healthy connection (C[i, j] > 0)
    tract_integrity(C, W) -> {name: float}   damaged weight / healthy weight over the tract's edges (1 = intact)

Our 80 regions are cortex only, so each tract is approximated by the cortical regions at its two ends (and
the connectome edges between them), not by its true white-matter course. The fornix runs hippocampus ->
mammillary bodies, both outside the model: it is listed in MISSING instead of being faked. Names follow
AAL2 (data/regions.csv); "_L"/"_R" pairs are made per hemisphere unless the tract crosses the midline.
"""
from __future__ import annotations

import numpy as np

from . import regions

MISSING = {"Fornix": "hippocampus to mammillary bodies: neither is in the 80 cortical regions"}


def _both(a: list[str], b: list[str]) -> list[tuple[str, str]]:
    """Every a-b pair within each hemisphere."""
    return [(x + s, y + s) for s in ("_L", "_R") for x in a for y in b]


def _across(a: list[str]) -> list[tuple[str, str]]:
    """Left-right homologue pairs (through the corpus callosum)."""
    return [(x + "_L", x + "_R") for x in a]


TRACTS = {
    "Cingulum (dorsal)": dict(
        pairs=_both(["Cingulate_Ant"], ["Cingulate_Mid"]) + _both(["Cingulate_Mid"], ["Cingulate_Post", "Precuneus"]),
        note="anterior → middle → posterior cingulate and precuneus; thins early in Alzheimer's"),
    "Parahippocampal cingulum (proxy)": dict(
        pairs=_both(["Cingulate_Post", "Precuneus"], ["Fusiform", "Temporal_Inf"]),
        note="posterior cingulate/precuneus to the medial temporal lobe (fusiform/inferior temporal stand in "
             "for the parahippocampal gyrus); among the earliest tracts to degrade"),
    "Uncinate fasciculus": dict(
        pairs=_both(["OFCmed", "OFCpost", "OFClat", "Frontal_Inf_Orb_2"], ["Temporal_Pole_Sup", "Temporal_Pole_Mid"]),
        note="orbitofrontal cortex to the temporal pole; memory and emotion"),
    "Splenium (corpus callosum)": dict(
        pairs=_across(["Precuneus", "Cuneus", "Calcarine", "Lingual", "Parietal_Sup", "Cingulate_Post"]),
        note="left-right link between posterior parietal and occipital cortex"),
    "Default-mode links": dict(
        pairs=_both(["Frontal_Sup_Medial", "Frontal_Med_Orb"], ["Cingulate_Post", "Precuneus", "Angular"])
              + _both(["Cingulate_Post", "Precuneus"], ["Angular"]),
        note="medial prefrontal ↔ posterior cingulate/precuneus ↔ angular gyrus; where amyloid starts"),
    "Superior longitudinal fasciculus": dict(
        pairs=_both(["Frontal_Mid_2", "Frontal_Inf_Oper"], ["Parietal_Inf", "SupraMarginal", "Angular"]),
        note="frontal to parietal; attention and working memory"),
    "Inferior longitudinal fasciculus": dict(
        pairs=_both(["Occipital_Mid", "Occipital_Inf", "Lingual"], ["Fusiform", "Temporal_Inf", "Temporal_Pole_Mid"]),
        note="occipital to temporal; object and face recognition"),
    "Inferior fronto-occipital fasciculus": dict(
        pairs=_both(["Frontal_Inf_Orb_2", "OFClat", "Frontal_Mid_2"], ["Occipital_Mid", "Occipital_Inf", "Cuneus"]),
        note="frontal lobe to occipital lobe, under the temporal lobe; visual attention and meaning"),
    "Genu (corpus callosum)": dict(
        pairs=_across(["Frontal_Sup_2", "Frontal_Mid_2", "Frontal_Sup_Medial", "Frontal_Med_Orb", "OFCmed",
                       "Cingulate_Ant"]),
        note="left-right link between the two frontal lobes (front of the corpus callosum)"),
}


def tract_edges(C: np.ndarray) -> dict[str, list[tuple[int, int]]]:
    idx = {n: i for i, n in enumerate(regions.names())}
    out = {}
    for name, t in TRACTS.items():
        e = [(idx[a], idx[b]) for a, b in t["pairs"] if a in idx and b in idx]
        out[name] = [(i, j) for i, j in e if C[i, j] > 0 or C[j, i] > 0]
    return out


def tract_integrity(C: np.ndarray, W: np.ndarray, edges: dict | None = None) -> dict[str, float]:
    edges = edges or tract_edges(C)
    out = {}
    for name, e in edges.items():
        if not e:
            continue
        i, j = np.array(e).T
        healthy = C[i, j].sum() + C[j, i].sum()
        out[name] = float((W[i, j].sum() + W[j, i].sum()) / healthy) if healthy > 0 else float("nan")
    return out
