"""Region table and seed mapping (brief Unit 1b-1c).

data/regions.csv (index,name,hemisphere,deep,scalp_reachable,x,y,z) is written by write_region_table()
from neurolib's own AAL2 atlas (neurolib.utils.atlases, "cortex" group = the 80 regions of its
datasets, L/R interleaved). Order checked: atlas-coordinate distances vs the dataset's fiber lengths
correlate r = 0.86 (shuffled order: r = -0.02).

The 80 regions are cortex only: no hippocampus, parahippocampal gyrus, amygdala or thalamus.
So the entorhinal tau seed uses Fusiform L/R, the cortical node next to the parahippocampal
gyrus across the collateral sulcus (where Braak stage I transentorhinal tau sits). (our choice)
"deep" here means medial/ventral/insular cortex that scalp tDCS/TMS can't focus on, not subcortical.
"""
from __future__ import annotations

import zlib
import pandas as pd

from . import config

# Alexandersen seeds mapped onto AAL2 (see brief table 1c). Names must match regions.csv.
TAU_SEEDS = {"left": ["Fusiform_L"], "right": ["Fusiform_R"],      # entorhinal proxy, see top
             "both": ["Fusiform_L", "Fusiform_R"]}
AMYLOID_SEEDS = [                               # Alexandersen: precuneus, isthmus cingulate, insula,
    "Precuneus_L", "Precuneus_R",               # medial + lateral orbitofrontal (12 nodes)
    "Cingulate_Post_L", "Cingulate_Post_R",     # isthmus cingulate
    "Insula_L", "Insula_R",
    "OFCmed_L", "OFCmed_R",                     # AAL2 splits DK orbitofrontal into med/ant/post/lat;
    "OFClat_L", "OFClat_R",                     # OFCant fills the 12 (our choice)
    "OFCant_L", "OFCant_R",
]
BASELINE_TARGETS = {
    "precuneus": ["Precuneus_L", "Precuneus_R"],    # Koch 2022
    "dlpfc": ["Frontal_Mid_2_L"],                   # Luppi 2026 usual pick (check AAL2 name)
}


DEEP_PREFIXES = ("Insula", "Olfactory", "Rectus", "Frontal_Med_Orb", "OFC", "Cingulate", "Fusiform",
                 "Lingual", "Heschl", "Temporal_Pole")


def write_region_table() -> pd.DataFrame:
    """Brief 1b: build data/regions.csv from neurolib's AAL2 atlas. Run once; the CSV is committed."""
    import logging
    import numpy as np
    from neurolib.utils.atlases import AutomatedAnatomicalParcellation2
    logging.disable(logging.WARNING)
    try:
        atlas = AutomatedAnatomicalParcellation2()
    finally:
        logging.disable(logging.NOTSET)
    nm = atlas.names("cortex")
    xyz = np.array(atlas.coords("cortex"))
    deep = [n.startswith(DEEP_PREFIXES) for n in nm]
    t = pd.DataFrame({"index": range(len(nm)), "name": nm, "hemisphere": [n[-1] for n in nm],
                      "deep": deep, "scalp_reachable": [not d for d in deep],
                      "x": xyz[:, 0], "y": xyz[:, 1], "z": xyz[:, 2]})
    config.DATA_DIR.mkdir(exist_ok=True)
    t.to_csv(config.DATA_DIR / "regions.csv", index=False, float_format="%.1f")
    return t


def load_region_table() -> pd.DataFrame:
    path = config.DATA_DIR / "regions.csv"
    if path.exists():
        return pd.read_csv(path)
    # STUB(Unit1b): placeholder table
    n = config.N_REGIONS
    return pd.DataFrame({
        "index": range(n),
        "name": [f"R{i:02d}" for i in range(n)],
        "hemisphere": ["L" if i % 2 == 0 else "R" for i in range(n)],
        "deep": [False] * n,
        "scalp_reachable": [True] * n,
    })


def names() -> list[str]:
    return load_region_table()["name"].tolist()


def indices_of(region_names: list[str]) -> list[int]:
    """Look up indices by name. Placeholder table -> deterministic fake indices so stubs run."""
    table = load_region_table()
    lookup = dict(zip(table["name"], table["index"]))
    out = []
    for i, nm in enumerate(region_names):
        if nm in lookup:
            out.append(int(lookup[nm]))
        elif table["name"].iloc[0] == "R00":       # placeholder mode
            out.append(zlib.crc32(nm.encode()) % config.N_REGIONS)  # stable across runs, unlike hash()
        else:
            raise KeyError(f"Region {nm!r} not in regions.csv")
    return out


def allowed_regions(device_mode: str = "tdcs_tms") -> list[int]:
    t = load_region_table()
    if device_mode == "tdcs_tms":
        return t.loc[t["scalp_reachable"].astype(bool), "index"].astype(int).tolist()
    return t["index"].astype(int).tolist()
