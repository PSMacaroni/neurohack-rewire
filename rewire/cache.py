"""Unit 6f: disk cache so experiments and the demo never recompute a simulation.

Usage:
    from rewire.cache import memory
    @memory.cache
    def expensive(...): ...

TODO(6f): wrap a pure function (patient params, year, plan dict, seed) -> (J, D, recall) with this.
Wrapping pipeline.evaluate directly won't hash well (it takes a context object).
"""
from joblib import Memory

from . import config

memory = Memory(location=str(config.CACHE_DIR), verbose=0)
