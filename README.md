# Rewire

Whole-brain simulations of Alzheimer's disease, and an optimizer that searches for the stimulation plan (which regions, how strong, which rhythm) that moves a simulated patient's brain activity and memory back toward healthy.

Built at NeuroHack Fall 2026 (NeuroTechX@UIUC). Implementation & Design track.

## How it works

1. **Brain.** 80 brain regions wired by a real human connectome, each one a noisy oscillator (neurolib's Hopf model). A healthy brain hums near 10 Hz.
2. **Disease.** Amyloid and tau spread along the wiring over 30 simulated years and damage each region's excitation, inhibition and connections (after Alexandersen et al., 2023). The brain's rhythm slows, like it does in real patients.
3. **Memory.** A small Hopfield network stands in for the hippocampus. Damage deletes its synapses and recall drops.
4. **Treatment.** A plan adds input to one or two regions. The optimizer (Optuna) scores each plan on how close the treated brain gets to healthy, how much stimulation it used, and how much memory recall came back.
5. **Patients.** 200 virtual patients with different disease patterns. A learned policy predicts a good plan for a new patient without running the full search.
6. **Demo.** A Streamlit app, plus a spoken summary of the plan made with ElevenLabs.

This is a computer model. The doses are model units and nothing here is medical advice.

## Run it

```
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python scripts/smoke_test.py
streamlit run app.py
```

For the voice feature, copy `.env.example` to `.env` and add an ElevenLabs API key.

## Where things are

| Path | What |
| --- | --- |
| `rewire/` | the package: `brain` (Hopf whole-brain model), `regions` (AAL2 atlas), `disease` (amyloid/tau spread), `readouts` (spectra, FC, distance to healthy), `memory`, `stim`, `optimize`, `cohort`, `policy`, `voice`, `pipeline` (glues them), `config` (every constant) |
| `scripts/` | one-off checks and runs (`smoke_test.py`, `tune_healthy.py`, `check_disease.py`, `check_stim.py`, `check_spread.py`, `noise_floor.py`, `run_cohort.py`) |
| `experiments/` | E1-E4, each writes figures to `results/figures/` |
| `tests/` | pytest: module contracts plus science checks |
| `data/regions.csv` | the 80 regions, hemisphere, deep or scalp-reachable, centre coordinates |
| `results/` | small saved outputs and figures (big caches are gitignored) |
| `docs/BRIEF.md` | the full plan |
| `docs/LAB_NOTEBOOK.md` | every step, number and decision so far |
| `docs/COLLABORATION.md` | how two people or agents share this repo |
| `app.py` | the Streamlit demo |

## AI use

We used Claude to help plan and write code. Every use is logged in `AI_LOG.md`.
