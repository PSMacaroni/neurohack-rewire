# Submitting on Devpost (starts 7:00 AM Sunday, after the code freeze at 6:40)

Checked on Devpost at 1:36 AM: **submissions close Sun Dec 6, 1:00 PM CST**; winners at 6:00 PM. We start at **7:00 AM**
(Prakhar's call), after the app is final and the video re-recorded, which still leaves a big margin. Devpost also says: **"you must present this to judges
to qualify for prizes"**, so someone has to be there to demo it live. Judging: Functionality, Usability, Potential
Impact, AI Transparency. The repo history was scanned at 1:36 AM: no `.env` file and no API key was ever committed,
so making it public is safe from that side.

Simple steps, one at a time. Everything you need to copy is in `docs/PITCH.md`; every picture is in `docs/img/`.

## Before you start (5 minutes)

0. **The voice (for the ElevenLabs prize).** Without the ElevenLabs key the app shows the briefing as text only,
   and the "Best Use of ElevenLabs" entry has nothing to hear. On this Mac: in the project folder, copy
   `.env.example` to `.env`, open `.env`, paste the key after `ELEVENLABS_API_KEY=`, save. Never paste the key
   in chat or a file that gets committed. Then make the clips once (needs internet, about a minute):
   ```bash
   .venv/bin/python scripts/precompute_demo.py --voice-only --voice-ids 46 14 --voice-years 24
   ```
   Then commit the clips (audio of our own text, no key inside) so the other laptop plays them too:
   ```bash
   git add results/audio && git commit -m "Voice clips for the demo"
   ```
1. **Make the GitHub repo visible to judges.** It is private now, so judges can't open the code or the README.
   Either make it public (github.com/PSMacaroni/neurohack-rewire → **Settings** → bottom of the page → **Change
   visibility** → **Public**), or ask the organizers how judges get access. Check that `.env` (the ElevenLabs
   key) is **not** in the repo first; it shouldn't be, because git ignores it.
2. **Put the backup video online.** Devpost wants a link, not a file. Upload `results/video/rewire_demo.mp4`
   to YouTube as **Unlisted** (youtube.com → Create → Upload video → Visibility: Unlisted). Copy the link.
3. **Open the app once** (`docs/DEMO.md`) to make sure it starts, in case judges want a live look.

## On Devpost

1. Go to the NeuroHack Fall 2026 page on Devpost → **Enter a submission** (or **Edit project** if it exists).
2. **Project name:** Rewire. **Tagline:** copy the tagline line from `docs/PITCH.md`.
3. **Thumbnail / cover image:** upload `docs/img/cover.jpg`.
4. **Story sections:** for each heading (Inspiration, What it does, How we built it, Challenges, Accomplishments,
   What we learned, What's next), copy the matching section from `docs/PITCH.md`. All numbers there are final.
5. **Built with:** copy the "Built with" line (python, numpy, scipy, numba, neurolib, optuna, pytorch, pandas,
   streamlit, altair, plotly, matplotlib, nilearn, elevenlabs, claude-code).
6. **"Try it out" links:** the GitHub repo URL.
7. **Video demo link:** the YouTube link from step 2 above.
8. **Image gallery:** upload, in this order, `docs/img/8_healthy_vs_year24.jpg`, `1_3d_brain.jpg`, `2_patient.jpg`,
   `3_treat.jpg`, `6_memory_before_after.jpg`, `7_device_on_head.jpg`, `4_compare.jpg`, `9_two_patients.jpg`,
   `5_under_the_hood.jpg`.
9. **Track / prizes:** choose **Implementation & Design**, and opt in to **Best Use of ElevenLabs**.
10. **AI use disclosure** (if Devpost or the organizers ask): copy "AI use disclosure" from `docs/PITCH.md`
    and link `AI_LOG.md` in the repo.
11. **Team members:** make sure everyone on the team is added.
12. Press **Submit**. Then open the public project page and check the video and pictures show.

## Live judging (needed for prizes)

1. Laptop plugged in. **Start the app fresh** shortly before judging (stop any old one with Ctrl+C, then
   `.venv/bin/streamlit run app.py`), so it surely runs the final code; open tab 1 once to warm it up
   (`docs/DEMO.md`, "Before judges arrive"). Patient 46, year 24.
2. Follow `docs/DEMO.md` (about 3 minutes). Video `results/video/rewire_demo.mp4` open in another window as backup.
3. Hard questions: `docs/JUDGE_QA.md`. Say "model units, not a dose; not medical advice" whenever mA comes up.

## If something goes wrong

- **Devpost won't take the video:** paste the YouTube link in the story text instead, and upload the
  pictures anyway.
- **The app won't start during judging:** play the video (`results/video/rewire_demo.mp4`).
- **A judge asks something hard:** `docs/JUDGE_QA.md` has short, honest answers.
