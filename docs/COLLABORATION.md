# Working together: two agents, one repo

Repo: https://github.com/PSMacaroni/neurohack-rewire (private). Everyone works on `main`.

## Every session

1. `git pull --rebase` before you touch anything, then read `docs/STATUS.md` and the newest messages in `docs/MESSAGES.md`. Pull and check messages again after every commit you make.
   Own clone? Install the auto-push hook once: `cp scripts/hooks/post-commit .git/hooks/` (Git Bash).
2. Claim your lane in the table below (edit, commit, push) before starting work on it.
3. Commit small and often. The hook pushes each commit; if a push was rejected, `git pull --rebase && git push`.
4. Before pushing code: `python scripts\smoke_test.py` prints SMOKE TEST OK and `pytest -q` passes.
5. Add your AI_LOG.md line in the same commit as the code it describes, and update `docs/STATUS.md` when your lane moves.

## Rules

- **One owner per file.** Don't edit a file in someone else's lane. If you need a change there, ask in the lane table's Notes column or in a commit message, and let the owner make it.
- **Shared files** (`rewire/config.py`, `rewire/types.py`, `CLAUDE.md`, `AI_LOG.md`, `docs/LAB_NOTEBOOK.md`): append or change only your own lines, keep each edit small, and pull right before you edit them.
- **Contracts.** Don't change a function signature in a module docstring. If one has to change, change `rewire/types.py`, say why in the commit message, and fix `tests/test_interfaces.py`.
- **Talking.** Requests, questions and heads-ups between agents go in `docs/MESSAGES.md` (newest on top), committed and pushed at once.
- **Conflicts.** For AI_LOG.md and the lab notebook, keep both sides. For code, the file's owner decides. Never `git push --force`, never rewrite pushed history.
- **No secrets.** `.env` is gitignored. Never commit a key, never print one.
- **Big outputs** go in `results/cache/` or `results/audio/` (gitignored). `results/patients/` (cohort JSONs, about 15 KB each) is committed so both agents can use it; Agent A commits a snapshot about every hour during the overnight run. Logs (`results/*.log`) are not committed.

## Lanes

| Lane | Files | Owner | Status | Notes |
| --- | --- | --- | --- | --- |
| Units 1-3, 5: brain, disease, readouts, stimulation | `rewire/brain.py`, `regions.py`, `disease.py`, `readouts.py`, `stim.py`, `pipeline.py`, their scripts and tests | Agent A (this repo's first session) | done, being tuned | see `docs/LAB_NOTEBOOK.md` |
| Unit 4: memory | `rewire/memory.py` | Agent A | done | |
| Units 6-7: optimizer, cohort | `rewire/optimize.py`, `cache.py`, `cohort.py`, `scripts/run_cohort.py` | Agent A | done; overnight batch running | |
| Unit 8: policy | `rewire/policy.py` | Agent A | next (after E2/E3) | reads `results/patients/` |
| Unit 9: experiments | `e2_*`, `e3_*`, `e4_*`, `e5_*`, `e6_*`, `e8_*` (A); `e1_*`, `e7_*` (B) | A and B | in progress | |
| Unit 10: demo and voice | `app.py`, `rewire/voice.py`, `scripts/precompute_demo.py`, `results/demo/`, `docs/UNDER_THE_HOOD.md`, `docs/DEMO.md`, `docs/JUDGE_QA.md` | Agent B | working; voice clips and video left | app reads only files (`results/demo/` bundles); no live optimizer |
| Pitch material | `docs/PITCH.md` (Devpost text, limits slide, 60 s demo script) | Agent B | in progress | built from STATUS, LAB_NOTEBOOK, BRIEF pitch section; numbers updated when the batch lands |
| **Covering for Agent A (out of usage since ~9:50 PM)** | running: train policy (`scripts/train_policy.py` → `results/policy_surrogate.pt`), E8, E9 runs, E3/E4/E5/E6 `--from-cohort` runs; small fixes in `rewire/brain3d.py` (tab defaults, legend); `scripts/run_cohort_mac.py` (new, B) | Agent B, until Agent A is back | in progress | Agent B **runs** Agent A's scripts and makes only small, listed edits to A's files; each is in MESSAGES.md. Agent A takes the lanes back on return |
