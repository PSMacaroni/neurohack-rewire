"""Unit 10: Streamlit demo.   Run:  streamlit run app.py

Four tabs, matching the pitch:
    Patient        pick a virtual patient + disease year, see damage and how their rhythm drifted
    Treat          run the optimizer (or load a cached result), see the plan, hear the briefing
    Compare        optimized plan vs the 4 baselines
    Under the hood model choices, assumptions, AI disclosure (judges score AI transparency)

Rule for demo day: never run a fresh optimization live. Precompute with scripts/run_cohort.py,
then the app loads results/ from disk. The "Run live" button is for small light runs only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from rewire import cohort, config, optimize, readouts, regions, voice
from rewire.pipeline import build_context

st.set_page_config(page_title="Rewire: stimulation plans for simulated Alzheimer's brains", layout="wide")


@st.cache_resource
def get_cohort():
    return cohort.make_cohort(n=20)          # small for the demo; the full cohort lives in results/


@st.cache_resource
def get_context(pid: int, year: float):
    return build_context(get_cohort()[pid], year)


names = regions.names()
st.sidebar.title("Rewire")
pid = st.sidebar.number_input("Patient", 0, 19, 0)
year = st.sidebar.select_slider("Disease year", options=[6, 12, 18, 24], value=12)
ctx = get_context(int(pid), float(year))

tab_p, tab_t, tab_c, tab_h = st.tabs(["Patient", "Treat", "Compare", "Under the hood"])

with tab_p:
    c1, c2, c3 = st.columns(3)
    c1.metric("Alpha peak (Hz)", f"{ctx.untreated.peak_freq:.1f}", f"{ctx.untreated.peak_freq - ctx.healthy.peak_freq:+.1f} vs healthy")
    c2.metric("Memory recall", f"{ctx.recall_untreated:.2f}", f"{ctx.recall_untreated - ctx.recall_healthy:+.2f} vs healthy")
    c3.metric("Memory damage d", f"{ctx.memory_d:.2f}")
    df = pd.DataFrame({"region": names, "amyloid": ctx.snapshot.q_beta, "tau": ctx.snapshot.q_tau})
    st.subheader("Where the damage is")
    st.bar_chart(df.set_index("region")[["amyloid", "tau"]])
    st.subheader("Power spectrum: healthy vs this patient")
    spec = pd.DataFrame({"healthy": ctx.healthy.psd_mean, "patient": ctx.untreated.psd_mean},
                        index=ctx.healthy.freqs).loc[1:30]
    st.line_chart(np.log10(spec + 1e-12))
    # TODO(10b): 3D brain view with nilearn plot_markers or a plotly scatter on MNI coordinates

with tab_t:
    if st.button("Run light optimization (~minutes on real model)"):
        with st.spinner("Searching..."):
            st.session_state["best"] = optimize.best_plan(ctx, n_trials=config.OPTUNA_TRIALS_LIGHT)
    best = st.session_state.get("best")
    if best:
        st.success(best.plan.to_text(names))
        a, b = st.columns(2)
        a.metric("Rhythm restored", f"{best.percent_restored:.0f}%")
        b.metric("Recall", f"{best.recall:.2f}", f"{best.recall - ctx.recall_untreated:+.2f}")
        audience = st.radio("Briefing for", ["clinician", "patient"], horizontal=True)
        text = voice.briefing_text(int(pid), float(year), best.plan, names, best.percent_restored,
                                   ctx.recall_untreated, best.recall, audience)
        st.write(text)
        if st.button("Speak it (ElevenLabs)"):
            try:
                st.audio(str(voice.synthesize(text)))
            except Exception as e:                     # demo must never crash
                st.warning(f"Voice unavailable: {e}")

with tab_c:
    res = optimize.run_baselines(ctx)
    if st.session_state.get("best"):
        res["optimized"] = st.session_state["best"]
    st.dataframe(pd.DataFrame([{"plan": k, "J": v.J, "D": v.D, "recall": v.recall,
                                "restored %": v.percent_restored} for k, v in res.items()]).set_index("plan"))
    # TODO(10c): bar chart across the cohort from results/ (E1), with error bars

with tab_h:
    st.markdown(open(config.ROOT / "docs" / "UNDER_THE_HOOD.md", encoding="utf-8").read()
                if (config.ROOT / "docs" / "UNDER_THE_HOOD.md").exists()
                else "TODO(10e): write docs/UNDER_THE_HOOD.md: model, assumptions, limits, AI use.")
