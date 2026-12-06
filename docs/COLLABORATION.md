# Working together: two agents, one repo

Repo: https://github.com/PSMacaroni/neurohack-rewire (private). Everyone works on `main`.

## Every session

1. `git pull --rebase` before you touch anything, then read `docs/STATUS.md`.
   Own clone? Install the auto-push hook once: `cp scripts/hooks/post-commit .git/hooks/` (Git Bash).
2. Claim your lane in the table below (edit, commit, push) before starting work on it.
3. Commit small and often. The hook pushes each commit; if a push was rejected, `git pull --rebase && git push`.
4. Before pushing code: `python scripts\smoke_test.py` prints SMOKE TEST OK and `pytest -q` passes.
5. Add your AI_LOG.md line in the same commit as the code it describes, and update `docs/STATUS.md` when your lane moves.

## Rules

- **One owner per file.** Don't edit a file in someone else's lane. If you need a change there, ask in the lane table's Notes column or in a commit message, and let the owner make it.
- **Shared files** (`rewire/config.py`, `rewire/types.py`, `CLAUDE.md`, `AI_LOG.md`, `docs/LAB_NOTEBOOK.md`): append or change only your own lines, keep each edit small, and pull right before you edit them.
- **Contracts.** Don't change a function signature in a module docstring. If one has to change, change `rewire/types.py`, say why in the commit message, and fix `tests/test_interfaces.py`.
- **Conflicts.** For AI_LOG.md and the lab notebook, keep both sides. For code, the file's owner decides. Never `git push --force`, never rewrite pushed history.
- **No secrets.** `.env` is gitignored. Never commit a key, never print one.
- **Big outputs** go in `results/cache/`, `results/patients/` or `results/audio/` (gitignored). Commit only small results the demo or docs need (figures, CSV summaries, `healthy.npz`).

## Lanes

| Lane | Files | Owner | Status | Notes |
| --- | --- | --- | --- | --- |
| Units 1-3, 5: brain, disease, readouts, stimulation | `rewire/brain.py`, `regions.py`, `disease.py`, `readouts.py`, `stim.py`, `pipeline.py`, their scripts and tests | Agent A (this repo's first session) | done, being tuned | see `docs/LAB_NOTEBOOK.md` |
| Unit 4: memory | `rewire/memory.py` | Agent A | done | |
| Units 6-7: optimizer, cohort | `rewire/optimize.py`, `cache.py`, `cohort.py`, `scripts/run_cohort.py` | Agent A | in progress | fresh-seed recheck, sanity filter, parallel runner |
| Unit 8: policy | `rewire/policy.py` | open | NN real, surrogate stub | |
| Unit 9: experiments | `experiments/e2_*.py`, `e3_*.py` (A); `e1_*.py`, `e4_*.py` open | Agent A for E2, E3 | in progress | |
| Unit 10: demo and voice | `app.py`, `rewire/voice.py`, `docs/UNDER_THE_HOOD.md`, `data/region_coords.csv` | Agent B | in progress | app loads results from disk; no live optimizer |
