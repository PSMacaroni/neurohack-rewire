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

## AI use

We used Claude to help plan and write code. Every use is logged in `AI_LOG.md`.
