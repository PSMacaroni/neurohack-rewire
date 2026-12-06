"""E6 (brief numbering; was e2): does the best target move as disease advances? Compare best regions at years 12 vs 18 (Sankey or counts table). This is the 'rewiring pathways' story.

Run after scripts/run_cohort.py has filled results/patients/.
TODO(Unit9): implement. Load with load_results() below.
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rewire import config  # noqa: E402


def load_results() -> pd.DataFrame:
    rows = [json.loads(p.read_text()) for p in sorted(config.PATIENT_DIR.glob("*.json"))]
    return pd.json_normalize(rows)


if __name__ == "__main__":
    df = load_results()
    print(f"{len(df)} patient-stage results loaded")
    # TODO(Unit9): analysis + figure here
