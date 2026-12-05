# AI use log

Every time an AI tool writes or changes something in this repo, add a line. Newest at the bottom.

| When (CST) | Tool | What we asked | What it produced / changed |
| --- | --- | --- | --- |
| Dec 5, 12:00–12:40 PM | Claude (claude.ai) | Research the event rules, Alzheimer's whole-brain models, and plan the build | `docs/BRIEF.md` (plan, units, timeline, risks, sources) |
| Dec 5, ~12:50 PM | Claude (claude.ai) | Set up the repo so we can start building in Claude Code | Whole scaffold: `rewire/` package with stubbed units and contracts, `pipeline.py`, optimizer, cohort, policy, voice; `app.py`; `scripts/`; `experiments/` skeletons; `tests/`; CLAUDE.md, README. All science units are stubs at this point. |
| Dec 5, 1:10–2:10 PM | Claude Code (Opus 5.5, orchestrator) + 2 subagents | Unit 1: real healthy brain. Read neurolib's API first; research Alexandersen 2023 node model and parameters; review the plan for quality improvements | `rewire/brain.py` (numba copy of neurolib's Hopf with per-region parameters + Alexandersen a/b semi-axes and tanh coupling; matches neurolib HopfModel to 1e-14), `rewire/regions.py` + `data/regions.csv` (from neurolib's AAL2 atlas; seeds mapped to cortical proxies), `rewire/config.py` (K_gl, noise, dt, t_sim), `rewire/readouts.py` (3c parabolic peak), `rewire/pipeline.py` (USE_STUB_INPUT=False), `scripts/tune_healthy.py`, `tests/test_brain.py`, `results/healthy.npz`, `results/figures/healthy_spectrum.png`. Subagents (Sonnet: paper extraction; Opus: plan review) wrote `docs/research/alexandersen_params.md` and `docs/PLAN_IMPROVEMENTS.md` |
