# Submitting on Devpost (do this by 8:45 AM Sunday)

Simple steps, one at a time. Everything you need to copy is in `docs/PITCH.md`; every picture is in `docs/img/`.

## Before you start (5 minutes)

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
   What we learned, What's next), copy the matching section from `docs/PITCH.md`. Skip any line that still has
   a ⟨fill⟩ mark. Agent B fills them in from the final results early in the morning.
5. **Built with:** copy the "Built with" line (python, numpy, scipy, numba, neurolib, optuna, pytorch, pandas,
   streamlit, altair, plotly, matplotlib, nilearn, elevenlabs, claude-code).
6. **"Try it out" links:** the GitHub repo URL.
7. **Video demo link:** the YouTube link from step 2 above.
8. **Image gallery:** upload, in this order, `docs/img/1_3d_brain.jpg`, `2_patient.jpg`, `3_treat.jpg`,
   `6_memory_before_after.jpg`, `7_device_on_head.jpg`, `4_compare.jpg`, `5_under_the_hood.jpg`.
9. **Track / prizes:** choose **Implementation & Design**, and opt in to **Best Use of ElevenLabs**.
10. **AI use disclosure** (if Devpost or the organizers ask): copy "AI use disclosure" from `docs/PITCH.md`
    and link `AI_LOG.md` in the repo.
11. **Team members:** make sure everyone on the team is added.
12. Press **Submit**. Then open the public project page and check the video and pictures show.

## If something goes wrong

- **Devpost won't take the video:** paste the YouTube link in the story text instead, and upload the
  pictures anyway.
- **The app won't start during judging:** play the video (`results/video/rewire_demo.mp4`).
- **A judge asks something hard:** `docs/JUDGE_QA.md` has short, honest answers.
