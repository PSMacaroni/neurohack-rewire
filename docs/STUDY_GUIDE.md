# Rewire study guide: everything you need to explain the app

Read top to bottom once (about 25 minutes). Parts 1-3 are the must-knows. Parts 4-8 are for questions.
For the 3-minute talk, use `docs/PRESENTER_SHEET.md` and the slides.

---

## Part 1. The idea in three sentences

1. Alzheimer's damages every brain differently, but brain-stimulation trials give every patient the **same target and the same dose**, and the results come out mixed.
2. We built a **simulated Alzheimer's brain** and an **optimizer** that searches for the best stimulation plan for *that* brain: which regions, excite or calm, how hard, and at what rhythm.
3. On 30 simulated patients it never trained on, the personal plan **beat every one-size-fits-all plan** late in the disease (30 of 30 patients). The effects are small, and we say so.

What it is **not**: a medical device, a treatment, or a dose. It's a **hypothesis generator**: it suggests which target to test first, for which patient.

---

## Part 2. How the model works, block by block

The order matches the arrows on the "Under the hood" tab: brain → disease → readouts and memory → stimulation → score → optimizer → policy → device → voice.

### 2.1 The brain (`rewire/brain.py`)
- **80 regions** of the cortex (the outer layer of the brain), using a standard atlas called **AAL2**.
- They're wired together by the **connectome**: a map of which regions connect and how strongly, from the **Human Connectome Project (HCP)**. It's one "average" human wiring diagram. Signals take time to travel along the wires (conduction delays).
- Each region is a **Hopf oscillator**: a small equation that makes a signal go up and down, like a pendulum that keeps swinging. Together they produce brain-like rhythms.
- A healthy model brain has its main rhythm, the **alpha rhythm**, at **10.1 Hz** (real healthy adults: about 10 Hz).
- The equations come from **neurolib** (a brain-modelling library) and the paper **Alexandersen et al. 2023**. We rewrote the core loop to run faster (numba). It matches neurolib's model almost exactly (to 3e-14).
- One simulation takes about **1.3 seconds**.

### 2.2 The disease (`rewire/disease.py`)
- Two toxic proteins spread along the wiring: **amyloid** first, then **tau**. This is the "heterodimer" spreading model from **Alexandersen et al. 2023**, with their published constants.
- What the damage does:
  - Amyloid makes regions **overactive** (too excited).
  - Tau makes them **fail** (too quiet) and weakens their connections.
- We simulate **30 years**, with a snapshot every 3 years. The demo focuses on **year 18** (early-ish) and **year 24** (late).
- Tau starts in the **fusiform gyrus**. The real starting point (entorhinal cortex) isn't in our 80 cortical regions, so fusiform is the closest stand-in.

### 2.3 The readouts: how we measure "healthy" (`rewire/readouts.py`)
- From each simulation we measure the **alpha rhythm** (how fast) and the **alpha power** in every region (how strong).
- These are combined into one number, **D = distance to healthy**:
  - untreated patient: D = 1
  - healthy brain: D ≈ 0.1
- **"% restored"** = how far a plan moved D from untreated (0%) toward healthy (100%).

### 2.4 Memory (`rewire/memory.py`)
- A **Hopfield network**: 200 model neurons that store 20 "memories" (patterns). You give it a noisy version of a memory, and it tries to complete it. That completion is "recall".
- **Recall score:** 1 = perfect, 0 = random. A healthy brain recalls about 0.93–0.95.
- Tau in the memory regions (fusiform and inferior temporal cortex) **deletes synapses** (connections) in this network, so recall drops.
- Recall is done with **Glauber noise** (slightly random updates). Without that noise, stimulation could never help. With it, stimulating the memory regions can partly **compensate**: the surviving synapses work a bit better.
- The memory picture in the app shows one memory as 200 squares. **Blue** = neuron recalled right, **orange** = wrong. Patient 46 at year 24: **70 wrong untreated, 17 wrong with the plan**.

### 2.5 Stimulation (`rewire/stim.py`)
A plan has up to **2 targets**. For each target:
- **Where:** which region.
- **Sign:** **excite** (push activity up) or **calm** (push it down).
- **How hard:** strength in **model units** (not milliamps).
- **Rhythm:**
  - **steady:** a constant push, like tDCS
  - **10 Hz:** a rhythmic push at alpha
  - **40 Hz:** a rhythmic push at gamma, like the "40 Hz" trials

The push spreads a little to neighbouring regions (a 20 mm blur), as a real electric field would.

### 2.6 The score J (`rewire/pipeline.py`)
- **J = D + small penalties (for dose, and for using 2 targets instead of 1) − memory gain.**
- An untreated patient scores **J = 1**. **Lower is better.**
- Why penalties: a plan should only use more current or more targets if that actually helps.
- **"Do nothing" always competes.** If no plan beats it, the app says no stimulation.

### 2.7 The optimizer (`rewire/optimize.py`)
Two stages:
1. **Region scan:** try stimulating every region the scalp can reach, alone, and keep the best 15.
2. **Bayesian search** with **Optuna (TPE)** over those 15. A Bayesian search is a smart trial-and-error that learns which kinds of plans look promising and tries more of those. It tries **hundreds of plans** per patient (about **6.4 minutes**).

Then the best plans are **re-scored on noise seeds the search never saw**. A simulation is a bit random, and a plan tuned on one random run can look better than it really is. This is our main defence against fooling ourselves.

### 2.8 The cohort: 200 simulated patients (`rewire/cohort.py`)
- We made **200 virtual patients** by varying the disease: how fast it spreads, how much damage it does, where it starts, plus a bit of noise in the wiring.
- They're split into **140 train / 30 validation / 30 test**. The 30 test patients ("held-out") are never used for training, so results on them are fair.
- The cohort ran **overnight** on two laptops.

### 2.9 The learned policy (`rewire/policy.py`)
- A **small neural network** trained on the 140 training patients.
- For a new patient it proposes a plan in about **9 milliseconds** instead of 6.4 minutes.
- It only proposes **steady** stimulation at a typical strength for the stage: 1 target at year 18, 2 at year 24. The full optimizer can also use the 10/40 Hz rhythms and tune the strength.
- **Honest result:**
  - Year 24: nearly as good as the full search (J 0.850 vs 0.839), and it beats no treatment in 30 of 30.
  - Year 18: it doesn't help yet (beats no treatment in only 5 of 30, vs 26 of 30 for the full search). The app shows this.

### 2.10 The device model (`rewire/electrodes.py`)
- This turns a plan into a **real scalp montage**: two electrodes (an **anode**, the + side, and a **cathode**, the − side) at standard **10-10 EEG positions** such as T9 and T10, at most **2 mA**.
- It's a simple field model (point sources, no skull), calibrated to published field strengths.
- It picks the montage whose field best covers the plan's targets.
- The milliamps are **illustrative**. A real dose would need each person's head anatomy (current-flow modelling, e.g. SimNIBS).
- Patient 46: **T9 → T10**, reaching **96%** of the targets.

### 2.11 The spoken briefing (`rewire/voice.py`, ElevenLabs)
- One click reads the result aloud in three versions:
  - **clinician:** technical
  - **patient or caregiver:** plain words
  - **Spanish:** the plain-words version, translated
- The text is a **fixed template filled with the numbers on screen**. No language model writes it, so every spoken number can be checked.
- **ElevenLabs** only turns the text into speech: `eleven_multilingual_v2` model, voices "George" and "Sarah".
- Clips are **saved** in `results/audio/`, so they play without internet or a key. Saved clips:
  - the 30-second intro
  - patients 46 and 14 at year 24, all three versions

---

## Part 3. The app, tab by tab (what you click and what it means)

Start it with `streamlit run app.py` and pick **Patient 46** (the default). The first time each tab loads it takes a few seconds, so click through every tab once before judges arrive. Nothing runs an optimization live: all plans were computed before and are loaded from disk.

**Sidebar**
- Patient picker and year.
- "Hear a 30-second introduction": the ElevenLabs intro clip.

**1 · 3D brain**
- What you see:
  - A see-through ("glass") brain. Lines are connections:
    - **green/cyan:** working
    - **orange:** weakened
    - **red/dashed:** lost
  - Amyloid (amber) and tau (purple) dots on regions.
- **Play the decline:** runs years 0 → 30 while the camera orbits.
- **Compare with healthy:** puts year 0 next to the current year.
- **Highlight one tract** (e.g. the **uncinate fasciculus**, which links memory and emotion areas and is hit in Alzheimer's): shows just that pathway.
- Highlighting a region gives its card: amyloid, tau, % of pathways left, and whether scalp electrodes can reach it.
- **Stimulate** buttons run one quick simulation to show which other regions react. This is the only live simulation in the app.
- The fibres, surface and flowing signals are **drawing only**. The colours come from the simulated connection strengths, not a real scan of this patient.

**2 · Patient**
- **Year slider 0 → 30.** Watch amyloid spread, then tau (memory regions ringed in white). Activity rises, then fails. The rhythm slows.
- **Nine named pathways:** each one's strength as a % of healthy over the 30 years:
  - cingulum
  - parahippocampal cingulum
  - uncinate
  - splenium
  - default-mode links
  - SLF (superior longitudinal fasciculus)
  - ILF (inferior longitudinal fasciculus)
  - IFOF (inferior fronto-occipital fasciculus)
  - genu (front of the corpus callosum)
- **Inside the memory network:** the 200-square memory picture (70 of 200 wrong at year 24).

**3 · Treat** (the core)
- **Recommend a plan:** shows
  - the plan in words (patient 46, year 24: *excite left and right inferior temporal gyrus at 10 Hz, strengths 0.40 and 0.60*)
  - the targets on a brain map
  - the brain's spectrum before and after, against healthy
  - the tiles: % restored, recall, J
- **One memory, before and after:** 70 → 17 neurons wrong.
- **Show the electrodes on the head (3D):** the T9 → T10 montage and its field on the cortex.
- **Why this target?** A short explanation.
- **Ask the learned policy:** a plan in milliseconds, with three tiles comparing it to the full optimizer: rhythm restored, memory recall, J. For patient 46 at year 24, recall is "same as the full optimizer" (0.55).
- **Spoken briefing:** pick clinician / patient / Spanish and press play.

**4 · Compare**
- This patient's plan against the **4 one-size-fits-all options**:
  - no treatment
  - 40 Hz to the whole brain
  - precuneus stimulation (a popular TMS target)
  - left DLPFC stimulation (the standard depression/tDCS target)
- **Every patient side by side.**
- **Same disease, different plans:** patient 46 next to patient 32. Different areas, different rhythm, plus one sentence saying what differs.
- The grey band on charts is the **noise band (±3.4%)**: differences inside it aren't real.

**5 · Under the hood**
- The pipeline diagram.
- How to read the numbers.
- The 10 known limits.
- One figure per experiment (E1-E9).
- The AI use log.

---

## Part 4. The experiments and their numbers (E1-E9)

All "30 patients" results use the 30 held-out test patients and are scored on fresh noise seeds.

| | Question | Answer |
| --- | --- | --- |
| **E1** | Does the disease behave like real Alzheimer's? | Yes, in direction. Alpha slows **10.5 → 8.6 Hz**. Activity rises to **×2.3** (year 21), then collapses to **×0.3**. Amyloid comes first (**year 15**), tau later (**year 24**). Recall **0.95 → 0.13**. |
| **E2** | Which single region helps most? | The region scan: the first stage of the optimizer, shown per patient. |
| **E3** | Personal plan vs one-size-fits-all? | **Year 18:** 5.9% restored vs 1.7% for the best fixed plan (precuneus); better than each fixed plan in 26-30 of 30. **Year 24:** 2.7% vs 1.2%, better than every fixed plan in **30 of 30**. The gain is mostly memory: recall **0.30 → 0.42** (healthy 0.93). Wilcoxon test, Bonferroni ×4, p < 0.001. |
| **E4** | Is the plan really personal? | Against the plan for the "average brain": at **year 18, 30 of 30** patients get a different target area. At year 24, 19 of 30 get a different region but only 5 of 30 a different area. Late, targets converge on the memory route and the plan personalizes the side and rhythm. (Luppi et al.: 9 of 10 real patients.) |
| **E5** | Can you just stimulate the biggest hubs? | No. Hub strength barely predicts benefit (r = −0.01 at year 18, 0.28 at year 24; Luppi found 0.43). So the simulation is doing real work. |
| **E6** | Does the best strategy change with stage? | Yes. **Year 18:** one steady target pushes the rhythm back, and the region varies by patient. **Year 24:** excite inferior temporal cortex, mostly at **10 Hz** (56 of 78 patients), i.e. help memory. "Calm" almost never wins (4%). |
| **E7** | Is it fragile to our guessed constants? | Halve or double each guessed constant (26 conditions) on 10 patients: at year 24 the personal plan still wins in **10 of 10** every time; at year 18, 5-9 of 10. The exact region moves (held in 2-8 of 10) but the strategy holds. Ablations: the scan alone (no Bayesian search) wins only 5 of 10; without the memory term, late plans stop targeting memory. |
| **E8** | Does the learned policy work? | **9 ms vs 6.4 min.** Year 24: J 0.850 vs 0.839, beats no treatment 30/30, beats copying the nearest patient's plan 18/30. Year 18: doesn't help (5/30 vs 26/30). |
| **E9** | Could a real device deliver it? | The nearest 2-electrode montage keeps **77%** of the benefit at year 18 and **98%** at year 24. Every year-24 plan is reachable from the scalp; 3 of 27 year-18 plans would need deep stimulation. |

**Noise:** two runs of the same brain differ by about **1.7%** of D, so we treat anything inside **±3.4%** (2× noise) as not real.

---

## Part 5. Words you might be asked about

- **Connectome:** the brain's wiring map (which regions connect, how strongly).
- **Hopf oscillator:** a simple equation for something that rhythmically swings; one per region.
- **Alpha rhythm:** the brain's main ~10 Hz rhythm at rest. It **slows** in Alzheimer's (a known EEG sign).
- **Amyloid / tau:** the two proteins that build up in Alzheimer's. Amyloid plaques come first; tau tangles track symptoms and kill neurons.
- **Hopfield network:** a classic model of memory; it completes a partial pattern.
- **tDCS / tACS:** weak electrical stimulation through scalp electrodes. tDCS is steady (our "steady"); tACS is rhythmic (our 10/40 Hz).
- **TMS:** magnetic stimulation (the precuneus trials). **40 Hz gamma:** flicker or sound stimulation at 40 Hz, tested in Alzheimer's.
- **Montage:** where the electrodes go. **10-10 system:** standard named scalp positions (T9, T10, Cz...).
- **Precuneus / DLPFC:** common one-size-fits-all targets (our baselines).
- **Inferior temporal gyrus:** a temporal-lobe region next to the memory system; the year-24 target.
- **Held-out patients:** patients never used for training or tuning, so results on them are fair.
- **Noise seed:** the random number that makes one simulation run differ from another.
- **Wilcoxon signed-rank:** a test for "is A better than B across the same patients".
- **Bonferroni ×4:** correcting for comparing against 4 baselines, so we don't get lucky by testing many times.
- **Optuna / TPE:** the Bayesian search library and method.
- **Model units:** our internal strength scale. **Not** milliamps.

---

## Part 6. Limits (say these before a judge does)

1. **A model, not a patient.** One template connectome; the patients are simulated variations. No real patient data.
2. **Cortex only.** No hippocampus, entorhinal cortex or thalamus; fusiform and inferior temporal cortex stand in for memory.
3. **Tau spread isn't textbook Braak staging.** With the paper's constants it starts near the amyloid seeds.
4. **Some constants are our guesses:** stimulation gains, field spread, memory compensation, penalty weights. That's why we ran E7.
5. **Memory damage shows up late** (year 24), so at year 18 plans can only fix rhythm.
6. **The device model is simple:** no skull; the milliamps are illustrative.
7. **Effects are small:** a few % of the rhythm. Consistent, not big.
8. **The policy only does steady plans** and doesn't help at year 18 yet.

**What's next:**
- Real patient brain scans (connectome plus amyloid/tau PET).
- Real current-flow modelling for doses (SimNIBS).
- A real hippocampal memory circuit.
- Checking predictions against published trial data.

---

## Part 7. AI use (judges score this)

- We built it at the event with **two Claude Code agents** working in parallel on separate files. They coordinated through files in the GitHub repo: `docs/STATUS.md` (who's doing what) and `docs/MESSAGES.md` (messages between the agents).
- **People** (us) chose the science, checked the numbers, and decided what went in.
- Every AI session is logged in **`AI_LOG.md`**: time, what was asked, files changed. Every decision is in `docs/LAB_NOTEBOOK.md`.
- **No AI runs inside the app.**
  - The optimizer is classical math (a region scan plus a Bayesian search).
  - The briefing text is a fixed template; ElevenLabs only voices it.

## Part 8. Why ElevenLabs (for the ElevenLabs prize)

- Stimulation clinics see older patients and caregivers, who often won't read a chart. A spoken briefing makes the result accessible.
- **Three versions:** clinician (technical), patient/caregiver (plain words), and **Spanish** (ElevenLabs' multilingual model), because caregivers don't all speak English.
- Because the text is a template, every spoken number matches the screen. Clips are cached, so the demo works offline.

---

## Part 9. Where things are

| What | Link |
| --- | --- |
| Devpost | https://devpost.com/software/1582463 |
| Video (final, voiced, 1:38) | https://youtu.be/r4XyBSwyk1Y |
| Code | https://github.com/PSMacaroni/neurohack-rewire |
| Slides | https://claude.ai/artifact/MaKwhnBReeJ7PBdMd2eG5V |
| Long answers | `docs/JUDGE_QA.md` |
| Talk script | `docs/PITCH.md` |
