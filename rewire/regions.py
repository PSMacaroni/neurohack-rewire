"""Region table and seed mapping (brief Unit 1b-1c).

STUB(Unit1): the real AAL2 names must come from neurolib's dataset or the AAL2 atlas file.
Fill data/regions.csv with columns: index,name,hemisphere,deep,scalp_reachable
Until then, placeholder names "R00".."R79" are used and seed lookups fall back to fixed indices.
"""
from __future__ import annotations

import zlib
import pandas as pd

from . import config

# Alexandersen seeds mapped onto AAL2 (see brief table 1c). Names must match regions.csv.
TAU_SEEDS = {"left": ["ParaHippocampal_L"], "right": ["ParaHippocampal_R"],
             "both": ["ParaHippocampal_L", "ParaHippocampal_R"]}
AMYLOID_SEEDS = [
    "Precuneus_L", "Precuneus_R",
    "Cingulate_Post_L", "Cingulate_Post_R",     # isthmus cingulate
    "Insula_L", "Insula_R",
    "OFCmed_L", "OFCmed_R",                     # orbitofrontal
    "OFClat_L", "OFClat_R",
    # TODO(Unit1c): 2 more from Alexandersen's amyloid seed list
]
BASELINE_TARGETS = {
    "precuneus": ["Precuneus_L", "Precuneus_R"],    # Koch 2022
    "dlpfc": ["Frontal_Mid_2_L"],                   # Luppi 2026 usual pick (check AAL2 name)
}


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
