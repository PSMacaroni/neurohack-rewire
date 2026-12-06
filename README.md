# Rewire

**A simulated Alzheimer's brain that finds its own stimulation plan.** An 80-region whole-brain model
develops amyloid and tau damage over 30 years. An optimizer searches for **where** and **how hard** to
stimulate (which regions, excite or calm, how strong, which rhythm) to move that patient's brain rhythm and
memory back toward healthy. A learned policy gives a plan for a new patient in milliseconds, each plan is
translated into a real scalp-electrode montage, and an ElevenLabs voice explains it in plain words, for a
clinician, a patient or caregiver, or in Spanish.

Built at **NeuroHack Fall 2026** (NeuroTechX@UIUC), **Implementation & Design** track; also entering
**Best Use of ElevenLabs**.

**Demo video (voiced):** https://youtu.be/3okcPueOHh8 · **Devpost:** https://devpost.com/software/1582463

> This is a computer model and a research demo. Stimulation strengths are model units; milliamp values only
> map a device onto the model and are illustrative. Nothing here is medical advice.

![3D brain: pathways working, weakened or lost](docs/img/1_3d_brain.jpg)

![The same simulated brain before the disease and at year 24](docs/img/8_healthy_vs_year24.jpg)

*The same simulated brain at year 0 (left) and year 24 (right): named tracts fade from cyan (working) to orange
(weakened), amyloid (amber) and tau (purple) build up. Tracts are drawings coloured by the simulated connections,
not this patient's tractography.*

## What you can do in the app

| | |
| --- | --- |
| ![Patient tab](docs/img/2_patient.jpg) | **Patient.** Slide through 30 years: amyloid spreads first, then tau; regions turn hyperactive, then fail; the alpha rhythm slows from 10.5 to 8.6 Hz. See how the major pathways Alzheimer's damages (cingulum, uncinate, default-mode links, ...) lose strength, and look inside the memory network: one stored memory, neuron by neuron, recalled right or wrong. |
| ![Treat tab](docs/img/3_treat.jpg) | **Treat.** Press *Recommend*: the plan in plain words, the targets on the brain, the spectrum before and after, the same memory before and after treatment, why those targets (the region scan), the nearest real electrode montage shown on a 3D head with the field it makes, and a briefing for a clinician or a patient (English or Spanish). |
| ![Memory before and after](docs/img/6_memory_before_after.jpg) | **Inside the memory network.** One stored memory as 200 model neurons, blue = recalled right, orange = wrong. Patient 46 at year 24: 70 wrong untreated, 17 with the plan. |
| ![Device on a 3D head](docs/img/7_device_on_head.jpg) | **On a real head.** The plan's nearest scalp montage in 3D: electrode pins, current direction, and the field on the cortex (milliamps illustrative). |
| ![Compare tab](docs/img/4_compare.jpg) | **Compare.** This patient's plan against 4 one-size-fits-all treatments (none, 40 Hz to the whole brain, precuneus, left DLPFC), and every patient side by side. Scored on noise seeds the optimizer never saw, with the run-to-run noise band drawn. |
| ![Two patients side by side](docs/img/9_two_patients.jpg) | **Same disease, different plans.** Two held-out patients side by side: where the optimizer stimulates each, the plans in words, the scores, and one line on what differs (regions, side, rhythm). |
| ![Under the hood](docs/img/5_under_the_hood.jpg) | **Under the hood.** The model block by block, how to read the numbers, the limits we know about, one figure per experiment, and the full AI use log. |

## Results so far

Every figure is in `results/figures/`, every number and
decision in [`docs/LAB_NOTEBOOK.md`](docs/LAB_NOTEBOOK.md).

- **E1, the disease behaves like the published model** (Alexandersen et al. 2023): alpha slows 10.5 → 8.6 Hz,
  activity rises to ×2.3 then collapses, amyloid comes before tau, memory falls once tau reaches the memory
  regions. 8 held-out patients follow the same course.
- **E3, personalized vs one-size-fits-all** (30 held-out cohort patients): at year 18 personalized plans restore a
  median **5.9%** of the healthy brain pattern vs **1.7%** for the best fixed plan, and score better (lower J) than
  each fixed plan in 26-30 of 30 patients; at year 24 **2.7% vs 1.2%**, and better than every fixed plan in **30 of
  30** (Wilcoxon, Bonferroni ×4, p < 0.001 each). Year 24's gain is mostly memory: recall rises from **0.30** to
  **0.42** (healthy 0.93), higher than every fixed plan in 30 of 30 patients, while the fixed plans leave it at
  ~0.30 (`results/figures/e3_vs_baselines_cohort.png`, `results/figures/e3_memory_cohort.png`).
- **E4, personalization:** at year 18 all 30 patients get a different target area than the "average brain" plan;
  at year 24, 19 of 30 a different region but only 5 of 30 a different area (left/right ignored). Early on every
  brain needs its own target; late, the target converges on the inferior temporal memory route and the plan
  personalizes side and rhythm.
- **E9, a real device could deliver it:** translated into the nearest scalp-electrode montage (≤ 2 mA, illustrative),
  plans keep 77% of the optimizer's benefit at year 18 and 98% at year 24; every year-24 plan is scalp-reachable.
- **E7, robustness:** halving or doubling each constant we guessed, one at a time, and re-optimizing 10
  held-out patients. At year 24 the personalized plan beats every fixed plan in 10 of 10 under every change;
  at year 18 in 5-9 of 10 (a doubled dose penalty makes "no stimulation" best for 4 of 10). The strategy holds;
  the exact target area moves (same area in 2-8 of 10). Ablations: without the Bayesian search (region scan only)
  plans win just 5 of 10 at year 18; without the memory term they chase the rhythm and stop targeting memory
  regions. (`results/e7_summary.csv`, 26 conditions)

## How it works

1. **Brain:** 80 cortical regions (AAL2) wired by the HCP connectome, each a Hopf oscillator near 10 Hz
   (neurolib's equations in our own numba kernel, matched to neurolib to 3e-14).
2. **Disease:** amyloid and tau spread along the wiring and damage each region's excitation, inhibition and
   connections (Alexandersen et al. 2023, published constants).
3. **Memory:** a 200-neuron Hopfield network; tau in ventral temporal regions deletes its synapses.
4. **Stimulation:** up to 2 targets; steady (excite/calm) or 10/40 Hz rhythmic input, spreading to neighbours.
5. **Optimizer:** a scan of every region, then Bayesian optimization (Optuna); top plans re-checked on fresh
   noise seeds; "do nothing" always competes.
6. **Cohort and policy:** 200 virtual patients; a neural network trained on 140 of them proposes a plan in about
   9 ms. At year 24 it is nearly as good as the 6-minute search (median J 0.850 vs 0.839); at year 18 it doesn't
   help, and only the per-patient search does (E8).
7. **Device:** a 10-10 electrode field model turns a plan into the nearest real montage (and back).
8. **App:** Streamlit; everything heavy is precomputed and loaded from disk. Voice: ElevenLabs text-to-speech (`rewire/voice.py`); the clips for the demo patients are
   committed in `results/audio/`, so they play on any machine without a key (other briefings show as text).

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The demo data in `results/demo/` is committed, so the app works right away. Step-by-step instructions,
including the ElevenLabs key: [`docs/DEMO.md`](docs/DEMO.md). Checks: `python scripts/smoke_test.py`, `pytest -q`.

## Where things are

| Path | What |
| --- | --- |
| `app.py` | the Streamlit demo (5 tabs) |
| `rewire/` | the package: `brain`, `regions`, `disease`, `readouts`, `memory`, `stim`, `pipeline` (glue), `optimize`, `cohort`, `policy`, `electrodes`, `brain3d`, `voice`, `config` (every constant) |
| `experiments/` | E1-E9, one script each; figures to `results/figures/` |
| `scripts/` | cohort runners, demo precompute, screenshots and backup video, checks |
| `results/` | saved results the demo and docs need (`demo/`, `patients/`, `e3/`, `e7/`, figures, `video/`) |
| `docs/` | `BRIEF.md` (plan), `LAB_NOTEBOOK.md` (every number), `UNDER_THE_HOOD.md`, `PITCH.md`, `DEMO.md`, `STATUS.md`, `MESSAGES.md` |
| `tests/` | contracts and science checks |

## AI use

We built this at the event with Claude as a coding partner: two Claude Code agents worked in parallel on
separate parts of the code and coordinated through files in this repo (`docs/STATUS.md`,
`docs/COLLABORATION.md`, `docs/MESSAGES.md`). People chose the science and decided what went in. Every AI
session is logged in [`AI_LOG.md`](AI_LOG.md): when, what was asked, which files changed. No AI writes text
live in the app: the briefing is a fixed template filled with the numbers on screen.
