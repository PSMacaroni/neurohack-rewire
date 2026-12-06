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
| Learned policy | A small neural network trained on the cohort's region scans ranks every region and sign for a new brain in milliseconds. The scans use one strength, so the policy takes the optimizer's typical strength for that stage, and proposes 1 target at year 18 and 2 at year 24 (chosen on validation patients). Steady only; the full optimizer can also use 10/40 Hz rhythms | `rewire/policy.py` |
| Device model | Scalp electrodes at standard 10-10 positions as point current sources, field calibrated so a standard 2 mA montage gives 0.4 V/m at the cortex (published range 0.2-0.55). Regions within 60% of the peak field become the plan's targets. Used to translate the optimizer's plan into the nearest real montage | `rewire/electrodes.py` |
| Named pathways | Nine major tracts: seven that Alzheimer's damages (cingulum, parahippocampal cingulum, uncinate, splenium, default-mode links, SLF, ILF) plus the inferior fronto-occipital fasciculus and the genu of the corpus callosum, each as the connectome links between the cortical regions at its ends; integrity = damaged / healthy weight. The fornix runs outside our regions and is not shown | `rewire/tracts.py` |
| Memory picture | One typical stored memory replayed with exactly the recall the memory score uses (tested equal), shown neuron by neuron | `rewire/memory_view.py` |
| 3D view | The 80 simulated regions and their connections drawn inside a real cortex surface (fsaverage5). Each pathway's colour compares its damaged weight with its healthy one. The surface, the curved fibres and the point clouds are drawing only, not extra simulated tracts or neurons | `rewire/brain3d.py` |

### How to read the numbers

- **% restored** = how far D moved from untreated (0%) toward healthy (100%). The simulation is noisy: two runs of the *same* brain differ by about 1.7% of D, so effects within **±3.4%** (2× noise) are not real.
- Every number in the Treat and Compare tabs is averaged over **noise seeds the optimizer never saw** while searching. Scoring a plan on the seed it was tuned on would flatter it.
- **Doses are model units, not milliamps.** Nothing here is a clinical dose, a device setting or medical advice.

### Limits we know about

1. **It is a model, not a patient.** No real brain data beyond the template connectome. Patients are simulated variations.
2. **Cortex only.** The 80 regions have no hippocampus, entorhinal cortex, amygdala or thalamus. Tau starts in the fusiform gyrus (the nearest cortical neighbour of entorhinal cortex), and memory regions are fusiform and inferior temporal cortex as stand-ins.
3. **Tau spread is not textbook Braak staging.** With the paper's published constants, tau ignites near amyloid seeds first.
4. **Stimulation constants are our guesses** (field spread, gains, memory compensation, penalty weights). Experiment E7 re-optimizes held-out patients with each one halved and doubled; see its figure in the evidence below.
5. **Memory damage only appears late** (year 24 in most patients), so at year 18 plans can only target rhythm.
6. **Functional connectivity is too noisy** in 10 s runs to use as a target, so D uses rhythm and power only.
7. **The device model is simple on purpose.** Electrodes are point sources in a uniform medium, with no skull, scalp or folding. The milliamp values only map a device onto the model's units; they are illustrative, not a dose or a device setting. Deep regions are mostly out of scalp reach, which the app says when it happens.
8. **Named pathways are stand-ins.** With cortex-only regions, a tract is approximated by the links between its end regions, not its real white-matter course, and in our spread model the tracts fail almost together (years 21-27) rather than parahippocampal cingulum and fornix first.
9. **The learned policy proposes steady targets only, at a typical strength for the stage**, so it trails the full optimizer where rhythms or a patient-specific strength help.
10. **Effects are small.** Across 30 held-out patients the personalized plan restores a median 5.9% of the healthy rhythm pattern at year 18 and 2.7% at year 24 (where the gain is mostly memory: recall 0.30 → 0.42). We show the noise band (±3.4%) on every chart so small effects aren't oversold.

Full record of every number and decision: `docs/LAB_NOTEBOOK.md`. Plan: `docs/BRIEF.md`.

### How AI was used

We built this at the event with Claude (Anthropic) as a coding partner: two Claude Code agents working in parallel on separate parts of the code, coordinated through GitHub (`docs/STATUS.md`, `docs/COLLABORATION.md`). People chose the science, checked every number, and decided what to keep. Every AI session is logged below with what was asked and which files changed.

- **The spoken briefing is not written by a language model.** It is a fixed template filled in with the plan and the numbers shown on screen, so every spoken number can be checked. ElevenLabs only turns that text into speech.
- **No AI runs live in the app.** The optimizer is classical (region scan + Bayesian search), and its results were computed ahead of time.
