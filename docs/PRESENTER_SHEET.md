# Presenter sheet: learn this one page

Slides: https://claude.ai/artifact/MaKwhnBReeJ7PBdMd2eG5V (speaker notes on every slide). Full script: `docs/PITCH.md`.
Full answers: `docs/JUDGE_QA.md`. Before judging: restart the app fresh (`streamlit run app.py`), pick **Patient 46**, year 24.

## The 3 minutes

| Time | Slide | Do | Say (short version) |
| --- | --- | --- | --- |
| 0:00 | Cover, Problem | | Every Alzheimer's brain breaks differently, but stimulation trials give everyone the same treatment, and results come out mixed. What if a model of *your* brain picked the treatment? |
| 0:20 | Pipeline | switch to app | A simulated brain: 80 regions wired like a real human connectome. |
| 0:25 | Brain | tab 1: Play the decline, Compare with healthy, highlight uncinate | Watch the pathways as Alzheimer's spreads over 30 years: green working, orange weakened, red lost. |
| 0:50 | Disease | tab 2: drag year 0 → 30 | Hyperactive first, then the rhythm slows from 10.5 to 8.6 hertz, and memory fails. |
| 1:00 | Plan | tab 3: Recommend; memory grid; electrodes 3D; ~10 s patient voice | The optimizer tried hundreds of plans. Here's its pick. One memory: 70 of 200 neurons wrong untreated, 17 with the plan. And here it is as real electrodes. |
| 1:40 | Results, Two patients | tab 4 | 30 held-out patients: 5.9% vs 1.7% at year 18; beats every fixed plan in 30 of 30 at year 24, through memory: recall 0.30 → 0.42. A real montage keeps 77–98% of the benefit. |
| 2:20 | Robust, Delivery | | Halve or double every guessed constant: the late-stage plan still wins 10 of 10. A policy trained on 140 patients plans in milliseconds instead of six minutes. *(Cut this line first if long.)* |
| 2:45 | Limits, Close | tab 5 (optional) | A simulation; the memory link is an assumption; model units, not milliamps. AI use is logged. **Every brain breaks differently. Its treatment plan should too.** |

## Ten answers in one line each

1. **Real patients?** No. Simulated, one public connectome, 200 simulated patients. A hypothesis generator, not a treatment.
2. **Milliamps?** Model units. Real doses need each head's anatomy; the 2 mA montage is illustrative.
3. **Effect size?** Small (a few %), consistent, and every chart shows the noise band.
4. **Year 24, rhythm barely moves?** The plan works through memory: recall 0.30 → 0.42 (patient 46: 0.33 → 0.55).
5. **Overfitting?** Searched on one noise seed, scored on 3 it never saw; E3 patients held out.
6. **Guessed constants?** E7: halve/double each, 10 of 10 still win at year 24. The exact region moves, the strategy holds.
7. **vs Luppi 2026?** They compared 6 fixed montages at one dose on 10 patients; we search the whole space and learn across 200.
8. **Policy?** Year 24: 9 ms, J 0.850 vs 0.839 for the 6-minute search. Year 18: it doesn't help yet, and we say so.
9. **AI use?** Two Claude Code agents wrote the code, every session in `AI_LOG.md`; people chose the science and checked the numbers. No AI writes text at runtime.
10. **Why ElevenLabs?** Older patients and caregivers: a spoken plain-words briefing, clinician/patient/Spanish, from a checkable template.

## If something breaks

- App slow or stuck: stay on the slide, it shows the same thing. Backup video: https://youtu.be/3okcPueOHh8
- Voice won't play: the clips are cached in `results/audio/`; say the line yourself and move on.
- Never run a new optimization live; everything loads from disk.
