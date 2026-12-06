"""Unit 10: Streamlit demo.   Run:  streamlit run app.py

Five tabs, matching the pitch (3D first: the looks lead):
    3D brain       Agent A's explorer (rewire/brain3d.py, brain3d.streamlit_tab(st)); hidden until it exists
    Patient        pick a simulated patient, slide through 30 years: where amyloid and tau are, how the rhythm slows
    Treat          the recommended stimulation plan, the regions it targets, before/after spectra, spoken briefing
    Compare        this patient's plan vs the 4 baselines, plus the E3 result across patients
    Under the hood model pipeline, assumptions and limits, AI use log (judges score AI transparency)

Rule 4: nothing heavy runs here. The app only reads files:
    results/demo/p<id>.json   one bundle per patient, made by scripts/precompute_demo.py
    results/e3_summary*.csv, results/figures/e3_vs_baselines*.png   (E3)
    results/audio/*.mp3       ElevenLabs briefings (made by precompute_demo.py --voice, or on first click)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from rewire import config, regions, ui, voice
from rewire.types import Plan, Target

st.set_page_config(page_title="Rewire: simulated stimulation planning for Alzheimer's", page_icon="🧠",
                   layout="wide")
ui.inject_css(st)

DEMO_DIR = Path(os.environ.get("REWIRE_DEMO_DIR", config.RESULTS_DIR / "demo"))   # override: tests only
METHOD_LABELS = {"optimized": "Personalized (ours)", "policy": "Learned policy (instant)",
                 "device": "Device version (scalp electrodes)", "no_treatment": "No treatment",
                 "global_40hz": "40 Hz, whole brain", "precuneus": "Precuneus", "dlpfc": "Left DLPFC"}
SOURCE_LABELS = {"cohort": "overnight cohort run (60 search trials)", "e3": "E3 experiment (150 search trials)",
                 "quick": "QUICK DEV RUN (12 trials): replace before the demo"}
T = ui.TOKENS   # the lab-notebook palette (rewire/ui.py, .streamlit/config.toml)
OURS, POLICY, DEVICE, GREY, HEALTHY = T["signal"], "#9db8f2", T["violet"], "#5b6477", T["mint"]
PATIENT_LINE = "#b9c7e6"
NOISE_PCT = 200 * config.NOISE_FLOOR_D          # % restored within 2x the run-to-run noise of D
EVIDENCE = [("e1", "E1 · Does the simulated disease behave like the published model?"),
            ("e2", "E2 · Where does stimulating a single region help at all?"),
            ("e3", "E3 · Does a personalized plan beat one-size-fits-all?"),
            ("e4", "E4 · How often does a patient's best target differ from the average brain's?"),
            ("e5", "E5 · Do hub regions matter?"),
            ("e6", "E6 · Does the best move change with disease stage?"),
            ("e7", "E7 · Is the answer fragile to the constants we guessed? (and ablations)"),
            ("e8", "E8 · Does the learned policy work on patients it never saw?")]


# ---------- loading (files only) ----------
@st.cache_data
def _load_bundles(signature: tuple) -> dict[int, dict]:
    out = {}
    for f in sorted(DEMO_DIR.glob("p*.json")):
        b = json.loads(f.read_text())
        out[b["patient_id"]] = b
    return out


def load_bundles() -> dict[int, dict]:
    """Cached, but keyed on the files' names and modification times, so rebuilt bundles show up without a restart."""
    return _load_bundles(tuple((f.name, f.stat().st_mtime) for f in sorted(DEMO_DIR.glob("p*.json"))))


@st.cache_resource
def get_policy():
    """The learned policy's recommend(features) -> Plan, or None until scripts/train_policy.py has saved it.
    This is the one live computation in the app (brief 10a): a few milliseconds, no simulation."""
    try:
        from rewire import policy
        if not policy.SURROGATE_PATH.exists():
            return None
        policy.recommend(np.zeros(4 * config.N_REGIONS + 1, np.float32))      # load + warm up once
        return policy.recommend
    except Exception:                                  # missing torch, bad file: the demo just hides the button
        return None


@st.cache_data
def region_table() -> pd.DataFrame:
    t = regions.load_region_table().copy()
    t["label"] = [voice.pretty_region(n) for n in t["name"]]
    return t


def plan_of(stage: dict) -> Plan:
    p = stage["plan"]
    return Plan([Target(**t) for t in p["targets"]], label=p.get("label", "optimized"),
                global_amplitude=p.get("global_amplitude", 0.0))


def versus(diff: float, digits: int, other: str) -> dict:
    """Delta for a comparison tile: "same as <other>" with no arrow when the rounded difference is 0."""
    r = round(float(diff), digits)
    if r == 0:
        return dict(delta=f"same as {other}", delta_color="off", delta_arrow="off")
    return dict(delta=f"{r:+.{digits}f} vs {other}", delta_color="off")


def plan_differences(a: Plan, b: Plan, pa: int, pb: int) -> str:
    """One plain sentence on how two patients' plans differ (regions, side, rhythm), from the plans alone."""
    if not a.targets or not b.targets:
        none = [f"patient {p_}" for p_, pl in ((pa, a), (pb, b)) if not pl.targets]
        return f"{' and '.join(none).capitalize()}: no stimulation beats doing nothing at this stage."
    base = lambda n: n.removesuffix("_L").removesuffix("_R")              # noqa: E731
    raw = regions.names()
    ra, rb = {t.region for t in a.targets}, {t.region for t in b.targets}
    aa, ab = {base(raw[r]) for r in ra}, {base(raw[r]) for r in rb}
    if ra == rb:
        where = "the same regions"
    elif aa == ab:
        where = "the same areas but on different sides"
    elif aa & ab:
        where = "partly the same areas"
    else:
        where = "different areas of the brain"
    wa = sorted({t.waveform for t in a.targets}); wb = sorted({t.waveform for t in b.targets})
    rhythm = {"steady": "steady", "10hz": "10 Hz", "40hz": "40 Hz"}
    rh = ("the same rhythm (" + ", ".join(rhythm[w] for w in wa) + ")") if wa == wb else \
        (", ".join(rhythm[w] for w in wa) + " vs " + ", ".join(rhythm[w] for w in wb))
    return f"Same disease model, same stage: the optimizer picked {where}, with {rh}."


def method_table(stage: dict) -> pd.DataFrame:
    df = pd.DataFrame(stage["rows"] + stage.get("policy", {}).get("rows", []) + stage.get("device", {}).get("rows", []))
    g = df.groupby("method")
    out = g[["J", "D", "recall", "percent_restored"]].mean().join(
        g["percent_restored"].agg(["min", "max"]).rename(columns={"min": "lo", "max": "hi"}))
    out = out.reindex([m for m in METHOD_LABELS if m in out.index])
    out["label"] = [METHOD_LABELS[m] for m in out.index]
    return out


# ---------- charts ----------
def brain_map(values: np.ndarray, title: str, scheme: str, domain=(0, 1), targets: list[Target] | None = None,
              legend: str = "", memory: bool = False, mid: float | None = None) -> alt.Chart:
    """Top-down view of the 80 cortical regions (atlas centroids), front of the head at the top."""
    t = region_table().assign(value=np.asarray(values, float))
    xr, yr = t.x.max() - t.x.min(), t.y.max() - t.y.min()
    w = 300
    base = alt.Chart(t).encode(
        x=alt.X("x:Q", axis=None, scale=alt.Scale(domain=[t.x.min() - 8, t.x.max() + 8])),
        y=alt.Y("y:Q", axis=None, scale=alt.Scale(domain=[t.y.min() - 8, t.y.max() + 8])),
        tooltip=[alt.Tooltip("label:N", title="region"), alt.Tooltip("value:Q", title=legend or title, format=".2f")])
    if scheme == "neutral":                      # target map: plain grey brain so the targets stand out
        dots = base.mark_circle(size=150, color="#3a4256", opacity=0.9)
    else:
        dots = base.mark_circle(size=170, stroke="#1d212a", strokeWidth=0.6, opacity=0.95).encode(
            color=alt.Color("value:Q", title=legend or title,
                            scale=alt.Scale(scheme=scheme, domain=list(domain), domainMid=mid) if mid is not None
                            else alt.Scale(scheme=scheme, domain=list(domain))))
    layers = [dots]
    if memory:                                  # the regions whose tau damage deletes the memory network's synapses
        mm = t[t.name.isin(config.MEMORY_REGIONS)].assign(role="memory regions")
        layers.append(alt.Chart(mm).mark_point(size=420, strokeWidth=2.5, filled=False).encode(
            x="x:Q", y="y:Q", color=alt.Color("role:N", title=None, scale=alt.Scale(range=["#e0ebfd"])),
            tooltip=[alt.Tooltip("label:N", title="memory region")]))
    if targets:
        tt = t.iloc[[x.region for x in targets]].assign(
            action=["excite" if x.sign > 0 else "calm" for x in targets],
            num=[str(k + 1) for k in range(len(targets))])   # numbers, not names: neighbours' names overlapped
        tscale = alt.Scale(domain=["excite", "calm"], range=[T["warm"], T["signal"]])
        tcolor = alt.Color("action:N", title="target", scale=tscale)
        layers.append(alt.Chart(tt).mark_circle(size=650, opacity=0.95, stroke="white", strokeWidth=2).encode(
            x="x:Q", y="y:Q", color=tcolor, tooltip=[alt.Tooltip("label:N", title="target"), "action:N"]))
        layers.append(alt.Chart(tt).mark_text(fontWeight="bold", fontSize=14, color="white").encode(
            x="x:Q", y="y:Q", text="num:N", tooltip=[alt.Tooltip("label:N", title="target"), "action:N"]))
    return alt.layer(*layers).resolve_scale(color="independent").properties(
        title=alt.TitleParams(title, subtitle="seen from above, front at top, left on left", subtitleColor="#8a8f98"),
        width=w, height=int(w * yr / xr), padding={"left": 14, "right": 6, "top": 6, "bottom": 6})


def spectrum_chart(freqs, series: dict[str, list], colors: dict[str, str], fmax: float = 30.0) -> alt.Chart:
    f = np.asarray(freqs)
    keep = (f >= 2) & (f <= fmax)
    df = pd.concat([pd.DataFrame({"Hz": f[keep], "log10 power": np.asarray(v)[keep], "brain": k})
                    for k, v in series.items()])
    return alt.Chart(df).mark_line(strokeWidth=2.2).encode(
        x=alt.X("Hz:Q", title="frequency (Hz)"), y=alt.Y("log10 power:Q", scale=alt.Scale(zero=False)),
        color=alt.Color("brain:N", scale=alt.Scale(domain=list(colors), range=list(colors.values())),
                        legend=alt.Legend(orient="top", title=None)),
        strokeDash=alt.condition(alt.datum.brain == "healthy", alt.value([5, 3]), alt.value([1, 0])),
        # untreated is drawn wide and light underneath: treated often lies right on top of it
        strokeWidth=alt.condition(alt.datum.brain == "untreated", alt.value(5.5), alt.value(2.2)),
        strokeOpacity=alt.condition(alt.datum.brain == "untreated", alt.value(0.75), alt.value(1.0)),
        tooltip=["brain:N", alt.Tooltip("Hz:Q", format=".1f"), alt.Tooltip("log10 power:Q", format=".2f")],
    ).properties(height=260)


def cohort_table(bundles: dict, year: int) -> pd.DataFrame:
    """One row per demo patient at this stage: personalized vs the best fixed plan (judge-seed means)."""
    rows = []
    for pid_, b in bundles.items():
        st_ = b["stages"].get(str(year))
        if not st_:
            continue
        mt_ = method_table(st_)
        fixed = mt_.drop(index=[m for m in ("optimized", "policy", "device", "no_treatment") if m in mt_.index])
        best = fixed.percent_restored.idxmax()
        p_ = plan_of(st_)
        rows.append({"patient": f"Patient {pid_}", "personalized": mt_.loc["optimized", "percent_restored"],
                     "best fixed plan": fixed.loc[best, "percent_restored"], "best fixed": METHOD_LABELS[best],
                     "beats every fixed plan (J)": bool(mt_.loc["optimized", "J"] < fixed.J.min()),
                     "plan": p_.to_text(pretty).replace(" hz", " Hz"),
                     "first target": pretty[p_.targets[0].region] if p_.targets else "none",
                     "source": st_["source"]})
    return pd.DataFrame(rows)


def cohort_chart(ct: pd.DataFrame) -> alt.Chart:
    long = ct.melt(id_vars=["patient", "plan", "best fixed"], value_vars=["personalized", "best fixed plan"],
                   var_name="method", value_name="% restored")
    order = list(ct.sort_values("personalized", ascending=False).patient)
    y = alt.Y("patient:N", sort=order, title=None, axis=alt.Axis(labelOverlap=False, labelFontSize=12))
    band = alt.Chart(pd.DataFrame({"lo": [-NOISE_PCT], "hi": [NOISE_PCT]})).mark_rect(
        color="#9e9e9e", opacity=0.18).encode(x="lo:Q", x2="hi:Q")
    rule = alt.Chart(ct).mark_rule(color="#888").encode(y=y, x="best fixed plan:Q", x2="personalized:Q")
    pts = alt.Chart(long).mark_circle(size=110, opacity=1).encode(
        y=y, x=alt.X("% restored:Q", title="% of healthy rhythm pattern restored (judge seeds)"),
        color=alt.Color("method:N", scale=alt.Scale(domain=["personalized", "best fixed plan"], range=[OURS, GREY]),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["patient:N", "method:N", alt.Tooltip("% restored:Q", format=".1f"), "plan:N", "best fixed:N"])
    return (band + rule + pts).properties(height=max(160, 30 * len(ct) + 40))


def method_bars(mt: pd.DataFrame) -> alt.Chart:
    df = mt.reset_index().rename(columns={"index": "method"})
    df["xl"] = df.label.str.replace(" (", "|(", regex=False)        # "|" = line break in the axis label
    order = list(df.xl)
    x = alt.X("xl:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, labelLimit=160, labelFontSize=11.5,
                                                            labelOverlap=False, labelExpr="split(datum.label, '|')"))
    band = alt.Chart(pd.DataFrame({"lo": [-NOISE_PCT], "hi": [NOISE_PCT]})).mark_rect(color="#9e9e9e", opacity=0.18).encode(
        y="lo:Q", y2="hi:Q")
    bars = alt.Chart(df).mark_bar(width=46).encode(
        x=x, y=alt.Y("percent_restored:Q", title="% of healthy rhythm pattern restored"),
        color=alt.Color("method:N", legend=None, scale=alt.Scale(
            domain=list(METHOD_LABELS), range=[OURS, POLICY, DEVICE] + [GREY] * (len(METHOD_LABELS) - 3))),
        tooltip=["label:N", alt.Tooltip("percent_restored:Q", title="mean %", format=".1f"),
                 alt.Tooltip("lo:Q", title="lowest seed", format=".1f"),
                 alt.Tooltip("hi:Q", title="highest seed", format=".1f"),
                 alt.Tooltip("recall:Q", format=".2f"), alt.Tooltip("J:Q", title="J (lower is better)", format=".3f")])
    err = alt.Chart(df).mark_rule(strokeWidth=1.5).encode(x=x, y="lo:Q", y2="hi:Q")
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=T["mist"]).encode(y="y:Q")
    return (band + bars + err + zero).properties(height=320)


def memory_grid(wrong: list[int], n: int, title: str, cols: int = 20) -> alt.Chart:
    """One stored memory as a grid of its neurons: blue = recalled right, orange = recalled wrong."""
    bad = set(wrong)
    df = pd.DataFrame({"col": [i % cols for i in range(n)], "row": [i // cols for i in range(n)],
                       "state": ["wrong" if i in bad else "right" for i in range(n)], "neuron": list(range(n))})
    return alt.Chart(df).mark_rect(stroke="#0c0f14", strokeWidth=1.5).encode(
        x=alt.X("col:O", axis=None), y=alt.Y("row:O", axis=None),
        color=alt.Color("state:N", scale=alt.Scale(domain=["right", "wrong"], range=["#0072B2", "#D55E00"]),
                        legend=None),
        tooltip=["neuron:Q", "state:N"]).properties(
        title=alt.TitleParams(title, fontSize=12), width=260, height=130)


def scan_chart(rows: list[dict], plan: Plan) -> alt.Chart:
    chosen = {t.region for t in plan.targets}
    df = pd.DataFrame(rows).sort_values("J").assign(
        region_name=lambda d: [voice.pretty_region(names[r]) for r in d.region],
        action=lambda d: ["excite" if x > 0 else "calm" for x in d.sign],
        chosen=lambda d: [r in chosen for r in d.region])
    df["label"] = [f"{'★ ' if c else ''}{n} ({a}, {amp:.2f})"
                   for n, a, amp, c in zip(df.region_name, df.action, df.amplitude, df.chosen)]
    df["gain"] = 1.0 - df.J                          # > 0: better than no treatment
    df["x0"] = 0.0
    y = alt.Y("label:N", sort=list(df.label), axis=None)
    xs = alt.Scale(domain=[min(df.gain.min(), 0.0) - 0.005, max(df.gain.max(), 0.0) * 1.05 + 0.005])
    bars = alt.Chart(df).mark_bar(height=20).encode(
        y=y, x=alt.X("x0:Q", scale=xs, title="improvement over no treatment (1 − J, higher is better)"),
        x2="gain:Q",
        color=alt.Color("action:N", scale=alt.Scale(domain=["excite", "calm"], range=[T["warm"], T["signal"]]),
                        legend=alt.Legend(orient="top", title=None)),
        opacity=alt.condition(alt.datum.chosen, alt.value(1.0), alt.value(0.55)),
        tooltip=[alt.Tooltip("region_name:N", title="region"), "action:N",
                 alt.Tooltip("amplitude:Q", title="strength (model units)", format=".2f"),
                 alt.Tooltip("J:Q", format=".3f"), alt.Tooltip("percent_restored:Q", title="% restored", format=".1f"),
                 alt.Tooltip("recall:Q", format=".2f")])
    text = alt.Chart(df).mark_text(align="left", dx=6, fontSize=12, fontWeight="bold").encode(   # theme text colour
        y=y, x=alt.X("x0:Q", scale=xs), text="label:N")
    one = alt.Chart(pd.DataFrame({"x": [0.0]})).mark_rule(color="#888", size=1.5).encode(x=alt.X("x:Q", scale=xs))
    return (bars + text + one).properties(height=26 * len(df) + 50)


def fix_3d_camera():
    # Plotly 3D inside Streamlit can draw with the WebGL camera far out (the brain shows as a dot) or, after a
    # button rerun, zoomed in with stale bounds, although the figure's camera is right; it can also go wrong
    # later, when the plot is scrolled into view. Re-applying the figure's own camera fixes every case.
    # So: one page-wide watcher that never stops, re-applying each scene's camera once per new figure and
    # whenever the GL eye drifts from the layout eye (Agent A's tested version, 1:02 AM). Wrapped in a
    # function because st.html scripts share the page's global scope. Re-applying gd.layout.sceneN.camera
    # keeps the user's own rotation, so nothing jumps.
    st.html("""<script>  // run %s
    (() => {
      const W = window.parent;
      const norm = v => Math.hypot(v[0], v[1], v[2]);
      const scenes = gd => Object.keys(gd._fullLayout).filter(k => /^scene\\d*$/.test(k));
      const off = (gd, k) => { const sc = gd._fullLayout[k]._scene, cam = gd._fullLayout[k].camera;
        if (!sc || !sc.glplot || !sc.glplot.camera || !cam) return false;
        const want = cam.eye, got = sc.glplot.camera.eye;
        return Math.abs(norm(got) / norm([want.x, want.y, want.z]) - 1) > 0.2; };
      const fix = async gd => { const upd = {};
        for (const k of scenes(gd)) if (gd.layout[k] && gd.layout[k].camera)
          upd[k + '.camera'] = JSON.parse(JSON.stringify(gd.layout[k].camera));
        gd.__rewireBusy = true; try { await W.Plotly.relayout(gd, upd); } finally { gd.__rewireBusy = false; } };
      const check = async () => { if (!W.Plotly) return;
        for (const gd of W.document.querySelectorAll('.js-plotly-plot')) {
          if (!gd._fullLayout || gd.__rewireBusy || !scenes(gd).length) continue;
          const fresh = gd.__rewireData !== gd.data;          // new figure after a rerun: re-apply once
          if (fresh || scenes(gd).some(k => off(gd, k))) { gd.__rewireData = gd.data; await fix(gd); } } };
      if (W.__rewireCamTimer) clearInterval(W.__rewireCamTimer);
      W.__rewireCamTimer = setInterval(check, 700);           // never stops
    })();
    </script>""" % time.time_ns(), unsafe_allow_javascript=True)


def play_briefing(text: str, audience: str, key: str):
    path = voice.cached_audio(text, audience)
    if path:
        st.audio(str(path), format="audio/mp3")
        return
    if not voice.has_key():
        st.info("No cached audio for this briefing and no ElevenLabs key on this machine, so the text is shown "
                "instead. To add audio: put the key in `.env`, then run `python scripts/precompute_demo.py --voice-only`.")
        return
    if st.button("Play briefing (ElevenLabs)", key=key, type="primary"):
        try:
            with st.spinner("Generating voice (a few seconds, then cached)..."):
                st.audio(str(voice.synthesize(text, audience=audience)), format="audio/mp3", autoplay=True)
        except Exception as e:                        # the demo must never crash
            st.warning(f"Voice unavailable right now ({type(e).__name__}). The text above is the full briefing.")


# ---------- page ----------
bundles = load_bundles()
names = regions.names()
pretty = [voice.pretty_region(n) for n in names]

st.sidebar.markdown('<div class="rw-label">Control panel</div><div style="font-size:26px;font-weight:600;'
                    'letter-spacing:-.04em;color:#e0ebfd;margin:2px 0 4px">Rewire</div>', unsafe_allow_html=True)
st.sidebar.caption("Planning brain stimulation for **simulated** Alzheimer's patients. "
                   "A research demo: doses are in model units, not milliamps. Not medical advice.")
if not bundles:
    st.title("Rewire")
    st.error("No demo data yet. Build it once (no internet needed afterwards):")
    st.code("python scripts/precompute_demo.py", language="bash")
    st.stop()

ids = list(bundles)
pid = st.sidebar.selectbox("Simulated patient", ids, format_func=lambda i: f"Patient {i}",
                           index=ids.index(config.DEMO_DEFAULT_PATIENT) if config.DEMO_DEFAULT_PATIENT in ids else 0)
B = bundles[pid]
stage_years = [int(y) for y in B["stages"]]
side = {"both": "both sides", "left": "left side", "right": "right side"}.get(B["tau_seed_side"], B["tau_seed_side"])
src = sorted({st_["source"] for st_ in B["stages"].values()})
st.sidebar.html(
    '<div class="rw-side">'
    f'<div><div class="rw-label">Patient</div><div class="rw-v">{pid:03d}</div></div>'
    f'<div><div class="rw-label">Tau starts</div><div class="rw-v">{side}</div></div>'
    f'<div><div class="rw-label">Plans at</div><div class="rw-v">yr {" / ".join(str(y) for y in stage_years)}</div></div>'
    f'<div><div class="rw-label">Source</div><div class="rw-v">{", ".join(src)}</div></div>'
    '</div>')
intro_clip = voice.cached_audio(voice.INTRO, "clinician")
if intro_clip:
    st.sidebar.caption("Hear a 30-second introduction (ElevenLabs):")
    st.sidebar.audio(str(intro_clip), format="audio/mp3")
elif voice.has_key() and st.sidebar.button("Hear a 30-second introduction"):
    try:
        st.sidebar.audio(str(voice.synthesize(voice.INTRO, audience="clinician")), format="audio/mp3", autoplay=True)
    except Exception as e:
        st.sidebar.caption(f"Voice unavailable right now ({type(e).__name__}).")
with st.sidebar.expander("New here? The 60-second tour", expanded=True):
    st.markdown("1. **3D brain**: drag the year slider and watch pathways go from working to weakened to lost.\n"
                "2. **Patient**: slide 0 → 30 years; amyloid, then tau; the rhythm slows, memory fades.\n"
                "3. **Treat**: press **Recommend a plan**, then play the spoken briefing.\n"
                "4. **Compare**: this plan vs 4 one-size-fits-all treatments, and every patient.\n"
                "5. **Under the hood**: limits, evidence, and our AI use log.")
if any(s["source"] == "quick" for s in B["stages"].values()):
    st.sidebar.warning("This patient's plan is from a quick dev run, not the real search.")

ui.hero(st, {
    "tl": "<b>Rewire</b> / lab build<br>NeuroHack Fall 2026",
    "tr": "80 regions · HCP connectome<br>Hopf oscillators · 10.1 Hz",
    "bl": f"t 00 → 30 yr · amyloid → tau<br>cohort 200 · held-out {len(bundles)}",
    "br": f"patient <b>{pid:03d}</b> · plans at yr {' / '.join(str(y) for y in stage_years)}<br>model units · not medical advice"})
st.markdown('<p style="color:#8795ad;font-size:15px;margin:-.2rem 0 .9rem">An 80-region simulated brain develops '
            "Alzheimer's-like damage over 30 years. An optimizer searches for <b style='color:#e0ebfd'>where</b> and "
            "<b style='color:#e0ebfd'>how hard</b> to stimulate it to move rhythm and memory back toward healthy. "
            "Everything heavy was computed ahead of time.</p>", unsafe_allow_html=True)

tab_3d, tab_p, tab_t, tab_c, tab_h = st.tabs(["1 · 3D brain", "2 · Patient", "3 · Treat", "4 · Compare",
                                              "5 · Under the hood"], key="page", on_change="rerun")
ALL_TABS = os.environ.get("REWIRE_ALL_TABS") == "1"     # tests: render every tab in one run


def is_open(tab) -> bool:
    """Only the open tab runs (faster reruns; Plotly 3D gets its real size instead of a hidden tab's)."""
    return ALL_TABS or tab.open is not False

# ---------- 1. Patient ----------
with tab_p:
    if is_open(tab_p):
        yrs = [int(y["year"]) for y in B["years"]]
        year = st.select_slider("Disease year (drag to watch the disease spread)", options=yrs,
                                value=min(yrs, key=lambda y: abs(y - stage_years[-1])))
        Y = B["years"][yrs.index(year)]
        H = B["healthy"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Alpha centre (Hz)", f"{Y['cog_hz']:.2f}", f"{Y['cog_hz'] - H['cog_hz']:+.2f} vs healthy",
                  delta_color="off")
        m2.metric("Recall (0-1)", f"{Y['recall']:.2f}", f"{Y['recall'] - H['recall']:+.2f} vs healthy",
                  delta_color="normal")
        m3.metric("Activity vs healthy", f"x{np.mean(Y['hyperactivity']):.2f}",
                  help="Above 1 = hyperactive (early amyloid stage); below 1 = quieting (tau stage)")
        m4.metric("Memory damage", f"{Y['memory_d']:.2f}", help="Tau damage in the 4 memory regions (ringed in white on the tau map: fusiform and inferior temporal, left and right). 0 = intact, 1 = fully damaged")

        a, b, c = st.columns(3)
        a.altair_chart(brain_map(Y["amyloid"], f"Amyloid damage, year {year}", "inferno", legend="amyloid"),
                       width="content")
        b.altair_chart(brain_map(Y["tau"], f"Tau damage, year {year}", "viridis", legend="tau", memory=True),
                       width="content")
        c.altair_chart(brain_map(Y["hyperactivity"], f"Activity vs healthy, year {year}", "blueorange",
                                 domain=(0, 2.5), mid=1.0, legend="x healthy"), width="content")

        left, right = st.columns(2)
        with left:
            st.markdown("**Brain rhythm: healthy vs this year**")
            st.altair_chart(spectrum_chart(B["freqs"], {"healthy": H["spectrum"], f"year {year}": Y["spectrum"]},
                                           {"healthy": HEALTHY, f"year {year}": PATIENT_LINE}), width="stretch")
        with right:
            st.markdown("**Over 30 years**")
            traj = pd.DataFrame({"year": yrs, "alpha centre (Hz)": [y["cog_hz"] for y in B["years"]],
                                 "recall": [y["recall"] for y in B["years"]]})
            base = alt.Chart(traj).encode(x=alt.X("year:Q", title="disease year"))
            hz = base.mark_line(point=True, color=PATIENT_LINE).encode(
                y=alt.Y("alpha centre (Hz):Q", scale=alt.Scale(zero=False), axis=alt.Axis(titleColor=PATIENT_LINE)))
            rc = base.mark_line(point=True, color=OURS, strokeDash=[4, 2]).encode(
                y=alt.Y("recall:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(titleColor=OURS)))
            now = alt.Chart(pd.DataFrame({"year": [year]})).mark_rule(color=T["mist"], strokeDash=[4, 2]).encode(x="year:Q")
            st.altair_chart(alt.layer(hz, rc, now).resolve_scale(y="independent").properties(height=260),
                            width="stretch")
        st.caption("Amyloid spreads first and makes regions hyperactive; tau follows from the temporal lobe, "
                   "regions quiet down and the alpha rhythm slows. Memory loss starts once tau reaches the memory regions.")

        TR = B.get("tracts")
        if TR:
            ui.section(st, "02 · pathways", "The major pathways Alzheimer's damages")
            tdf = pd.concat([pd.DataFrame({"year": TR["years"], "integrity": v, "pathway": k})
                             for k, v in TR["integrity"].items()])
            now_tr = tdf[tdf.year == min(TR["years"], key=lambda y_: abs(y_ - year))]
            lines = alt.Chart(tdf).mark_line(point=True, strokeWidth=2).encode(
                x=alt.X("year:Q", title="disease year"),
                y=alt.Y("integrity:Q", title="connection strength left (1 = healthy)", scale=alt.Scale(domain=[0, 1.05])),
                color=alt.Color("pathway:N", legend=alt.Legend(orient="right", title=None, labelLimit=260),
                                scale=alt.Scale(range=["#4a80e8", "#ff8a4c", "#7fd1b9", "#b48cf0", "#f2c14e",
                                                       "#e86a8a", "#5cc8e8", "#a3d977", "#d9a066", "#8795ad"])),
                tooltip=["pathway:N", "year:Q", alt.Tooltip("integrity:Q", format=".2f")])
            rule = alt.Chart(pd.DataFrame({"year": [year]})).mark_rule(color=T["mist"], strokeDash=[4, 2]).encode(x="year:Q")
            c1, c2 = st.columns([1.8, 1.2])
            c1.altair_chart((lines + rule).properties(height=300), width="stretch")
            c2.dataframe(now_tr.sort_values("integrity")[["pathway", "integrity"]].rename(
                columns={"integrity": f"yr {year}"}), hide_index=True, width="stretch",
                column_config={"pathway": st.column_config.TextColumn(width=240),
                               f"yr {year}": st.column_config.NumberColumn(
                                   width=64, format="%.2f", help=f"Connection strength left at year {year} (1 = healthy)")})
            miss = "; ".join(f"**{k}** ({v})" for k, v in TR.get("missing", {}).items())
            st.caption("Each pathway is the set of connectome links between the cortical regions at its two ends "
                       "(our 80 regions are cortex only, so this is a stand-in for the real white-matter tract). "
                       "In this model the pathways fail almost together, around years 21-27; in real Alzheimer's the "
                       "parahippocampal cingulum and fornix go first, a known limit of our spread model."
                       + (f" Not shown: {miss}." if miss else ""))

        MP = B.get("memory_picture")
        if MP:
            ui.section(st, "03 · memory", "Inside the memory network")
            yi = min(range(len(MP["years"])), key=lambda i_: abs(MP["years"][i_]["year"] - year))
            Y0, Yy = MP["years"][0], MP["years"][yi]
            g1, g2, g3 = st.columns([1, 1, 1.2])
            g1.altair_chart(memory_grid(Y0["wrong"], MP["n"], "Year 0: healthy"), width="content")
            g2.altair_chart(memory_grid(Yy["wrong"], MP["n"], f"Year {year}"), width="content")
            g3.metric(f"Neurons wrong, year {year}", f"{len(Yy['wrong'])} of {MP['n']}",
                      help=f"Neurons recalling this memory wrongly at year {year}. One typical stored memory (the one "
                           "whose recall is closest to the average over all 20).")
            g3.caption("A Hopfield network of 200 model neurons stores 20 memories. Tau in the memory regions "
                       "deletes synapses; each square is one neuron after recall from a noisy cue: blue = right, "
                       "orange = wrong. Same recall the score above averages, shown for one typical memory.")

# ---------- 2. Treat ----------
with tab_t:
    if is_open(tab_t):
        ty = st.radio("Disease stage to treat", stage_years, horizontal=True, format_func=lambda y: f"year {y}",
                      index=len(stage_years) - 1)
        S = B["stages"][str(ty)]
        plan = plan_of(S)
        mt = method_table(S)
        opt = mt.loc["optimized"]
        if st.button("Recommend a plan", type="primary"):
            st.session_state["shown"] = True
        if not st.session_state.get("shown"):
            st.info("Press **Recommend a plan**. It loads the plan the optimizer found for this patient ahead of time "
                    "(scan of every region, then a Bayesian search over up to 2 targets, sign, strength and rhythm).")
        else:
            ui.plan_card(st, f"Recommended plan · patient {pid:03d} · year {ty}", plan.to_text(pretty).replace(" hz", " Hz"))
            st.caption(f"Source: {SOURCE_LABELS.get(S['source'], S['source'])}. Outcomes are means over "
                       f"{len({r['seed'] for r in S['rows']})} fresh noise seeds the optimizer never saw.")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Rhythm restored", f"{opt.percent_restored:.0f}%",
                      help=f"How far D (distance to healthy) moved from untreated (0%) to healthy (100%). "
                           f"Within ±{NOISE_PCT:.0f}% is run-to-run noise.")
            memory_matters = S["recall_healthy"] - S["recall_untreated"] >= config.RECALL_DEFICIT_FLOOR
            m2.metric("Memory recall", f"{opt.recall:.2f}", f"{opt.recall - S['recall_untreated']:+.2f}"
                      if memory_matters else "no deficit yet", delta_color="normal" if memory_matters else "off")
            m3.metric("Alpha peak (Hz)", f"{S['peak_treated']:.2f}", f"{S['peak_treated'] - S['peak_untreated']:+.2f}",
                      delta_color="off", help="Single run on the search seed (same run as the spectrum below). 10 Hz stimulation "
                           "itself adds power at 10 Hz, so a peak near 10 Hz is partly the stimulus, not a cure. "
                           "D uses the alpha centre of gravity and power, scored on fresh seeds.")
            m4.metric("Total dose (model units)", f"{plan.total_dose():.2f}", help=f"Cap {config.A_MAX_STIM} per target")

            a, b = st.columns([1, 1.3])
            with a:
                if plan.targets:
                    st.altair_chart(brain_map(np.zeros(len(names)), "Where to stimulate", "neutral",
                                              targets=plan.targets), width="content")
                else:
                    st.info("No target: at this stage every plan the optimizer tried scored worse than doing "
                            "nothing (J above 1), so it recommends no stimulation.")
            with b:
                st.markdown("**Spectrum: healthy vs untreated vs treated**")
                st.altair_chart(spectrum_chart(B["freqs"], {"healthy": B["healthy"]["spectrum"],
                                                            "untreated": S["spectrum_untreated"],
                                                            "treated": S["spectrum_treated"]},
                                               {"healthy": HEALTHY, "untreated": T["mist"], "treated": OURS},
                                               fmax=45 if any(t.waveform == "40hz" for t in plan.targets) else 30),
                                width="stretch")
                if plan.targets:
                    st.dataframe(pd.DataFrame([{"#": k + 1, "region": pretty[t.region], "action": "excite" if t.sign > 0 else "calm",
                                                "rhythm": {"steady": "steady", "10hz": "10 Hz", "40hz": "40 Hz"}[t.waveform],
                                                "strength (model units)": round(t.amplitude, 2),
                                                "scalp": "yes" if bool(region_table().scalp_reachable[t.region]) else "no"}
                                               for k, t in enumerate(plan.targets)]), hide_index=True, width="stretch",
                                 column_config={"#": st.column_config.NumberColumn(width=28),
                                                "action": st.column_config.TextColumn(width=62),
                                                "rhythm": st.column_config.TextColumn(width=62),
                                                "strength (model units)": st.column_config.NumberColumn(
                                                    "strength (model)", width=124, format="%.2f", help="Model units, 0-1; not milliamps"),
                                                "scalp": st.column_config.TextColumn(width=60, help="Can scalp electrodes reach this region? (no = deep, DBS only)")})

            dev = S.get("device")
            if dev:
                st.markdown("**Device version of this plan** (scalp electrodes)")
                if dev["montage"]:
                    c1, c2 = st.columns([1.2, 1])
                    with c1:
                        st.dataframe(pd.DataFrame([{"electrode (10-10)": n, "role": "anode (+)" if mA > 0 else "return (−)",
                                                    "current (mA, illustrative)": round(mA, 2)} for n, mA in dev["montage"]]),
                                     hide_index=True, width="stretch")
                    with c2:
                        dt = method_table(S)
                        if "device" in dt.index:
                            st.metric("Rhythm restored (device version, judge seeds)", f"{dt.loc['device', 'percent_restored']:.0f}%",
                                      **versus(dt.loc['device', 'percent_restored'] - opt.percent_restored, 0, "the ideal plan"))
                        st.metric("Intended targets reached", f"{dev['fraction'] * 100:.0f}%",
                                  help="How much of each target's intended strength this montage delivers with the right sign, "
                                       "averaged over targets. Scalp fields are broad, so other regions get some too.")
                    if st.toggle("Show the electrodes on the head (3D)", key=f"dev3d_{pid}_{ty}"):
                        try:
                            from rewire import device_view
                            st.plotly_chart(device_view.device_figure([tuple(m) for m in dev["montage"]], plan.targets),
                                            width="stretch", key=f"devfig_{pid}_{ty}")
                            fix_3d_camera()
                        except Exception as e:                 # the device view must never break the Treat tab
                            st.warning(f"3D device view unavailable ({type(e).__name__}).")
                    st.caption(f"{dev['text']}. The nearest real tDCS montage (pairs and 4x1 rings at up to the device cap) "
                               "whose simulated field reaches the plan's targets, then simulated like any plan. The mA "
                               "values only map a device onto the model's units: illustrative, not a dose or a device "
                               "setting, and not medical advice.")
                else:
                    st.caption(f"Device version: {dev['text']}. This target is out of scalp reach; it would need "
                               "deep stimulation (DBS). Illustrative only, not medical advice.")

            MP = B.get("memory_picture")
            if MP and str(ty) in MP.get("treated", {}) and plan.targets:
                yi = min(range(len(MP["years"])), key=lambda i_: abs(MP["years"][i_]["year"] - ty))
                U, T_ = MP["years"][yi], MP["treated"][str(ty)]
                st.markdown("**One memory, before and after** (200 model neurons; blue = recalled right, orange = wrong)")
                m1_, m2_, m3_ = st.columns([1, 1, 1.2])
                m1_.altair_chart(memory_grid(U["wrong"], MP["n"], f"Untreated: {len(U['wrong'])} wrong"), width="content")
                m2_.altair_chart(memory_grid(T_["wrong"], MP["n"], f"With this plan: {len(T_['wrong'])} wrong"),
                                 width="content")
                m3_.caption(f"Stimulation that reaches the memory regions strengthens their surviving synapses "
                            f"(×{T_['compensation']:.2f} here), so the same damaged network recalls better. One "
                            f"typical stored memory; the recall score averages all 20.")

            if S.get("scan_top"):
                with st.expander("Why this target? The single-region scan the search started from"):
                    st.altair_chart(scan_chart(S["scan_top"], plan), width="stretch")
                    st.caption("Every scalp-reachable region was first tried alone (excite and calm, steady). Bars show "
                               "how much each region's best single plan beats no treatment on the score J (dose and "
                               "target-count costs included; a bar left of 0 would mean worse than doing nothing). ★ and solid colour = regions in the final plan. The "
                               "Bayesian search then combined the best 15 regions with strengths and rhythms.")

            recommend = get_policy()
            if recommend is not None:
                st.divider()
                ui.section(st, "policy · surrogate MLP", "Instant plan from the learned policy")
                st.caption("A neural network trained on the cohort's region scans predicts the score of every single-region "
                           "plan for this brain and keeps the best regions (1 at year 18, 2 at year 24), at the strength "
                           "the optimizer typically chose for that stage. It takes milliseconds instead of minutes, but "
                           "it only proposes steady stimulation (no 10 or 40 Hz rhythm).")
                try:
                    from rewire import policy as _pol
                    _t = time.strftime("%-I:%M %p", time.localtime(_pol.SURROGATE_PATH.stat().st_mtime))
                    st.caption("Model file `results/policy_surrogate.pt`, trained on all 140 training patients. On 30 new "
                               "patients (E8): at year 24 nearly as good as the full search (median J 0.850 vs 0.839) in "
                               "milliseconds; at year 18 it doesn't help, so use the full search there.")
                except Exception:
                    pass
                key = f"pol_{pid}_{ty}"
                if st.button("Ask the learned policy", key=f"btn_{key}"):
                    t0 = time.perf_counter()
                    pplan = recommend(np.asarray(S["features"], np.float32))
                    st.session_state[key] = (pplan, (time.perf_counter() - t0) * 1000)
                if key in st.session_state:
                    pplan, ms = st.session_state[key]
                    ui.plan_card(st, f"Learned policy · answered in {ms:.0f} ms", pplan.to_text(pretty).replace(" hz", " Hz"),
                                 accent="#9db8f2")
                    scored = S.get("policy")
                    if scored and plan_of(scored).to_text() == pplan.to_text():
                        pt = method_table(S).loc["policy"]
                        q1, q2, q3 = st.columns(3)
                        q1.metric("Rhythm restored (policy plan)", f"{pt.percent_restored:.0f}%",
                                  **versus(pt.percent_restored - opt.percent_restored, 0, "the full optimizer"))
                        q2.metric("Memory recall (policy plan)", f"{pt.recall:.2f}",
                                  **versus(pt.recall - opt.recall, 2, "the full optimizer"))
                        q3.metric("Score J (lower is better)", f"{pt.J:.2f}",
                                  **versus(pt.J - opt.J, 2, "the full optimizer"))
                        st.caption("Scored on the same noise seeds the optimizer never saw. Late in the disease most of "
                                   "the benefit is memory, so compare recall too.")
                    else:
                        st.caption("This plan hasn't been scored by simulation yet; that happens offline "
                                   "(`scripts/precompute_demo.py`), never live in the app.")
                    same = {t.region for t in pplan.targets} & {t.region for t in plan.targets}
                    st.caption("Same target region as the full optimizer." if same else
                               "Different target from the full optimizer." if pplan.targets or plan.targets else
                               "Both say: no stimulation.")

            st.divider()
            ui.section(st, "voice · ElevenLabs", "Spoken briefing")
            audience = st.radio("Who is listening?", voice.AUDIENCES, horizontal=True,
                                format_func=lambda a: {"clinician": "Clinician (technical)",
                                                       "patient": "Patient or caregiver (plain words)",
                                                   "patient_es": "Paciente o cuidador (español)"}[a])
            text = voice.briefing_from_bundle(B, ty, audience, names)
            st.markdown(f"> {text}")
            play_briefing(text, audience, key=f"play_{pid}_{ty}_{audience}")
            st.caption("The script is filled in from a fixed template with the numbers above (no language model "
                       "writes it), so every spoken number can be checked. Voice by ElevenLabs.")

# ---------- 3. Compare ----------
with tab_c:
    if is_open(tab_c):
        cy = st.radio("Stage", stage_years, horizontal=True, format_func=lambda y: f"year {y}",
                      index=len(stage_years) - 1, key="cmp_year")
        mtc = method_table(B["stages"][str(cy)])
        ui.section(st, f"01 · patient {pid:03d} · year {cy}", "Personalized plan vs one-size-fits-all")
        st.altair_chart(method_bars(mtc), width="stretch")
        st.caption(f"Bars: mean over fresh noise seeds; lines: lowest to highest seed. Grey band: ±{NOISE_PCT:.1f}%, "
                   "within 2x run-to-run noise. Baselines: no treatment; 40 Hz to every region (gamma sensory "
                   "stimulation idea); excite both precunei (Koch 2022); excite left DLPFC (common rTMS target).")
        show = mtc[["label", "percent_restored", "recall", "D", "J"]].rename(columns={
            "label": "plan", "percent_restored": "% restored", "D": "D (distance to healthy)", "J": "J (lower is better)"})
        show["% restored"] = show["% restored"].round(1) + 0.0          # + 0.0 turns -0.0 into 0.0
        st.dataframe(show, hide_index=True, width="stretch", column_config={
            "% restored": st.column_config.NumberColumn(format="%.1f"),
            "recall": st.column_config.NumberColumn(format="%.2f"),
            "D (distance to healthy)": st.column_config.NumberColumn(format="%.3f"),
            "J (lower is better)": st.column_config.NumberColumn(format="%.3f")})

        ct = cohort_table(bundles, cy)
        if len(ct) > 1:
            ui.section(st, f"02 · cohort · year {cy}", "Every patient in this demo")
            st.altair_chart(cohort_chart(ct), width="stretch")
            n_beat = int(ct["beats every fixed plan (J)"].sum())
            n_none = int((ct["first target"] == "none").sum())
            top = ct[ct["first target"] != "none"]["first target"].value_counts()
            st.caption(f"Blue: this patient's personalized plan; grey: the best of the 4 fixed plans *for that patient* "
                       f"(a generous comparison). The personalized plan scores better than every fixed plan in "
                       f"{n_beat} of {len(ct)} patients"
                       + (f"; {n_none} get 'no stimulation'" if n_none else "")
                       + (f". Most common first target: {top.index[0]} ({top.iloc[0]} of {len(ct)})." if len(top) else ".")
                       + " Grey band: within 2x run-to-run noise.")
            with st.expander("Each patient's plan"):
                st.dataframe(ct[["patient", "plan", "personalized", "best fixed plan", "best fixed", "source"]].round(1),
                             hide_index=True, width="stretch")

        others = [p_ for p_ in sorted(bundles) if p_ != pid and str(cy) in bundles[p_]["stages"]]
        if others:
            ui.section(st, f"03 · two patients · year {cy}", "Same disease, different plans")
            mine = {t.region for t in plan_of(B["stages"][str(cy)]).targets}
            # open on a patient whose plan shares no target with this one, so the difference shows at once
            differ = [p_ for p_ in others if plan_of(bundles[p_]["stages"][str(cy)]).targets
                      and not mine & {t.region for t in plan_of(bundles[p_]["stages"][str(cy)]).targets}]
            start = others.index(differ[0]) if differ else 0
            other = st.columns([1, 2])[0].selectbox("Compare with", others, index=start,
                                                    format_func=lambda i: f"Patient {i}", key=f"cmp_other_{pid}_{cy}")
            pair = [(p_, bundles[p_]["stages"][str(cy)]) for p_ in (pid, other)]
            pair = [(p_, S_, plan_of(S_), method_table(S_)) for p_, S_ in pair]
            # one row per kind of content, so the two sides line up even when one plan sentence is longer
            for col, (p_, S_, pl, mt_) in zip(st.columns(2), pair):
                with col:
                    if pl.targets:
                        st.altair_chart(brain_map(np.zeros(len(names)), f"Patient {p_}", "neutral",
                                                  targets=pl.targets), width="content")
                    else:
                        st.info(f"Patient {p_}: no stimulation beats doing nothing at this stage.")
            for col, (p_, S_, pl, mt_) in zip(st.columns(2), pair):
                with col:
                    ui.plan_card(st, f"plan · patient {p_:03d} · year {cy}",
                                 pl.to_text(pretty).replace(" hz", " Hz") if pl.targets else "No stimulation.")
            cells = st.columns(6)
            for k, (p_, S_, pl, mt_) in enumerate(pair):
                o, u = mt_.loc["optimized"], mt_.loc["no_treatment"]
                cells[3 * k].metric("Rhythm restored", f"{o['percent_restored']:.1f}%")
                cells[3 * k + 1].metric("Recall", f"{o['recall']:.2f}", f"{o['recall'] - u['recall']:+.2f}")
                cells[3 * k + 2].metric("J", f"{o['J']:.2f}", f"{o['J'] - 1:+.2f}", delta_color="inverse")
            st.caption(plan_differences(plan_of(B["stages"][str(cy)]), plan_of(bundles[other]["stages"][str(cy)]),
                                        pid, other)
                       + " Each map is seen from above, front at the top. Scores are means over noise seeds the "
                         "optimizer never saw; strengths are model units, not milliamps.")

        ui.section(st, "04 · E3 · held-out patients", "Across patients")
        shown = False
        for tag, label in (("_cohort", "held-out cohort patients"), ("", "E3 test patients")):
            fig = config.FIG_DIR / f"e3_vs_baselines{tag}.png"
            summ = config.RESULTS_DIR / f"e3_summary{tag}.csv"
            if fig.exists():
                st.image(str(fig), caption=f"Personalized vs baselines, {label}. Scored on noise seeds the optimizer "
                                           "never saw; paired Wilcoxon on J, Bonferroni x4.")
                memfig = config.FIG_DIR / "e3_memory_cohort.png"
                if tag == "_cohort" and memfig.exists():
                    st.image(str(memfig), caption="The same patients and seeds: memory recall and the overall score J. "
                                                  "Late in the disease the plans work through memory, which the "
                                                  "rhythm figure above can't show.")
                shown = True
            if summ.exists():
                s = pd.read_csv(summ)
                s["method"] = s["method"].map(METHOD_LABELS).fillna(s["method"])
                st.dataframe(s, hide_index=True, width="stretch")
                shown = True
            if shown:
                break
        if not shown:
            st.info("The E3 figure appears here once `experiments/e3_vs_baselines.py` has run.")

# ---------- 4. Under the hood ----------
with tab_h:
    if is_open(tab_h):
        ui.section(st, "01 · pipeline", "How it works")
        st.graphviz_chart("""
        digraph {
          bgcolor="transparent"; rankdir=TB; pad=0.25; nodesep=0.5; ranksep=0.35;
          node [shape=box, style="rounded,filled", fillcolor="#111622", color="#2a3346", fontcolor="#e0ebfd",
                fontname="Helvetica", fontsize=13, penwidth=1.2, margin="0.2,0.1"];
          {rank=same; d; s;} {rank=same; b; m;} {rank=same; j; o;}
          edge [color="#6f7d96", arrowsize=0.7, penwidth=1.1];
          p [label="Virtual patient\\n(200, varied knobs)"]; d [label="Disease engine\\namyloid + tau spread\\n30 years"];
          b [label="Brain model\\n80 Hopf oscillators\\nHCP connectome"]; r [label="Readouts\\nalpha rhythm, power"];
          m [label="Memory model\\nHopfield network"]; s [label="Stimulation plan\\n≤2 targets, sign,\\nstrength, rhythm"];
          j [label="Score J\\n(1 = untreated,\\nlower is better)"]; o [label="Optimizer\\nregion scan → Optuna"];
          c [label="Precomputed\\nresults on disk"]; a [label="This app\\n+ ElevenLabs voice", fillcolor="#173064", color="#4a80e8"];
          p -> d -> b -> r -> j; d -> m -> j; s -> b; s -> m; j -> o -> s; o -> c -> a;
        }""")
        doc = config.ROOT / "docs" / "UNDER_THE_HOOD.md"
        st.markdown(doc.read_text(encoding="utf-8") if doc.exists() else "_docs/UNDER_THE_HOOD.md is missing._")

        ui.section(st, "02 · experiments", "The evidence, one experiment at a time")
        st.caption("Each figure's title states what it found. Figures are made by `experiments/e*.py` and loaded from "
                   "`results/figures/`; the full record of every number and decision is in `docs/LAB_NOTEBOOK.md`.")
        for prefix, question in EVIDENCE:
            figs = sorted(config.FIG_DIR.glob(f"{prefix}_*.png"))
            figs = [f for f in figs if f.stem.endswith("_cohort")] or figs      # prefer the n = 30 cohort version
            if figs:
                with st.expander(question, expanded=prefix == "e3"):
                    for f in figs:
                        st.image(str(f), width="stretch")
        try:
            from rewire import ailog
            log_rows = ailog.parse_ai_log((config.ROOT / "AI_LOG.md").read_text(encoding="utf-8"))
        except Exception:
            log_rows = []
        if log_rows:
            ui.section(st, "03 · AI transparency", "Who built what, when")
            ldf = pd.DataFrame(log_rows)
            ldf["ask_short"] = ldf["ask"].str.slice(0, 120)
            order = ["Planning (claude.ai)", "Agent A", "Agent B"]
            st.altair_chart(alt.Chart(ldf).mark_bar(cornerRadius=2, height=16).encode(
                x=alt.X("start:T", title=None, axis=alt.Axis(format="%-I %p")), x2="end:T",
                y=alt.Y("who:N", sort=order, title=None),
                color=alt.Color("who:N", sort=order, legend=None,
                                scale=alt.Scale(domain=order, range=[T["violet"], T["mint"], OURS])),
                tooltip=[alt.Tooltip("start:T", format="%-I:%M %p", title="from"),
                         alt.Tooltip("end:T", format="%-I:%M %p", title="to"), "who:N",
                         alt.Tooltip("ask_short:N", title="asked")]).properties(height=150), width="stretch")
            n_a, n_b = int((ldf.who == "Agent A").sum()), int((ldf.who == "Agent B").sum())
            st.caption(f"Every AI session in `AI_LOG.md` ({len(ldf)} entries: {n_a} by Agent A, {n_b} by Agent B). "
                       "Two Claude Code agents worked in parallel on separate files and coordinated through "
                       "files in the repo; when Agent A ran out of usage in the evening, Agent B took over its "
                       "lanes and logged each change. Hover a bar to see what was asked.")
        with st.expander("AI use log (AI_LOG.md): every Claude session, what it was asked, which files changed"):
            st.markdown((config.ROOT / "AI_LOG.md").read_text(encoding="utf-8"))

# ---------- 1. 3D brain explorer (Agent A's rewire/brain3d.py; this tab only hosts it) ----------
with tab_3d:
    if is_open(tab_3d):
        try:
            from rewire import brain3d
        except ImportError:
            brain3d = None
        if brain3d is None:
            st.info("The 3D brain explorer (pathways working / weakened / lost by year, region filters, a one-region "
                    "stimulation experiment) is being built and will appear here.")
        else:
            try:
                import inspect
                if "patient_id" in inspect.signature(brain3d.streamlit_tab).parameters:
                    brain3d.streamlit_tab(st, patient_id=pid, year=24)      # opens on the sidebar's patient
                else:                                                      # older brain3d without the defaults
                    brain3d.streamlit_tab(st)
            except Exception as e:                         # the explorer must never take down the other tabs
                st.warning(f"3D explorer hit an error ({type(e).__name__}: {e}). The other tabs are unaffected.")
            fix_3d_camera()

ui.status_line(st, [f"source results/demo/p{pid:03d}.json", f"{len(bundles)} held-out patients",
                    "3 judge seeds per plan", "noise floor ±3.4% restored", "model units · not medical advice"])
