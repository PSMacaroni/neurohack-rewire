# Plan improvements (review of BRIEF.md + current code, Sat Dec 5, ~1:15 PM)

These changes raise quality without changing the idea. Ranked by points gained per hour. "Tonight" means
before the overnight batch starts (~10:30 PM), because the batch output can't be fixed after it runs.
Costs are **net new** hours on top of work the brief already plans.

## Ranked list

| # | Change | Criterion it raises | Cost | Unit / file | When |
|---|---|---|---|---|---|
| 1 | Headline numbers only on held-out noise seeds | Functionality, Transparency | 0.75 h | 6d, 3i: `optimize.py`, `scripts/run_cohort.py` | Tonight |
| 2 | Fair baselines: tuned dose + "average-brain plan" | Impact, Transparency | 0.75 h | 6h, 8e: `optimize.py`, `experiments/` | Tonight (tuning), Sunday (avg-brain) |
| 3 | Stop the recall term from picking the answer by itself | Functionality, Impact | 1 h | 4e: `memory.py`, `regions.py`, `config.py` | Tonight |
| 4 | Size the batch from measured t_sim, and make it crash-proof | Functionality | 1.25 h | 7d: `scripts/run_cohort.py` | Tonight |
| 5 | App loads from disk only; commit a demo bundle | Usability | 1.5 h | 10a: `app.py`, `.gitignore` | Start tonight, finish Sunday |
| 6 | One headline number with its uncertainty | Usability, Impact | 1 h | 10b, E3: `app.py`, `experiments/` | Sunday 6–7:30 AM |
| 7 | E1 signature check plus an "imposed vs emergent" table | Transparency, Functionality | 0.5 h on top of E1 | 2h, E1: `experiments/`, Under the hood | Tonight (E1 is planned anyway) |
| 8 | Test that the numba kernel matches neurolib | Functionality | 0.75 h | 1d, 5g: `tests/`, `brain.py` | Tonight, before Unit 6 |
| 9 | Sensitivity analysis almost free, from stored raw terms | Transparency | 0.75 h | E7: `experiments/` | Sunday |
| 10 | Policy: gradient-boosted surrogate, judged against NN and avg-brain | Functionality, Impact | 1.5 h | 8: `policy.py`, `experiments/` | Sunday 6–7 AM |
| 11 | ElevenLabs two-voice case review plus pre-made FAQ clips | ElevenLabs prize, Usability | 1.5 h | 10d: `voice.py`, `app.py` | Tonight during the batch |
| 12 | "Why this plan" panel: scan map, improved readouts, ties | Transparency | 1 h | 10b: `app.py` | Sunday |
| 13 | Auto-generated honesty ledger in Under the hood | Transparency | 0.5 h | 10b: `app.py` | Tonight during the batch |
| 14 | Wording pass: remove clinical-sounding language | Transparency, rule 5 | 0.5 h | `voice.py`, `app.py`, pitch | Tonight |
| 15 | Housekeeping: experiment numbering, requirements | Usability for teammates | 0.25 h | `experiments/`, `requirements.txt` | Now |

### 1. Report headline numbers only on held-out noise seeds
Right now every Optuna trial runs on one fixed noise seed (good for search). But the reported J/D/recall
come from that same seed, after 60–150 tries. The optimizer has had 150 chances to get lucky and each
baseline has had one, so the comparison is biased toward us (winner's curse).
- Implement 6d: re-run the top 3 plans **and all baselines** on 3 seeds never used in search
  (`seed + 1000..1002`). Store the per-seed values. Every number on a chart comes from these runs.
- Measure the noise floor (3i): untreated patient on 5 seeds, std of D. Put it in `config.NOISE_FLOOR_D`
  and draw it as a grey band on every percent-restored chart.
- In `distance_to_healthy`, floor each normalizer at its noise level:
  `np.maximum(norm, noise_term)`, not `1e-9`. At year 12 the untreated peak shift can be ~0.1 Hz, and
  dividing by it turns noise into a huge D term.
- Average the healthy target over 5 seeds as 1h says. `_HEALTHY_CACHE` keys on `id(Cmat)`, so it never
  hits. Key it on `patient.seed` instead.

### 2. Fair baselines, including the one that actually tests personalization
- **Tuned baselines.** Precuneus and DLPFC at fixed `+A/2` / `+A` invite "you just found a better
  dose." The stage-1 scan already contains those regions at 3 amplitudes × 2 signs, so take the best
  one for each patient (free). For global 40 Hz, try 3 amplitudes (3 extra sims). Then the win comes
  from *where*, not from *how much*.
- **Average-brain plan** (Luppi's comparison, brief 8e). This is the real personalization test: the
  one plan with the best mean J across *training* patients, given to every test patient. Get it from
  the stored scans. Report "personalized minus best one-size-fits-all". If that gap sits inside the
  noise floor, say so. It's still a finding.
- Compare D and recall **separately**, not J. The global 40 Hz plan's energy isn't counted in J
  (`pipeline.objective_J` TODO), so J comparisons are inconsistent across baselines.

### 3. Stop the recall term from deciding the answer by itself (likely failure)
`compensation_from_plan` gives full credit (link = 1) when a plan targets a memory region directly,
and `LAMBDA_R = 1` lets recall gain move J by up to 1.0, as much as all of D. On real data the
optimizer will likely pick "excite the memory proxy at max" for nearly every patient. Then E4
("X of 30 get a different target") collapses, and the personalization story is an artifact of our
formula.
- `MEMORY_REGIONS` and `TAU_SEEDS` still name Hippocampus/ParaHippocampal. `indices_of` will raise
  `KeyError` once `regions.csv` is real. Switch to the cortical proxies (Fusiform, Temporal_Inf,
  Temporal_Pole_*) and say plainly that our tau seed is the first Braak-like stop this atlas has.
- Drive compensation from **simulated activity**, not plan geometry. For example
  `c = 1 + κ·max(0, restored fraction of |log alpha-power deviation| in the proxy regions)`. Then any
  target that normalizes the memory proxies through the network gets credit, and the simulator
  decides, not us.
- Mark the ventral/medial temporal proxies `scalp_reachable = False`. Precuneus stays reachable
  (Koch used TMS there). Drop the `dbs` device mode: the deep targets don't exist in this network.
- Run the λ_R = 0 ablation (comes free with item 9) and show both answers.

### 4. Size the batch from t_sim, and make it crash-proof
The math: one patient-stage ≈ 2 contexts + 480 scan + 60 TPE + 4 baselines + ~21 re-check ≈
**570 sims**. At t_sim = 2 s on 7 worker processes, 7.5 h overnight gives about
7.5·3600·7 / (570·2) ≈ **165 patient-stages**. So 200 × 2 = 400 does **not** fit, and the script is
serial today (≈ 19 min per patient-stage).
- Run two tiers. **Tier 1** = the test split (~20 patients): full search (150 trials + held-out
  re-check), run first, so the headline exists even if the night fails. **Tier 2** = training
  patients: scan at 2 amplitudes (320) + 30 TPE trials. The scan rows *are* the surrogate's training
  data. TPE adds little there.
- Set n with `n = hours·3600·workers / (sims_per_stage · t_sim)` after a 3-patient timing run at ~10 PM.
- Parallelize across patients (`joblib.Parallel(n_jobs=7)`). Put all top-level code under
  `if __name__ == "__main__":` (Windows spawn), set `NUMBA_NUM_THREADS=1` per worker, and use
  `@njit(cache=True)` so workers don't each recompile.
- Write atomically (write `*.tmp`, then `os.replace`). Today a crash mid-`write_text` leaves a partial
  JSON that the resume check skips forever. Wrap each patient in try/except and log failures to
  `results/failed.csv`.
- **Save what Sunday needs.** The JSON keeps only `scan.head(30)`. The surrogate needs the **full scan**
  (one parquet per patient-stage), the **patient feature vector** (`policy.patient_features`), and the
  **raw D terms** (peak, power, FC) plus recall per row. Without them, items 9 and 10 can't run.
- Laptop: plugged in, sleep off in Windows Settings, print a heartbeat line per patient with an ETA.

### 5. App loads from disk only
`app.py` breaks rule 4 today. `build_context` runs simulations on every patient/year change. The
Compare tab calls `run_baselines` (4 sims) on **every rerun** with no cache. "Run light optimization"
is a 10+ minute live search. On the real model every click costs seconds to minutes.
- Load `results/patients/*.json` + parquet. Delete the live optimize button, or hide it behind a
  `--dev` flag. The policy/NN recommendation is the only live computation.
- `results/patients/` and `results/audio/` are gitignored. Copy 3–5 demo patients, the figures and the
  mp3s into a committed `results/demo/`, so a fresh clone (or a judge reading the repo) has a working
  demo. MP3s hold no keys.

### 6. One headline number, shown with its uncertainty
Put one banner on the first screen: *"On N held-out virtual patients (fresh noise seeds), personalized
plans restored a median X% of the lost healthy pattern [IQR], vs Y% for the best one-size-fits-all
plan."* Below it: a paired dot plot (one line per patient, ours vs avg-brain), the noise-floor band,
and the Wilcoxon p-value with Bonferroni correction. Show patients where we lose. Recall gets a second,
smaller number. Use the same color for "ours" everywhere.

### 7. E1, plus an "imposed vs emergent" table
A neuro judge will ask whether alpha slowing is a result or an input. In our Hopf kernel, tau lowers
each region's `w` and amyloid/tau move `a`, so slowing and the rise-then-fall of amplitude are
**partly put in by hand**. The spatial order and timing come from spread on the connectome, and that
part is emergent. Add a 4-row table to Under the hood (imposed / emergent / source), and run 2h check 5
(γ × 5 weakens slowing). Claim "qualitatively reproduces the spatiotemporal pattern," never "explains."

### 8. Test that the numba kernel matches neurolib
We replaced a library model with our own kernel. One test: with uniform `a, w`, our spectrum peak and
mean FC fall within noise of `neurolib.models.hopf.HopfModel` on the same Cmat/Dmat. Add the 5g checks
too (a 40 Hz input shows up in that region's spectrum; steady +/− input raises/lowers its amplitude).
This is cheap, and it's the only way to show Functionality isn't resting on a hand-written bug.

### 9. Sensitivity analysis from stored raw terms
If item 4 stores raw D terms and recall per scan row, re-ranking under any λ_E, λ_S, λ_R or D weight
is pure pandas, with no new simulations. Report "the top region stays the same for X% of patients when
each weight is halved or doubled." Only γ (disease) sensitivity needs re-simulation: do it on 5
patients if time allows. This is E7, the brief's "AI Transparency gold", at about 1/10 the cost.

### 10. Policy: gradient boosting, and an honest comparison with nearest neighbor
- Surrogate = `sklearn.ensemble.HistGradientBoostingRegressor` (scikit-learn is already in the venv;
  add it to `requirements.txt`). Input = patient features + region one-hot + sign + amplitude.
  Target = held-out-comparable J (or D and recall as two models). It trains in seconds with no tuning,
  and works better than a 321→256→256 MLP on ~300 patients' worth of rows. Skip policy B and the GNN.
- Nearest neighbor on 321 z-scored features is dominated by noisy near-constant columns. Use q_tau and
  q_beta only (or PCA to 10 dims).
- Judge with the simulator: run each policy's plan for each **test** patient on the 3 held-out seeds
  (~20 patients × 3 policies × 3 seeds ≈ 180 sims ≈ 6 min). Report regret, the share of the optimizer's
  benefit, and top-3 hit rate vs NN and avg-brain. If GBM ≤ NN, demo NN and say so.

### 11. ElevenLabs: more than reading a paragraph aloud
- **Two-voice case review** using the Text to Dialogue API (`/v1/text-to-dialogue`, Eleven v3, one call
  with several voice IDs, ≤ 2,000 characters). A "presenter" voice gives the plan and numbers, and a
  "reviewer" voice reads the uncertainty: tie with runner-up plans, noise floor, limits. The
  transparency story becomes audio, and it's a deliberate multi-voice design, not a demo of TTS.
- **Pre-made FAQ clips** (6 buttons): "Why this region?", "How sure is the model?", "How does this
  compare to 40 Hz?", "What's assumed?", "Is this medical advice?", "What would make it real?".
  Answers come from templates filled with stored numbers. Generate once, cache, commit.
- Keep the plain-language version, but frame it as an explainer for non-specialists, not as speech to
  a patient.
- Skip a live conversational agent. It needs network access at the venue, an LLM can improvise
  medical-sounding claims, and it costs 2+ hours. The FAQ buttons give 80% of the effect with 0% risk.
- Fallback if the API version differs: plain `text_to_speech.convert` per line with 2 voices,
  joined in order.

### 12. "Why this plan" panel
For the chosen patient: (a) stage-1 scan as a brain map (best J per region, excite vs calm), (b) bars
for each D term and recall, before and after, (c) the runner-up plans with held-out mean ± sd. If the
top 3 overlap within the noise floor, print "several plans tie; the model can't separate them." This
covers the "explain the model" half of AI Transparency.

### 13. Auto-generated honesty ledger
A small function that greps `config.py` for `(our guess)` and the package for `STUB|PLACEHOLDER`, and
reads `AI_LOG.md`. It renders a table in Under the hood: each constant, its value, and its source
(paper or guess), plus each module's status and whether AI wrote it. Judges see "N of M constants are
our guesses" without taking our word for it.

### 14. Wording pass (rule 5)
Found in the current text:
- `voice.py` patient mode says "Here is what the model suggests for this simulated patient… memory
  recall improved from 61% to 78%". Hopfield overlap is **not** the percent of memories recalled.
  Say "recall score 0.61 → 0.78 (model units)".
- BRIEF 10d sample: "The model recommends gently calming the left precuneus…" Use "In this
  simulation, the lowest-cost plan was…".
- App: tab "Treat" → "Simulate stimulation". Button "Recommend" → "Find plan (simulation)".
  "Patient" → "virtual patient" in every UI label.
- Pitch: "brings memory back", "treatment could slow damage", "searched thousands of plans" (it's
  ~500). Add "in the model" or use the real number. The brief's tDCS row "safe range": drop "safe".
- Keep the closing line: "This is a research hypothesis from a simulation, not medical advice."

### 15. Housekeeping
The brief and the code number experiments differently. Brief: E1 = disease reproduction,
E2 = scan, E3 = vs baselines, E4 = personalization count. Code: `e1_vs_baselines`, `e2_stage_shift`,
`e3_ablations`, `e4_policy`. CLAUDE.md's 9:30 PM checkpoint uses the brief's numbering. Rename the
files to match the brief before anyone writes figures.

## Cut or skip (likely to waste time)
- **200 × 2 patient-stages**: doesn't fit (item 4). Plan ~100–150, tiered.
- **neurolib optimal control (6g)**: our kernel is no longer neurolib's model, so the comparison costs
  porting. Skip.
- **Policy B (direct net), GNN, E9 (disease slowing), spillover (5e)**: skip unless the deadline
  proves to be 12:30.
- **DBS device mode / `deep` flag**: no deep regions exist. Delete.
- **Conversational ElevenLabs agent**: see item 11.
- **3D brain viewer**: a 2D top-down scatter from a committed coordinate CSV is enough.

## Literature check: 2023–2026 work to cite or contrast (all confirmed to exist)
1. Luppi et al. 2026, eNeuro. Personalized neural-mass models of 10 AD patients choose tDCS montage;
   personalized models favor DLPFC, the average brain favors precuneus. **Our closest prior work.**
   Contrast: 6 fixed montages vs our search over target, sign and dose, plus a policy across patients.
   https://www.eneuro.org/content/13/8/ENEURO.0407-25.2026
2. Dong et al. 2026, CogSci. Normative model + digital twin; ranks single stimulation targets by how
   far they pull FC back toward normal. Contrast: one region at a time, no dose.
   https://escholarship.org/content/qt5z67191b/qt5z67191b.pdf
3. Cabrera-Álvarez, Stefanovski, … Ritter 2024, eNeuro. Same heterodimer spread coupled to Jansen–Rit
   masses, **calibrated** to empirical AD (slowing, alpha loss, FC). Finds inhibition changes drive the
   EEG effects. Cite as the validation standard we only meet qualitatively, and as support for the
   E/I damage mapping. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11026343/
4. Alexandersen, Goriely, Bick et al. 2024, J. Math. Biol. "Neuronal activity induces symmetry breaking
   in neurodegenerative disease spreading". Follow-up to our disease engine: activity shapes spread.
   Cite for 2j/E9 as future work. https://link.springer.com/article/10.1007/s00285-024-02103-x
5. Sanz Perl et al. 2023, eLife (just before the 2024 window, but judges may know it). Perturbs whole-brain
   AD/bvFTD models to find regions that push a diseased state back toward healthy. The nearest
   precedent for "stimulate to restore healthy dynamics". Contrast: no progression over time, no dose
   search, no learned policy. https://elifesciences.org/articles/83970

## Suggested order
- **Now–6 PM:** items 15, 3 (region names + new compensation), 8 as soon as the kernel runs.
- **6–10:30 PM:** items 1, 2 (tuning), 4, 7, 14. Run the 3-patient timing, then size n.
- **During the batch (10:30 PM–12:30 AM):** items 5 (structure), 11, 13.
- **Sunday 6–7:45 AM:** items 2 (avg-brain), 6, 9, 10, 12. Then Devpost.
