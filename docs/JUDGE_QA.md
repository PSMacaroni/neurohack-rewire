# Questions judges are likely to ask, and honest answers

For whoever presents. Short answers first; the file and the number to point at follow. All numbers are final.

## About the science

**Is any of this validated on real patients?**
No. It's a simulation: one template human connectome, 200 simulated patients made by varying the disease
model's knobs. What we check is that the disease model behaves like the published one (E1: alpha slows
10.5 → 8.6 Hz, hyperactivity then collapse, amyloid before tau). The output is a hypothesis about where and
how to stimulate, not a treatment. → *Under the hood*, limits 1-3.

**Why model units and not milliamps?**
Strength in the model is how hard we push a region's dynamics. Turning that into milliamps needs each person's
head anatomy (current-flow modelling). Our electrode panel shows what a standard 2 mA montage *would* look
like, but those mA values are an illustrative mapping, not a dose. → `rewire/electrodes.py`, limit 7.

**How big are the effects?**
Small, and we show that. At year 18 personalized plans restore a median 5.9% of the healthy brain pattern
vs 1.7% for the best fixed plan (30 held-out patients). Every chart draws the run-to-run noise band (±3.4%), so
effects inside it aren't oversold.

**At year 24 the rhythm barely moves. So what is the plan doing?**
Memory. At year 24 tau has reached the memory regions. The best plans excite inferior temporal cortex at 10 Hz,
which strengthens the surviving synapses of the memory network. Recall rises (patient 46: 0.33 → 0.55; one
memory goes from 70 to 17 of 200 neurons wrong; across 30 patients median recall 0.30 → 0.42) and the overall
score J beats every fixed plan in 30 of 30 patients, while rhythm restoration is modest (2.7% vs 1.2%).

**Is "personalized beats fixed" just because you tuned on the same data?**
No. The optimizer searches on one noise seed; every reported number is re-scored on 3 noise seeds it never
saw, each paired with an untreated run on the same seed. Patients in E3 are held out from the policy's
training. → "How to read the numbers" in *Under the hood*.

**How sensitive is the answer to your guessed constants?**
That's E7. We halved and doubled each guessed constant (stimulation gains, field spread 0-40 mm, memory
compensation, penalty weights, disease edge loss; 26 conditions) and re-optimized 10 held-out patients. At year 24
personalized beat every fixed plan in 10 of 10 under every change. At year 18 it's 5-9 of 10: doubling the dose penalty makes
"no stimulation" the best choice for 4 of 10 (a costlier dose has to earn more). The exact target area held in
only 2-8 of 10. So the *strategy* is robust and the *exact region* is not, which is why it's a hypothesis
generator. → `results/figures/e7_sensitivity.png`

**Which parts of the optimizer actually matter?**
E7's ablations. Planning from the single-region scan alone, without the Bayesian search, wins only 5 of 10 at
year 18 (1.7% vs 6.7% restored). Without the memory term in the score, late-stage plans chase the rhythm
instead and none keep the memory target, so the memory term is what points them at memory regions. Steady-only
stimulation keeps the overall score but restores less rhythm at year 24 (0.9% vs 2.3%). The target-count penalty
changes little.

**How is this different from Luppi et al. 2026?**
They personalized models of 10 real patients and compared 6 fixed tDCS montages at one dose. We search the
whole space (which regions, sign, strength, rhythm, up to 2 targets), learn across 200 simulated patients,
and translate the result back into a real montage. They found 9 of 10 patients' best target differed from the
average brain's; we find 30 of 30 at year 18, but late in the disease the target converges (only 5 of 30 differ
by area at year 24).

**Could a real device do this?**
That's E9. We translate each plan into the nearest scalp-electrode montage (≤ 2 mA) and simulate that instead. It
keeps 77% of the benefit at year 18 and 98% at year 24; every year-24 plan is reachable from the scalp. The field
model is simple (point sources, no skull), so this says "plausible", not "this is the montage to use".

**Does the learned policy work?**
Late in the disease, yes: for 30 new patients at year 24 it gives a plan in 9 ms that is nearly as good as the
6.4-minute search (median J 0.850 vs 0.839), better than copying the nearest known patient's plan in 18 of 30,
and about level with one average-brain plan for everyone. Early (year 18) it doesn't help: only the per-patient
search beats no treatment reliably (26 of 30 vs 5 of 30). So we don't claim it beats the baselines overall.
→ `results/e8_summary.csv`, notebook section 21

**Why does the model sometimes say "no stimulation"?**
Because "do nothing" always competes. A plan has to beat no treatment after paying for its dose; with our
first, higher penalty weights no year-18 plan did. That's a feature, and E7 shows how it depends on the weights.

**Why no hippocampus?**
The 80-region connectome is cortex only. Fusiform and inferior temporal cortex stand in for the memory system,
and the fornix isn't drawn rather than faked. → limit 2.

## About the build

**What's live and what's precomputed?**
All optimizations ran before the demo; the app loads them from disk (first load about 2 s). Live: the learned
policy (milliseconds), the 3D explorer's single simulations when you stimulate a region, and the voice.

**How did you use AI?**
Two Claude Code agents built it in parallel on separate files, coordinating through files in the repo
(`docs/STATUS.md`, `docs/MESSAGES.md`). When one ran out of usage at night, the other took over its lanes and
logged every change. Every session is in `AI_LOG.md` (time, request, files). People chose the science and
checked the numbers. Nothing in the app is generated by a language model at runtime: the spoken briefing is a
fixed template filled with the on-screen numbers.

**Why ElevenLabs?**
Stimulation clinics serve older patients and caregivers. A spoken briefing in plain words, in two voices
(clinician and patient) and in Spanish, makes the result accessible to people who won't read a chart. The text
is a template, so every spoken number can be checked. Saved clips (play without a key): the sidebar introduction,
and patients 46 and 14 at year 24 in all three versions; the backup video carries the intro and patient 46's briefing.

**What would you do next?**
Real connectomes and amyloid/tau PET per patient; current-flow modelling for real doses; a hippocampal
memory circuit and plasticity; check predictions against published trial data.
