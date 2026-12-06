# Pitch material: Devpost text, 3-minute pitch, 60-second demo video, limits slide

Owner: Agent B. Rule from the brief: **never write a number the code didn't produce.** Every number below
names its source file. All results are final (30 held-out patients; E7 on 10).

---

## Devpost

**Tagline (under 60 characters):** A simulated Alzheimer's brain that picks its own stimulation plan

**Images to upload:** cover `docs/img/cover.jpg` (made by `scripts/make_cover.py`), then the gallery `docs/img/1_3d_brain.jpg`,
`2_patient.jpg`, `3_treat.jpg`, `6_memory_before_after.jpg`, `7_device_on_head.jpg`, `4_compare.jpg`, `5_under_the_hood.jpg`
(retake with `scripts/screenshots.py` after the last data update). Video: `results/video/rewire_demo.mp4`.

**Track:** Implementation & Design. Also entering Best Use of ElevenLabs.

### Inspiration

Brain stimulation for Alzheimer's keeps coming out "mixed" in trials. Gamma (40 Hz) sensory stimulation and
precuneus TMS have both shown promise in some patients and not others, and every patient in a trial gets
the same target and the same dose. Alzheimer's doesn't damage every brain the same way, though. Luppi et al.
(eNeuro, 2026) built personalized brain models for 10 patients and found the best tDCS montage for most of
them was not the one the average brain picked. They compared only 6 fixed montages at one dose. We wanted to
let a model search the whole space instead: which regions, excite or calm, how hard, at what rhythm. Then we
wanted to learn from many simulated patients, so a new patient gets a plan in milliseconds.

### What it does

- **A 3D brain you can explore.** A glass cortex with its wiring drawn as fibre bundles: pathways turn from
  working to weakened to lost as the disease advances. Filter them, highlight a region and only its
  pathways, colour regions by damage or activity, and stimulate a region to see which others react.
  Named Alzheimer's tracts (cingulum, uncinate, inferior longitudinal, ...) glow by strength, signals flow
  along them (a drawing, not measured traffic), "Play the decline" runs 30 years while the camera orbits, and
  "Compare with healthy" puts the same brain at year 0 beside it. A region card gives its amyloid, tau,
  pathways left and whether scalp electrodes can reach it.
- **Inside the memory network.** One stored memory drawn as 200 model neurons, each recalled right (blue) or
  wrong (orange): healthy at year 0, mostly orange by year 24, and back to mostly blue with the recommended plan
  (patient 46: 70 → 17 neurons wrong).
- **The pathways Alzheimer's hits.** Cingulum, parahippocampal cingulum, uncinate, splenium, default-mode
  links and two long fasciculi, each tracked as its share of healthy strength across 30 years.
- **The plan on a real head.** The nearest scalp-electrode montage drawn in 3D: pins on the scalp, current
  direction, and the field glowing on the cortex where it lands.
- A **simulated patient** develops Alzheimer's-like damage over 30 years. Amyloid and tau spread along the
  wiring of an 80-region brain model, regions turn hyperactive and then fail, the alpha rhythm slows, and
  memory recall drops.
- Press **Recommend** and you get a **stimulation plan for that brain** in plain words, for example
  *"Excite right inferior temporal gyrus (at 10 Hz, strength 0.81)"*. Strength is in model units, not
  milliamps. You also see the target on a brain map and the brain's spectrum before and after, against healthy.
- **Compare** shows how much of the healthy pattern that plan restores next to 4 one-size-fits-all options:
  no treatment, 40 Hz to the whole brain, precuneus stimulation, and left DLPFC stimulation. Every number is
  scored on noise seeds the optimizer never saw, with the run-to-run noise band drawn on the chart.
- **Spoken briefing (ElevenLabs).** One click reads the recommendation aloud in three versions: a technical one
  for a clinician, a plain-words one for a patient or caregiver, and the same in **Spanish** (ElevenLabs'
  multilingual voice), because caregivers don't all speak English. The script comes from a fixed template
  filled with the numbers on screen. No language model writes it, so every spoken number can be checked.
- **Under the hood** shows the model pipeline, how to read the numbers, the known limits and our full AI use log.

### How we built it

- **Brain:** 80 cortical regions (AAL2 atlas) wired by the HCP connectome from neurolib, with conduction
  delays. Each region is a Hopf oscillator in the form Alexandersen et al. (2023) use. We wrote a numba
  kernel that matches neurolib's Hopf model to 3e-14 and adds per-region parameters. Healthy peak:
  10.1 ± 0.2 Hz (`docs/LAB_NOTEBOOK.md` §1).
- **Disease:** Alexandersen et al. 2023 heterodimer amyloid and tau spread on the graph Laplacian, with damage
  rules that change each region's excitation and inhibition and prune its connections. We used the published
  constants and checked them against the paper.
- **Memory:** a 200-neuron Hopfield network storing 20 patterns. Tau in ventral temporal regions deletes its
  synapses. Recall uses noisy (Glauber) updates so that stimulation reaching those regions can partly
  compensate.
- **Stimulation:** steady stimulation shifts a region's excitability (excite or calm); 10 Hz and 40 Hz add a
  rhythmic input. Up to 2 targets, with a 20 mm Gaussian field spread to neighbours and a total-dose cap.
- **Optimizer:** score J = distance to healthy + dose and target-count penalties − memory gain (untreated = 1,
  lower is better). It scans every scalp-reachable region alone, runs Bayesian optimization (Optuna TPE) over
  the best 15, and re-checks the top plans on fresh noise seeds. "Do nothing" always competes, so a plan has
  to beat no treatment to be recommended.
- **Cohort and policy:** 200 virtual patients (Latin hypercube over spread speed, damage rates, seed regions
  and wiring noise), split by patient into train/validation/test (140 / 30 / 30). A small neural network trained on the 140 train
  patients' region scans predicts a plan's score and proposes a plan in milliseconds (E8 below).
- **App:** Streamlit and Altair; every result is precomputed and loaded from disk. Voice: ElevenLabs
  text-to-speech (multilingual v2), cached per briefing; the demo clips ship in the repo, so they play without a key.
- **Two AI coding agents in parallel** (Claude Code), each owning separate files, coordinated through a status
  file, a lane table and a message board in the GitHub repo. See the AI disclosure below.

### Challenges we ran into

- **No hippocampus.** The 80-region connectome is cortex only, with no entorhinal cortex, hippocampus or
  thalamus. Tau starts in the fusiform gyrus instead (the nearest cortical neighbour of entorhinal cortex), and
  the memory regions are fusiform and inferior temporal cortex as stand-ins.
- **Noise vs. small effects.** Two runs of the same brain differ by about 1.7% of the distance-to-healthy
  score, and the best single plans move it by about 10%. We measured that noise floor, scored every
  plan on fresh seeds, and draw the ±2× noise band on every chart so small effects aren't oversold.
- **The Hopfield trap.** With deterministic updates, scaling the surviving synapses changes nothing, so
  "compensation" was a no-op. Noisy Glauber recall at a measured temperature fixed it.
- **A score that blew up.** When a patient had no memory deficit yet, dividing by a near-zero deficit turned
  a 0.01 wobble into J = −165. Now the memory term is off below a measured floor.
- **Compute.** One simulation takes about 1.3 s, and a patient-stage needs about 200 of them. Two laptops ran
  the overnight cohort and the sensitivity tests in parallel.

### Accomplishments that we're proud of

- **The disease model behaves like the paper (E1):** the alpha rhythm slows from 10.5 to 8.6 Hz; mean
  activity rises to ×2.3 at year 21 and then collapses to ×0.3; amyloid comes first (year 15) and tau later
  (year 24); recall falls from 0.95 to 0.13. (`results/figures/e1_disease.png`)
- **Personalized plans beat one-size-fits-all (E3, 30 held-out patients).** At year 18 they restore a median
  **5.9%** of the healthy brain pattern vs **1.7%** for the best fixed plan (precuneus), and score better (lower J)
  than each fixed plan in 26-30 of 30 patients; at year 24 **2.7% vs 1.2%**, better than every fixed plan in
  **30 of 30** (Wilcoxon, Bonferroni ×4, p < 0.001 each). Year 24's gain is mostly **memory**: recall rises from
  **0.30** to **0.42** (healthy 0.93), higher than every fixed plan in **30 of 30**; the fixed plans leave it at ~0.30.
  (`results/e3_summary_cohort.csv`, `results/figures/e3_vs_baselines_cohort.png`, `results/figures/e3_memory_cohort.png`)
- **A real device could deliver it (E9, 30 held-out patients).** Each plan translated into the nearest scalp montage
  (standard 10-10 positions, at most 2 mA; currents illustrative) keeps **77%** of the optimizer's benefit at year 18
  and **98%** at year 24 (where the optimizer beats the noise). Every year-24 plan is reachable from the scalp, usually
  with the anode and cathode on the two temporal sides; 3 of 27 year-18 plans would need deep stimulation.
  (`results/e9_summary.csv`, notebook section 16)
- **Personalization (E4).** Compared with the plan for an "average brain" (the template patient), at year 18
  **30 of 30** held-out patients get a different target area; at year 24, 19 of 30 get a different region but only
  5 of 30 a different area (most differ by side). Early, every brain needs its own target; late, the target
  converges on the inferior temporal memory route and the plan personalizes side and rhythm. Luppi et al. (2026)
  found 9 of 10 with real patient models. (`results/e4_personalization_cohort.csv`)
- **Robustness (E7):** halving or doubling each guessed constant and re-optimizing 10 held-out patients, the
  personalized plan beats every fixed plan in 10 of 10 at year 24 under every change, and in 5-9 of 10 at
  year 18 (doubling the dose penalty makes "no stimulation" best for 4 of 10). The exact target area held in
  2-8 of 10. Ablations: region scan alone (no Bayesian search) wins only 5 of 10 at year 18 (1.7% vs 6.7%
  restored); without the memory term, late-stage plans chase the rhythm and none keep the memory target.
  (`results/e7_summary.csv`)
- **Learned policy (E8):** late in the disease, the policy gives a plan in **9 ms** that is nearly as good as the
  **6.4-minute** per-patient search (median J 0.850 vs 0.839 at year 24, 30 test patients); it beats no treatment
  in 30/30 and copying the nearest train patient's plan in 18/30, and is about level with the single
  average-brain plan (0.844). Early in the disease it doesn't help: at year 18 only the per-patient search beats
  no treatment reliably (26/30 vs 5/30 for the policy). (`results/e8_summary.csv`, notebook section 21)

### What we learned

- **The best move depends on the stage (E6).** At year 18, before tau reaches the memory regions, the winning
  plans push the rhythm back with one steady target, and the region differs from patient to patient (frontal,
  motor). At year 24 they converge on exciting inferior temporal cortex, mostly at 10 Hz (56 of 78 patients):
  the route into the memory layer. Calming barely appears (4% of early plans); the "calm the hubs early" idea
  (de Haan) didn't come out of the search. (E6, 78 patients)
- **You can't pick targets from the wiring diagram alone (E5).** A region's hub strength barely predicts how
  much stimulating it helps (Spearman r = −0.01 at year 18, 0.28 at year 24; Luppi et al. found 0.43). The
  simulation is doing real work. (E5, 78 patients)
- **How much a dose "costs" changes the answer.** With our first penalty weights, no year-18 plan beat doing
  nothing; lowering them (dose 0.1 → 0.04, target count 0.05 → 0.02) let real but small rhythm gains through.
  E7 shows how the answer moves with each weight, so this choice is visible, not hidden.
- **Simulation noise is the enemy of honest results.** Scoring a plan on the seed it was tuned on flatters
  it. Fresh-seed scoring and the noise band changed which plans we'd have called winners.
- **Stimulation constants matter.** Several are our guesses, which is why we ran E7.

### What's next

- Real patient connectomes and amyloid/tau PET maps instead of simulated patients.
- Current-flow modeling (e.g. SimNIBS) to turn model units into a real field and dose for each head.
- A hippocampal memory circuit instead of a cortical stand-in, and plasticity, so stimulation can have
  lasting effects.
- Closed-loop timing: stimulate when the rhythm drifts, not on a fixed schedule.
- Check predictions against published stimulation trial data.

### Built with

python · numpy · scipy · numba · neurolib · optuna · pytorch · pandas · streamlit · altair · matplotlib ·
nilearn · elevenlabs · claude-code

### AI use disclosure

We built this at the event with Claude as a coding partner. Literature research and the build plan were
drafted with Claude (claude.ai); every paper is linked in `docs/BRIEF.md`. Code was written with two Claude
Code agents (Opus 5.5) working in parallel on separate files. People chose the science, checked every
number, and decided what went in. Every AI session is in `AI_LOG.md`: time, what was asked, which files
changed. In the app itself, no AI writes text live: the optimizer is classical (scan + Bayesian search), and
the spoken briefing is a fixed template that ElevenLabs reads.

---

## 3-minute pitch

| Time | Say | Show |
| --- | --- | --- |
| 0:00–0:20 | "Implementation & Design. Every Alzheimer's brain breaks differently, but stimulation trials give everyone the same treatment, and the results come out mixed. We asked: what if a model of *your* brain picked the treatment?" | App title |
| 0:20–0:50 | "This is a simulated brain: 80 regions wired like a real human connectome. Watch the pathways as Alzheimer's spreads over 30 years: green is working, orange weakened, red lost." | **1 · 3D brain** (opens first): **Play the decline** with orbit; then **Compare with healthy** at year 24; highlight the uncinate |
| 0:50–1:00 | "Amyloid and tau follow a published model, and the brain shows the real signature: hyperactive first, then the rhythm slows from 10.5 to 8.6 hertz and memory fails." | **2 · Patient**: drag the year slider 0 → 30 |
| 1:00–1:40 | "For this patient at year 24, the optimizer tried hundreds of plans: which regions, excite or calm, how strong, which rhythm. Here's its pick. Look at one memory: untreated, 70 of its 200 neurons recall it wrong; with the plan, 17. And here it is as real electrodes on a head." | **3 · Treat**: press **Recommend**; scroll to **One memory, before and after**; flip **Show the electrodes on the head (3D)**. Play ~10 s of the **patient** voice briefing |
| 1:40–2:20 | "Across 30 held-out patients, personalized plans restored 5.9% of the healthy pattern vs 1.7% for the best fixed plan at year 18, and beat every fixed plan in 30 of 30 at year 24, where they work through memory: recall 0.30 to 0.42. And the plan survives translation to real scalp electrodes, keeping 77-98% of its benefit." | **4 · Compare**: every patient side by side, then the E3 figure |
| 2:20–2:45 | "We also checked whether this is fragile. Halving or doubling every constant we guessed, the late-stage plan still wins for all 10 test patients; what moves is the exact region, so we call it a hypothesis, not a prescription." "And late in the disease, a model trained on 140 patients gives a nearly-as-good plan in milliseconds instead of six minutes." | E7 figure |
| 2:45–3:00 | "Limits: it's a simulation, the memory link is an assumption, and doses are model units, not milliamps. All our AI use is logged in the app. Twenty years from now, we think treatment gets chosen this way." | **5 · Under the hood** |

Rehearse with a timer. If it runs long, cut the 2:20 line first.

---

## 60-second backup demo video (record Saturday night)

Screen-record the app (macOS: Cmd+Shift+5 → "Record Selected Portion"; Windows: Win+G). Sound on, so the
voice briefing is in the recording. Pick **Patient 46** in the sidebar (two-target plan, clear effect).

| Time | Do | Say (or caption) |
| --- | --- | --- |
| 0–12 s | 3D brain tab: Orbit, Play the decline, Compare with healthy, highlight the uncinate | "A simulated brain: its pathways go from working to weakened to lost as Alzheimer's spreads." |
| 12–20 s | Patient tab, drag the slider from 0 to 30 | "Amyloid, then tau; hyperactive, then failing; the rhythm slows." |
| 10–25 s | Treat tab, year 24, press **Recommend a plan** | "The optimizer picks where and how hard to stimulate this patient. Here are the targets and the spectrum before and after." |
| 25–40 s | Scroll to Spoken briefing, choose "Patient or caregiver", press play | (let the voice play) |
| 40–52 s | Compare tab | "Against four one-size-fits-all treatments, on noise it never saw while searching." |
| 52–60 s | Under the hood tab, open the AI use log | "Limits and every AI session are listed here. Model units only; not medical advice." |

---

## Limits slide (copy as is)

**What this is:** a hypothesis generator, run on simulated patients.

1. **A model, not a patient.** Patients are simulated variations on one template connectome.
2. **Cortex only.** No hippocampus or entorhinal cortex. Fusiform and inferior temporal cortex stand in for them.
3. **The memory link is an assumption.** Whole-brain models reproduce EEG signatures, not memory. Our Hopfield
   layer connects the two by design.
4. **Guessed constants.** Stimulation gains, field spread and memory compensation are our estimates. E7 tests
   how much they matter.
5. **Small effects.** The best plans restore single-digit to low-double-digit percent of the healthy pattern.
   We show the noise band on every chart.
6. **Model units, not milliamps.** Nothing here is a dose, a device setting or medical advice.
