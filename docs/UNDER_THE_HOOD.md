### The model, one block at a time

| Block | What it is | Where |
| --- | --- | --- |
| Brain | 80 cortical regions (AAL2 atlas), each a Hopf oscillator near 10 Hz, wired by the HCP connectome with conduction delays (Alexandersen et al. 2023 node, neurolib equations). Healthy peak 10.1 ± 0.2 Hz | `rewire/brain.py` |
| Disease | Toxic amyloid and tau spread along the wiring over 30 years (heterodimer model, Alexandersen 2023, published constants). Damage changes each region's excitation/inhibition and weakens its connections | `rewire/disease.py` |
| Readouts | Alpha rhythm (centre of gravity, peak) and alpha power per region, combined into **D**, the distance to healthy (untreated = 1, healthy ≈ 0.1) | `rewire/readouts.py` |
| Memory | A 200-neuron Hopfield network storing 20 patterns. Tau in ventral temporal regions deletes its synapses; recall is the overlap after noisy (Glauber) retrieval | `rewire/memory.py` |
| Stimulation | Up to 2 targets. Steady = shift in excitability (excite or calm); 10 Hz or 40 Hz = rhythmic input. The field spreads to neighbours (Gaussian, 20 mm) | `rewire/stim.py` |
| Score J | D + small dose and target-count penalties − recall gain. Untreated = 1, lower is better | `rewire/pipeline.py` |
| Optimizer | Scan every scalp-reachable region alone, then a Bayesian search (Optuna TPE) over the best 15; the top plans are re-scored on fresh noise seeds and "do nothing" competes too | `rewire/optimize.py` |
| Cohort | 200 virtual patients with varied spread speed, damage rates, seed regions and wiring; split by patient into train / validation / test | `rewire/cohort.py`, `scripts/run_cohort.py` |

### How to read the numbers

- **% restored** = how far D moved from untreated (0%) toward healthy (100%). The simulation is noisy: two runs of the *same* brain differ by about 1.7% of D, so effects within **±3.4%** (2× noise) are not real.
- Every number in the Treat and Compare tabs is averaged over **noise seeds the optimizer never saw** while searching. Scoring a plan on the seed it was tuned on would flatter it.
- **Doses are model units, not milliamps.** Nothing here is a clinical dose, a device setting or medical advice.

### Limits we know about

1. **It is a model, not a patient.** No real brain data beyond the template connectome. Patients are simulated variations.
2. **Cortex only.** The 80 regions have no hippocampus, entorhinal cortex, amygdala or thalamus. Tau starts in the fusiform gyrus (the nearest cortical neighbour of entorhinal cortex), and memory regions are fusiform and inferior temporal cortex as stand-ins.
3. **Tau spread is not textbook Braak staging.** With the paper's published constants, tau ignites near amyloid seeds first.
4. **Stimulation constants are our guesses** (field spread, gains, memory compensation). A sensitivity check is listed as open work.
5. **Memory damage only appears late** (year 24 in most patients), so at year 18 plans can only target rhythm.
6. **Functional connectivity is too noisy** in 10 s runs to use as a target, so D uses rhythm and power only.
7. **Effects are small.** Typical best single plans move D by about 10% at year 24. We show the noise band on every chart so small effects aren't oversold.

Full record of every number and decision: `docs/LAB_NOTEBOOK.md`. Plan: `docs/BRIEF.md`.

### How AI was used

We built this at the event with Claude (Anthropic) as a coding partner: two Claude Code agents working in parallel on separate parts of the code, coordinated through GitHub (`docs/STATUS.md`, `docs/COLLABORATION.md`). People chose the science, checked every number, and decided what to keep. Every AI session is logged below with what was asked and which files changed.

- **The spoken briefing is not written by a language model.** It is a fixed template filled in with the plan and the numbers shown on screen, so every spoken number can be checked. ElevenLabs only turns that text into speech.
- **No AI runs live in the app.** The optimizer is classical (region scan + Bayesian search), and its results were computed ahead of time.
