# NeuroHack: Rewiring Memory Pathways in Alzheimer's — Research Brief

Dec 5, 2026 · @Prakhar

## The idea

We build a simulated brain that develops Alzheimer's, then train an ML model to decide where to stimulate and how strongly so the damaged memory network works again. It is a working small version of a 20-year vision: stimulation therapy picked for each patient by a model of their own brain.

The project has three stacked parts:

1. **Disease model.** Amyloid and tau damage the network over time: synapses weaken, hub regions get overactive and then degrade, memory recall drops.
2. **Brain simulator.** A whole-brain network (about 80 regions wired by a real human connectome) plus a small memory circuit for recall. The disease model plugs into its parameters.
3. **Treatment optimizer.** An ML layer that tries stimulation plans on the simulated patient (which region, what frequency, how much current, when) and learns which plan restores normal activity and recall with the least stimulation.

The theme is "Rewiring Pathways", and the pitch is literal: we use a model to find which pathways to push, and how hard, to bring memory back.

## Event facts: what the Discords and Devpost actually say

Checked Dec 5 around 12:20 PM in both servers you're in (NeuroHack Fa26 and NeuroTechX@UIUC) and on the Devpost pages. The short version: there is no hardware, dataset, compute or API credit on offer. Everything we need is open software and published equations, so nothing here blocks the plan.

### Day 1 schedule (NeuroTechX #announcements)

| Time | What |
| --- | --- |
| 10–11 AM | Check-in |
| 11 AM–12 PM | Idea approval |
| 12–2 PM | Work time, office hours |
| 2:15 PM | Lunch (free pizza) |
| 2:30–3:30 PM | Guest speaker (Dr. Gribkova) |
| 4–6 PM | Work time, office hours |

Room 143 in the Armory. Enter through the door closest to the ice arena; the east entrance elevator lets out right by the room. No Day 2 schedule has been posted yet.

### Rules that matter for us

- **Theme:** "Rewiring Pathways: Innovative Neuroscience." The FAQ asks teams to imagine what neuroscience and neurotech could look like 20 years from now. Our pitch (model-picked stimulation for each patient's brain) fits that word for word.
- **Team size:** 1 to 4 people. This replaces the 3-person cap from the spring event.
- **Who can join:** any UIUC student, any major or year.
- **No early work:** you can only start building once the event begins. A project found to have started early can be disqualified. The research brief is reading, not code, but write every line of code during the event and keep the git history as proof.
- **AI is allowed, but the extent has to be disclosed.** AI Transparency is also one of the four judging criteria. See the AI transparency note below, and keep a running log.
- **Idea approval comes first.** Devpost says the idea "MUST BE APPROVED BY US" before you build. Approval was scheduled for 11 AM–12 PM. If you haven't gotten a yes yet, get one before anything else.
- **You must present to the judges** to qualify for any prize.

### Prizes and judging (Devpost)

- Seven prizes, all non-cash, with no values listed: 1st and 2nd in Implementation & Design, 1st and 2nd in Theory & Research, Best Use of ID8, Best Use of ElevenLabs, and Best Use of TBA.
- Judging criteria: Functionality, Usability, Potential Impact, AI Transparency. No weights are given.
- Judge listed on Devpost: Moukthika Nellutla (NeuroTechX@UIUC).
- ElevenLabs is the event's sponsor ("NeuroHack (sponsored by ElevenLabs)"). That makes the ElevenLabs prize the cheapest extra prize to aim for. Unit 10 adds a voice layer for it.
- ID8 is still unexplained. It isn't named anywhere on Devpost's resources page or in either Discord, and a web search found nothing.

### What we get access to

- **Hardware, datasets, compute, API credits:** none announced. The Devpost resources page has only empty headings.
- **People:** office hours during both work blocks, plus #help-desk and #mentor-support on the NeuroHack server (empty so far). The guest talk at 2:30 is our one chance to put the memory-layer questions to Dr. Gribkova.
- **NeuroHack server:** #announcements, #rules, #event-schedule and #resources have no posts yet. #faq, #introductions and #general-chat are locked for your role. #team-formation exists if you want a fourth teammate. There are no scheduled server events.
- **Slides or presentations:** none posted in either server.
- **Food:** pizza at lunch.

### Conflicts to clear up with organizers today

1. **Deadline.** The Devpost rules page says Dec 6 at 9:00 AM CST. The earlier event page said submissions run until Dec 6 at 12:30 PM. Plan for 9:00 AM until someone confirms.
2. **Places.** The rules page says "1st to 3rd place for our two tracks," but the prize list shows only 1st and 2nd.
3. **ID8.** What is it, and what counts as "Best Use of ID8"?
4. **ElevenLabs.** Is there an API key or credits for participants, or do we use the free tier?
5. **Presentation format.** Length, live demo or slides, and when on Day 2.
6. **Open-source code.** Confirm that pip libraries (neurolib, Optuna) and equations copied from papers are fine. They should be, since the rule is about our own project code.

## Idea approval: the 30-second version

If you haven't been approved yet, say this to an organizer:

> "Implementation & Design track. We're building a simulated human brain that develops Alzheimer's over 30 years, using published amyloid and tau spreading models on a real connectome. Then we use machine learning to search for the brain stimulation plan, which regions, how strong, excite or calm, that best restores normal brain rhythms and memory recall for each simulated patient. We compare it to one-size-fits-all treatments from real trials, like 40 Hz stimulation. The 20-year vision: stimulation therapy picked by a model of your own brain. All code is written here; we use open-source libraries and published equations."

Expect these follow-ups:

- **"Is this medical advice?"** No. It generates hypotheses in simulation; nothing is tested on people.
- **"Did you start early?"** We read papers beforehand. The code starts today, and the git history shows it.
- **"Where's the neurotech?"** Brain stimulation (tDCS, TMS, DBS) is neurotech. We're designing how to aim it.

## Alzheimer's models to build on

The best model to copy is Alexandersen et al. (2023). It spreads amyloid and tau over a real human connectome for 30 simulated years and turns the damage into brain-rhythm changes you can measure. Three older families of models fill in the memory and spread pieces.

| Model | Scale | What it simulates | Use it for |
| --- | --- | --- | --- |
| [Alexandersen et al. 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC9810432) | Whole brain, 83 regions | Amyloid + tau spread, local damage, oscillation slowing | Main disease engine |
| [de Haan et al. 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3420961) | Whole brain, 78 neural masses | Activity-dependent degeneration: busy hub regions degrade first | Why hubs fail; feedback loop between activity and damage |
| [van Nifterick et al. 2022](https://link.springer.com/doi/10.1186/s13195-022-01041-4) | Whole brain, 78 neural masses | Six cellular E/I-imbalance scenarios checked against MEG of 18 prodromal AD patients | Which parameter changes look like real early AD |
| [Stefanovski et al. 2019](https://www.frontiersin.org/articles/10.3389/fncom.2019.00054/pdf) | Whole brain, The Virtual Brain | Each patient's amyloid PET sets local excitation/inhibition | Personalizing the model per patient |
| [Horn, Ruppin et al. 1993](https://resolver.caltech.edu/CaltechAUTHORS:HORnc93) | Single memory network (Hopfield) | Synapse deletion causes recall loss; scaling remaining synapses delays it | Memory recall score |
| [Rowan 2011](https://arxiv.org/pdf/1106.6185) / [2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC3260488) | Single memory network | Tau as spreading Gaussian synaptic suppression; amyloid via synaptic scaling | More realistic damage in the memory net |
| [Raj et al. 2012](https://pmc.ncbi.nlm.nih.gov/articles/PMC6331437) | Whole brain | Network diffusion: misfolded protein spreads like heat on a graph | Simple spread model if Alexandersen's is too heavy |

### Alexandersen et al. in detail (the numbers to copy)

- **Brain:** 83 regions and 579 links from the Budapest Reference Connectome v3.0, built from diffusion MRI of 418 healthy people.
- **Each region:** an oscillator with excitatory size a and inhibitory size b. Intrinsic frequency is about 10 Hz (SD 1 Hz). Coupling κ = 5, with transmission delays at 130 cm/s.
- **Spread:** a heterodimer prion-like model with four species: healthy and toxic amyloid, healthy and toxic tau. They spread over the graph Laplacian. Tau is seeded in 2 entorhinal regions; amyloid in 12 regions, including precuneus, isthmus cingulate, insula and orbitofrontal cortex.
- **Damage:** each region builds amyloid damage q\_β and tau damage q\_τ. Amyloid raises excitation a and lowers inhibition b, so the region gets hyperactive. Tau lowers a and slowly degrades the links touching that region.
- **Constants:** c\_β = 0.8, c\_τ = 1.8, c\_β2 = 0.4, edge loss γ = 0.2, a and b bounded to 1 ± 0.95.
- **Run:** 30 years of spread. Every 3 years, 20 s of brain activity is simulated at 500 Hz, and alpha power (8–12 Hz) and peak frequency are measured.
- **Result:** activity rises first, then falls. Parietal cortex gets hyperactive early; frontal and limbic regions go quiet earlier. Alpha slows most in frontal and parietal lobes.

Why this matters for us: the disease has a clear signature (hyperactive early, slowed and quiet later) that a treatment can aim to reverse. de Haan's work adds a twist that strengthens the pitch. Hub regions are both the busiest and the first to degrade, so cooling down overactive hubs early could matter as much as boosting weak regions late.

The update rules, written out (from Alexandersen et al.):

```latex
\dot q^{\beta}_i = k_\beta\,\tilde u_i\,(1-q^{\beta}_i) \qquad \dot q^{\tau}_i = k_\tau\,\tilde v_i\,(1-q^{\tau}_i) \qquad \dot w_{ij} = -\gamma\,(q^{\tau}_i + q^{\tau}_j)
```

```latex
\dot a_i = \left[c_\beta\, q^{\beta}_i (a_{max}-a_i) - c_\tau\, q^{\tau}_i\right](a_i-a_{min}) \qquad \dot b_i = -c_{\beta 2}\, q^{\beta}_i\,(b_i-b_{min})
```

## Brain simulators to host the disease model

Use neurolib. It is a pip-installable Python library with built-in whole-brain models, a bundled connectome, and built-in optimization, so a two-day build is realistic. The Virtual Brain is the gold standard in the papers, but it is heavier to learn.

| Simulator | What it is | Fit for a 24-hour build | Notes |
| --- | --- | --- | --- |
| [neurolib](https://pypi.org/project/neurolib) | Python, whole-brain neural mass models, MIT license | Best | `pip install neurolib`; ALN, Wilson-Cowan, FitzHugh-Nagumo, Hopf models; ships with a connectome; has evolutionary optimization and optimal control tools |
| [The Virtual Brain (TVB)](https://www.thevirtualbrain.org) | Open-source whole-brain platform with personalized connectomes | Possible, slower | Used by the Stefanovski amyloid-PET papers; big install and API |
| BrainWave (Stam) | GUI tool behind the de Haan / Luppi AD papers | Poor | Point-and-click, hard to put inside an ML loop |
| Hand-rolled NumPy | Copy Alexandersen's Hopf equations directly | Good backup | About 100 lines; full control, no dependency risk |
| Brian2 / NEST | Spiking neuron simulators | Only for the memory circuit | Too slow for whole-brain plus thousands of optimizer runs |

neurolib's paper describes it as a framework for prototyping models, running large numerical experiments, and in-silico optimization of whole-brain models ([Cakan et al. 2021](https://link.springer.com/doi/10.1007/s12559-021-09931-9)). The same group has published optimal-control work on these models (see the next sections), which is exactly the treatment-search piece we need.

Plan: run neurolib's Hopf or Wilson-Cowan model on its bundled connectome. Then add Alexandersen's damage variables as a slow outer loop that rewrites each region's parameters every simulated "year". If neurolib fights back, fall back to a NumPy port of the Alexandersen equations.

## What real stimulation trials show

No stimulation therapy has clearly worked for everyone with Alzheimer's. The strongest signals come from targeting one network hub (precuneus) or from treating only milder patients. That gap is our pitch: the same dose for everyone is the problem, so personalize where and how much.

| Method | Target | Dose and schedule | Result | What it means for our model |
| --- | --- | --- | --- | --- |
| 40 Hz light + sound ([HOPE trial](https://www.neurologylive.com/view/spectris-misses-primary-end-point-pivotal-hope-trial-alzheimer-disease), Nov 2026) | Whole brain via senses | Daily at home, 12 months, 673 people | Missed main goal; mild subgroup slowed 56% on daily-living score and 47% on CDR-SB vs sham. Seizures 0.9% vs 0.3% | Model a 40 Hz drive as one fixed "global" baseline to beat |
| Precuneus rTMS ([Koch et al. 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC9679166)) | Precuneus, a default-mode hub | Daily 5x/week for 2 weeks, then weekly for 22 weeks; 50 patients | CDR-SB stayed stable vs worsening on sham; local gamma rose ([PubMed](https://www.pubmed.gov/36281767/)) | Hub targeting is a real, tested strategy |
| Fornix DBS ([ADvance](https://pmc.ncbi.nlm.nih.gov/articles/PMC5026133)) | Fornix, memory circuit fiber bundle | Implanted, 12 months, 42 patients | Safe; benefit depended on age, favoring patients over 65. [ADvance II](https://clinicaltrials.gov/study/NCT03622905) is testing it further | Deep target; good for the hippocampal memory circuit layer |
| Closed-loop temporal stimulation ([Ezzyat et al. 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC5802791)) | Left lateral temporal cortex | A classifier reads brain activity and fires stimulation only when memory encoding looks weak | Improved later recall; a 47-patient follow-up found targets near white matter worked best ([Ezzyat 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10441352)) | Proof that ML deciding *when* to stimulate helps memory |
| tDCS (typical clinical use) | Scalp montage, e.g. F3/F4 | 1–2 mA; 2 mA gives roughly 0.2–0.55 V/m at the cortex ([Caulfield et al.](https://pubmed.ncbi.nlm.nih.gov/36418438/)) | Effects vary a lot between people; field strength depends on each head's anatomy | The "how much" knob, with a safe range to stay inside |

The closed-loop result matters most for our design. Ezzyat's system trained a classifier on each patient's own recordings, then stimulated only during predicted lapses. Our optimizer does the same thing inside a simulation, deciding where, how strongly and when.

### How the papers turn stimulation into model parameters

- **tDCS (Luppi et al. 2026):** anodal stimulation lowered each region's firing threshold from 7 to 5, making it more excitable. Cathodal raised it from 7 to 9. A region counted as stimulated when [SimNIBS](https://simnibs.github.io) put more than 0.6 of the peak field on at least half of it ([eNeuro](https://www.eneuro.org/content/13/8/ENEURO.0407-25.2026)).
- **Digital-twin stimulation (Dong et al. 2026):** an extra input term was added to one region's synaptic gating variable at a time, across 68 regions ([CogSci 2026](https://escholarship.org/content/qt5z67191b/qt5z67191b.pdf)).
- **In our model:** stimulation u\_i(t) is added as an input to region i's oscillator. Its sign says excite or inhibit, its size says how much, and its time course can be constant (tDCS-like) or 40 Hz (tACS/gamma-like).

## Deciding where and how much to stimulate

The closest published work is Luppi et al. (eNeuro, July 2026). They personalized a virtual Alzheimer's brain for 10 patients and picked the best tDCS montage. But they compared only 6 fixed montages, all at one dose. Our twist is to let ML search the whole space of where, how much and when, and then learn a fast policy that works for a new patient instantly.

### What the closest papers did, and the gap we fill

| Paper | How targets were chosen | Search space | Gap |
| --- | --- | --- | --- |
| [Luppi et al. 2026](https://www.eneuro.org/content/13/8/ENEURO.0407-25.2026) | Ran each montage in each personalized model, kept the best | 6 montages, fixed 2 mA-like dose | No dose or timing search; no learning across patients |
| [Dong et al. 2026](https://escholarship.org/content/qt5z67191b/qt5z67191b.pdf) | Scored regions by structural links to abnormal regions, then stimulated one at a time in a digital twin | 68 single regions | One region at a time; no dose or timing |
| [Muldoon et al. 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC5017638) | Network control theory on 8 people's connectomes | Single regions | Linear theory; predicts focal vs global spread, not a treatment |
| [Chouzouris et al. 2021](https://arxiv.org/pdf/2102.08524.pdf) | Nonlinear optimal control on a 94-region brain | Every region, any time course | Healthy brain only; no disease |
| [Van Bueren et al. 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8454957/) | Personalized Bayesian optimization with real people | tACS 5–50 Hz, 0–1.6 mA | One region; arithmetic task, not disease |

Key details worth copying:

- **Luppi's main finding:** personalized models picked frontal stimulation over the DLPFC in 9 of 10 patients, while the average brain picked posterior (precuneus-area) stimulation. Success tracked how connected the stimulated region was (r = 0.434). In other words, the average brain gives the wrong answer for most individuals. That is our strongest argument.
- **Chouzouris's finding on hubs:** for one kind of state switch, the optimal control put the most stimulation on high-degree hub regions. For a different switch, it favored low-degree regions. They also found that simple linear controllability scores did not reliably predict which regions mattered. So you have to simulate; a graph metric alone is not enough.
- **Van Bueren's finding on dose:** the best tACS setting shifted with a person's baseline. Low performers did best near 38.7 Hz and 0.97 mA; average performers near 16.7 Hz and 0.88 mA. Bayesian optimization found these with far fewer tests than a grid search.
- **de Haan's warning:** hubs degrade because they are overactive. Early in the disease, the right move may be to calm hubs down (cathodal), not excite them. The optimizer should be allowed both signs.

### The objective to optimize

Chouzouris et al. use a cost with three parts: how far the brain is from the target state, how much energy the stimulation uses, and how many regions get stimulated. We use the same shape. Our "target" is the healthy brain's activity pattern (alpha peak, power per region, functional connectivity), plus a memory-recall term.

```latex
J(u) = \underbrace{\textstyle\sum_i \big(x_i - x_i^{\text{healthy}}\big)^2}_{\text{distance from healthy}} \;+\; \frac{I_e}{2}\int \lVert u(t) \rVert^2 dt \;+\; I_s \sum_k \sqrt{\int u_k(t)^2\, dt} \;-\; \lambda\, \text{Recall}(u)
```

The energy term keeps the dose low. The sparsity term pushes toward a few targets, which matters because a real device can only hit a few spots. The recall term ties brain rhythms back to the thing patients care about: remembering.

### Search methods, fastest to most ambitious

1. **Scan:** stimulate each of about 80 regions alone at a few doses and rank them. Fast baseline, same as Dong et al.
2. **Bayesian optimization:** choose 1–3 regions plus dose and frequency. Good when each simulation is slow. Libraries: `scikit-optimize` or `optuna`.
3. **Optimal control:** neurolib ships gradient-based optimal control for its Wilson-Cowan, FitzHugh-Nagumo, Hopf and ALN models (`neurolib.control.optimal_control`, [example](https://neurolib-dev.github.io/examples/example-5.2-oc-wc-model-deterministic)). It gives a full time course per region.
4. **Learned policy (our twist):** generate hundreds of simulated patients with different damage. Find each one's best plan with method 2 or 3, then train a small neural net that maps a patient's damage pattern straight to their plan. A new patient gets a recommendation in milliseconds instead of hours of search.

## What we build and in what order

We build four layers, and each one has to work before the next starts. The demo needs only the first three plus a working optimizer. The learned policy is the stretch goal that makes it real ML.

&#91;embedded content: system architecture · 5 parts, one feedback loop\]

The optimizer tries a plan, the simulator runs it on the damaged brain, and the readouts score how close it got to healthy. The best plans from many simulated patients then train the policy.

### Build steps (plan for a Dec 6, 9:00 AM deadline until organizers confirm)

1. **Healthy brain (about 3 hours).** Load neurolib's Hopf or Wilson-Cowan model on its bundled connectome (check the region count with the connectivity matrix's shape). Tune it until the alpha peak sits near 10 Hz. Time one simulation. If it takes more than a couple of seconds, shorten the window, because the optimizer will run it hundreds of times.
2. **Disease engine (about 4 hours).** Port Alexandersen's damage rules to NumPy: seed tau in the entorhinal regions and amyloid in the 12 listed regions. Then step it year by year, rewriting each region's excitation and inhibition. If the full heterodimer model is too slow to code, use Raj's simpler network diffusion for the spread and keep Alexandersen's damage-to-parameter rules. **Check:** early hyperactivity, then slowing of the alpha peak, as in the paper.
3. **Memory layer (about 3 hours).** Add a Hopfield network (for example 200 neurons and 20 stored memories). Delete its synapses in proportion to tau damage in the entorhinal and hippocampal regions. Let stimulation of those regions act like Horn and Ruppin's compensation factor, scaling surviving synapses back up. Recall score = overlap between the recalled and stored pattern. This link is a simplification; say so.
4. **Optimizer (about 5 hours).** Plan = up to 2 regions, each with a sign (excite or calm), an amplitude and a waveform (constant like tDCS, or 40 Hz). Minimize J(u) from the section above with Optuna, about 100–200 trials per patient. Compare against four baselines:
   - no treatment
   - global 40 Hz drive (like HOPE)
   - precuneus only (like Koch)
   - DLPFC only (like Luppi's personalized pick)
5. **Learned policy (about 4 hours, stretch).** Make a few hundred virtual patients by varying seed regions, spread speed and the damage constants by about ±20%. Label each with its best plan from step 4, using fewer trials to save time. Train a small neural net: input = each region's amyloid and tau damage; output = target regions and dose. Report how close it gets to the optimizer's result on patients it never saw.
6. **Demo (about 3 hours).** Build a Streamlit app with a year slider that shows damage spreading on a brain map, a Treat button, and before/after alpha peak and recall. Show our plan side by side with the four baselines.

### The one number to lead the demo with

Lead with "percent of the lost healthy pattern restored" for our plan vs. each baseline, plus recall restored. A judge should see in one chart that a plan chosen for this patient beats one-size-fits-all.

## Limits to state up front, and questions for Dr. Gribkova

Pitch this as a tool that generates hypotheses about where and how much to stimulate, not as a treatment. Judges score AI Transparency, and being upfront about the limits makes the project more credible, not less.

### Limits

- **The memory link is a shortcut.** The whole-brain papers reproduce EEG and MEG signatures (alpha slowing, hyperactivity), not memory. Our Hopfield recall layer connects the two by assumption.
- **The disease model is sensitive.** In Alexandersen et al., alpha slowing only showed up when tau's damage to connections was kept small. Show how results change when that constant moves.
- **No plasticity.** Luppi et al. note their degeneration model has no plasticity, so the network eventually just breaks down. Real stimulation probably works partly through plasticity, which our model mostly misses.
- **Simulated dose isn't real dose.** Our amplitude is in model units. Turning it into milliamps needs per-head current modeling such as SimNIBS, and the same 2 mA lands very differently in different heads.
- **Real trials are mixed.** HOPE missed its main goal, and the precuneus TMS trial had 50 patients. Nothing here is proven in people.

### AI transparency note (fill in before submitting)

- Literature search and this brief: put together with Claude, and every paper is linked so judges can check it.
- Code: list which files AI helped write and which you wrote or rewrote yourself.
- Model choices and the final pitch: yours.

### Questions for Dr. Gribkova

Her work includes a computational model of synaptic memory with NMDA-receptor plasticity, and a model where cognitive maps and episodic memory emerge from simple associative learning rules. That puts her squarely on our memory layer.

1. Is a Hopfield network a fair stand-in for episodic memory loss, or would an associative-learning model like hers capture Alzheimer's better?
2. If stimulation works through NMDA-dependent plasticity, how would you model it, beyond just scaling synapses up?
3. Early in the disease, should a treatment calm overactive hubs or excite weak regions? Our optimizer can try both.
4. What readout would you trust most to link whole-brain rhythms to memory?

## Detailed build plan, unit by unit

The sections above say what to build. The ones below break each part into small units: what goes in, what comes out, the exact numbers to start from, how to check it works, and what to do when it doesn't. Every unit ends with a **done when** line. Don't start the next unit until it's true.

A few numbers below are starting guesses, not values from a paper. They are marked *(our guess)* so the team knows which knobs are free to tune.

### Unit 0: code layout and setup

**Repo tree.** One Python package, so every teammate imports the same functions:

```
rewire/
  config.py        # every constant in one place (dt, durations, seeds, weights)
  brain.py         # Unit 1: connectome + healthy model
  disease.py       # Unit 2: amyloid/tau spread + damage -> parameters
  readouts.py      # Unit 3: alpha peak, power, FC, distance to healthy
  memory.py        # Unit 4: Hopfield recall layer
  stim.py          # Unit 5: stimulation plans -> input arrays
  optimize.py      # Unit 6: objective J(u) + Optuna search
  cohort.py        # Unit 7: virtual patient generator
  policy.py        # Unit 8: learned policy network
  experiments/     # Unit 9: one script per figure, writes to results/
  app.py           # Unit 10: Streamlit demo
  voice.py         # Unit 10: ElevenLabs narration
results/           # cached .npz / .parquet outputs, never recomputed live
AI_LOG.md          # running log of what AI wrote (for AI Transparency)
```

**Setup, step by step:**

1. Make a new folder and a fresh virtual environment: `python -m venv .venv`, then activate it.
2. Install the core stack: `pip install neurolib optuna numpy scipy pandas matplotlib streamlit`.
3. Install the ML piece: `pip install torch` (the CPU build is enough).
4. Install the voice piece: `pip install elevenlabs`.
5. Run `python -c "import neurolib; print('ok')"` to check the install.
6. `git init` and make the first commit right away. The timestamps prove the code started at the event.
7. Make one shared GitHub repo and add teammates. Everyone works on their own branch per unit and merges often.

**config.py holds every constant.** The sweeps in Units 7 and 9 change constants in one file instead of hunting through code. Start it with: `DT_MS = 0.1`, `SIM_SECONDS = 10`, `TRANSIENT_SECONDS = 2`, `FS_OUT = 500`, `YEARS = 30`, `YEAR_STEP = 3`, `RNG_SEED = 0`.

**Seeds.** Every random call takes a seed from config. Simulations with noise must be repeatable, or the optimizer chases noise. Pass the same noise seed to the treated and untreated runs of a patient, so any difference comes from the stimulation alone.

**Done when:** a teammate can clone the repo, install, and run `python -m rewire.brain` without asking anyone a question.

### Unit 1: connectome and healthy brain

**Goal:** a healthy whole-brain simulation that oscillates near 10 Hz, runs in a few seconds, and saves a "healthy target" every later unit compares against.

**1a. Load the wiring.** neurolib ships two 80-region datasets built on the AAL2 atlas: `Dataset("gw")` and `Dataset("hcp")`, from `neurolib.utils.loadData`. Each gives `Cmat` (connection strengths) and `Dmat` (fiber lengths in mm). Use `"hcp"` and print `Cmat.shape` to confirm 80 × 80. Zero the diagonal. Normalize `Cmat` so its largest entry is 1, so one global coupling knob means the same thing everywhere.

**1b. Make a region table.** Write `regions.csv` with each index, its AAL2 name, its hemisphere, and two flags: `deep` (hippocampus, amygdala, thalamus and the like, which only implants can reach) and `scalp_reachable` (lateral and dorsal cortex). Unit 5 uses those flags to keep plans physically possible. If the dataset doesn't carry labels, take the AAL2 order from neurolib's docs or the AAL2 atlas file, and check a few regions by hand.

**1c. Map the paper's seed regions onto AAL2.** Alexandersen uses the Desikan–Killiany atlas (83 regions). AAL2 has different names, and it has no entorhinal cortex at all:

| Alexandersen region | Closest AAL2 region | Note |
| --- | --- | --- |
| Entorhinal (tau seed) | ParaHippocampal L/R | Entorhinal cortex sits on the parahippocampal gyrus; say so in the write-up |
| Precuneus (amyloid) | Precuneus L/R | Direct match |
| Isthmus cingulate (amyloid) | Cingulate\_Post L/R | Closest match |
| Insula (amyloid) | Insula L/R | Direct match |
| Orbitofrontal (amyloid) | OFCmed / OFClat L/R | Pick 1–2 per side to keep about 12 seeds total |
| Remaining amyloid seeds | Copy from the paper's seed list | Fill until there are 12 amyloid seed indices |

The other option is the Budapest Reference Connectome (83 regions) from braingraph.org, which matches the paper exactly. It costs a download plus a loader, so only switch if the AAL2 mapping causes trouble.

**1d. Pick the node model.** Use neurolib's `HopfModel(Cmat=..., Dmat=...)`. Each region is a noisy oscillator sitting near the edge between quiet and oscillating. The knobs, starting values in brackets:

- `a`, the bifurcation parameter \[about −0.02, a slightly damped oscillator kicked by noise; *(our guess)*\]
- `w`, the angular frequency. Check its time unit in the docs. If time is in ms, then 10 Hz is `w = 2π·10/1000 ≈ 0.0628`. Give each region its own value drawn from 10 ± 1 Hz, as in Alexandersen.
- `K_gl`, the global coupling \[sweep it, see 1f\]
- `signalV`, the conduction speed. Alexandersen's 130 cm/s is 1.3 m/s, which equals 1.3 mm/ms, so delay (ms) = length (mm) / 1.3.
- `sigma_ou`, the noise level \[start small and raise it until the spectra look smooth\]
- `duration` = 10,000 ms, `dt` = 0.1 ms

Run `print(model.params)` once and write down every key. Unit 5 needs the name of the external-input array (look for something like `x_ext`).

**1e. Mapping to Alexandersen's E/I knobs.** Alexandersen's damage acts on each region's excitation `a_i` and inhibition `b_i`. A plain Hopf node has no separate E and I, so use this translation *(our guess, state it plainly)*: the bifurcation parameter becomes `a_i − b_i` scaled to the healthy value (more excitation pushes a region toward strong oscillation, the hyperactive phase), and tau's loss of excitation pulls it back toward quiet. If that feels too loose, use neurolib's Wilson–Cowan model instead. It has explicit excitatory and inhibitory populations, so `a_i` and `b_i` map onto its E and I input gains directly. That costs about an hour.

**1f. Tune the healthy brain.** Sweep `K_gl` over about 10 values. For each, run 10 s, drop the first 2 s, and compute the readouts from Unit 3. Pick the value where:

1. the whole-brain spectrum peaks at 9.5–10.5 Hz,
2. mean functional connectivity is moderate (roughly 0.2–0.5, not near 0 and not near 1) *(our guess)*, and
3. regions are not all locked in phase.

**1g. Time it.** Run the healthy model 5 times and record the average seconds per run as `t_sim`. Everything in Units 6–8 is budgeted from this number. If `t_sim` is over 3 s, cut `SIM_SECONDS` to 6 or raise `dt` to 0.2 ms, and check that the peak didn't move.

**1h. Save the healthy target.** Run 5 noise seeds and average the readouts: peak frequency, power per region, and the FC matrix. Save them to `results/healthy.npz`. That file defines "healthy" for the whole project.

**Done when:** a plot of the averaged spectrum shows a clear alpha bump near 10 Hz, `t_sim` is written down, and `healthy.npz` exists.

### Unit 2: disease engine

**Goal:** a function `progress(patient_params) -> snapshots` that spreads amyloid and tau over 30 simulated years and returns each region's damage and model parameters every 3 years.

**Two clocks.** Disease runs in *years*, brain activity runs in *milliseconds*. Never mix them. The disease loop is a slow outer loop of cheap ODE steps. The brain sim from Unit 1 only runs at the 11 snapshots (years 0, 3, 6, …, 30).

**2a. State per region i.** Healthy and toxic amyloid (βᵢ, β̃ᵢ), healthy and toxic tau (τᵢ, τ̃ᵢ), amyloid damage qᵝᵢ, tau damage qᵗᵢ, excitation aᵢ, inhibition bᵢ. Per edge: weight wᵢⱼ. That makes 8 numbers per region, plus the edge matrix.

**2b. The spreading equations** (heterodimer form used by Goriely's group, which Alexandersen builds on). For amyloid:

```latex
\dot\beta_i = -\rho\sum_j L_{ij}\beta_j + k_0 - k_1\beta_i - k_2\beta_i\tilde\beta_i \qquad \dot{\tilde\beta}_i = -\rho\sum_j L_{ij}\tilde\beta_j - \tilde k_1\tilde\beta_i + k_2\beta_i\tilde\beta_i
```

Tau has the same form, plus one cross term: toxic amyloid speeds up tau's conversion to its toxic form (+k₃ β̃ᵢ τᵢ τ̃ᵢ in the toxic tau equation, and the same amount subtracted from healthy tau). That term is how amyloid "switches on" tau, the amyloid-first story.

- **Laplacian:** L = D − W, where W is the connectome weight matrix and D is a diagonal matrix of row sums. Use the weights from Unit 1. Recompute L whenever tau damage erodes edges.
- **Constants:** copy k₀, k₁, k̃₁, k₂, k₃ and ρ from the paper's parameter table. If you can't reach it, start from normalized values *(our guess)*: k₀ = k₁ = 1 (healthy level 1), k̃₁ = 0.5, k₂ = 1, k₃ = 1. The toxic form only spreads when k₂·k₀/k₁ > k̃₁. Check that this holds (1 > 0.5) or nothing will happen.
- **Spread speed ρ:** tune it so toxic tau reaches most of the brain around year 20–25, not year 2 and not never.

**2c. Seeding.** Start every region at the healthy steady state (β = k₀/k₁, toxic = 0). Then add a small toxic amount (about 1% of healthy) at the seed regions from the 1c table: tau in both ParaHippocampal regions, amyloid in the 12 amyloid seeds.

**2d. Damage.** Use the two update-rule blocks above as written: toxic amyloid drives qᵝ up, toxic tau drives qᵗ up, and both saturate at 1. Then qᵝ raises excitation aᵢ and lowers inhibition bᵢ (hyperactive), and qᵗ lowers aᵢ (quiet). Use cᵝ = 0.8, cᵗ = 1.8, cᵝ₂ = 0.4, with a and b kept inside 1 ± 0.95. Pick the rates kᵝ and kᵗ so damage reaches about 0.5 in the seed regions around year 10 *(our guess)*.

**2e. Edge loss.** Each edge decays as tau damage builds at its two ends, with γ = 0.2. Floor weights at 0. Check in the paper whether the rule also multiplies by wᵢⱼ. If it does, follow the paper. The paper's main caveat lives here: slowing only showed up when γ was small. Expose γ in config.py.

**2f. Integrate.** Use explicit Euler in years with dt = 0.01 (3,000 steps of 80-dimensional math, which takes milliseconds). For stability, keep ρ · (largest eigenvalue of L) · dt below about 0.5. If it isn't, shrink dt. Use `scipy.integrate.solve_ivp` only if Euler misbehaves.

**2g. Hand off to the brain sim.** At each snapshot year, build the damaged brain: `Cmat_t = W(t)`, plus each region's node parameter from (aᵢ, bᵢ) using the 1e mapping. Run the 10 s simulation and compute the Unit 3 readouts. Store everything in one `.npz` per patient: years, qᵝ, qᵗ, a, b, W snapshots, and readouts.

**2h. Checks, in order:**

1. **Tau order.** Toxic tau should go parahippocampal → temporal → limbic and association cortex → frontal. Plot first-arrival year per region. Roughly Braak-like ordering is what we want.
2. **Amyloid spreads earlier and wider** than tau.
3. **Activity rises, then falls.** Mean oscillation amplitude goes up in the early years (parietal first), then drops below healthy.
4. **Alpha slows.** The whole-brain peak frequency trends down in later years, most in frontal and parietal regions.
5. **Caveat check.** Re-run with γ five times larger. Slowing should weaken or vanish, as in the paper. If it does, you have implemented the paper faithfully, and that is worth a line in the pitch.

**2i. Fallback if 2b eats too much time.** Swap the four-species model for Raj's network diffusion. Toxic load x follows dx/dt = −ρ L x, seeded in the same regions, with separate runs for amyloid and tau, and damage q = 1 − exp(−cumulative x). That's about 10 lines. Keep 2d–2g unchanged.

**2j. Stretch: activity-dependent damage (de Haan).** Multiply the damage rates by (activityᵢ / healthy activityᵢ)^η with η = 1 *(our guess)*, using the activity from the last snapshot. Busy hubs then degrade faster, as de Haan found. This matters because it lets a treatment that calms hubs *slow the disease*, not just patch symptoms. That's the strongest "20 years from now" story (Unit 9, experiment E9).

**Done when:** one patient runs from year 0 to 30 in under a minute (11 brain sims plus the ODE), and the four checks in 2h pass on a plot.

### Unit 3: readouts

**Goal:** one function `readouts(sim_output) -> dict` that turns 10 seconds of simulated activity into a few numbers, plus `distance_to_healthy(r) -> float`. Every unit after this one depends on these being stable, so test them hardest.

**3a. Prepare the signal.** Take each region's activity (the `x` variable for Hopf, or the E population for Wilson–Cowan). Drop the first 2 s as transient. Downsample to 500 Hz, as Alexandersen did. Remove each region's mean.

**3b. Power spectrum.** Use `scipy.signal.welch` per region with `fs = 500` and `nperseg = 1000` (2 s windows, so 0.5 Hz resolution) and 50% overlap. With 8 s of data that gives about 7 windows, which is enough to smooth the spectrum.

**3c. Alpha peak frequency.** Average the spectra over all regions, find the maximum between 4 and 14 Hz, and refine it with a parabola through the peak bin and its two neighbors. Without the refinement, 0.5 Hz steps make small shifts invisible. Also store the peak per region (frontal and parietal are where slowing shows first).

**3d. Band power per region.** Integrate the spectrum over 8–12 Hz, then take the log. Logs make "twice as strong" and "half as strong" equally far from healthy.

**3e. Hyperactivity index.** Use each region's mean oscillation amplitude (standard deviation of the signal) divided by its healthy value. Above 1 is hyperactive, below 1 is quiet. This is the number that tracks Alexandersen's early rise and late fall.

**3f. Functional connectivity (FC).** Band-pass 8–12 Hz with a 4th-order Butterworth filter (`filtfilt`), take the Hilbert amplitude envelope, and correlate envelopes between every pair of regions. That gives an 80 × 80 FC matrix. Compare it to healthy with the Pearson correlation of the two upper triangles (3,160 pairs).

**3g. Distance to healthy.** Three parts, each divided by its value in the untreated patient so all three start at about 1:

```latex
D = w_1\frac{|f_{peak}-f^{H}_{peak}|}{\cdot} + w_2\,\frac{\overline{|\log P_i - \log P^H_i|}}{\cdot} + w_3\,\frac{1-\mathrm{corr}(FC,FC^H)}{\cdot}
```

The dots stand for "same quantity, untreated patient". Start with w₁ = w₂ = w₃ = 1/3 *(our guess)*. This D is the first term of J(u).

**3h. The headline number.** Percent restored = (D\_untreated − D\_treated) / D\_untreated × 100. That's the number for the demo's first chart.

**3i. Noise check (do this before Unit 6).** Run the same damaged patient with 5 noise seeds and no treatment. Compute D each time. The spread of D is the *noise floor*: any treatment effect smaller than about 2× that spread is not real. If the noise floor is large, lengthen `SIM_SECONDS`, lower `sigma_ou`, or fix one noise seed for all optimizer trials of a patient.

**Done when:** across years 0→30 of one patient, peak frequency and hyperactivity plots show the expected rise-then-fall, and the noise floor is written in config.py.

### Unit 4: memory layer

**Goal:** `recall(tau_damage_hippo, stim_boost) -> score in [0, 1]`. This is the one number that tells a judge the patient remembers more.

**4a. Network size.** N = 200 neurons, P = 20 stored memories. The load P/N = 0.1 sits safely under the classic Hopfield capacity of about 0.138. Close to that limit, recall collapses for reasons unrelated to disease.

**4b. Store memories.** Draw P random patterns ξ of ±1 (fixed seed). Hebbian weights: W = (1/N) Σ ξξᵀ, with the diagonal set to 0.

**4c. The trap to avoid.** With the usual deterministic update x ← sign(Wx), scaling every weight by a factor c changes nothing, because sign(cWx) = sign(Wx). Synapse loss would then barely hurt, and compensation would do nothing. Horn and Ruppin's models avoid this with noise or a firing threshold. Use noisy (Glauber) updates at temperature T:

```latex
P(x_i=+1) = \frac{1}{1+e^{-2h_i/T}}, \qquad h_i = \sum_j W_{ij}x_j
```

Now cutting synapses shrinks the signal h relative to the noise T, and recall degrades smoothly. Scaling the surviving synapses back up restores it, which is Horn and Ruppin's compensation. Pick T so the healthy network recalls at about 0.95 overlap *(our guess: start near T = 0.3 and adjust)*.

**4d. Damage.** Let d = mean tau damage qᵗ over the hippocampus and parahippocampal regions, both sides. Delete a fraction λ·d of synapses at random, with a fixed mask per patient, and λ = 0.8 so even full damage leaves some wiring *(our guess)*. Optionally (Rowan's variant), also weaken the remaining synapses by amyloid damage: W ← W·(1 − 0.3·qᵝ).

**4e. Compensation from stimulation.** Multiply surviving weights by c = 1 + κ·s, where s is the stimulation effect reaching the memory regions. Only count it when the plan stimulates the hippocampus or parahippocampal region directly, or a region with a strong connectome link to them (s = Σ amplitude × connection weight to those regions). Cap c at 1/(1 − λ·d). Overshooting adds no recall in reality, and the cap stops the optimizer from cheating. κ is a free constant; start at 1.

**4f. Recall test.** For each stored pattern, start from a copy with 20% of bits flipped. Run 20 asynchronous sweeps at temperature T. Score the overlap m = (1/N) ξ·x. Recall = mean m over the 20 patterns. Average over 3 noise seeds to cut jitter.

**4g. Honest framing for the pitch.** Whole-brain models predict EEG/MEG signatures, not memory. The recall layer is a bridge we built on purpose and labeled as an assumption. The useful part is that it lets the optimizer trade "normal rhythms" against "better memory". Ask Dr. Gribkova at 2:30 whether her associative-learning model would be a better bridge.

**4h. Checks:**

1. Recall vs. d is a falling S-curve: flat at first, then a drop. Horn and Ruppin show this shape.
2. At fixed d, raising c brings recall back up toward healthy.
3. Recall is the same across reruns with the same seed.

**Done when:** the two curves (recall vs. damage, recall vs. compensation) are plotted and look right. Runtime per recall call should be well under 0.5 s; 200 × 200 matrix math is cheap.

### Unit 5: stimulation model

**Goal:** `plan_to_input(plan, n_regions, n_steps) -> array` that turns a readable plan, like "calm left precuneus, 0.4, steady", into the input array the simulator adds to each region.

**5a. What a plan is.** A short list of up to 2 targets. Each target has:

| Field | Values | Real-world meaning |
| --- | --- | --- |
| region | 1 of the 80 AAL2 regions | Where the electrode or coil aims |
| sign | +1 excite, −1 calm | Anodal vs. cathodal tDCS; high- vs. low-frequency rTMS |
| amplitude | 0 to A\_max (model units) | Current strength |
| waveform | steady, 10 Hz, 40 Hz | tDCS; alpha-band tACS; gamma (like HOPE) |
| duty | fraction of the window that stim is on, 0.25–1 | Session length, or closed-loop bursts (stretch) |

Use a Python dataclass with `to_text()` so plans print as plain sentences in the demo and the voice layer.

**5b. How it enters the equations.** Add uᵢ(t) to region i's `dx/dt`. In neurolib that means the model's external-input array (find its name in 1d, likely `x_ext`), shaped regions × time steps. Steady: u = sign·A. Oscillating: u = A·sin(2πft), For oscillating waveforms the sign only flips the phase, so ignore it there. Luppi et al. did the same thing in their model, as a shift in firing threshold (7 → 5 anodal, 7 → 9 cathodal). Our additive input plays that role.

**5c. Choosing A\_max.** Stimulate one healthy region alone at increasing A. Set A\_max where that region's own amplitude changes by about 50% *(our guess)*. That's strong but not chaotic. Real tDCS shifts things gently, so also run a "gentle" setting at A\_max/4 and report both.

**5d. Physical-realism switches** (from the 1b region flags):

- **Device mode "tDCS/TMS":** targets must be `scalp_reachable`. Deep regions are off-limits.
- **Device mode "DBS":** one deep target allowed (fornix-like means hippocampal/parahippocampal), as in the ADvance trial.
- **Total-dose cap:** the sum of amplitudes is at most A\_max, mirroring a 2 mA device that splits its current between electrodes.

The demo shows which mode a plan came from. Judges will ask "could a real device do this?", and this answers it.

**5e. Spillover (stretch).** Real tDCS fields smear over neighbors. Luppi counted a region as stimulated when it got at least 0.6 of peak field over half its area. A cheap stand-in: give each target's direct neighbors (by atlas adjacency, or strongest 3 connections) 30% of its amplitude *(our guess)*.

**5f. Units honesty.** Amplitude is in model units, not milliamps. To map to mA you would need per-head current modeling (SimNIBS) plus a calibration, which is out of scope. Write that sentence in the Devpost.

**5g. Checks:**

1. Exciting a region raises its amplitude; calming lowers it.
2. A 40 Hz input shows up as a 40 Hz bump in that region's spectrum. This proves the input reaches the right place.
3. Effects spread along the strongest connections and fade with distance.

**Done when:** the three checks pass and `plan.to_text()` prints a readable sentence.

### Unit 6: optimizer

**Goal:** `best_plan(patient, year, budget) -> (plan, J, readouts)`. It finds the plan that pulls this patient's brain closest to healthy, with the least stimulation, at one disease stage.

**6a. The objective, made concrete.** All terms are scaled so the untreated patient scores J = 1 and a perfect fix scores about 0:

```latex
J(u) = \underbrace{D(u)}_{\text{Unit 3}} + \lambda_E\,\frac{\sum_k A_k^2\,\text{duty}_k}{A_{max}^2} + \lambda_S\,\frac{n_{targets}}{2} - \lambda_R\,\frac{R(u)-R(0)}{R^{H}-R(0)}
```

The energy term is Chouzouris's energy cost, the target-count term replaces their sparsity term (with at most 2 targets, counting them is simpler than their square-root sum), and the recall term is our addition. Defaults: λ\_E = 0.1, λ\_S = 0.05, λ\_R = 1 *(our guess)*. Unit 9 shows how the answer changes when they move. If recall saturates, the optimizer stops caring about it, so that's fine.

**6b. Stage 1, single-region scan (cheap, always run).** For each allowed region × {excite, calm} × 3 amplitudes (A\_max/4, /2, full), steady waveform, run once. That's about 80 × 2 × 3 = 480 runs. Rank regions by best J. This alone is Dong et al.'s method, and it doubles as a baseline and a heatmap figure.

**6c. Stage 2, Bayesian optimization over the top 15 regions.** Use an Optuna study with `TPESampler(multivariate=True, seed=...)` and `n_startup_trials=20`. Search space per trial:

- `r1`: categorical over the top 15 regions from 6b
- `s1`: categorical {+1, −1}
- `A1`: float in \[0, A\_max\]
- `wave1`: categorical {steady, 10 Hz, 40 Hz}
- `use2`: categorical {no, yes}; if yes, `r2`, `s2`, `A2` the same way, with r2 ≠ r1 (on a duplicate, return J of the 1-target plan)
- the total-dose cap: if A1 + A2 > A\_max, scale both down before simulating. Don't reject the trial, or TPE learns little.

Budget: 100–150 trials per patient. Shrinking to 15 regions is what makes that budget enough.

**6d. Fight the noise.** Use a fixed noise seed for all trials of one patient, so trials differ only by plan. After the search, re-run the top 3 plans on 3 fresh seeds and keep the best average. That guards against a plan that only won by luck (the winner's curse).

**6e. Compute budget, worked out.** Runtime ≈ runs × t\_sim ÷ cores. If t\_sim = 1.5 s on an 8-core laptop: stage 1 is 480 × 1.5 / 8 ≈ 1.5 min, and stage 2 is 150 × 1.5 ≈ 4 min (TPE runs one trial at a time). That's about 6 min per patient-stage. Parallelize *across patients* with `multiprocessing.Pool`, one patient per core, not across trials. Write t\_sim into this formula as soon as Unit 1g measures it.

**6f. Cache everything.** Key = hash(patient id, year, plan, seed); value = J and readouts, stored in a SQLite file or `joblib.Memory`. Re-running an experiment, or the demo, then costs nothing.

**6g. Optional: neurolib optimal control as a check.** For one patient, run neurolib's gradient-based optimal control (oc\_fhn or oc\_wc, matching your node model) toward the healthy activity. It returns a full time course per region, with no 2-target limit. If its top-weighted regions overlap with our Optuna picks, say so in the pitch. Two very different methods agreeing is strong evidence. Skip if time is short.

**6h. The four baselines,** each run through the same J:

1. no treatment (J = 1 by construction)
2. global 40 Hz: every region, small equal amplitude, same total dose (HOPE-like)
3. precuneus both sides, excite, steady (Koch-like)
4. left DLPFC (AAL2 Frontal\_Mid L), excite, steady (Luppi's usual personalized pick)

**Done when:** for 5 patients at one stage, the optimizer's plan beats all four baselines on J, or it doesn't and you know why. That result is also worth reporting honestly.

### Unit 7: virtual patient cohort

**Goal:** `make_cohort(n, seed) -> list of patient params`, a population of different-but-plausible Alzheimer's brains. Without it, "personalized" means nothing, and the policy has nothing to learn from.

**7a. What varies between patients:**

| Knob | Range | Why it varies in real people |
| --- | --- | --- |
| Tau seed side | left, right, both | AD is often asymmetric |
| Amyloid seeds | random 8–12 of the 12 seed regions | Amyloid patterns differ on PET |
| Spread speed ρ | ±30% | Fast vs. slow progressors |
| cᵝ, cᵗ, γ | ±20% each | How hard each protein hits each person's circuits |
| Damage rates kᵝ, kᵗ | ±20% | Same |
| Connectome | each edge × lognormal(0, 0.2), kept symmetric | Everyone's wiring differs; stands in for personal DTI scans we don't have |
| Node frequencies | redraw 10 ± 1 Hz | Individual alpha frequency |
| Disease stage | years 6, 12, 18, 24 | Early hyperactive vs. late quiet stages |

All ranges are *(our guess)*, chosen to be wide enough to make patients differ and narrow enough to stay Alzheimer's-like.

**7b. Sampling.** Use a Latin hypercube (`scipy.stats.qmc.LatinHypercube`) over the continuous knobs, so 200 patients cover the space evenly instead of clumping. Draw the categorical knobs uniformly. Save each patient's knob values with its id, so every result traces back to its inputs.

**7c. Sanity filter.** Drop a patient if its untreated year-12 brain is indistinguishable from healthy (D within the noise floor), or if the simulation blew up. Log how many you drop.

**7d. Size from the budget.** From 6e: about 6 min per patient-stage with full search, or about 3 min with a lighter labeling search (stage 1 plus 60 TPE trials). Running 8 cores overnight for 6 hours gives about 8 × 360 / 3 ≈ 960 patient-stages. Aim for **200 patients × 2 stages (12 and 18) = 400 labeled examples**, with spare time for failures.

**7e. Split by patient, not by row.** Use 70 / 15 / 15 train / val / test, assigned per patient id, so the same brain never appears in both training and test at different stages. Otherwise the test score lies.

**Done when:** `cohort.parquet` holds 200 rows of knobs, and a script runs Units 2 + 6 over it with a progress bar and resumes after a crash (skip ids whose results already exist).

### Unit 8: learned policy

**Goal:** a model that takes a new patient's damage map and returns a good plan in milliseconds, close to what the 6-minute optimizer would find. This is the "ML that generalizes" part of the pitch.

**8a. Inputs (per patient-stage).** Four numbers per region: amyloid damage qᵝ, tau damage qᵗ, hyperactivity index, and log alpha-power deviation from healthy. That's 4 × 80 = 320 numbers, plus the stage year. In a clinic these would come from amyloid PET, tau PET and EEG, which is the 20-year story.

**8b. Two ways to learn. Build A, then B if time allows.**

- **A, surrogate (recommended first).** Predict J for (patient, single-region plan). Each patient's stage-1 scan already gives 480 labeled rows for free, so 200 patients means about 96,000 rows, plenty for a small net. At inference, score all candidate plans with the surrogate (milliseconds) and return the best. Optionally polish it with 10 real simulations.
- **B, direct policy.** Map the patient straight to the plan, with heads for region 1 (masked softmax over allowed regions), sign (2-way), amplitude (sigmoid × A\_max), waveform (3-way) and use-second-target (binary). Loss = cross-entropy + binary cross-entropy + MSE. With only about 280 training examples it will overfit, so use dropout and early stopping.

**8c. Architecture.** Start with an MLP: 321 → 256 → 256 → output, ReLU, dropout 0.1, AdamW at lr 1e-3, batch 256, early stopping on the validation set. For the surrogate, append a one-hot of the plan's region plus sign and amplitude to the input. **Stretch:** a graph neural network on the connectome (`torch_geometric`, 2–3 GCN layers) with 4 features per node and one output score per node. That fits the problem better, because "which node to stimulate" is a node-level question on a graph.

**8d. Evaluation on test patients, using the simulator itself as the referee:**

1. **Percent restored, policy vs. optimizer:** run the policy's plan through the simulator and compare to the optimizer's best. Report the median ratio, e.g. "the policy gets 85% of the optimizer's benefit".
2. **Regret:** J(policy plan) − J(optimizer plan). Lower is better.
3. **Top-3 hit rate:** how often the optimizer's region is in the policy's top 3.
4. **Speed:** ms per recommendation vs. minutes.

**8e. Baselines the policy must beat:**

- **Average-brain plan:** the single plan that's best for the average patient, given to everyone. This is Luppi's comparison. Beating it is the personalization result.
- **Nearest neighbor:** find the training patient with the closest damage map and copy their plan. If the net can't beat this, say so and use nearest neighbor in the demo. It's still ML, and it's honest.

**Done when:** a table of the 4 metrics vs. the 2 baselines on the test patients exists, and `policy.recommend(patient)` is callable from the app.

### Unit 9: experiments and figures

**Goal:** a fixed list of experiments, one script each in `experiments/`, each writing one figure and one small table to `results/`. Priority order: E1–E4 are the minimum for a credible demo, E5–E7 make it strong, E8–E9 are stretch.

| # | Question | How | Figure | Must-have? |
| --- | --- | --- | --- | --- |
| E1 | Does our disease model behave like the paper? | 1 patient, years 0→30, readouts every 3 years | Peak frequency and mean hyperactivity vs. year, two lines | Yes |
| E2 | Where does stimulation help at all? | Stage-1 scan (6b) on 1 patient at year 12 | Brain map or bar chart of best J per region, excite vs. calm | Yes |
| E3 | Does a personalized plan beat one-size-fits-all? | Optimizer vs. 4 baselines on 30 test patients at year 12 | Box plot of percent restored per method; paired Wilcoxon test vs. each baseline | Yes, headline |
| E4 | How often does the best target differ from the average brain's? | Compare each patient's best region with the average-brain plan | "X of 30 patients get a different best target" (mirrors Luppi's 9 of 10) | Yes |
| E5 | Do hubs matter? | Correlate each region's degree with how often it's chosen, and with its stage-1 benefit | Scatter plus Spearman r (Luppi found r = 0.434) | Strong |
| E6 | Does the best move change with stage? | Optimize the same 30 patients at years 6, 12, 18, 24 | Fraction of plans that "calm" vs. "excite" by year | Strong: tests de Haan's "calm hubs early" idea |
| E7 | Is the answer fragile? | Re-optimize 10 patients with γ ×2 and ×0.5, and with λ\_E, λ\_R doubled or halved | Does the top region stay the same? (% unchanged) | Strong: AI Transparency gold |
| E8 | Does the learned policy generalize? | Unit 8d metrics on test patients | Bar chart: policy vs. optimizer vs. average-brain vs. nearest neighbor | Stretch |
| E9 | Can treatment slow the disease? | With 2j on, apply the year-6 plan every year and run to year 30 | Damage over years, treated vs. untreated | Stretch, but the best "20 years from now" slide |

**Statistics, kept simple and correct:**

- Comparisons are **paired** (same patient, two plans), so use the Wilcoxon signed-rank test, not a t-test between groups.
- With 4 baselines, multiply p-values by 4 (Bonferroni).
- Report the median and interquartile range of percent restored, not just the mean.
- Say plainly that these are simulated patients and that p-values only measure differences *inside the model*.

**Figure rules:** one message per figure, written as its title ("Personalized plans restore 2× more than precuneus stimulation"), with axis labels in plain words and the same color for "ours" on every chart. Save each figure as both PNG (for slides) and the data behind it (for the app).

**Done when:** E1–E4 figures exist with titles that state the finding. Each one should be readable in 5 seconds.

### Unit 10: demo app and ElevenLabs voice layer

**Goal:** a Streamlit app a judge can use alone in 60 seconds, plus a spoken treatment briefing aimed at the Best Use of ElevenLabs prize.

**10a. Rule one: nothing heavy runs live.** Every simulation is precomputed and cached (6f). The app only loads files. The one live action is the learned policy, or nearest neighbor if that's what won, because it takes milliseconds. A demo that hangs for 6 minutes loses Usability points.

**10b. Pages:**

1. **Patient.** Pick a patient from a dropdown, then move the year slider 0→30. A brain map shows tau and amyloid spreading (region dots colored by damage). Beside it, the alpha peak and recall score for that year.
2. **Treat.** A **Recommend** button runs the policy and shows the plan as a sentence (`plan.to_text()`), the target regions lit up on the map, and before/after spectra overlaid on healthy.
3. **Compare.** The E3 box plot, plus this patient's plan vs. the 4 baselines as one bar chart of percent restored. This is the slide that wins.
4. **Under the hood.** The architecture diagram from this brief, the limits list, and the AI use log. This is where AI Transparency lives.

**10c. Brain map, cheap version.** Region centroid coordinates for AAL2 can come from `nilearn` (`plotting.find_parcellation_cut_coords` on the AAL atlas). Draw a top-down scatter with matplotlib or `nilearn.plotting.plot_markers`. Fetch the atlas once during setup and commit the coordinates as a CSV, so the venue Wi-Fi can't break the demo.

**10d. ElevenLabs voice briefing.** A **Play briefing** button reads a short, plain-language summary of the recommendation:

> "Patient 17, year 12. Amyloid is concentrated in the precuneus and posterior cingulate. The model recommends gently calming the left precuneus and exciting the right parahippocampal region. In simulation this restores 64 percent of the healthy rhythm pattern and raises recall from 0.61 to 0.78. This is a research hypothesis, not medical advice."

- **Text:** build it from a template filled with the plan and numbers, not from an LLM. That keeps it accurate and easy to disclose.
- **Audio:** call the ElevenLabs text-to-speech API through the `elevenlabs` Python SDK (`client.text_to_speech.convert(...)` with a voice id and model id; check the current SDK docs, since names change). Save the MP3 to `results/audio/` and play it with `st.audio`. Cache by plan, so each briefing is generated once.
- **Why it isn't a gimmick:** stimulation clinics serve older patients and caregivers, and many find a spoken briefing easier than a chart. Two voices, "clinician" (technical) and "patient" (plain), show you thought about the audience. That's Potential Impact plus the sponsor prize in one feature.
- **Keys:** put the API key in `st.secrets` or an environment variable, never in the repo. Ask organizers whether ElevenLabs gave participants credits; otherwise use the free tier and pre-generate the clips.

**10e. Failure-proofing.** Record a 60-second screen capture of the full flow by Saturday night. If Wi-Fi, the laptop or Streamlit dies during judging, play the video.

**Done when:** a teammate who didn't build the app can go Patient → Treat → Compare → Play briefing without help, and the backup video exists.

## Timeline, hour by hour

Written at 12:40 PM Saturday, against a 9:00 AM Sunday deadline (the earlier of the two times posted). The unit estimates in "Build steps" add up to about 22 hours of work. Wall-clock time left is about 20 hours, including sleep. So the plan only fits if work runs in **parallel lanes** and the computer works overnight while people sleep.

**Lanes** (see Team roles below for who takes which):

- **A, Brain + disease:** Units 1, 2
- **B, Readouts + memory:** Units 3, 4
- **C, Stim + optimizer + ML:** Units 5, 6, 7, 8
- **D, Demo + story:** Unit 10, figures, Devpost, pitch

### Saturday at the Armory

| Time | Lane A | Lane B | Lane C | Lane D |
| --- | --- | --- | --- | --- |
| Now–1:00 | Confirm idea approval. Repo + setup (Unit 0) | Setup; read Unit 3 | Setup; read Units 5–6 | Ask organizers the 6 questions in Event facts |
| 1:00–2:15 | 1a–1d: load connectome, Hopf model runs | 3a–3d on fake sine waves, so readouts are ready before real data | 5a–5b: plan dataclass + input array | Region coordinates CSV, app skeleton with empty pages |
| 2:15–2:30 | Lunch | Lunch | Lunch | Lunch |
| 2:30–3:30 | Guest talk: ask Dr. Gribkova the 4 questions (everyone) |  |  |  |
| 3:30–4:00 | Write down her answers; adjust Unit 4 if she suggests something better |  |  |  |
| 4:00–5:00 | 1e–1h: tune to 10 Hz, measure t\_sim, save healthy target | 3e–3g, then 4a–4c on the Hopfield net | 5c–5g checks, using lane A's model | Patient page with slider (fake data) |
| 5:00–6:00 | 2a–2c: spreading ODE + seeding | 4d–4h: damage + compensation curves | 6a–6b: objective + stage-1 scan | Hook pages to real files as they appear |

**Checkpoint at 6:00 PM (don't skip):** the healthy brain peaks near 10 Hz, the spread runs, readouts work, and a single-region scan has run on *something*. If the disease engine isn't spreading yet, switch to the Raj fallback (2i) tonight. No arguing.

### Saturday night

| Time | Goal |
| --- | --- |
| 7:00–8:30 | Lane A: 2d–2h, damage and checks, E1 figure. Lane C: 6c–6f, Optuna + caching on 1 patient. |
| 8:30–9:30 | Everyone: run E2 and E3 on 5 patients. **This is the minimum viable result.** Lane D records the backup demo video as soon as E3 exists. |
| 9:30–10:30 | Lane C: Unit 7 cohort + resumable batch script. Test on 3 patients. |
| 10:30–11:00 | **Start the overnight batch** (200 patients × years 12 and 18, light search) on the fastest laptop, plugged in, sleep disabled. |
| 11:00–12:30 | Lane D: Devpost draft. Lane B: E4–E5 on the 30 patients already done. Others: sleep. |

### Sunday morning

| Time | Goal |
| --- | --- |
| 6:00–7:00 | Check the batch. Train the policy (Unit 8, surrogate first). Run E8. |
| 7:00–7:45 | Final figures (E3 headline, E4, E8). Update the app's Compare page. Generate ElevenLabs clips. |
| 7:45–8:30 | Finish the Devpost: write-up, AI disclosure, video or screenshots, repo link. |
| 8:30–8:45 | **Submit.** Don't wait until 8:59. |
| After | Rehearse the 3-minute pitch twice with a timer. |

**If the deadline is actually 12:30 PM,** use the extra 3.5 hours for E6 (calm vs. excite by stage) and E9 (slowing the disease). Don't use them to start anything new.

**If you're solo or two people:** drop Unit 8B, the GNN, E7 and E9. Keep the surrogate (8A) only if the batch finished. Otherwise demo the optimizer plus nearest neighbor.

## Team roles

Teams can now be up to 4. One owner per lane: owners decide inside their lane and only bring cross-lane questions to the group.

| Lane | Owner | Owns | Needs | Hands off to |
| --- | --- | --- | --- | --- |
| A, Brain + disease | \_\_\_ | Units 1–2, E1 | Comfortable with NumPy and reading equations | `brain.py` + `disease.py` to B and C by 6 PM |
| B, Readouts + memory | \_\_\_ | Units 3–4, E4–E5 | Signal processing basics (scipy) | `readouts.py`, `memory.py` to C |
| C, Stim + optimizer + ML | Prakhar (suggested) | Units 5–8, E2–E3, E8; overnight batch | Python, Optuna, PyTorch | Plans + results files to D |
| D, Demo + story | \_\_\_ | Unit 10, all figures, Devpost, pitch, AI log | Streamlit; clear writing; doesn't need neuroscience | The submission |

**Rules that save time:**

1. **Interfaces first.** In the first hour, agree on the function signatures from each unit's Goal line, and commit stub versions that return fake but correctly shaped data. Then every lane can work at once without waiting.
2. **One integrator.** Lane C merges branches into `main` and runs the end-to-end script every 2 hours.
3. **AI log is everyone's job.** Anyone who uses AI for code adds one line to `AI_LOG.md`: file, what the AI wrote, what you changed. Five seconds now saves an hour of reconstruction at 8 AM.
4. **Short on people?** Lane D can be someone with no neuroscience at all. Post in the NeuroHack #team-formation channel for a designer or writer. Lanes A and B merge naturally if you're three.

## How this scores against the judging criteria

Devpost lists four criteria with no weights, so treat them as equal. For each one: what a judge is probably checking, our evidence, and where they'll see it.

| Criterion | What a judge checks | Our evidence | Where they see it |
| --- | --- | --- | --- |
| **Functionality** | Does it actually run? | Live app; the policy recommends in milliseconds; E1 reproduces a published model | Treat page, live; E1 chart |
| **Usability** | Could someone else use it? | Four-page app, slider plus one button, plain-sentence plans, voice briefing | Hand a judge the mouse |
| **Potential Impact** | Would this matter if it worked? | Stimulation trials are mixed because everyone gets the same dose. We show personalization beats one-size-fits-all in simulation (E3, E4), and treatment could slow damage (E9) | Compare page; the 20-years-from-now closing line |
| **AI Transparency** | Was AI use disclosed, and is the model's reasoning visible? | `AI_LOG.md`; every recommendation shows its readouts; the limits list; the sensitivity test (E7) | Under the hood page; Devpost disclosure |

"AI Transparency" can be read two ways: disclosing *our* use of AI tools, and making *our* ML model explainable. Cover both. For the second, show for each recommendation which readouts improved, and the stage-1 heatmap that shows why that region was picked.

**Special prizes:**

- **Best Use of ElevenLabs:** the voice briefing (10d). Mention it in the Devpost's "Built with" list and say it out loud in the pitch.
- **Best Use of ID8:** unknown. Ask at office hours. If it's a tool or API that takes under an hour to wire in, it may be worth it. Otherwise skip.
- **Best Use of TBA:** watch the NeuroHack #announcements channel for what this becomes.

**Track:** Implementation & Design. It's a working build, not a literature review. Say the track name in the first sentence of the pitch.

## Devpost write-up and pitch

### Devpost sections (draft Saturday night, finish Sunday 7:45 AM)

Devpost's standard headings, with what goes under each. Fill in the numbers from the real results. Never write a number the code didn't produce.

1. **Inspiration.** Stimulation trials for Alzheimer's keep landing "mixed": HOPE's 40 Hz trial missed its main goal but helped milder patients, and precuneus TMS worked in 50 people. Our read: the same treatment for every brain is the problem. Luppi et al. (2026) showed the best tDCS target for most patients differed from the average brain's.
2. **What it does.** A simulated patient develops Alzheimer's over 30 years. You press Recommend and get a stimulation plan for that brain, see how much of the healthy pattern and memory it restores, compared with 4 one-size-fits-all treatments, and hear a spoken briefing.
3. **How we built it.** neurolib Hopf whole-brain model on an 80-region connectome; Alexandersen et al. 2023 amyloid/tau damage rules; a Hopfield memory layer with Horn & Ruppin compensation; Optuna Bayesian optimization; a PyTorch policy trained on \_\_\_ virtual patients; Streamlit; ElevenLabs text-to-speech.
4. **Challenges.** Pick real ones, for example: AAL2 has no entorhinal cortex; the Hopfield scaling trap (4c); simulation noise vs. small treatment effects (3i); fitting the compute budget (6e).
5. **Accomplishments.** The headline E3 number; the E4 personalization count; the policy's speed vs. the optimizer.
6. **What we learned.** One honest scientific surprise from E5 or E6, e.g. whether the best move flips from calming to exciting as the disease progresses.
7. **What's next.** Real patient connectomes and PET maps; SimNIBS field modeling to turn model units into milliamps; closed-loop timing (Ezzyat-style); checking predictions against stimulation trial data.
8. **AI use disclosure.** A short table from `AI_LOG.md`: which tools, which files, what humans changed. Plus: "literature research and planning were assisted by Claude; every claim links to its source paper."
9. **Built with.** python, neurolib, numpy, scipy, optuna, pytorch, streamlit, nilearn, elevenlabs.

### 3-minute pitch script

| Time | Say | Show |
| --- | --- | --- |
| 0:00–0:20 | "Implementation & Design. Every Alzheimer's brain breaks differently, but brain stimulation trials give everyone the same treatment, and results come out mixed. We asked: what if a model of *your* brain picked the treatment?" | Title slide |
| 0:20–1:00 | "We built a simulated brain, 80 regions wired like a real human connectome. Amyloid and tau spread through it over 30 years using a published model, and it reproduces the real signature: hyperactive early, slowed rhythms later." | App, Patient page: drag the slider from 0 to 30 |
| 1:00–1:40 | "For this patient, our optimizer searched thousands of plans: which regions, excite or calm, how strong. Here's the plan, and here's what it restores." | Press Recommend; before/after spectrum; play 10 s of the voice briefing |
| 1:40–2:20 | "Across \_\_\_ simulated patients, personalized plans restored \_\_\_% of the healthy pattern vs. \_\_\_% for 40 Hz and \_\_\_% for precuneus stimulation. And for \_\_\_ of \_\_\_ patients, the best target wasn't the one the average brain picks." | Compare page, E3 box plot |
| 2:20–2:45 | "A trained model now gives that recommendation in milliseconds instead of minutes, on patients it never saw." | E8 bar chart |
| 2:45–3:00 | "Limits: it's simulation, the memory link is an assumption, and doses are in model units. All AI use is logged. Twenty years from now, we think treatment gets chosen this way." | Under the hood page |

Rehearse it with a timer. If it runs long, cut the 2:20 line first.

## Risks and fallbacks

Each risk has an early warning sign and a decision made in advance, so nobody has to think about it at 2 AM.

| Risk | Warning sign | Fallback | Decide by |
| --- | --- | --- | --- |
| neurolib won't install or its Hopf model won't fit our needs | Import errors, or can't find the external-input parameter, by 1:30 PM | Hand-rolled NumPy Hopf: \~100 lines, Euler steps, delays from a ring buffer | 2:00 PM |
| Simulation too slow | t\_sim > 3 s after 1g | Shorter windows (6 s), dt 0.2 ms, fewer regions in the scan (cortical only), smaller cohort (100) | 5:00 PM |
| No 10 Hz alpha peak | Spectrum flat or peaked elsewhere after the K\_gl sweep | Fix w per region to exactly 10 Hz, lower noise, try Wilson–Cowan | 5:00 PM |
| Disease engine doesn't spread or blows up | Toxic levels stay \~0, or go NaN | Check k₂k₀/k₁ > k̃₁; shrink dt; else Raj diffusion (2i) | 6:00 PM checkpoint |
| No hyperactive-then-slow pattern | E1 flat | Check the 1e mapping signs; lower γ (the paper's own caveat). If still flat, report it honestly and continue: the optimizer still works on whatever damage exists | 8:30 PM |
| Treatment effects smaller than noise | Optimizer "wins" by less than 2× the noise floor (3i) | Fixed noise seeds, longer windows, re-test the top 3 plans (6d) | 9:30 PM |
| Optimizer finds silly plans (max dose everywhere) | Best plans always hit A\_max | Raise λ\_E; enforce the dose cap; check the energy term's sign | During E3 |
| Personalized plan doesn't beat baselines | E3 box plots overlap | Report it. That's a real finding. Then check E6: maybe personalization only matters at certain stages | Sunday 7 AM |
| Overnight batch crashes | Morning check shows few results | Resumable script (7d); train the surrogate on whatever finished; demo nearest neighbor | Sunday 6 AM |
| Policy no better than nearest neighbor | E8 | Demo nearest neighbor, still personalized and learned from data; say so | Sunday 7 AM |
| ElevenLabs key or credits unavailable | API errors | Pre-generate clips on the free tier tonight; worst case, the browser's built-in speech, and drop the prize claim | Saturday night |
| Demo breaks during judging | — | Backup screen recording (10e) | Recorded by Saturday night |
| Disqualification over early work or AI | Questions from organizers | Git history from Dec 5 on; `AI_LOG.md`; this brief has no code | Always |
| Deadline is 9:00 AM, not 12:30 PM | Unconfirmed | Already planned for 9:00 | Ask today |

**The cut list, in order.** When behind, drop items from the top:

1. E9 (disease slowing) and 2j
2. E7 (sensitivity)
3. GNN, then policy B
4. Spillover (5e) and the DBS device mode
5. 10 Hz and 40 Hz waveforms (keep steady only)
6. Second target (plans become single-region)
7. The learned policy entirely: demo the optimizer, with cached results

Never cut: the healthy baseline, the disease engine (Raj fallback is fine), readouts, the optimizer vs. 4 baselines (E3), the limits slide, and the AI disclosure.

## Sources

**Alzheimer's models**

- Alexandersen, de Haan, Bick, Goriely (2023). [A multi-scale model explains oscillatory slowing and neuronal hyperactivity in Alzheimer's disease](https://pmc.ncbi.nlm.nih.gov/articles/PMC9810432). J. R. Soc. Interface.
- de Haan et al. (2012). [Activity dependent degeneration explains hub vulnerability in Alzheimer's disease](https://pmc.ncbi.nlm.nih.gov/articles/PMC3420961). PLOS Comput Biol.
- van Nifterick et al. (2022). [A multiscale brain network model links AD-mediated neuronal hyperactivity to large-scale oscillatory slowing](https://link.springer.com/doi/10.1186/s13195-022-01041-4). Alzheimer's Res Ther.
- Stefanovski et al. (2019). [Linking molecular pathways and large-scale computational modeling in Alzheimer's disease](https://www.frontiersin.org/articles/10.3389/fncom.2019.00054/pdf). Front Comput Neurosci.
- Horn, Ruppin, Usher, Herrmann (1993). [Neural network modeling of memory deterioration in Alzheimer's disease](https://resolver.caltech.edu/CaltechAUTHORS:HORnc93). Neural Computation.
- Horn, Levy, Ruppin (1996). [Neuronal-based synaptic compensation: a computational study in Alzheimer's disease](https://www.tau.ac.il/~horn/publications/neco.1996.8.6.pdf).
- Rowan (2011). [Effects of compensation, connectivity and tau in a computational model of Alzheimer's disease](https://arxiv.org/pdf/1106.6185). Rowan (2012). [Information-selectivity of beta-amyloid pathology in an associative memory model](https://pmc.ncbi.nlm.nih.gov/articles/PMC3260488).
- Raj & Iturria-Medina (2019). [Network spread models of neurodegenerative diseases](https://pmc.ncbi.nlm.nih.gov/articles/PMC6331437) (editorial covering Raj's network diffusion model).

**Simulators and control**

- Cakan, Jajcay, Obermayer (2021). [neurolib: a simulation framework for whole-brain neural mass modeling](https://link.springer.com/doi/10.1007/s12559-021-09931-9). [PyPI](https://pypi.org/project/neurolib) · [optimal control example](https://neurolib-dev.github.io/examples/example-5.2-oc-wc-model-deterministic).
- Chouzouris, Roth, Cakan, Obermayer (2021). [Applications of optimal nonlinear control to a whole-brain network of FitzHugh-Nagumo oscillators](https://arxiv.org/pdf/2102.08524.pdf).
- Salfenmoser & Obermayer (2022). [Nonlinear optimal control of a mean-field model of neural population dynamics](https://frontiersin.org/articles/10.3389/fncom.2022.931121/pdf).
- Muldoon et al. (2016). [Stimulation-based control of dynamic brain networks](https://pmc.ncbi.nlm.nih.gov/articles/PMC5017638). PLOS Comput Biol.
- Van Bueren et al. (2021). [Personalized brain stimulation for effective neurointervention across participants](https://pmc.ncbi.nlm.nih.gov/articles/PMC8454957/). PLOS Comput Biol.

**Personalized stimulation in Alzheimer's (closest prior work)**

- Luppi, Koomen, Stam, Scheltens, de Haan (2026). [Connectome-guided personalization of optimal tDCS intervention selection in Alzheimer's disease](https://www.eneuro.org/content/13/8/ENEURO.0407-25.2026). eNeuro.
- Dong et al. (2026). [Normative model and connectome-driven target prioritization for personalized precision modulation of Alzheimer's disease](https://escholarship.org/content/qt5z67191b/qt5z67191b.pdf). CogSci 2026.

**Clinical stimulation evidence**

- Cognito HOPE trial results, Nov 2026: [NeurologyLive](https://www.neurologylive.com/view/spectris-misses-primary-end-point-pivotal-hope-trial-alzheimer-disease).
- Koch et al. (2022). [Precuneus magnetic stimulation for Alzheimer's disease](https://pmc.ncbi.nlm.nih.gov/articles/PMC9679166). Brain.
- Lozano et al. (2016). [A phase II study of fornix deep brain stimulation in mild Alzheimer's disease](https://pmc.ncbi.nlm.nih.gov/articles/PMC5026133). [ADvance II on ClinicalTrials.gov](https://clinicaltrials.gov/study/NCT03622905).
- Ezzyat et al. (2018). [Closed-loop stimulation of temporal cortex rescues functional networks and improves memory](https://pmc.ncbi.nlm.nih.gov/articles/PMC5802791). Nat Commun. Follow-up: [Ezzyat et al. (2023)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10441352).
- Caulfield et al. (2022). [APPS-tDCS electric field modeling](https://pubmed.ncbi.nlm.nih.gov/36418438/) (cortical field at 2 mA).

**Event pages**

- [NeuroHack Fall 2026 on Devpost](https://neurohack-fall-2026.devpost.com/), plus its [rules](https://neurohack-fall-2026.devpost.com/rules) and [resources](https://neurohack-fall-2026.devpost.com/resources) pages (resources was empty on Dec 5).
- NeuroTechX@UIUC Discord: #announcements (Day 1 schedule, venue directions) and #neurohack-faq (theme, team size, AI rule). NeuroHack Fa26 Discord: channels were empty or locked as of Dec 5, 12:20 PM.

**Tools for the build**

- [Optuna](https://optuna.org/) (Bayesian optimization, TPE sampler)
- [nilearn](https://nilearn.github.io/) (atlas coordinates and brain plots)
- [ElevenLabs API docs](https://elevenlabs.io/docs) (text-to-speech)
- [Streamlit](https://streamlit.io/)
