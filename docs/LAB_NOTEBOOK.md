# Lab notebook: Rewire

How to use this notebook: one section per build step, in time order (all Dec 5, 2026, CST, times from commit timestamps). Each has the goal, what we did, the numbers we measured, the decisions with the options we rejected, and what is still open. All doses are model units, not medical doses. Nothing here is medical advice. AI use is logged line by line in `../AI_LOG.md`.

Agents used across the build: Sonnet (paper extraction and verification), Opus (plan review), Sonnet (this notebook), Sonnet (stimulation tests), Opus (code review). Opus 5.5 orchestrated the code changes.

Figures: [healthy spectrum](../results/figures/healthy_spectrum.png), [disease progression](../results/figures/disease_progression.png).

---

## 0. Setup check (13:02 scaffold, 13:05 check)

**Goal.** Confirm the scaffold runs before changing anything.

**What we did.** Ran `python scripts\smoke_test.py` and `pytest -q` on the stubbed pipeline (commit 56cc54c, 13:02).

**Numbers.** Smoke test printed SMOKE TEST OK. pytest passed. At this point every science unit was a stub returning fake data of the right shape.

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Build all units as stubs first, then replace one by one | Build each unit fully in order | The pipeline, optimizer and demo run from the first hour. Each unit can be swapped without touching the others. |

**Open issues.** None.

---

## 1. Unit 1: healthy brain (commit 4c958d2, 13:29)

**Goal.** A healthy 80-region whole-brain model whose alpha spectrum peaks near 10 Hz, with a measured simulation time and a saved baseline (`results/healthy.npz`).

**What we did.**
1. Loaded neurolib 0.6.2 `Dataset("hcp")`: connectivity matrix 80x80 (max already 1), fiber lengths in mm (max 248).
2. Found region labels. The dataset has none. `neurolib.utils.atlases.AutomatedAnatomicalParcellation2().names("cortex")` gives 80 names. We checked the order: the correlation between atlas centroid distances and the fiber-length matrix is 0.86, against -0.02 when the order is shuffled. Result in `data/regions.csv`.
3. Read neurolib's `HopfModel`. It takes scalar `a` and `w` only. Time is in ms, `w` in rad/ms (w = 0.2 gives 32 Hz), and external input `x_ext` is added to dx/dt.
4. Read Alexandersen 2023 (notes in `docs/research/alexandersen_params.md`). Their node is a Hopf normal form with semi-axes a and b and coupling `kappa * tanh(sum w x_j(t - tau))`. The semi-axes a, b do not change the intrinsic frequency. Slowing is a network effect.
5. Wrote a numba kernel (`rewire/brain.py`) that copies neurolib's equations with per-node parameters, adds a_i, b_i semi-axes (a = b = 1 is neurolib exactly), and supports COUPLING "tanh" or "diffusive".
6. Tuned noise, lambda, coupling strength and intrinsic frequency (`scripts/tune_healthy.py`).

**Numbers.**
- The kernel matches neurolib's `HopfModel` to <= 3e-14 with uniform parameters and no noise (`tests/test_brain.py`). Two measurements: the first kernel (per-node lambda and w only) matched to 7e-16. After adding the a/b semi-axes and the coupling switch it matched to 3.3e-14, and the review agent re-measured 3e-14 with delays up to 955 steps. The commit message and AI_LOG say 1e-14, which is inside this bound.
- sigma_ou 0.02 saturated the nodes and smeared the peak to about 5.5 Hz even at K = 0. sigma_ou 0.002 fixed it.
- lambda -0.01 (the paper's table value) gave mean alpha-envelope FC of about 0.05. Lambda +0.01 was used instead.
- Mean envelope FC never exceeded about 0.12 in any setting. The brief guessed 0.2 to 0.5.
- Sweep, 3 seeds, K in {0.015, 0.02, 0.025, 0.03, 0.035} by intrinsic f0 in {10, 10.5, 11} Hz: coupling slows the network by about 1 Hz. Chosen K_gl 0.02 and f0 11 Hz: peak 10.12 +- 0.32 Hz, SC-FC r 0.33.
- Final healthy brain, 5 seeds: peak 10.11 +- 0.24 Hz, SC-FC r 0.53.
- dt 0.1 ms took 3.1 s per simulation. dt 0.2 ms takes 1.2 to 1.5 s (T_SIM_SECONDS = 1.47). Peak 10.27 Hz at dt 0.1 vs 10.12 Hz at dt 0.2, inside the seed spread.
- Both diffusive and tanh coupling cause amplitude death at high K.

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Own numba kernel copying neurolib's equations | Use `HopfModel` directly | neurolib only takes scalar a and w. We need per-region lambda, frequency, a and b. A test pins the kernel to neurolib. |
| tanh coupling | neurolib diffusive coupling | tanh is the paper's mechanism for slowing. Diffusive was kept as an option. |
| sigma_ou 0.002 | Keep 0.02 | 0.02 saturated nodes and destroyed the peak. |
| lambda = +0.01 | Paper table value -0.01 | The paper's text assumes lambda > 0, and only then do a and b scale amplitude. At -0.01 FC was about 0.05. |
| Intrinsic f0 11 Hz, K_gl 0.02 | Paper f0 10 Hz | Coupling pulls the peak down by about 1 Hz, so 11 Hz gives a whole-brain peak near 10 Hz. |
| dt 0.2 ms | dt 0.1 ms | Same peak within noise, about 2.3x faster. Speed matters for the cohort. |
| Cortex-only regions, proxies for deep ones | Switch to a dataset with hippocampus | The 80 regions are cortex only: no hippocampus, parahippocampal, amygdala or thalamus. Tau seed (entorhinal in the paper) goes to Fusiform L/R, next to the parahippocampal gyrus across the collateral sulcus. MEMORY_REGIONS are Fusiform L/R and Temporal_Inf L/R. |
| 12 amyloid seeds: precuneus, posterior cingulate (isthmus), insula, OFCmed, OFClat, OFCant, both hemispheres | Fewer seeds | The paper names 5 regions (10 nodes) and says 12 nodes. AAL2 splits the Desikan orbitofrontal region, so OFCant fills the count to 12 (our reading). |
| "deep" flag on medial, ventral and insular cortex (32 regions); 48 are scalp-reachable | Treat all 80 as reachable | Scalp stimulation cannot focus on deep regions. |

**Open issues.**
- SC-FC r is 0.33 to 0.53, and mean FC is far below the brief's guess. We report it as is.
- The seed mapping is a proxy, not anatomy. Say so in the demo.

---

## 2. Unit 2: disease engine (commit 8f59bba, 13:42)

**Goal.** Amyloid and tau spread over 30 years with snapshots every 3 years, damage changing each region's a and b, and alpha slowing with stage.

**What we did.**
1. A Sonnet subagent re-fetched the paper and verified the heterodimer equations and Table 1 constants. The first fetch had restated the equations; the check confirmed them.
2. Wrote `rewire/disease.py`: four species (healthy and toxic amyloid, healthy and toxic tau) spreading on the graph Laplacian, damage variables q_beta and q_tau, the a/b update rules, and edge loss.
3. Damage enters the brain only as the paper's own a and b. No extra mapping.
4. `scripts/check_disease.py` runs the checks and draws the progression figure.

**Numbers.**
- Constants verified against the paper: k0 = k3 = 2, k1 = k4 = 2, k1T = 1.5, k4T = 2.66, k2 = k5 = 2, k6 = 12; k_beta = k_tau = 1; c_beta 0.8, c_tau 1.8, c_beta2 0.4; a in [0.05, 1.95]; b_min 0.05.
- Tau cannot grow without toxic amyloid above about 0.055 (k5 * v0 < k4T: 2 - 2.66 + 12 * u_toxic needs u_toxic above 0.055).
- Amyloid damage 0.24 at year 15 and 0.79 at year 21. Tau damage 0.13 at year 21 and 0.71 at year 24.
- Activity rises to 2.1 to 2.6x healthy at year 21 and falls to 0.25x by year 30. Frontal regions quiet first.
- Alpha peak 10.08 Hz (healthy) to 9.63 (year 21) to 8.59 (year 24) to about 5.4 (weak, late).
- Alpha/theta ratio 9.5 to 0.85, a shift toward theta like the classic AD EEG pattern.
- gamma (edge loss rate) of 0, 0.02 and 0.2 gave identical slowing.

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Use the paper's Table 1 values unchanged | Retune to get Braak-like order | The model is the published one. We report what it does. |
| rho = 0.1 | Paper's 1e-3 cm/yr | Our weights are in different units (neurolib connectivity, max 1), so the paper's value does not transfer. Tuned so spread finishes in 30 years. Our value. |
| Edge loss multiplicative: dw/dt = -gamma (q_i + q_j) w | Paper's additive form | The paper's additive form is in its own weight units and can go negative. Ours is scale-free. Our choice. |
| Keep the result that tau ignites at amyloid seeds | Force tau to start at the fusiform seed | With the published parameters, tau at its seed decays until amyloid arrives. So tau ignites first in orbitofrontal and cingulate regions, not in a Braak-like order. We state this in the demo. |

**Open issues.**
- gamma does not change slowing here. The paper says small gamma is needed for slowing. In our model slowing comes from falling a, so the gamma story from the paper is not reproduced.
- Tau spread is not Braak-like. Consistent with the published parameters, but not a match to pathology staging.
- Peak frequency at late stages (about 5.4 Hz) is from a weak, noisy spectrum.

---

## 3. Unit 3: readouts and noise floor (commit e0856a9, 14:13)

**Goal.** Readouts (peak frequency, alpha power, alpha-envelope FC), and a distance-to-healthy score D whose noise level we know.

**What we did.**
1. Implemented alpha-envelope FC: 8 to 12 Hz Butterworth filter, Hilbert envelope, correlation.
2. Implemented the alpha centre of gravity frequency (Klimesch style) next to the parabolic peak.
3. Ran healthy against healthy with new noise seeds (`scripts/noise_floor.py`) to measure noise in each raw term of D.
4. Floored each normalizer at its measured noise, and rescaled D so an untreated patient scores exactly 1.

**Numbers.**
- Healthy against healthy FC: 1 - r = 0.96. The FC pattern is pure noise in a 10 s run, and it is above every disease stage.
- Per-run peak SD 0.25 to 0.95 Hz. Alpha centre of gravity SD 0.03 Hz.
- Centre of gravity values: healthy 10.45 Hz, year 21 9.33 Hz, year 24 8.73 Hz.
- D_TERM_FLOOR (0.0421, 0.1345, 0.9586) for centre-of-gravity Hz, log power, 1 - FC corr.
- Untreated D over new seeds: 0.99 +- 0.017. NOISE_FLOOR_D = 0.017.
- A healthy brain scored against a patient gives D of 0.08 to 0.10.

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| D uses centre of gravity, not the peak | Peak frequency | Peak SD is 0.25 to 0.95 Hz per run, more than the disease effect. Centre of gravity SD is 0.03 Hz. The peak is kept for display. |
| FC weight in D = 0 (weights 0.5, 0.5, 0) | Keep 1/3 each | FC only added noise. FC is still computed and plotted. |
| Floor normalizers at measured noise | Floor at 1e-9 | Dividing by a tiny early-stage shift turns noise into a huge D term. |
| D scaled so untreated = 1 exactly | Raw D | Matches the CLAUDE.md contract (untreated J about 1). |
| Optional `Readouts.cog_freq` field in `types.py` | Change a signature | Adds a field with a default. No contract signature changes. |

**Open issues.**
- Mean FC is low (about 0.05 to 0.12), so FC cannot be a target in this model. We say so rather than hide it.
- Effects under about 2x NOISE_FLOOR_D (0.034) are noise.

---

## 4. Stimulation calibration and cohort years (commit 6815159, 14:29)

**Goal.** Make stimulation change a target region by a believable amount, with an excite and a calm direction, and pick cohort stages that show memory damage.

**What we did.**
1. Measured a steady push on x in one Hopf node. +0.01 and -0.01 both reduce amplitude to x0.6, because a Hopf oscillator is symmetric under x to -x. The old A_MAX of 1.0 would wipe a region out.
2. Moved steady targets to an excitability shift of lambda (an analogue of the firing-threshold change in Luppi et al.'s tDCS model: threshold 7 to 5 or 9). Anodal raises, cathodal lowers.
3. Kept 10 Hz and 40 Hz as sine input added to dx/dt.
4. Calibrated gains (`scripts/check_stim.py`).
5. Checked spillover to other regions.
6. Looked at stage choice: year 12 had zero memory damage, so the recall term was divided by about 0.

**Numbers.**
- STIM_LAM_GAIN 0.025: at A = 1, excite gives x1.55 amplitude, calm gives x0.59.
- STIM_OSC_GAIN 0.04: 40 Hz at A = 1 gives x1.53 amplitude and x15000 power at 40 Hz. 10 Hz gives x2.8 (resonance with the alpha rhythm).
- Neighbours change by 9% or less. Weakly linked regions change by 0%.
- Cohort stages moved from 12 and 18 to 18 and 24. Smoke test and contract tests now use the last stage.
- At year 24 with single-region focal stimulation, the best single-region plan moved D by 0.4%. That is below the 1.7% noise floor. Nothing beat no treatment.

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Steady targets act on lambda | Steady push on x (original) | Sign-symmetric, so "excite" and "calm" meant nothing. |
| Separate oscillating route for 10/40 Hz | Everything through lambda | Frequency-specific effects need a time-varying input. |
| Amplitude range 0 to 1 model units | Larger range | At 1 the target changes about 50%. Larger values wipe a region out. |
| Cohort stages 18 and 24 | 12 and 18 | Year 12 has no memory damage, so the recall term breaks. Year 18 has amyloid and hyperactivity. Year 24 has tau, quieting and slowed alpha. |

**Open issues.**
- With focal stimulation, no plan beats the noise floor. Section 5 addresses this.
- The Luppi mapping is an analogy, not a calibration to real tDCS.

---

## 5. Field spread (5e)

**Goal.** A scalp electrode or coil reaches a patch of cortex, not one atlas region. Model that, and see whether any plan clearly beats no treatment.

**What we did.**
1. Added `spread_matrix()` in `rewire/stim.py`: each target also drives nearby regions with weight exp(-d^2 / 2 sigma^2), d = distance between region centres in mm. Sigma 20 mm (`STIM_SPREAD_MM`), weights under 0.05 dropped (`STIM_SPREAD_MIN`). About 6 regions above weight 0.1 per target, roughly one tDCS pad. Replaces the old `SPILLOVER_FRACTION` guess.
2. `scripts/check_spread.py` scans 48 scalp-reachable regions x 4 plans (steady +, steady -, 10 Hz, 40 Hz) at A = 1 (192 plans) and writes `results/spread_scan_y24_s20.csv` and `results/spread_scan_y18_s20.csv`.
3. Re-checked the top plans on fresh noise seeds 1 to 3.
4. Re-ran the calibration (`scripts/check_stim.py`) with spread on.

**Numbers.** Noise floor 0.017, so 2x floor means D below 0.966.
- Year 24: best is 10 Hz at Frontal_Inf_Orb_2_L, D 0.890 (11.0% restored). 25 plans are below 0.966. Best steady excite 0.981 (Frontal_Sup_Medial_L). Best 40 Hz 0.997. Calm never helps (best 1.000).
- Year 18: best is steady excite at Occipital_Sup_R, D 0.926 (7.4%). 11 plans below 0.966. Best calm 0.972 (Frontal_Inf_Orb_2_L). Best 40 Hz 0.991. 10 Hz hurts (best 1.019, median 1.052).
- Fresh seeds, year 24: 10 Hz Frontal_Inf_Orb_2_L 0.882 +- 0.003; 10 Hz Frontal_Mid_2_L (DLPFC) 0.926 +- 0.002; steady excite Frontal_Sup_Medial_L 0.970 +- 0.003; 10 Hz Precuneus_L 0.965; calm Precuneus_L 0.996.
- Fresh seeds, year 18: steady excite Frontal_Sup_Medial_L 0.963 +- 0.018; 10 Hz plans 1.02 to 1.06 (worse than nothing).
- Calibration with spread on, A = 1: target amplitude unchanged (steady excite x1.57, calm x0.58, 40 Hz x1.52, 10 Hz x2.78). Top-3 neighbours now x1.21 (excite), x0.83 (calm), x1.86 (10 Hz). Weakly linked regions x1.00.

**Interpretation.** The best plan depends on stage. Late (year 24), 10 Hz entrainment pulls the slowed rhythm back. Early (year 18, hyperactive), 10 Hz hurts and a steady excitatory plan is best. This supports choosing plans per patient and stage.

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Gaussian spread, sigma 20 mm | Focal only; flat spillover fraction | Closer to what a pad does. Focal gave no effect above noise (section 4). Sigma is our guess. |
| Do not raise coupling or gains | Raise K_gl until effects grow | Rule: raise coupling only if spread is not enough. Spread was enough. |
| Keep gains after spread | Retune gains | Target amplitude did not change. |
| Dose and energy count the target amplitude, not the sum of spread weights | Count A x row sum (row sums average 2.84, max 4.71) | Spread models the same current reaching a patch of cortex, as an electrode field does, not extra current. Open question. |
| Drop weights under 0.05 | Keep all | Keeps effects local. |

**Open issues.**
- Sigma 20 mm is our guess. Run a sensitivity check.
- Effects are for the template patient. Cohort re-check pending.
- The dose-accounting choice affects the energy term in J.
- Device-mode checks (tdcs_tms vs dbs) still to do.

---

## 6. Code review and fixes

**Goal.** Find bugs before the cohort run. An Opus agent reviewed the code read-only. Fixes were made by the orchestrator and a Sonnet agent.

**Fixes.**

| # | Problem found | Fix |
| --- | --- | --- |
| 1 | The D rescale inflated D for patients within noise of healthy (year 6: noise-level D = 16.8) | Divide by the sum of weights. Untreated D = 1 at all cohort stages, and below 1 if the patient is within noise. Percent restored uses the context's own untreated D (`ctx.D_untreated`), not a hardcoded 1. |
| 2 | `evaluate()` with a fresh noise seed compared against an untreated run at a different seed | New `pipeline.untreated_at(ctx, seed)` simulates untreated at the same seed (paired comparison). |
| 3 | `disease.integrate` dropped snapshots when dt was shrunk for stability | Integer step count per snapshot. `tests/test_disease.py` added. Default results unchanged (max diff 0.0). |
| 4 | `enforce_dose_cap` changed the caller's plan | Returns a capped copy. `evaluate` caps once and returns the capped plan. |
| 5 | Spread changed neighbours | Recalibrated (section 5). |
| 6 | `brain.simulate` zero-padded an (N,1) constant input so it acted only at step 0 | Pad only time-varying inputs. Test `test_constant_input_shapes_agree` added. |
| 7 | Duty window started inside the dropped 2 s transient | Starts after the transient. |
| 8 | Parabolic peak refinement used an out-of-band neighbour at band edges | Fixed. |
| 9 | Healthy-reference cache keyed on `id(Cmat)` (never hit, could collide) | Keyed on (patient seed, connectome noise, noise seed). |

**Tests added.** `tests/test_stim.py` (4 tests: spread matrix, lam shift, input, real-model sign asymmetry), `tests/test_disease.py`, `tests/test_brain.py::test_constant_input_shapes_agree`.

**Known risks left open.**
- The centre of gravity over 4 to 14 Hz partly counts power changes too. Kept, because that is how theta slowing shows up.
- The optimizer scores all plans on one seed. Paired and fair, but it can fit that seed. A fresh-seed recheck is needed (now possible).
- Noise floors were measured on the template patient only.
- `spread_matrix` is cached per process.

## 7. Unit 4: memory layer (Hopfield + Glauber)

**Goal.** One recall number in [0, 1] that falls with damage in the memory regions and that stimulation can partly restore (brief 4a-4h).

**What we did.** `rewire/memory.py`: 200 neurons, 20 random patterns (load 0.1), Hebbian weights with zero diagonal. Damage d = mean tau damage over MEMORY_REGIONS deletes a fraction 0.8 d of synapses with a fixed symmetric mask per patient (nested: more damage removes a superset). Survivors are scaled by compensation c, capped at 1/(1 - 0.8 d). Recall: cues with 20% of bits flipped, 20 asynchronous Glauber sweeps at temperature T, mean overlap over 20 patterns and 3 noise seeds. All 60 runs go as one batch, neuron by neuron: 0.05 s per call. Same synapse seed gives the same mask and noise, so treated vs untreated recall is paired. `scripts/check_memory.py` makes the two curves; `tests/test_memory.py` checks them.

**Numbers.**

| T | recall at d = 0, 0.2, 0.4, 0.6, 0.8, 1 |
| --- | --- |
| 0.2 (chosen) | 0.95, 0.91, 0.75, 0.41, 0.27, 0.11 |
| 0.3 (brief's starting guess) | 0.82, 0.68, 0.43, 0.28, 0.14, 0.05 |
| 0.4 | 0.59, 0.34, 0.29, 0.20, 0.10, 0.04 |

Compensation at its cap (3 seeds): d = 0.3: 0.82 to 0.90; d = 0.5: 0.57 to 0.77; d = 0.7: 0.32 to 0.60. Healthy 0.95. Partial, as intended.

Memory damage in the cohort (first 8 patients): d = 0 at years 6, 12 and 18 in every patient; 0.61 to 0.77 at year 24. Tau reaches the memory regions late in our disease model, so the recall term only matters at year 24.

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| T = 0.2 | Brief's guess 0.3 | 0.3 gives healthy recall 0.82; the brief asks for about 0.95 |
| Symmetric, nested deletion mask | Independent mask per damage level | Symmetric keeps an energy function; nested makes recall vs d smooth and monotone for one patient |
| Compensation from reach: s = sum of amplitude x mean over memory regions of (field spread + connectome link); only exciting targets count | Brief: a direct hit counts as 1 | The brief's memory region (hippocampus) is deep, so no scalp target hits it directly. Our proxies include Temporal_Inf, which is scalp-reachable: counting a direct hit as 1 would make "excite Temporal_Inf" the answer for every year-24 patient. Measured reach: Temporal_Inf 0.45, Temporal_Mid 0.33, median region 0.012 |
| Tau damage only | Rowan's variant: also weaken synapses by amyloid | Kept to the brief's main rule; amyloid weakening would give memory loss before year 24. Open question |

**Open issues.** Memory loss appears only at year 24. HOP_KAPPA = 1 is a guess, and with it the best temporal target adds up to about c = 1.45.

## 8. Units 6-7: optimizer recheck, cohort runner

**Goal.** Make the optimizer's answer trustworthy (6d) and make the overnight cohort run fit the night (7c-7d).

**What we did.**
- `optimize.best_plan`: after the Optuna search (all trials on the patient's search seed), the top 3 distinct plans plus "no treatment" are re-scored on 3 fresh seeds (`seed + 500 + k`), each paired with an untreated run on the same seed, and the best average J wins. So the optimizer can answer "don't stimulate" when nothing beats doing nothing.
- Experiments judge on yet other seeds (`seed + 1000 + k`), so the recheck's selection doesn't flatter E3.
- `pipeline.objective_J`: the global plan's dose now counts in the energy term (N regions x amplitude squared). Before, the global 40 Hz baseline had zero energy.
- `scripts/run_cohort.py`: one patient-stage per core (multiprocessing Pool), patient by patient so a cut-short run leaves complete patients, resumable, writes `results/cohort.parquet`, ETA per line. 7c sanity filter: a patient-stage is dropped (JSON with a reason) if the simulation is not finite or untreated D < 0.5.
- 6f cache: skipped. Every experiment and the runner save results to disk and resume, so reruns already cost nothing.

**Numbers.**
- Simulation cost with 7 workers at once: about 2.5 s per run (single run alone: 1.3 s). Measured from E3's scan files: 290 runs in 12.3 min per worker.
- Full job (3-strength scan 288 + 60 trials + recheck 15 + baselines 4) = about 370 runs = 15 min. 400 jobs would take about 15 h on 7 cores. Too long for 10:30 PM to 6 AM.
- On 7 E3 scans, the region with the best J was at strength 0.25 for 90% of regions (stimulation mostly costs more in the energy and target-count terms than it gains in D). Ranking regions by the 0.25 scan alone matches the 3-strength top 15 in 12 to 15 of 15 regions (Spearman 0.81 to 1.0). The 1.0 scan alone matches only 6 to 13.
- Smoke test with the recheck: the optimized plan's J is 0.994 on fresh seeds (was 1.001 to 1.013 on the search seed before).

**Decisions and why.**

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Cohort scan at strength 0.25 only (`COHORT_SCAN_FRACTIONS`) | 3 strengths; fewer patients (100) | Same top-15 ranking, 177 runs per job, 200 x 2 fits in about 7 h. Optuna still searches strength freely. E3 keeps the full 3-strength scan |
| "No treatment" is a recheck candidate | Always return a stimulation plan | An optimizer that never says "don't" invents benefit |
| Recheck seeds differ from judge seeds | Same fresh seeds | Selecting and judging on the same seeds is the winner's curse again |

**Bug found by E3 (fixed).** At year 18, memory damage is about 0.003, so healthy minus untreated recall is about 0.000. J divided the recall gain by that (floored only at 1e-6), so a 0.01 wobble in recall scored J = -165 for patient 46. Measured recall wobble near d = 0 when c changes: SD 0.006, max 0.016 (10 patients). Fix: `RECALL_DEFICIT_FLOOR = 0.05` (3x the max wobble); below it the recall term is 0 (no deficit, nothing to restore). `tests/test_objective.py` checks both cases. Year 24 (deficit about 0.5) is unchanged; E3's year-18 jobs were rerun.

**Cohort runner also judges.** Each patient-stage now scores the final plan and the 4 baselines on the judge seeds (`seed + 1000 + k`, 15 extra runs, about 8%), in E3's row format. `python experiments\e3_vs_baselines.py --from-cohort` gives E3 on the 30 test patients from the overnight batch. With 5 patients a paired Wilcoxon can't go below p = 0.0625, so n = 30 is needed for the headline.

**Open issues.** Stimulation mostly hurts J at the scanned strengths: the energy (lambda_E 0.1) and target-count (lambda_S 0.05) penalties are of the same size as the best D gains (about 0.1 at year 24). The lambdas are guesses. E7 should test them.

## 9. E2 and E3 on 5 test patients (first headline result)

**Goal.** The 9:30 PM minimum viable result: does a personalized plan beat one-size-fits-all (E3), and where does one target help (E2)?

**What we did.** First 5 test-split patients (ids 14, 32, 46, 56, 58), years 18 and 24. Full 3-strength scan, 150 Optuna trials, fresh-seed recheck. Then the final plan and the 4 baselines were scored on 3 judge seeds (`seed + 1000 + k`) the optimizer never saw, each paired with an untreated run on the same seed. Paired Wilcoxon on J, Bonferroni x4. About 19-22 min per patient-stage with 5-7 jobs in parallel.

**Numbers (judge seeds).**

| Year | Method | Median % restored (IQR) | Median J | Personalized has lower J in |
| --- | --- | --- | --- | --- |
| 24 | personalized | 7.7 (2.7 to 8.7) | 0.83 | |
| 24 | no treatment | 0.0 | 1.00 | 5 of 5 |
| 24 | 40 Hz whole brain | 0.0 | 1.00 | 5 of 5 |
| 24 | precuneus | 1.1 | 1.09 | 5 of 5 |
| 24 | DLPFC | 1.0 | 1.11 | 5 of 5 |
| 18 | personalized = no treatment | 0.0 | 1.00 | |

- Year-24 plans: 4 of 5 excite Temporal_Inf (one or both sides) at 10 Hz, mostly through the memory route (recall 0.34 to up to 0.5). Patient 56 instead calms Calcarine_L + Precuneus_R at 10 Hz.
- Year 18: the optimizer returns "no stimulation" for all 5. E2 shows why: every single target at every strength scores J above 1 (the best is +0.018). D gains of 1-3% don't pay for lambda_S x 0.5 = 0.025 plus the energy term. There is no memory deficit to restore at year 18.
- Bonferroni p = 0.25 for every comparison: with n = 5 a two-sided Wilcoxon can't go below 0.0625. The 30 test patients come from the overnight batch (`--from-cohort`).
- 40 Hz whole brain does nothing: the brief's "same total dose" spreads strength 1 over 80 regions (0.0125 each).

**Decisions.** Report year 18 as it is: in this model, at these cost weights, stimulation only pays off once memory damage starts. Whether to lower lambda_E / lambda_S is a choice for E7 (sensitivity) and for Prakhar, not something to tune until the headline looks good.

## 10. E4 on 5 test patients (personalization count)

**What we did.** Average brain = the template patient (all disease rates x1, all 12 amyloid seeds, both tau seeds, template connectome), optimized with the same search as E3 (3-strength scan, 150 trials, recheck). Each patient's main target (strongest) is compared with it. `experiments/e4_personalization.py`, `results/e4_personalization.csv`, templates in `results/e4_template_y18.json` and `_y24.json`.

**Numbers.** Year 18: template and all 5 patients get "no stimulation". Year 24: template = excite Temporal_Inf_L at 10 Hz (0.78). 4 of 5 patients get a different main target; 3 of these are Temporal_Inf_R (same area, other side). Ignoring side: 1 of 5 differs (patient 56 calms Calcarine_L + Precuneus_R). Move (excite vs calm) differs in 1 of 5.

**Decision.** Report both counts. A left/right swap is real personalization (it follows which side tau hit harder) but weaker than a different strategy; counting only exact region would overstate it.

## 11. Lowered the cost weights (lambda_E 0.1 -> 0.04, lambda_S 0.05 -> 0.02)

**Why.** With the brief's guessed weights, every year-18 plan scored worse than no treatment (section 9), so the optimizer always said "no stimulation" at year 18. Prakhar asked to lower them and report it.

**How the new values were picked.** From the 10 saved E3 scans (D and recall per single-target plan), J was recomputed for four weight sets:

| lambda_E, lambda_S | Year 18 best J (5 patients) | Year 18 D gain of best plan | Year 24 best J |
| --- | --- | --- | --- |
| 0.10, 0.05 (old) | 1.007 to 1.018 (nothing beats no treatment) | 0.013 to 0.043 | 0.78 to 1.00 |
| **0.04, 0.02 (new)** | **0.948 to 0.982** | **0.068 to 0.102** | 0.71 to 0.92 |
| 0.02, 0.01 | 0.923 to 0.958 | 0.068 to 0.102 | 0.68 to 0.90 |
| 0.01, 0.005 | 0.910 to 0.945 | 0.068 to 0.102 | 0.67 to 0.88 |

Year-18 full-strength single targets improve D by 0.07 to 0.10, which is 2 to 3x the noise floor of D (0.017 x 2 = 0.034): real effects the old weights blocked. Rule for the new values: one full-strength target costs 0.04 + 0.02 x 1/2 = 0.05, about 3x NOISE_FLOOR_D, so a plan still has to beat noise clearly to be worth its dose. Lower weights (0.02/0.01) would let plans through whose gain is close to noise.

**What changed.** `config.LAMBDA_E = 0.04`, `config.LAMBDA_S = 0.02`. The overnight batch was restarted at 8:01 PM with the new weights (the 21 finished patient-stages from the old weights were discarded; backup kept outside the repo). E4 templates re-optimized (old ones kept as `results/e4_template_y*_oldweights.json`). The 5-patient E3 results in `results/e3/` and sections 9-10 used the OLD weights; the n = 30 E3/E4 from the batch use the new ones. Agent B's E7 tests weights around the new values.

---

## 12. E1: disease course (Agent B, commit 668dbab, ~8 PM)

**Goal.** Brief E1: does our disease model behave like Alexandersen et al. 2023? One patient, years 0 → 30, readouts every 3 years.

**What we did.** `experiments/e1_disease.py`: the template patient (`PatientParams(0, 0)`, no variation) with 3 noise seeds, plus 8 held-out cohort patients (1 seed each) as a spread check. Each simulates its own healthy brain for the activity reference, then the untreated brain at all 11 snapshots. 121 simulations, 2 workers, about 8 min. Output `results/e1_disease.csv`, `results/figures/e1_disease.png`.

**Numbers (template, mean of 3 seeds).**

| Year | 0 | 21 | 24 | 30 |
| --- | --- | --- | --- | --- |
| Alpha centre of gravity (Hz) | 10.45 | 9.33 | 8.74 | 8.63 |
| Mean activity / healthy | 1.00 | 2.28 | 1.14 | 0.27 |
| Mean amyloid damage | 0.00 | 0.79 | 0.92 | 0.99 |
| Mean tau damage | 0.00 | 0.13 | 0.71 | 0.98 |
| Connection weight left | 1.00 | 0.98 | 0.59 | 0.07 |
| Recall | 0.95 | 0.94 | 0.32 | 0.13 |

- The alpha centre is very stable across seeds (largest SD 0.04 Hz). The spectral *peak* isn't: from year 27 it drops to theta (about 5 Hz, SD 0.8 Hz between seeds) because the alpha peak fades. This is why D uses the centre of gravity.
- The 8 held-out patients follow the same course: activity peaks at x2.0-2.5, always at year 21; alpha centre 8.5-8.8 Hz at year 30; tau passes 0.2 at year 24 in all of them; recall 0.83-0.98 at year 21 and 0.28-0.38 at year 24.

**Decisions and why.**

| Decision | Alternatives | Why |
| --- | --- | --- |
| Plot the alpha centre of gravity and the peak together | Peak only (brief) | The peak jumps to theta late and is noisy; showing both makes that visible instead of hiding it |
| Healthy reference per patient and seed | `results/healthy.npz` (template only) | Cohort patients have their own wiring noise; their activity ratio needs their own healthy brain |
| 3 seeds for the template, 1 for cohort patients | More seeds | The disease course is deterministic; seeds only move the brain readouts, and the alpha centre SD is 0.04 Hz |

**Matches the paper:** amyloid first, then tau; hyperactivity then hypoactivity; alpha slowing with a shift toward theta. **Differs:** see Open issues 1-2 (tau ignites near amyloid seeds, not Braak-like; gamma has no effect on slowing).

## 13. Overnight batch pace, E5/E6 method, 3D explorer (Agent A, 8:00-8:36 PM)

**Batch pace.** Measured 18 patient-stages in the first 40 min (0.45/min) with 6 workers while subagents and Agent B's tests share the CPU. At that pace 400 stages need about 15 h, past the deadline. Decision (8:35 PM): run the 30 test patients first (E3, E4, E8 need all of them; about 2.3 h), then the 30 val, then train. Whatever train patients finish by about 5:30 AM train the final policy (expected about 50-60). The runner skips finished files, so the reorder lost only the jobs in flight. Two earlier restarts: lowered weights (8:01 PM) and a crash at 8:09 PM because a `git stash` deleted the then-empty `results/patients/` folder (the runner now recreates it before every write).

**E5 (hubs).** Per scalp-reachable region: hub score = connection strength in the healthy connectome. Compared (Spearman, per stage) with (a) how often the optimizer picks the region as a patient's main target and (b) the mean over patients of the best single-target D improvement in that region's scan rows (1 - D, best sign at the scanned strength). Luppi et al. report r = 0.434 between degree and benefit. First 3 patients: r = 0.26 (year 18) and 0.14 (year 24) for benefit; picks too few to mean anything. Final numbers after the test patients finish.

**E6 (stage shift).** From each patient-stage's best plan: move (excite / calm / mixed / none), main target, rhythm; and the year 18 -> 24 transition table. First 3 patients: every plan excites; year 18 plans use steady stimulation on scattered targets (Cuneus_L, Frontal_Inf_Tri_R, Supp_Motor_Area_R), year 24 plans use 10 Hz on Temporal_Inf. If it holds at n = 30, the stage shift is in the rhythm and the target, not in excite vs calm (de Haan's "calm hubs early" is not what this model finds).

**E4 templates (lowered weights).** Year 18: excite Occipital_Sup_R, steady. Year 24: excite Temporal_Inf_L, 10 Hz. The n = 30 comparison comes from the test patients.

**3D explorer (`rewire/brain3d.py`).** Pathway state = damaged weight / healthy weight from the disease model (working >= 0.8, lost < 0.4, our guesses); node damage = 0.5 amyloid + 0.5 tau; activity from a simulation only when asked. The cortex is the fsaverage5 pial surface (nilearn, cached in `data/brain_mesh.npz`), scaled per axis to the region table (which is not in MNI mm). Fibres, the surface and neuron dots are drawing detail; the model has 80 regions. Template patient: all pathways working to year 18, mostly weakened by 24, all lost by 27: the decline is abrupt because tau arrives around year 21 and damages every pathway together.

## 14. Covering for Agent A; interim cohort results; demo features (Agent B, 9:50-11:10 PM)

**Context.** Agent A ran out of usage around 9:50 PM. Its batch keeps running on the Windows laptop, but its results
only reach GitHub when committed there. To get the held-out numbers and policy training data onto GitHub, Agent B
added `scripts/run_cohort_mac.py` (reuses `run_cohort.run_one`, so files, settings and seeds match) and runs test → train
→ val by descending id on the Mac. Agent A's laptop goes test → val → train ascending.

**Interim results (Agent A's scripts, run unchanged; new weights 0.04 / 0.02).**

| Experiment | n | Result |
| --- | --- | --- |
| E3 `--from-cohort` | 7 test patients | Year 18: personalized 7.6% median restored vs 1.6% best fixed; lower J than every baseline in 7/7. Year 24: rhythm about even (1.4 vs 1.3%), J 0.79 vs ≥ 1.0: the plans win through recall. Best possible Bonferroni p at n = 7 is 0.0625 |
| E4 `--from-cohort` | 7 | Year 18: 7/7 differ from the average brain's main target and area. Year 24: 5/7 differ by region, 2/7 by area ignoring side |
| E5 | 15 patients | Hub strength vs single-target benefit: Spearman 0.02 (yr 18), 0.26 (yr 24); vs times picked −0.32 / 0.27 |
| E6 | 15 | Year 18: 93% excite (steady, varied frontal/motor targets), 7% none. Year 24: 100% excite, inferior temporal in 12/15, 10 Hz in 11/15 |
| E9 | 14 patient-stages | Nearest scalp montage reaches a median 69% (yr 18) / 66% (yr 24) of the planned strength and keeps 82% / 84% of the optimizer's benefit; all plans scalp-reachable |

**New demo pieces and how they were checked.**
- `rewire/tracts.py`: 7 named tracts as connectome edges between cortical end regions; integrity = damaged / healthy
  weight. Patient 46: all tracts 1.0 to year 18, 0.54-0.64 at year 24, 0.09-0.11 at year 30. They fail almost together
  (uncinate slightly first), because tau ignites near-globally in our spread model (open issue 1). Fornix not
  representable. Tests: integrity 1 for W = C, 0 for W = 0, 0.5 for W = C/2.
- `rewire/memory_view.py`: replays `memory.recall_score`'s random stream for the whole batch and keeps one memory, so
  the picture is one of the recalls the score averages; tested equal to `recall_score` to 1e-12. The memory shown is the
  one closest to the average at the patient's year-24 damage (memory #0 for patient 46 was a lucky 77% vs 37% mean).
  Patient 46, year 24: 70 of 200 neurons wrong untreated, 17 with the plan (compensation ×1.41).
- `rewire/device_view.py`: field per region from `electrodes.field_values`, painted on the cortex mesh via each
  vertex's nearest region; pins from `electrodes.pin_traces`. No simulation (~0.4 s).
- App: tabs render only when open (first load 12.9 s → 1.7 s). Plotly's WebGL camera starts ~5x too far out on first
  draw inside Streamlit (measured: figure eye −1.15, 0.55, 0.4 vs gl eye ≈ −5.2, 2.5, 1.8); a 1-px width relayout
  re-syncs it, applied by a small injected script only when the two disagree.

**Decisions.**

| Decision | Alternative | Why |
| --- | --- | --- |
| Mac runner repeats test/val patients Agent A's laptop has done | Wait for Prakhar to push the laptop's files | He couldn't tonight; the headline needs all 30 test patients on GitHub |
| Show a "typical" memory | Always memory #0 | #0 is unrepresentative at high damage |
| Tracts as end-region edges, fornix omitted | Draw a fornix anyway | Cortex-only model; drawing it would be invented |

## 15. Final results on the 30 test patients (Agent A, 11:40 PM)

All 30 test patients and 30 val patients finished by 11:40 PM (the batch now runs train patients, ETA about 5 AM). Test patients were never used to train the policy. Each plan is scored on 3 fresh judge seeds (`seed + 1000 + k`) paired with untreated runs on the same seeds; numbers are medians over patients. Weights lambda_E 0.04, lambda_S 0.02, lambda_R 1.

**E3, personalized vs one-size-fits-all (n = 30 per stage).**

| Year | Personalized % restored (IQR) | Best fixed plan | Personalized J | Lower J than every baseline |
| --- | --- | --- | --- | --- |
| 18 | 5.9% (4.0-7.7) | precuneus 1.7%; DLPFC -1.4%; 40 Hz all 0.0% | 0.980 | 26-30 of 30 per baseline, Wilcoxon p < 0.001 each (Bonferroni x4) |
| 24 | 2.7% (0.7-5.9) | DLPFC 1.2%; precuneus 1.1%; 40 Hz all 0.0% | 0.839 | 30 of 30 vs every baseline, p < 0.001 each |

Year 24's J gain is mostly memory: median recall untreated 0.30, personalized 0.42, healthy 0.93 (about 19% of the deficit recovered). At year 18 memory is still intact (memory damage 0, recall 0.92) and the gain is in the rhythms. Year 18's 26 of 30 vs no treatment: in the other 4 the best plan was no stimulation. Figure: `results/figures/e3_vs_baselines_cohort.png`.

**E4, does the best target differ from the average brain's?** Year 18: 30 of 30 patients get a different main region than the template (Occipital_Sup_R), 30 a different area ignoring side, 3 a different move. Year 24: 19 of 30 differ by region, but only 5 of 30 by area ignoring side (most are Temporal_Inf_L vs _R), 1 by move. Honest reading: early on, personalization picks genuinely different targets; late, the target is nearly universal (inferior temporal, the memory route) and personalization mostly picks the side and the rhythm.

**E5, hubs (78 patients with results at that time).** Spearman between hub score and single-target benefit: year 18 r = -0.01, year 24 r = 0.28 (vs times picked: -0.07 and 0.27). Luppi et al. found 0.43. Hubs don't predict the best target early; they weakly do late.

**E6, stage shift (78 patients).** Year 18 plans: 83% excite, 10% no stimulation, 4% calm, 3% mixed; almost all steady (68 of 78); targets spread over motor/frontal areas (SMA_R, Frontal_Inf_Orb_2_R, Rolandic_Oper_R, Paracentral). Year 24: 83% excite, 17% mixed (excite one, calm another), 0% none; mostly 10 Hz (56 of 78), some 40 Hz (7); targets inferior temporal L/R (62 of 78). So the shift is in where and which rhythm (steady and spread out early, 10 Hz on the temporal memory route late), not "calm early, excite late".

**E2, single-target scan (78 patients).** Year 18 top-5 regions are spread out (SMA_R in 17 of 78 patients' top 5, the most common). Year 24 converges: Temporal_Inf_L in 66 of 78, Temporal_Inf_R 64, Temporal_Mid_R 56, Temporal_Mid_L 52.

## 16. E9: could a real device do it? (Agent A, 11:59 PM)

For each test patient-stage with a stimulation plan (27 of 30 at year 18, 30 of 30 at year 24), `electrodes.plan_to_montage` finds the best scalp montage at <= 2 mA (every electrode pair and every 4x1 ring of the 10-10 system, 0.5-2 mA). A montage runs one rhythm, so the part of a plan with another rhythm counts as not delivered. If scalp reaches < 0.3 of the plan, a DBS lead is tried. The device plan is scored on the optimizer's own judge seeds.

| Year | Scalp-reachable | Median strength reached | Optimizer % restored | Device % restored | Device share of the optimizer's benefit (where the optimizer beats 2x noise) | Recall, optimizer → device |
| --- | --- | --- | --- | --- | --- | --- |
| 18 | 89% (3 need DBS) | 0.69 | 6.3 | 4.7 | 77% (n = 25) | 0.92 → 0.92 |
| 24 | 100% | 0.55 | 2.7 | 2.0 | 98% (n = 14) | 0.42 → 0.38 |

The most common year-24 montages put the anode and cathode on the two temporal sides (FT10/T9, AF5/T10), matching the inferior-temporal targets. Limits: point-source head model, not finite-element (SimNIBS); a deliberately rough excite/calm sign for medial regions; the field is smoothed twice (device model, then stim.py's spread). Figure: `results/figures/e9_device.png`.

## 17. E7: sensitivity to the guessed constants, and ablations (Agent B, 12:55-2:55 AM)

**Question.** Several constants are our guesses (section "Open issues", item 5). Does "personalized beats one-size-fits-all"
survive if they are wrong, and does the chosen target move?

**Method.** `experiments/e7_ablations.py`. 10 held-out test patients, years 18 and 24. Base config frozen in
`results/e7/base_config.json` (lambda_E 0.04, lambda_S 0.02, lambda_R 1, STIM_LAM_GAIN 0.025, STIM_OSC_GAIN 0.04,
STIM_SPREAD_MM 20, HOP_KAPPA 1, GAMMA_EDGE 0.2). One constant at a time is halved or doubled (spread: 0, 10, 40 mm),
then the full optimizer is re-run and every plan, including the 4 fixed baselines, is re-scored on the 3 judge seeds.
Conditions that only change a penalty weight reuse the base region scan (the scan doesn't depend on it).
Memory-weight-only conditions skip year 18, where memory damage is 0 (item 7). "Same area" ignores left/right.

**Result (all 26 conditions, 10 patients each; finished 3:05 AM).** "Win" = lower J than
all 4 fixed plans on the judge seeds; "same area" = same target regions as the reference, left/right ignored.

| Condition | Year 18 wins | Year 24 wins | Same area (y18 / y24) | Median J y24 |
| --- | --- | --- | --- | --- |
| reference | 8/10 | 10/10 | — | 0.84 |
| dose penalty x0.5 / x2 | 9/10 / 5/10 (4 "no stimulation") | 10/10 / 10/10 | 6, 4 / 8, 5 | 0.82 / 0.86 |
| target-count penalty x0.5 / x2 | 9/10 / 8/10 (2 "no stimulation") | 10/10 / 10/10 | 6, 8 / 6, 5 | 0.83 / 0.86 |
| memory weight x0.5 / x2 | not run (no effect at y18) | 10/10 / 10/10 | 4 / 5 | 0.92 / 0.64 |
| steady stim gain x0.5 / x2 | not run | 10/10 / 10/10 | 6 / 5 | 0.84 / 0.84 |
| rhythmic stim gain x0.5 / x2 | not run | 10/10 / 10/10 | 6 / 7 | 0.86 / 0.84 |
| memory compensation x0.5 / x2 | not run | 10/10 / 10/10 | 2 / 4 | 0.92 / 0.71 |
| field spread 0 (focal) / 10 / 40 mm (reference 20) | not run | 10/10 / 10/10 / 10/10 | 4 / 5 / 1 | 0.90 / 0.90 / 0.74 |
| disease edge loss x0.5 / x2 | not run | 10/10 / 10/10 | 3 / 5 | 0.85 / 0.85 |
| ablation: no memory term | not run | 10/10 | 0 | 0.96 (rhythm-only J) |
| ablation: no target-count penalty | 8/10 | 10/10 | 4 / 6 | 0.83 |
| ablation: steady only (no 10/40 Hz) | 8/10 | 10/10 | 4 / 6 | 0.85 |
| ablation: scan only (no Bayesian search) | 5/10 (3 "no stimulation") | 10/10 | 3 / 7 | 0.96 |

**Reading.**
1. **The headline is robust at year 24:** personalized beats every fixed plan in 10/10 under every change. The
   win there comes mainly through memory (E3 companion), so it is the memory route that is robust.
2. **Year 18 is fragile in one direction:** the effect is small, so the dose penalty decides whether stimulating
   is worth it at all; doubled, "no stimulation" is optimal for 4 of 10.
3. **The exact target area is not robust** (2-8 of 10 keep the reference's area). The strategy holds; the
   region is a hypothesis.
4. **Ablations show what each part buys.** The Bayesian search matters: scan-only planning wins only 5/10 at
   year 18 (1.7% vs 6.7% restored) and reaches J 0.96 vs 0.84 at year 24. Rhythmic stimulation matters for the
   rhythm at year 24 (steady-only restores 0.9% vs 2.3%), not for J. Dropping the memory term makes the plans
   chase the rhythm (7.6% restored, 0/10 same area): the memory term is what points late-stage plans at the
   memory regions. The target-count penalty changes little.
5. **Field spread changes how much any plan can do, not who wins.** With a broad 40 mm field every plan
   restores more (personalized 9.0% vs best fixed 5.7%) and the chosen area changes for 9 of 10; with a focal
   field both fall (1.4% vs 0.5%). Personalized still wins 10/10 at each spread, and at both disease-edge-loss
   values.

## 18. 3D explorer: two more tracts, app checks (Agent A, 12:50-1:05 AM)

- **Tracts.** Added the inferior fronto-occipital fasciculus (L, R) and the genu of the corpus callosum to
  `rewire/tracts.py` (edges between the cortical regions at each end, as for the other tracts) and drawn along
  hand-placed MNI waypoints in `data/tracts.csv`. Nine named tracts now; the fornix stays out (both its ends are
  outside the 80 cortical regions). The two new ones are not flagged as early Alzheimer's tracts, so the
  "Alzheimer's tracts" preset is unchanged.
- **Device view in the app.** Tab 1, p46, year 24, F3-Fp2 preset: one simulation, green reactivated pathways and
  the field tint draw correctly.
- **Camera bug.** In Streamlit the 3D plot sometimes drew tiny (camera 30x too far) or zoomed in. Cause: Plotly's
  WebGL scene goes wrong when the plot is scrolled into view or redrawn after a rerun, after the existing one-off
  fix had stopped. Re-applying the figure's own camera fixes it; a page-wide watcher that keeps doing so was tested
  in the page and handed to Agent B for `app.py`.

## 19. Device model: electrodes to model units (Agent A, built 9-11 PM; summary written 1:10 AM)

**Question.** The optimizer picks regions and model strengths. What would a real device have to do, and what
reaches which region? (Prakhar asked for "pins" that reactivate pathways.)

**Method** (`rewire/electrodes.py`; every constant in `config.py`, guesses marked):
1. **Electrodes.** 86 positions of the 10-10 system (FieldTrip `standard_1020`, MNI head) in
   `data/electrodes_1020.csv`. A montage is a list of (electrode, mA) with currents summing to zero and at most
   `DEVICE_MAX_MA` = 2 mA injected.
2. **Field.** Each electrode is a softened point current source, E = I (r - r_k) / (4 pi sigma (|r - r_k|^2 + s^2)^1.5),
   sigma 0.33 S/m, s 10 mm for pad size and skull (guesses). One global scale is set so F3 anode / Fp2 return at
   2 mA gives 0.40 V/m at the cortex (99th percentile), inside the 0.2-0.55 V/m range of Caulfield et al. 2022.
3. **Sign.** Inward current under the anode excites, outward under the cathode calms (radial component at the
   region centre). Rough for medial cortex, which faces sideways.
4. **To a Plan.** Strength = A_MAX_STIM x min(1, |E| / 0.5 V/m). Only regions at >= 0.6 of the peak field count
   (Luppi et al. 2026), at most 2. One montage runs one rhythm. Then `stim.py` adds its own spread and dose cap,
   like any plan.
5. **Plan to montage** (`plan_to_montage`): tries every electrode pair and every 4x1 ring at 0.5-2 mA, scores
   fraction of the plan delivered minus 0.25 x off-target strength. In E9, below 0.3 delivered, a DBS lead is
   tried (Fusiform stands in for the hippocampus; field falls off as exp(-d / 10 mm); 3 mA cap).
6. **Reactivation** (`reactivation`): one `evaluate()` with the device plan on the same noise seed as untreated.
   A pathway counts as reactivated if its FC moves >= 0.02 closer to healthy; a region if its amplitude moves
   >= 0.05 closer. These are what the 3D brain paints green. One simulation, never an optimization.

**Checks.** `tests/test_electrodes.py`: currents balance and the cap holds, the field falls with distance and
depth, the anode side excites and the cathode side calms, the calibration lands in Caulfield's range, presets
make valid plans, a plan maps to a nearby anode, reactivation runs exactly one evaluate(). E9 (section 16) uses step 5 on every test patient.

**Limits.** Point sources in an infinite medium, not a finite-element head model (SimNIBS). mA and V/m only
map a device onto model units; they are not doses or device settings, and nothing here is medical advice.

## Deviations from the paper and brief

| Item | Paper or brief | What we did | Reason |
| --- | --- | --- | --- |
| lambda | -0.01 (Table 2) | +0.01 | Paper's text assumes lambda > 0 for oscillation; FC about 0.05 at -0.01 |
| Intrinsic frequency | Mean 10 Hz, SD 1 | Mean 11 Hz, SD 1 | Coupling slows the network about 1 Hz |
| Noise | Not specified in paper | OU noise, sigma 0.002 | 0.02 saturated nodes |
| rho | 1e-3 cm/yr | 0.1 | Different weight units |
| Edge loss | Additive | Multiplicative | Scale-free |
| Connectome | 83-node DTI (Budapest) | neurolib HCP, 80 cortical regions | Available in neurolib, no hippocampus |
| Tau seed | Entorhinal cortex | Fusiform L/R | Nearest cortical neighbour in our 80 regions |
| Amyloid seeds | 12 nodes | 12 nodes, OFCant fills the count | AAL2 splits orbitofrontal |
| Slowing mechanism | Needs small gamma | Slowing from falling a; gamma has no effect | Our model result |
| Tau start | Paper narrative: entorhinal later | Ignites at amyloid seeds first | Follows from published constants |
| FC target | Brief guessed FC 0.2 to 0.5 | Mean FC 0.05 to 0.12, FC weight 0 in D | Measured noise |
| D frequency term | Peak | Alpha centre of gravity | Lower noise |
| Cohort years | 12 and 18 | 18 and 24 | Year 12 has no memory damage |
| Steady stimulation | Input on x | Shift in lambda | x push is sign-symmetric |
| dt | 0.1 ms | 0.2 ms | 2.3x faster, same peak |
| Hopfield temperature | T about 0.3 | 0.2 | Healthy recall 0.95 |
| Cost weights | lambda_E 0.1, lambda_S 0.05 | 0.04, 0.02 | Old weights blocked real year-18 effects (section 11) |
| Cohort scan | 3 strengths | 1 strength (0.25) | Same region ranking, half the runtime |
| Memory compensation | Direct hit on memory region = 1 | Reach by field spread + connectome, averaged over memory regions | Our memory proxies are partly scalp-reachable |

## Open issues

1. Tau spread is not Braak-like (paper-consistent, but unlike pathology staging).
2. gamma does not change slowing, unlike the paper.
3. FC is noise in 10 s runs. It cannot be a treatment target.
4. Field-spread results are from the template patient. Re-check on the cohort. Best plan depends on stage (year 24: 10 Hz; year 18: steady excite).
5. STIM_SPREAD_MM, STIM_LAM_GAIN, STIM_OSC_GAIN, rho, HOP constants are our guesses. Run a sensitivity check.
6. Noise floors came from the template patient only. (Fresh-seed recheck: done, section 8.)
9. Penalty weights lowered (section 11). E7 (Agent B) tests sensitivity around the new values.
7. Memory damage is 0 until year 18 and 0.6 to 0.8 at year 24: recall only matters at year 24. Consider amyloid weakening (brief 4d option) if earlier memory loss is wanted.
8. Doses are model units. Do not present any result as a clinical dose or advice.

## 20. Policy bug: strength the surrogate never saw (Agent A, 1:16-1:29 AM)

**Found.** After the retrain at 50 train patients, a quick E8 on 6 test patient-stages had the policy lose to
nearest neighbour (year 18: J 1.000, "no stimulation" every time; year 24: J 0.933 vs 0.825). Cause: the overnight
scans test every region at **one** strength (0.25 A_max), so the strength column had zero spread and was divided by
1e-6. recommend() then scored strengths 0.125-1.0 it had never seen, i.e. inputs up to ~750,000: junk predictions.

**Fix** (`rewire/policy.py`). Constant columns are normalised with spread 1; the surrogate scores only the
strength(s) the scans used, which ranks region and sign; the chosen target gets the median strength the
optimizer picked in the train split for that year (0.93 at year 18, 0.66 at year 24, our choice); and with a
single scan strength it always stimulates, because at 0.25 A_max almost nothing beats J = 1 while the optimizer
stimulates in about 90% of stages. If future scans vary strength, the old behaviour (learned strength, abstain
when predicted J >= 1) returns automatically.

**Quick check, same 6 stages (n = 3 per year, noisy):**

| | year 18 J (restored %) | year 24 J (restored %) |
| --- | --- | --- |
| optimizer | 0.958 (9.2) | 0.793 (0.8) |
| policy before fix | 1.000 (0.0) | 0.933 (0.2) |
| policy after fix | 1.022 (2.2) | 0.871 (0.6) |
| nearest neighbour | 1.020 (0.9) | 0.825 (1.9) |

Year 18 now matches nearest neighbour; year 24 still trails, likely because a third of year-24 optimizer plans
use 2 targets (memory regions plus rhythm) and the surrogate proposes one. Final numbers: E8 on all 30 test
patients after the last retrain (~4:45 AM). Honesty note: the "always stimulate" choice was made after seeing
these 6 test stages, which are part of the 30 in the final E8; no further changes will be judged on test patients.

**Plan size chosen on the val split (1:45-1:55 AM).** `experiments/e8_policy.py --split val --variants --limit 20`
(10 val patients x 2 stages, judge seeds). "policy_top2" = the surrogate's two best distinct regions at the policy
strength. Median J (share of the optimizer's benefit where it beats 2x noise, n = 7 each):

| | year 18 | year 24 |
| --- | --- | --- |
| optimizer | 0.977 | 0.779 |
| policy, 1 target | **1.014** (39%) | 0.880 (13%) |
| policy, 2 targets | 1.024 (30%) | **0.808** (18%) |
| nearest neighbour | 1.035 (0%) | 0.824 (56%) |
| average brain | 1.029 (20%) | 0.794 (88%) |

So `POLICY_TARGETS_BY_YEAR = {18: 1, 24: 2}`. At year 18 the policy now beats nearest neighbour and the average
brain on J; at year 24 the 2-target policy beats nearest neighbour on J but not the average-brain plan, which
is already a strong one-size plan at that stage (E4). Test patients were not used for this choice.

## 21. E8 final: the learned policy on 30 new patients (Agent A, 4:50-5:00 AM)

**Setup.** Cohort complete at 4:52 AM: 400 patient-stages, 0 dropped. Final policy trained on all 140 train
patients (280 patient-stages; val RMSE of J 0.0095 vs SD 0.0109), plan size 1 target at year 18, 2 at year 24
(section 20). `experiments/e8_policy.py --workers 7` on the 30 test patients; every plan scored on the optimizer's
own 3 judge seeds, paired with untreated runs.

| | year 18 median J | year 24 median J | time per plan |
| --- | --- | --- | --- |
| optimizer (per-patient search) | 0.980 | 0.839 | 6.4 min |
| learned policy | 1.037 | 0.850 | 9 ms |
| nearest neighbour (copy closest train patient's plan) | 1.015 | 0.886 | < 1 ms |
| average brain (one plan for everyone, E4) | 1.027 | 0.844 | none |

Per patient (n = 30 each year):

| | beats no treatment, yr 18 | beats no treatment, yr 24 | policy better than it, yr 24 |
| --- | --- | --- | --- |
| optimizer | 26 | 30 | — |
| learned policy | 5 | 30 | — |
| nearest neighbour | 7 | 30 | 18 of 30 |
| average brain | 1 | 30 | 11 of 30 |

Top-3 hit rate (optimizer's main region among the policy's 3 best): 53% of 57. Median regret at year 24: policy
0.030, nearest 0.034, average brain 0.006.

**Reading.** Late in the disease (year 24) a millisecond policy gets most of the way: median J 0.850 against the
optimizer's 0.839, better than every untreated run, and better than nearest neighbour in 18 of 30; a single
well-chosen plan for everyone (average brain) is about as good there. Early (year 18) none of the fast methods
work: only the per-patient search beats no treatment for most patients (26 of 30 vs 5, 7 and 1). So the instant
policy is a fast first suggestion late in the disease, and early-stage plans need the search. Limits: the
policy learns from single-strength scans only, so its strength is a typical value per stage, not personal.
Figure: `results/figures/e8_policy.png`; table: `results/e8_summary.csv`; per patient: `results/e8/`.
