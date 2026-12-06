# Running the demo (Mac, Agent B's laptop)

The demo reads precomputed files: it never runs an optimization, so it starts in seconds and needs no internet.
Two exceptions: the 3D tab's optional "Stimulate" buttons run one simulation each (a few seconds), and a briefing
that has no saved clip shows as text (or, with a key, is made on the spot). **Saved voice clips (no key needed):** the
sidebar introduction, and patients 46 and 14 at year 24 in all three versions (clinician, patient or caregiver,
Spanish), in `results/audio/`.

## Start it

1. Open **Terminal** (press Cmd+Space, type `Terminal`, press Return).
2. Go to the project folder. Copy this line, paste it, press Return:
   ```bash
   cd ~/Downloads/neurohack-rewire-main
   ```
3. Start the app:
   ```bash
   .venv/bin/streamlit run app.py
   ```
4. A browser tab opens at **http://localhost:8501**. If it doesn't, open that address yourself.
5. To stop it: click the Terminal window and press **Ctrl+C**.

## Before judges arrive (2 minutes, once)

The first view of each tab computes and caches a few things (the 3D brain takes 6-12 s the first time per patient).
After starting the app, click through every tab once on **Patient 46** (the default), then come back to
**1 · 3D brain**. After that everything opens in about a second.

## Click path for judges (about 60 seconds)

1. **1 · 3D brain** (opens first): the glass brain with its named tracts and signals flowing along them. Press
   **Orbit** on the figure. Open **Play the decline: years 0 to 30**, tick **Show the animation**, press **Play
   decline** (the camera orbits while amyloid, then overactivity, then tau spread and the tracts fade). Flip
   **Compare with healthy** at year 24 (same brain at year 0 on the left). Then **Highlight one tract** → uncinate
   fasciculus, and highlight a region for its card (amyloid, tau, pathways % of healthy, scalp reach).
2. **Sidebar:** pick a patient for the other tabs. Patient 46 has a clear two-target plan.
3. **2 · Patient:** drag the year slider from 0 to 30. Amyloid spreads, then tau (memory regions ringed in white); activity rises, then fails; the rhythm slows. Scroll down: the major pathways losing strength, and **Inside the memory network** (one memory, neuron by neuron).
4. **3 · Treat:** keep year 24, press **Recommend a plan**. Scroll to **One memory, before and after** (patient 46: 70 → 17 neurons wrong), flip **Show the electrodes on the head (3D)**, open **Why this target?**. Then **Ask the learned policy** (once the policy is trained).
5. Scroll to **Spoken briefing**, pick *Patient or caregiver*, press play.
6. **4 · Compare:** this patient's plan vs the 4 one-size-fits-all options, every patient side by side, then the result across patients.
7. **5 · Under the hood:** limits, the evidence (one figure per experiment), and the AI use log.

## Add the ElevenLabs key (only to make new clips)

Not needed for the demo: the clips above are already committed. Only for briefings of other patients or stages:

1. In Terminal, in the project folder, run:
   ```bash
   cp .env.example .env
   ```
2. Open the file:
   ```bash
   open -e .env
   ```
3. Paste the key right after `ELEVENLABS_API_KEY=` (no spaces, no quotes). Save with Cmd+S and close it.
4. Make the voice clips for the demo patients in advance. ElevenLabs charges per character (the free tier is
   about 10,000 a month), so start with the clips the demo uses. This line makes the year-24 briefings for
   patients 46 and 14 (about 2,600 characters) and prints the cost before it starts:
   ```bash
   .venv/bin/python scripts/precompute_demo.py --voice-only --voice-ids 46 14 --voice-years 24
   ```
   The sidebar's 30-second spoken introduction is made first.
   Dropping `--voice-ids` and `--voice-years` makes every clip, still stopping at 8,000 new characters
   (`--voice-budget` changes that). In the app, any briefing without a clip gets a Play button that makes
   it on the spot (a few seconds, then cached).
   The key stays in `.env`, which git ignores. Never paste it into chat or a file that gets committed.

## If something goes wrong

- **No sound:** check the laptop volume and that you're on patient 46 or 14 at year 24 (the stages with saved
  clips). The full briefing text is always on screen; read it out if needed.
- **The app won't start or freezes:** play the backup video (script in `docs/PITCH.md`).
- **"No demo data yet":** run `.venv/bin/python scripts/precompute_demo.py` (about 1 minute per patient).

## Refreshing the data (Agent B does this; listed so anyone can)

```bash
git pull --rebase --autostash
```

```bash
.venv/bin/python scripts/precompute_demo.py --workers 4
```

The second command rebuilds `results/demo/` from the newest results: overnight cohort plans for test patients
beat E3 plans, and the learned policy's plan gets scored too once `results/policy_surrogate.pt` exists.
