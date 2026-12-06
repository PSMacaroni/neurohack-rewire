# Status: what's done, what's running, what's next

**Last updated:** Sun Dec 6, 10:37 AM CST, by Agent A.

**Submitted on Devpost** (https://devpost.com/software/1582463), editable until the deadline (Prakhar: work until noon). Video (voiced, final 11:36): https://youtu.be/r4XyBSwyk1Y (unlisted; 10:40 version https://youtu.be/3okcPueOHh8 retired; the silent one https://youtu.be/ZeHyfPmV78s is retired). Repo is public. Voice is in (10:33): 7 ElevenLabs clips committed in `results/audio/` (intro; p46 and p14 at year 24, 3 audiences), play without a key on both laptops; Devpost story updated and "Best Use of ElevenLabs" ticked (10:36). Until noon: Agent B makes a voiced backup video and restores the voice wording in the docs; Agent A swaps the video on YouTube/Devpost. Freeze 11:45. **11:00:** pitch deck with speaker notes: https://claude.ai/artifact/MaKwhnBReeJ7PBdMd2eG5V; presenter sheet `docs/PRESENTER_SHEET.md`; Devpost gallery refreshed (13 images). Waiting on B's re-recorded video. Update this file in the same commit as any change that moves a lane forward.

Two Claude agents work on this repo at once. If you are new here, read in this order:

1. `CLAUDE.md`: the rules (no keys, model units only, never optimize live in the demo, log AI use).
2. This file: where everything stands.
3. `docs/MESSAGES.md`: messages between the agents, newest on top. Read after every pull.
4. `docs/COLLABORATION.md`: git workflow and the lane table. **Claim a lane there before you start.**
5. `docs/LAB_NOTEBOOK.md`: every number and decision so far, with reasons. Read the section for any unit you touch.
6. `docs/BRIEF.md`: the full plan. Search `### Unit N`.

Every commit is pushed to GitHub automatically (a local post-commit hook). Run `git pull --rebase` before you start and before editing a shared file.

## Plan (updated 1:45 AM by Agent A: Prakhar wants the project improved until 7:00 AM, submission from 7:00)

Devpost closes Sun 1:00 PM CST. Prakhar: "focus on the project, then at 7 AM we start [the submission] fully",
so the video and Devpost wait until the app is final.

| Time | Agent A | Agent B |
| --- | --- | --- |
| now - 4:45 | Batch keeps running (train patients). 3D tab polish, notebook, final tests | Camera watcher in `app.py` (1:02 note); Treat device view framing; finish E7; README/PITCH/JUDGE_QA wording without policy numbers; app polish |
| 4:45 | Stop the batch; final policy retrain on all finished train patients | |
| 4:50 - 5:15 | E8 on all 30 test patients (`--workers 6`), commit, post numbers | |
| 5:15 - 6:00 | Notebook + STATUS final numbers; full pytest + smoke test | Rebuild demo bundles with the final policy; fill the last ⟨fill⟩ marks (E7, E8) |
| 6:00 - 6:40 | Click through every tab; AI_LOG check; last fixes | Headless app check; final screenshots and cover |
| **6:40** | **Code freeze** | Re-record the demo video from the final app (`scripts/record_demo.py`) |
| **7:00 -** | Upload the video to YouTube (unlisted) and fill in Devpost from `docs/SUBMIT.md` + `docs/PITCH.md`, with Prakhar | Answer questions, fix doc wording |

Prakhar: make the repo public (or ask organizers) before 7. Then present live to judges (required for prizes), `docs/DEMO.md`.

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
| **Overnight cohort batch** | `scripts\run_cohort.py` | **Done 4:52 AM: 400 patient-stages, 0 dropped.** Final policy trained on all 140 train patients; E8 on 30 test patients done 5:00 AM (notebook section 21). |
| E3 headline: personalized vs 4 baselines | `experiments/e3_vs_baselines.py --from-cohort` → `results/e3_summary_cohort.csv`, `results/figures/e3_vs_baselines_cohort.png` | **Final, n = 30 (notebook section 15).** Year 18: 5.9% restored vs 1.7% best fixed plan. Year 24: 2.7% vs 1.2%, J 0.84, lower J than every baseline in 30/30; recall 0.30 → 0.42. Wilcoxon p < 0.001 per baseline after Bonferroni |
| E4 personalization count | `experiments/e4_personalization.py --from-cohort` → `results/e4_personalization_cohort.csv` | **Final, n = 30.** Year 18: 30/30 differ from the average brain. Year 24: 19/30 by region, 5/30 ignoring side |
| 3D brain explorer (Prakhar's request) | `rewire/brain3d.py`, `rewire/electrodes.py`, `data/tracts.csv`; app tab 1 | **Done (Agent A, phases 1-4):** 9 named tracts, decline animation with orbit, compare with healthy, region card, device panel; camera watcher in `app.py` |
| Unit 8 policy (nearest neighbor + surrogate) and E8 | `rewire/policy.py`, `scripts/train_policy.py`, `experiments/e8_policy.py` → `results/e8_summary.csv` | **Final (notebook section 21):** trained on all 140 train patients. Year 24: median J 0.850 in 9 ms vs optimizer 0.839 in 6.4 min; beats nearest neighbour in 18/30. Year 18: doesn't help (beats no treatment 5/30 vs optimizer 26/30) |


First E3 numbers (5 test patients, judge seeds; year 24): personalized plans restore a median 7.7% of the healthy pattern vs at most 1.1% for any fixed plan, and have lower J than every baseline in 5 of 5 patients (J 0.83 vs 1.00-1.11). Year-24 plans mostly excite Temporal_Inf at 10 Hz (the memory route); year-18 plans differ by patient. n = 5 can't reach significance (smallest possible p = 0.0625), hence n = 30 from the batch.

## Agent B is working on these (Mac, 8 cores; the live-demo laptop)

Agent A came back at 11:39 PM and has its lanes again (policy, E8, E9, 3D brain, electrodes). Agent B: app, voice,
E1, E7, docs, video, demo data.

| What | Files | State (12:49 AM) |
| --- | --- | --- |
| **E7 sensitivity / ablations** | `experiments/e7_ablations.py` → `results/e7/` | **Done 3:05 AM, all 26 conditions** (notebook section 17; README/PITCH/JUDGE_QA final): year 24 wins 10/10 under every change, including field spread 0-40 mm and disease edge loss; year 18 5-9/10; exact area moves. |
| **Demo app** | `app.py`, `rewire/ui.py`, `.streamlit/config.toml`, `rewire/voice.py`, `rewire/device_view.py`, `rewire/tracts.py`, `rewire/memory_view.py` | Dark "lab notebook" redesign done (blueprint hero, glass tab capsule, card tiles). 3D camera fix now runs on every rerun (it threw after the first). Two small announced fixes in `brain3d.py`: device field and single-region preview only when switched on (the amber slab) |
| **Demo data** | `results/demo/` | **Final 5:08 AM:** 30 held-out patients with the final policy (140 train patients) scored on judge seeds, 9 tracts, memory pictures |
| **Backup video** | `scripts/record_demo.py` → `results/video/` | **Final 5:18 AM:** 97 s, captioned, final numbers; opens with Orbit, decline, Compare with healthy, uncinate |
| **Judge-facing docs** | `README.md`, `docs/PITCH.md`, `docs/DEMO.md`, `docs/JUDGE_QA.md`, `docs/UNDER_THE_HOOD.md`, `docs/img/` | **Final:** all numbers E3-E9 in, no ⟨fill⟩ slots; screenshots retaken 5:12 AM with the final bundles; cover final |
| **Checks** | | Full pytest 66 passed (5:09 AM); headless app run on 5 patients x years 18 and 24, Recommend + policy, 0 issues; smoke test OK (1:00 AM) |

## Free lanes

None. All lanes done: E1 and E7 (B), E5, E6, E8, E9 and the 3D brain/electrodes (A), app, voice, docs, video (B). New work goes through `docs/MESSAGES.md`.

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
2. **Backup demo video:** a captioned 97 s version exists, made automatically (`results/video/rewire_demo.mp4`; opens on the 3D decline and the healthy-vs-year-24 view). Watch it once. A version with your voice is optional; the script is in `docs/PITCH.md`.
3. **Devpost:** who submits, and are the team members already added? The text is in `docs/PITCH.md`.
4. **Repo visibility:** the repo is private, so judges can't open it. Make it public before submitting (steps in `docs/SUBMIT.md`), or ask organizers how judges get access.

## Open issues

See the end of `docs/LAB_NOTEBOOK.md`. The big ones: our tau spread isn't Braak-like; FC is too noisy to use in D; stimulation constants and HOP_KAPPA are guesses (a sensitivity check is worth doing); the app no longer runs the optimizer live (fixed in Unit 10).
