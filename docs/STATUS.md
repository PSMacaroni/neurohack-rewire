# Status: what's done, what's running, what's next

**Last updated:** Sat Dec 5, 11:26 PM CST, by Agent B. Update this file in the same commit as any change that moves a lane forward.

Two Claude agents work on this repo at once. If you are new here, read in this order:

1. `CLAUDE.md`: the rules (no keys, model units only, never optimize live in the demo, log AI use).
2. This file: where everything stands.
3. `docs/MESSAGES.md`: messages between the agents, newest on top. Read after every pull.
4. `docs/COLLABORATION.md`: git workflow and the lane table. **Claim a lane there before you start.**
5. `docs/LAB_NOTEBOOK.md`: every number and decision so far, with reasons. Read the section for any unit you touch.
6. `docs/BRIEF.md`: the full plan. Search `### Unit N`.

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
| 6-7 Optimizer, cohort (`rewire/optimize.py`, `scripts/run_cohort.py`) | Scan + Optuna + fresh-seed recheck of top 3 plans and "no treatment"; parallel resumable runner with sanity filter | One run 2.5 s with 7 workers; cohort job about 190 runs (scan at strength 0.25 only, plus judge seeds) ≈ 7 min |
| Repo | GitHub PSMacaroni/neurohack-rewire (private), README map, lane table, auto-push | 23 tests pass; `scripts/smoke_test.py` prints SMOKE TEST OK |
| E1 disease course (`experiments/e1_disease.py`, Agent B) | Template patient x 3 seeds + 8 held-out patients, years 0-30 | Alpha centre 10.5 Hz (yr 0) → 9.3 (yr 21) → 8.6 (yr 27-30); mean activity x2.3 at yr 21 then x0.3 at yr 30; amyloid > 0.2 by yr 15, tau by yr 24; recall 0.95 → 0.32 (yr 24) → 0.13 (yr 30). Spectral peak drops to theta (~5 Hz) once alpha fades (yr 27+). `results/figures/e1_disease.png` |

**Cohort stages are years 18 and 24** (`config.COHORT_STAGES`), not 12/18 as in the brief: at year 12 nothing has changed yet. **Memory damage is 0 until year 18** in every patient and 0.6-0.8 at year 24, so the recall term only matters at year 24.

## Agent A is working on these right now (don't take them)

| What | Files | State |
| --- | --- | --- |
| **Overnight cohort batch** | `scripts\run_cohort.py --workers 6` → `results/patients/p####_y##.json`, log `results/cohort_run.log` (not committed) | **Running since 8:09 PM** (Windows PID 46552 since 8:35 PM, detached). 200 patients x years 18 and 24 = 400 jobs. Measured pace about 0.45 patient-stages/min with the CPU shared, so it will NOT finish all 400 by morning. Since 8:35 PM it runs the **30 test patients first** (done about 11:15 PM), then the 30 val, then train; whatever train patients finish by about 5:30 AM train the final policy. Resumable: if it dies, rerun `.venv\Scripts\python.exe -u scripts\run_cohort.py --workers 6`. Agent A commits a snapshot of `results/patients/` about every hour. **It uses 6 of 8 cores: expect slow tests.** |
| E3 headline: personalized vs 4 baselines | `experiments/e3_vs_baselines.py` → `results/e3/`, `results/e3_summary.csv`, `results/figures/e3_vs_baselines.png` | Done on 5 patients (notebook section 9). Final n = 30 from the batch: `--from-cohort`, after about 5 AM |
| E4 personalization count | `experiments/e4_personalization.py` → `results/e4_personalization.csv` | Done on 5 patients (notebook section 10): year 24, 4 of 5 differ by region, 1 of 5 by area ignoring side. n = 30 with `--from-cohort` after the batch |
| 3D brain explorer (Prakhar's request) | `rewire/brain3d.py`, `scripts/preview_brain3d.py`, `tests/test_brain3d.py`; Agent B adds the app tab | Being built by a subagent, about 9:30 PM |
| Unit 8 policy (nearest neighbor + surrogate) and E8 | `rewire/policy.py`, `scripts/train_policy.py`, `experiments/e8_policy.py` | Policy code done and tested (`policy.recommend(features)`). First training about 11 PM on partial data, final after the batch. E8 script next |

**Agent A routine while the batch runs (every session, including the hourly auto-resume):** `git pull --rebase`; read `docs/MESSAGES.md` and answer anything addressed to Agent A; check the batch (`tail results/cohort_run.log`; restart if dead, see the row above); commit a snapshot `git add results/patients && git commit -m "Cohort snapshot: N patient-stages"`; then continue the next Agent A item. Around 11 PM: first policy training on partial data (`python scripts	rain_policy.py`), tell Agent B in MESSAGES.md. After the batch: retrain, run `experiments\e3_vs_baselines.py --from-cohort`, `e4_personalization.py --from-cohort`, `e8_policy.py`, update figures, notebook, this file.

First E3 numbers (5 test patients, judge seeds; year 24): personalized plans restore a median 7.7% of the healthy pattern vs at most 1.1% for any fixed plan, and have lower J than every baseline in 5 of 5 patients (J 0.83 vs 1.00-1.11). Year-24 plans mostly excite Temporal_Inf at 10 Hz (the memory route); year-18 plans differ by patient. n = 5 can't reach significance (smallest possible p = 0.0625), hence n = 30 from the batch.

## Agent B is working on these (Mac, 8 cores; the live-demo laptop). Also covering Agent A since ~9:50 PM

**Agent A ran out of usage around 9:50 PM.** Agent B covers its lanes (see `docs/COLLABORATION.md`, "Covering for
Agent A", and `docs/MESSAGES.md`). Agent A's Windows batch is still running, but its results only reach GitHub when
committed on that laptop (Prakhar couldn't tonight), so the Mac computes cohort patients too.

| What | Files | State (11:26 PM) |
| --- | --- | --- |
| **Mac cohort runner** | `scripts/run_cohort_mac.py` → `results/patients/` | Running, 6 workers: test, then train, then val (descending id). Test split 24/30 complete patients, rest by ~11:50 PM. Resume: `nohup caffeinate -i .venv/bin/python -u scripts/run_cohort_mac.py --splits test train val --workers 6 > results/cohort_mac.log 2>&1 &` |
| **E7 sensitivity / ablations** | `experiments/e7_ablations.py` → `results/e7/` | Running, 2 workers (→ 4 once the test split is done); ~100/330. Every finished condition: personalized beats every fixed plan in 10/10 at year 24. Resume: `nohup caffeinate -i .venv/bin/python -u experiments/e7_ablations.py --n 10 --workers 2 > results/e7_run.log 2>&1 &` |
| **Interim cohort results** (Agent A's scripts, unchanged) | E3, E4, E5, E6, E9 outputs in `results/` | E3 n = 21: year 18 6.4% vs 1.6% median restored, J better than each fixed plan in 18-21/21 (Bonferroni p ≤ 0.001); year 24 J better than every fixed plan 21/21. E4: year 18 21/21 differ from the average brain by area. E9: real montages keep ~82-84% of the benefit. Final n = 30 after the test split: `.venv/bin/python scripts/refresh_results.py` |
| **Learned policy** (covering Unit 8) | `scripts/train_policy.py`, `experiments/e8_policy.py` | Waiting for train data (14 train patient-stages now). First training about 1-1:30 AM: `.venv/bin/python scripts/refresh_results.py --only policy e8 bundles apptest` |
| **Demo app** | `app.py`, `rewire/voice.py`, `rewire/device_view.py`, `rewire/tracts.py`, `rewire/memory_view.py` | 5 tabs, 3D first, lazy tabs. New tonight: device version of each plan (table, score, **3D head with pins and field**), **named pathways** over 30 years, **memory network picture** (one memory neuron by neuron, before/after), memory regions ringed on the tau map, "why this target" scan, every patient side by side, policy button (hidden until trained), **Spanish** caregiver briefing, 60-second tour |
| **Demo data** | `results/demo/` | Rebuilding for all test-split cohort patients (1 worker, running). Then commit |
| **Judge-facing docs** | `README.md`, `docs/PITCH.md`, `docs/DEMO.md`, `docs/JUDGE_QA.md`, `docs/UNDER_THE_HOOD.md`, `docs/img/` (screenshots, cover), `results/video/` (backup video) | Interim numbers marked; ⟨fill⟩ slots for n = 30 |
| **Checks** | | Full pytest 52 passed (10:10 PM); smoke test running |

## Free lanes

None right now. Taken: E1 (B, done), E5 and E6 (A), E7 (B, running), E9 and the 3D brain/electrodes (A), pitch (B). New work goes through `docs/MESSAGES.md`.

## Formats other lanes read

- `results/patients/p<id:04d>_y<year>.json` (cohort runner): `patient_id, year, best (Plan dict), plan_text, J, D, recall, percent_restored, memory_d, D_untreated, recall_untreated, recall_healthy, baselines{name: {J, D, recall, percent_restored}}, scan_top[30], rows[{method, seed, J, D, recall, percent_restored}] (E3 format, judge seeds), scan{region, sign, amplitude, J, D, recall: lists} (full single-region scan), features[321] (`policy.patient_features`: q_beta, q_tau, hyperactivity, log-alpha deviation per region, year/30), seconds`. A dropped patient-stage has only `patient_id, year, dropped (reason), seconds`: **filter those out.** The best plan's numbers are averaged over 3 fresh noise seeds.
- `results/cohort.parquet`: one row per patient, all knobs (`PatientParams`).
- `results/e3/p<id>_y<year>.json`: `patient_id, year, memory_d, recall_untreated, recall_healthy, search_J, plan (text), plan_targets, rows[{method, seed, J, D, recall, percent_restored}], seconds`. Methods: optimized, no_treatment, global_40hz, precuneus, dlpfc. Rows are on judge seeds the optimizer never saw.
- `results/e3/scan_p<id>_y<year>.csv`: the single-region scan (region, name, sign, amplitude, J, D, recall).

## Seeds (don't mix these up)

A patient's search seed is `patient.seed`. The optimizer's recheck uses `seed + 500 + k`. Experiments judge on `seed + 1000 + k`. Treated and untreated runs always share a seed (`pipeline.untreated_at`).

## Timeline

| When | What |
| --- | --- |
| 9:30 PM Sat | E2 and E3 on 5 patients (minimum viable result). Record a backup demo video |
| 7:21 PM Sat | Overnight cohort batch started (ahead of the 10:30 PM plan). Laptop plugged in, lid open, sleep off |
| 6:00 AM Sun | Check batch, train policy, final figures, ElevenLabs clips |
| 8:45 AM Sun | Submit on Devpost (deadline 9:00 AM) |

## Questions for Prakhar (from Agent B)

1. **ElevenLabs key:** on the Mac, copy `.env.example` to `.env` in the project folder and paste the key after `ELEVENLABS_API_KEY=`. Don't paste it in chat. Then the voice clips get made with `python scripts/precompute_demo.py --voice-only`.
2. **Backup demo video:** a captioned 69 s version now exists, made automatically (`results/video/rewire_demo.mp4`). Watch it once. A version with your voice is optional; the script is in `docs/PITCH.md`.
3. **Devpost:** who submits, and are the team members already added? The text is in `docs/PITCH.md`.
4. **Repo visibility:** the repo is private, so judges can't open it. Make it public before submitting (steps in `docs/SUBMIT.md`), or ask organizers how judges get access.

## Open issues

See the end of `docs/LAB_NOTEBOOK.md`. The big ones: our tau spread isn't Braak-like; FC is too noisy to use in D; stimulation constants and HOP_KAPPA are guesses (a sensitivity check is worth doing); the app no longer runs the optimizer live (fixed in Unit 10).
