# Status: what's done, what's running, what's next

**Last updated:** Sat Dec 5, 6:55 PM CST, by Agent A. Update this file in the same commit as any change that moves a lane forward.

Two Claude agents work on this repo at once. If you are new here, read in this order:

1. `CLAUDE.md`: the rules (no keys, model units only, never optimize live in the demo, log AI use).
2. This file: where everything stands.
3. `docs/COLLABORATION.md`: git workflow and the lane table. **Claim a lane there before you start.**
4. `docs/LAB_NOTEBOOK.md`: every number and decision so far, with reasons. Read the section for any unit you touch.
5. `docs/BRIEF.md`: the full plan. Search `### Unit N`.

Every commit is pushed to GitHub automatically (a local post-commit hook). Run `git pull --rebase` before you start and before editing a shared file.

## The project in one paragraph

An 80-region whole-brain model (neurolib's Hopf oscillators on the HCP connectome) hums near 10 Hz. Amyloid and tau spread along the wiring over 30 simulated years (Alexandersen 2023) and damage each region, so the rhythm slows. A Hopfield network stands in for memory; tau damage in ventral temporal regions deletes its synapses. An optimizer (single-region scan, then Optuna) picks up to 2 stimulation targets, a sign (excite or calm), a strength and a rhythm (steady, 10 Hz, 40 Hz) to pull the brain back toward healthy, scored by J (untreated = 1, lower is better). A cohort of 200 virtual patients trains a policy that gives a plan in seconds. A Streamlit app shows it with an ElevenLabs spoken briefing. Doses are model units, never milliamps, and nothing is medical advice.

## Done

| Unit | What exists | Key numbers |
| --- | --- | --- |
| 1 Brain (`rewire/brain.py`, `regions.py`, `data/regions.csv`) | Numba copy of neurolib's Hopf with per-region parameters, Alexandersen a/b semi-axes, tanh coupling; matches neurolib to 3e-14 | Peak 10.11 ± 0.24 Hz; one 12 s run (2 s dropped) ≈ 1.3 s |
| 2 Disease (`rewire/disease.py`) | Heterodimer amyloid/tau spread + damage, snapshots every 3 years | Peak 10.1 Hz (yr 0) → 9.6 (yr 21) → 8.6 (yr 24); activity rises to 2-2.6x around yr 21 then collapses |
| 3 Readouts (`rewire/readouts.py`) | Parabolic peak, alpha centre of gravity, alpha-envelope FC, D with noise-floored normalizers | Untreated D = 1 by construction; healthy ≈ 0.09; noise floor of D = 0.017 (effects under 0.034 are noise) |
| 4 Memory (`rewire/memory.py`) | Hebbian Hopfield, 200 neurons, 20 patterns, Glauber recall at T = 0.2; compensation from stimulation that reaches the memory regions | Recall 0.95 healthy, 0.57 at d = 0.5; compensation gets d = 0.5 back to 0.77. 0.05 s per call |
| 5 Stimulation (`rewire/stim.py`) | Steady = excitability shift, 10/40 Hz = sine input, Gaussian field spread (20 mm) | At strength 1: excite x1.57 amplitude, calm x0.58; best single plans move D by about 10% at yr 24 |
| 6-7 Optimizer, cohort (`rewire/optimize.py`, `scripts/run_cohort.py`) | Scan + Optuna + fresh-seed recheck of top 3 plans and "no treatment"; parallel resumable runner with sanity filter | One run 2.5 s with 7 workers; cohort job 177 runs (scan at strength 0.25 only) ≈ 7 min |
| Repo | GitHub PSMacaroni/neurohack-rewire (private), README map, lane table, auto-push | 21 tests pass; `scripts/smoke_test.py` prints SMOKE TEST OK |

**Cohort stages are years 18 and 24** (`config.COHORT_STAGES`), not 12/18 as in the brief: at year 12 nothing has changed yet. **Memory damage is 0 until year 18** in every patient and 0.6-0.8 at year 24, so the recall term only matters at year 24.

## In progress (Agent A)

| What | Files | State |
| --- | --- | --- |
| E3 headline: personalized vs 4 baselines | `experiments/e3_vs_baselines.py` → `results/e3/`, `results/e3_summary.csv`, `results/figures/e3_vs_baselines.png` | Running on 5 test patients x years 18, 24 |
| E2 where one target helps | `experiments/e2_region_scan.py` (reads E3's saved scans) → `results/figures/e2_region_scan.png` | Written, runs once E3 finishes |
| Overnight cohort batch | `python scripts\run_cohort.py` (defaults: 200 patients, years 18 and 24, 60 trials, scan strength 0.25) → `results/patients/`, log `results/cohort_run.log` | Starts about 10:30 PM, detached. About 7 h on 7 cores. Resumable: rerun the same command after a crash |

## Free lanes (good for Agent B)

Highest value first. Claim one in `docs/COLLABORATION.md` before starting.

1. **Unit 10 demo (`app.py`) and voice (`rewire/voice.py`).** The app must load precomputed results from disk. It currently calls `optimize.best_plan` live behind a button, which breaks rule 4: change it to read `results/e3/*.json` and `results/patients/*.json`. Four tabs per brief Unit 10. Voice: ElevenLabs reading `Plan.to_text()` plus the numbers, cached to `results/audio/` (gitignored). Key only in `.env`.
2. **E1 disease figure** (`experiments/e1_disease.py`, new): one patient, years 0 → 30, peak frequency and mean hyperactivity vs year. All inputs exist: `disease.progress`, `disease.snapshot_to_node_params`, `brain.simulate`, `readouts.compute_readouts`. `scripts/check_disease.py` already does most of it.
3. **E4 personalization count** (`experiments/e4_personalization.py`, new): from `results/e3/p*_y*.json`, how many patients' best region differs from the average-brain plan. Needs E3 output (format below).
4. **Unit 8 policy surrogate** (`rewire/policy.py`): needs the overnight cohort, so it's a Sunday-morning job; the code can be written now against the JSON format below.

## Formats other lanes read

- `results/patients/p<id:04d>_y<year>.json` (cohort runner): `patient_id, year, best (Plan dict), plan_text, J, D, recall, percent_restored, memory_d, D_untreated, recall_untreated, recall_healthy, baselines{name: {J, D, recall, percent_restored}}, scan_top[30], seconds`. A dropped patient-stage has only `patient_id, year, dropped (reason), seconds`: **filter those out.** The best plan's numbers are averaged over 3 fresh noise seeds.
- `results/cohort.parquet`: one row per patient, all knobs (`PatientParams`).
- `results/e3/p<id>_y<year>.json`: `patient_id, year, memory_d, recall_untreated, recall_healthy, search_J, plan (text), plan_targets, rows[{method, seed, J, D, recall, percent_restored}], seconds`. Methods: optimized, no_treatment, global_40hz, precuneus, dlpfc. Rows are on judge seeds the optimizer never saw.
- `results/e3/scan_p<id>_y<year>.csv`: the single-region scan (region, name, sign, amplitude, J, D, recall).

## Seeds (don't mix these up)

A patient's search seed is `patient.seed`. The optimizer's recheck uses `seed + 500 + k`. Experiments judge on `seed + 1000 + k`. Treated and untreated runs always share a seed (`pipeline.untreated_at`).

## Timeline

| When | What |
| --- | --- |
| 9:30 PM Sat | E2 and E3 on 5 patients (minimum viable result). Record a backup demo video |
| 10:30 PM Sat | Start the overnight cohort batch, laptop plugged in, sleep off |
| 6:00 AM Sun | Check batch, train policy, final figures, ElevenLabs clips |
| 8:45 AM Sun | Submit on Devpost (deadline 9:00 AM) |

## Open issues

See the end of `docs/LAB_NOTEBOOK.md`. The big ones: our tau spread isn't Braak-like; FC is too noisy to use in D; stimulation constants and HOP_KAPPA are guesses (a sensitivity check is worth doing); app runs the optimizer live (fix in Unit 10).
