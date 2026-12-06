# Rewire study guide (the simple version)

**Part A** is what you MUST know. If you only have 10 minutes, read Part A and nothing else.
**Part B** explains each piece with everyday comparisons.
**Part C** is for when a judge asks something hard.

---

# PART A: The must-knows

## A1. What we built, in one breath

> We built a **computer model of a brain getting Alzheimer's**, and a program that **tries hundreds of brain-stimulation plans on that model** and picks the best one **for that specific brain**.

That's it. Everything else is detail.

## A2. Why it matters (the problem)

- Doctors are testing **brain stimulation** for Alzheimer's: gentle electricity or magnets aimed at part of the brain.
- In a trial, **everyone gets the same treatment**: same spot, same strength.
- Results are **mixed**: it helps some people and not others.
- Our guess: **every brain gets damaged differently**, so every brain might need a **different plan**.

## A3. The 5 numbers to memorise

| Number | What it means |
| --- | --- |
| **80** | regions in our model brain |
| **30 of 30** | late in the disease, our personal plan beat every one-size-fits-all plan for all 30 test patients |
| **70 → 17** | for patient 46: neurons getting a memory wrong, before → after our plan (out of 200) |
| **0.30 → 0.42** | memory score across the 30 test patients, untreated → with our plan (healthy is 0.93) |
| **9 ms vs 6 min** | our trained AI shortcut gives a plan in 9 milliseconds; the full search takes about 6 minutes |

## A4. The 4 things you must say honestly (judges love this)

1. **It's a simulation, not real patients.** No real patient data.
2. **The effects are small** (a few percent), but they're **consistent**.
3. **Strengths are "model units", not milliamps.** This is **not medical advice** and not a real dose.
4. **It's a hypothesis generator**: it suggests what to test first. It's not a prescription.

## A5. AI use (part of the judging)

- **Two Claude Code AI agents** wrote most of the code. **We** chose the science, checked the numbers and decided what went in.
- Every AI session is written down in **`AI_LOG.md`**.
- **No AI runs inside the app.** The spoken briefing is a fill-in-the-blanks template; ElevenLabs only reads it aloud.

## A6. Why ElevenLabs (for the ElevenLabs prize)

- Patients and their caregivers are often older and **won't read a chart**. So the app **reads the result out loud**.
- Three versions:
  - **for doctors** (technical)
  - **for patients/caregivers** (plain words)
  - **in Spanish**
- The clips are saved, so they play even without internet.

## A7. The demo in 6 clicks (Patient 46, year 24)

1. **Tab 1 · 3D brain:** press **Play the decline**. "Green = working, orange = weakened, red = lost."
2. **Tab 2 · Patient:** drag the **year slider 0 → 30**. "The disease spreads, the rhythm slows, memory fails."
3. **Tab 3 · Treat:** press **Recommend a plan**. Read the plan out loud. Point at the memory picture: **70 → 17**.
4. Same tab: turn on **Show the electrodes on the head (3D)**. "This is how a real 2-electrode device could deliver it."
5. Same tab: play ~10 seconds of the **Patient or caregiver** voice.
6. **Tab 4 · Compare:** "Our plan vs the one-size-fits-all plans, and two patients getting different plans."

---

# PART B: How it works, explained simply

## B1. The brain model: "80 swings connected by rubber bands"

- We split the brain's outer layer (the **cortex**) into **80 regions**.
- Each region is a tiny equation that **goes up and down in a rhythm**, like a **swing**. Scientists call it a **Hopf oscillator**.
- The regions are connected using a real map of how human brain regions are wired, the **connectome** (from the Human Connectome Project). Think of it as **rubber bands between the swings**: when one swings, it tugs on the others.
- Together they make a rhythm at about **10 beats per second (10 Hz)**. That's the **alpha rhythm**, the brain's main "resting hum". Real healthy brains hum at about 10 Hz too.

## B2. The disease: "two kinds of rust spreading along the wires"

- Alzheimer's involves two harmful proteins, **amyloid** and **tau**. In our model they **spread along the connections over 30 years**, like rust creeping along wires.
- **Amyloid comes first** and makes regions **too excited**, like a swing being pushed too hard.
- **Tau comes later** and makes regions **go quiet** and **weakens the connections**: the rubber bands go slack.
- We copied the spreading rules from a published paper (Alexandersen et al. 2023).
- What happens in the model (and matches real Alzheimer's):
  - The hum **slows down**: 10.5 → 8.6 Hz.
  - Brain activity **goes up first, then crashes**.
  - **Memory fails**: the score drops from 0.95 to 0.13.

## B3. How we measure "healthy": the score D

- We compare the sick brain's rhythm to a healthy brain's rhythm and get one number, **D = distance from healthy**.
- An **untreated sick brain = 1**. A **healthy brain ≈ 0.1**. Lower is healthier.
- **"% restored"** = how much of the way back to healthy a plan got us. 0% = no help, 100% = fully healthy.

## B4. Memory: "200 light bulbs that remember a pattern"

- The memory model (a **Hopfield network**) is **200 neurons**, like **200 light bulbs**. It stores **20 patterns** (20 "memories").
- When you show it a fuzzy version of a pattern, it tries to **fill in the rest**. That's **recalling** a memory.
- **Tau cuts the wires between bulbs**, so it fills in the pattern wrong more often.
- In the app's memory picture each square is one bulb: **blue = right, orange = wrong**.
- Stimulating the memory area gives the remaining wires a boost, so recall improves (patient 46: **70 wrong → 17 wrong**).

## B5. A stimulation plan: "where, which way, how hard, what beat"

A plan picks up to **2 spots**. For each spot:
1. **Where:** which region.
2. **Which way:** **excite** (turn it up) or **calm** (turn it down).
3. **How hard:** a strength in model units.
4. **What beat:**
   - **steady:** a constant push
   - **10 Hz:** a rhythmic push at the brain's hum
   - **40 Hz:** a fast push, like the "40 Hz" therapy people are testing

Patient 46's plan: **excite the left and right inferior temporal gyrus (a memory-related area on the sides of the brain) at 10 Hz**.

## B6. The score J: "the golf score"

- Every plan gets a score called **J**. Like golf, **lower is better**.
- **Untreated = 1.** A plan with J under 1 helped.
- J = how far from healthy + a small **penalty for using a lot of stimulation** − a **bonus if memory improves**.
- The penalty matters because a plan shouldn't zap harder than it needs to. **"Do nothing" is always an option.** If nothing beats it, the app says so.

## B7. The optimizer: "a smart trial-and-error machine"

1. First it **tries every region on its own** (the "region scan") and keeps the **best 15**.
2. Then it uses a **smart search** (Bayesian optimization, with a tool called **Optuna**). It's like a chef tasting soup: after each try it learns what's working and tries more of that. It tests **hundreds of plans** per patient in about **6 minutes**.
3. **Fair testing:** the simulation has a bit of randomness, like rolling dice. A plan can look great just from a lucky roll. So we **re-test the winning plans with new dice rolls it never saw**. That's how we know the result is real, not luck.

## B8. 200 simulated patients and a "test group"

- We made **200 different fake patients** by changing how fast and where the disease spreads.
- We split them like school:
  - **140 to learn from** (training)
  - **30 to fine-tune on** (validation)
  - **30 for the final exam** (test)
- The **final-exam 30 were never seen during learning**, so results on them are fair. When we say "30 of 30", it's these.

## B9. The learned policy: "the AI shortcut"

- The full search takes ~6 minutes per patient. We trained a **small neural network** on the 140 training patients so it can **guess a good plan in 9 milliseconds**.
- **Honest result:**
  - **Late disease (year 24):** almost as good as the full search, and it beats no treatment for all 30 test patients.
  - **Earlier (year 18):** it **doesn't help yet**. The app says so.

## B10. The device: "turning the plan into real electrodes"

- Real stimulation (called **tDCS**) uses **two electrodes on the scalp**: a **+** one and a **−** one.
- Our program picks the **standard electrode spots** (named like **T9** and **T10**, on the sides of the head) that best reach the plan's targets.
- Patient 46: **T9 → T10**, reaching **96%** of the targets.
- Across test patients, this simple 2-electrode setup keeps **77–98%** of the benefit.
- The milliamps shown are **illustrative only**.

---

# PART C: If a judge asks something hard

## C1. The experiments, in one line each

You don't need to memorise these. Know they exist and the big ones (E1, E3, E7, E8, E9).

- **E1: Does our disease act like real Alzheimer's?** Yes: the hum slows (10.5 → 8.6 Hz), activity goes up then crashes, memory drops (0.95 → 0.13).
- **E2: Which single spot helps most?** The "try every region alone" scan.
- **E3: Personal plan vs one-size-fits-all (the main result).**
  - Earlier (year 18): **5.9% vs 1.7%** restored.
  - Later (year 24): our plan wins for **30 of 30** patients, mostly by helping memory (**0.30 → 0.42**).
  - The statistics say this isn't chance (p < 0.001).
- **E4: Is each plan really personal?** Earlier in the disease, all 30 patients got a different target than an "average brain" would. Later, targets get more similar (the memory area), but the side and beat still differ.
- **E5: Could you just stimulate the "busiest" regions?** No. How connected a region is barely predicts whether stimulating it helps. So you need the simulation.
- **E6: Does the best plan change over time?**
  - Earlier: fix the rhythm, with a different spot for each patient.
  - Later: boost the memory area at 10 Hz.
- **E7: What if our guessed numbers are wrong?** We doubled and halved each guess. The late-stage plan still won **10 of 10** every time.
- **E8: Does the AI shortcut work?** 9 ms vs 6 minutes. Good late in the disease, not yet early.
- **E9: Could a real device do it?** A simple 2-electrode setup keeps 77–98% of the benefit.

## C2. Tough questions with short answers

- **"Is this tested on real people?"** No. It's a simulation. It's a way to pick what to test in real people first.
- **"Why not milliamps?"** Real doses depend on each person's skull and head shape. We'd need head scans and current-flow software (like SimNIBS) for that.
- **"The effects look tiny."** They are small, and we show that. The point is they're **consistent**: 30 of 30 patients. We also draw the "noise band" on every chart, so you can see what's real and what's random.
- **"Couldn't you have just gotten lucky?"** We re-tested every plan with fresh randomness it never saw, and the 30 test patients were never used for training.
- **"Some of your numbers are guesses?"** Yes, and they're marked. We tested halving and doubling each one (E7). The main result held.
- **"How is this different from Luppi et al. 2026?"** They compared just 6 fixed electrode setups at one strength on 10 real patients. We search **every** option (spot, direction, strength, beat) and learn across 200 patients.
- **"Why no hippocampus?"** Our brain map only covers the outer layer (cortex). We use nearby cortex regions as stand-ins for the memory system.
- **"What's next?"**
  - Real patients' brain scans.
  - Real dose modelling.
  - A proper memory circuit.
  - Checking our predictions against real trial results.

## C3. Words you might hear

| Word | Simple meaning |
| --- | --- |
| Cortex | The wrinkly outer layer of the brain |
| Connectome | A map of how brain regions are wired together |
| Alpha rhythm | The brain's ~10 Hz resting hum; it slows in Alzheimer's |
| Amyloid / tau | The two harmful proteins in Alzheimer's (amyloid first, tau later) |
| Hopfield network | A simple model of memory that fills in patterns |
| tDCS | Gentle steady electricity through scalp electrodes |
| tACS | The same, but rhythmic (our 10 / 40 Hz) |
| TMS | Stimulation with magnets |
| Montage | Where the electrodes go on the head |
| Precuneus / DLPFC | Popular one-size-fits-all targets (we compare against them) |
| Held-out / test patients | Patients the program never learned from: the fair exam |
| p < 0.001 | If there were really no difference, a result this strong would happen less than 1 time in 1000 |
| Model units | Our made-up strength scale. NOT milliamps |

---

## Links

| What | Link |
| --- | --- |
| Devpost | https://devpost.com/software/1582463 |
| Video | https://youtu.be/r4XyBSwyk1Y |
| Code | https://github.com/PSMacaroni/neurohack-rewire |
| Slides | https://claude.ai/artifact/MaKwhnBReeJ7PBdMd2eG5V |
| 3-minute script | `docs/PRESENTER_SHEET.md` |
