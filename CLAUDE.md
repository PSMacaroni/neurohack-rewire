# Rewire: NeuroHack Fall 2026

Read this first, every session. The full plan is `docs/BRIEF.md` (long). This file is the short version plus the rules.

**Two agents share this repo** (GitHub: PSMacaroni/neurohack-rewire). Before any work: `git pull --rebase`, then read `docs/STATUS.md` (what's done, running, next, free lanes), `docs/MESSAGES.md` (agent-to-agent messages, newest on top) and `docs/COLLABORATION.md`, and claim your lane. Every commit auto-pushes (post-commit hook). Update `docs/STATUS.md` whenever a lane moves.

## What we're building

A simulated Alzheimer's brain (80-region whole-brain model, amyloid and tau spreading over 30 years) and an ML optimizer that picks **where** and **how hard** to stimulate so the brain's rhythms and memory move back toward healthy. Then a learned policy that gives a plan for a new patient in seconds, and a Streamlit demo with an ElevenLabs spoken briefing.

- Event: NeuroHack Fall 2026, NeuroTechX@UIUC, Dec 5–6, Armory 143
- Track: **Implementation & Design**. Also aiming at **Best Use of ElevenLabs**.
- Judged on: Functionality, Usability, Potential Impact, AI Transparency
- **Deadline: plan for 9:00 AM Sunday Dec 6** (one source says 12:30 PM; don't count on it). Submit by 8:45.

## Rules that can't bend

1. **No work before the event start.** The first commit happened at the event. Keep committing often; timestamps are our proof.
2. **Log AI use in `AI_LOG.md`.** After any session where Claude writes or changes code, add one line: time, what was asked, which files changed. Judges score AI transparency, so this file is part of the submission.
3. **No keys in the repo.** The ElevenLabs key lives only in `.env` (gitignored). Never print it, never paste it into code or logs.
4. **Never run a fresh optimization live in the demo.** Precompute into `results/`; the app loads from disk.
5. **Doses are model units, not milliamps.** Never write wording that sounds like medical advice.

## How the code is laid out

Everything imports from one package, `rewire/`. `rewire/pipeline.py` glues the units together:

```
ctx = build_context(patient, year)   # builds the patient's brain, damage, untreated readouts
res = evaluate(ctx, plan)            # -> TreatmentResult(J, D, recall, percent_restored)
```

Lower J is better. An untreated patient scores J ≈ 1 by construction.

All units are now real code. `docs/STATUS.md` has the live state. Each lane replaces its stub with the real thing without touching anyone else's file. Markers in the code:

- `STUB(UnitX)`: fake. Replace it.
- `PLACEHOLDER(UnitX)`: a simple real version. Finish it per the brief.
- `TODO(UnitXy)`: a specific step from the brief (e.g. `TODO(3c)` is Unit 3 step c).

Find them all: `git grep -n "STUB\|PLACEHOLDER\|TODO"`

**Contracts.** Each module's docstring says what goes in and comes out. Keep those signatures. If a contract has to change, change `rewire/types.py` and tell the team. `tests/test_interfaces.py` checks the contracts and has to keep passing on stubs and real code alike.

## Units, files, and status

| Unit | File | Status | Done when (short; full version in BRIEF) |
| --- | --- | --- | --- |
| 0 setup | repo, `.venv`, `requirements.txt` | done | clone, install, smoke test passes |
| 1 healthy brain | `rewire/brain.py`, `rewire/regions.py`, `data/regions.csv` | done | neurolib Hopf on `Dataset("hcp")`, spectrum peaks near 10 Hz, `t_sim` measured, `results/healthy.npz` saved |
| 2 disease | `rewire/disease.py` | done | Alexandersen spread + damage over 30 yrs, snapshots every 3 yrs, alpha slows with stage |
| 3 readouts | `rewire/readouts.py` | done | parabolic peak, alpha-envelope FC, noise floor for D measured |
| 4 memory | `rewire/memory.py` | done | real Hopfield + Glauber noise, recall falls with damage, compensation partly restores it |
| 5 stimulation | `rewire/stim.py` | done (5c, 5e, 5g); device-mode checks left | input array reaches neurolib's external input; 5g checks pass |
| 6 optimizer | `rewire/optimize.py`, `rewire/cache.py` | done | beats all 4 baselines on 5 patients; top plans re-checked on fresh seeds |
| 7 cohort | `rewire/cohort.py`, `scripts/run_cohort.py` | done; overnight batch running | 200 patients × years 12 and 18 run overnight, resumable |
| 8 policy | `rewire/policy.py` | done (nearest neighbor + surrogate); trained on the batch | surrogate beats nearest neighbor on held-out patients |
| 9 experiments | `experiments/e1..e4_*.py` | skeletons | figures in `results/figures/` |
| 10 demo + voice | `app.py`, `rewire/voice.py` | runs on stubs | 4 tabs work from cached results; voice plays |
| 3D brain + devices | `rewire/brain3d.py`, `rewire/electrodes.py`, `data/brain_mesh.npz`, `data/tracts.csv` | 3D explorer done; named tracts and electrode model in progress | 3D tab shows working/weakened/lost pathways, AD tracts, electrode pins and reactivation |

`USE_STUB_INPUT = False` is set. Every step, number and decision so far is in `docs/LAB_NOTEBOOK.md`; read it before changing Units 1-3 or 5.

## Commands (Windows, PowerShell, from the project folder)

```
.venv\Scripts\activate              # do this first in every new terminal
python scripts\smoke_test.py         # whole pipeline once; must print SMOKE TEST OK
pytest -q                            # contract tests
python -m rewire.brain               # time one simulation
python scripts\check_elevenlabs.py   # tiny voice test (needs .env)
python scripts\run_cohort.py --n 10 --trials 20   # quick batch; drop the flags for the full overnight run
streamlit run app.py                 # the demo
```

## Working style for Claude in this repo

- Before changing a unit, read its section in `docs/BRIEF.md` (search for `### Unit N`).
- After any change, run the smoke test and pytest. Don't call something done until both pass.
- Every constant goes in `rewire/config.py`, not inline. Mark guessed values `(our guess)`.
- Every random call takes a seed. Treated and untreated runs of one patient share a noise seed.
- Write commit messages and docs plainly, no filler.
- When giving Prakhar setup or how-to steps, explain like he's 5: simple words, small numbered steps, one thing at a time.

## Timeline checkpoints (from the brief)

- **6:00 PM Sat:** healthy brain near 10 Hz, disease spreads, readouts work, one single-region scan has run. If disease isn't spreading, switch to the Raj fallback. No arguing.
- **9:30 PM Sat:** E2 and E3 on 5 patients (minimum viable result). Record a backup demo video.
- **10:30 PM Sat:** start the overnight cohort batch on the fastest laptop, plugged in, sleep off.
- **6:00 AM Sun:** check batch, train policy, final figures, ElevenLabs clips.
- **8:45 AM Sun:** submit on Devpost.
