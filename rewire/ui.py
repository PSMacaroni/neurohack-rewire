"""Rewire's look: a dark engineer's lab notebook (design tokens shared with .streamlit/config.toml).

Contract:
    inject_css(st)                       global styles; call once per run, right after set_page_config
    hero(st, readouts: dict[str, str])   the Blueprint Blue opening panel with HUD readouts in the corners
    TOKENS                               the colours, for charts that set their own

Pure CSS/HTML (no JavaScript), so it works offline; fonts come from Google Fonts when online, else system fonts.
"""
from __future__ import annotations

TOKENS = {
    "void": "#060709", "card": "#0c0f14", "hairline": "#1d212a", "frost": "#e0ebfd", "mist": "#8795ad",
    "signal": "#4a80e8", "blueprint": "#0046b0", "warm": "#ff8a4c", "mint": "#7fd1b9", "violet": "#b48cf0",
    "slate": "#3a4256",
}
MONO = "'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace"
SANS = "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');
:root {{ --void:{TOKENS['void']}; --card:{TOKENS['card']}; --hair:{TOKENS['hairline']}; --frost:{TOKENS['frost']};
        --mist:{TOKENS['mist']}; --signal:{TOKENS['signal']}; --blueprint:{TOKENS['blueprint']}; }}
html, body, [data-testid="stAppViewContainer"] {{ background: var(--void); }}
[data-testid="stAppViewContainer"] * {{ letter-spacing: -0.006em; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMainBlockContainer"], .block-container {{ padding-top: 3.1rem; max-width: 1320px; }}
h1, h2, h3, h4 {{ letter-spacing: -0.025em !important; color: var(--frost); font-weight: 560 !important; }}
h3 {{ font-size: 1.28rem !important; }}
p, li {{ color: #c9d6ec; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: var(--mist) !important; }}
code {{ font-family: {MONO} !important; color: #b9cdf5 !important; background: #111622 !important; }}

/* tabs: a floating glass navigation capsule */
.stTabs [role="tablist"], [data-baseweb="tab-list"] {{ position: sticky; top: .6rem; z-index: 60; width: fit-content; gap: 2px;
  padding: 5px; border-radius: 999px; border: 1px solid rgba(160,185,230,.16);
  background: rgba(12,15,20,.72); backdrop-filter: blur(14px) saturate(140%); -webkit-backdrop-filter: blur(14px);
  box-shadow: 0 8px 30px rgba(0,0,0,.45), inset 0 1px 0 rgba(255,255,255,.05); margin-bottom: .6rem; }}
.stTabs [data-testid="stTab"], [data-baseweb="tab"] {{ border-radius: 999px !important; padding: 7px 15px !important; height: auto !important;
  background: transparent !important; color: var(--mist) !important; font-weight: 510 !important; }}
.stTabs [data-testid="stTab"] p, [data-baseweb="tab"] p {{ font-size: 13.5px !important; font-weight: 510 !important; }}
.stTabs [data-testid="stTab"]:hover {{ color: var(--frost) !important; background: rgba(255,255,255,.035) !important; }}
.stTabs [data-testid="stTab"][aria-selected="true"], [data-baseweb="tab"][aria-selected="true"] {{ background: #18202f !important; color: var(--frost) !important;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.07), 0 0 0 1px #263045; }}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {{ display: none !important; }}

/* tiles: metrics, expanders, charts */
[data-testid="stMetric"] {{ background: var(--card); border: 1px solid var(--hair); border-radius: 12px; padding: 14px 16px 12px; height: 100%; box-sizing: border-box; }}
[data-testid="stColumn"] > div:has(> div > [data-testid="stMetric"]), [data-testid="stColumn"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] > [data-testid="stMetric"]) {{ height: 100%; }}
[data-testid="stElementContainer"]:has(> [data-testid="stMetric"]) {{ height: 100%; }}
[data-testid="stMetricLabel"] p, [data-testid="stMetricLabel"] div {{ font-family: {MONO} !important; font-size: 10.5px !important;
  text-transform: uppercase; letter-spacing: .07em !important; color: var(--mist) !important; }}
[data-testid="stMetricValue"] {{ letter-spacing: -0.03em !important; color: var(--frost); }}
[data-testid="stMetricDelta"] {{ font-family: {MONO}; font-size: 11.5px; }}
[data-testid="stExpander"] details {{ background: var(--card); border: 1px solid var(--hair) !important; border-radius: 12px; }}
[data-testid="stExpander"] summary p {{ font-weight: 510; }}
[data-testid="stVegaLiteChart"], [data-testid="stPlotlyChart"], [data-testid="stGraphVizChart"], [data-testid="stImage"] {{
  background: var(--card); border: 1px solid var(--hair); border-radius: 12px; padding: 10px; }}
[data-testid="stDataFrame"] {{ border: 1px solid var(--hair); border-radius: 12px; overflow: hidden; }}

/* alerts: the plan sentence and notes */
[data-testid="stAlert"] {{ border-radius: 12px !important; }}
[data-testid="stAlertContentSuccess"] {{ background: rgba(74,128,232,.08); }}

/* the one bevelled Signal Blue button */
[data-testid="stBaseButton-primary"] {{ background: linear-gradient(180deg, #5c90f2 0%, #3d71d8 100%) !important;
  border: 1px solid #77a2f4 !important; color: #fff !important; font-weight: 560 !important;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.35), inset 0 -2px 0 rgba(0,0,0,.25), 0 8px 22px rgba(74,128,232,.28) !important; }}
[data-testid="stBaseButton-primary"]:hover {{ filter: brightness(1.07); }}
[data-testid="stBaseButton-secondary"] {{ background: var(--card) !important; border: 1px solid #2a3140 !important; }}

/* sidebar */
[data-testid="stSidebar"] {{ border-right: 1px solid var(--hair); }}
[data-testid="stSidebar"] h1 {{ font-size: 1.35rem !important; }}
.rw-side {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; padding: 12px 14px; margin: 4px 0 8px;
  background: var(--card); border: 1px solid var(--hair); border-radius: 12px; }}
.rw-v {{ font-size: 14px; font-weight: 510; color: var(--frost); margin-top: 2px; letter-spacing: -0.01em; }}
.rw-label {{ font-family: {MONO}; font-size: 10.5px; text-transform: uppercase; letter-spacing: .08em; color: var(--mist); }}

/* markdown tables (Under the hood) */
[data-testid="stMarkdownContainer"] table {{ border-collapse: separate; border-spacing: 0; width: 100%;
  background: var(--card); border: 1px solid var(--hair); border-radius: 12px; overflow: hidden; }}
[data-testid="stMarkdownContainer"] th {{ font-family: {MONO}; font-size: 10.5px; font-weight: 500; text-transform: uppercase;
  letter-spacing: .07em; color: var(--mist); background: #0f131b; border: none !important; border-bottom: 1px solid var(--hair) !important; }}
[data-testid="stMarkdownContainer"] td {{ border: none !important; border-top: 1px solid var(--hair) !important; color: #c9d6ec; }}
[data-testid="stMarkdownContainer"] tr:first-child td {{ border-top: none !important; }}

/* section headings, status line */
.rw-section {{ margin: 1.4rem 0 .55rem; }}
.rw-section .rw-label {{ color: #6f86b3; margin-bottom: 3px; }}
.rw-h {{ font-size: 1.32rem; font-weight: 560; letter-spacing: -0.025em; color: var(--frost); }}
.rw-status {{ margin: 2.2rem 0 .5rem; padding: 10px 14px; border: 1px solid var(--hair); border-radius: 999px;
  background: var(--card); font-family: {MONO}; font-size: 10.5px; letter-spacing: .06em; text-transform: uppercase;
  color: var(--mist); display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; }}
.rw-sep {{ color: #3a4256; }}
.rw-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #7fd1b9; box-shadow: 0 0 8px #7fd1b9; margin-right: 4px; }}

/* plan card */
.rw-plan {{ border-radius: 12px; padding: 14px 18px 15px; margin: 4px 0 10px;
  background: linear-gradient(180deg, rgba(74,128,232,.13), rgba(74,128,232,.04)); border: 1px solid rgba(74,128,232,.45);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.05); }}
.rw-plan .rw-label {{ color: #9db8f2; margin-bottom: 5px; }}
.rw-plan-text {{ font-size: 17px; font-weight: 560; letter-spacing: -0.015em; color: var(--frost); line-height: 1.4; }}

/* hero */
.rw-hero {{ position: relative; height: 300px; border-radius: 16px; overflow: hidden; margin: 0 0 1.1rem;
  background: radial-gradient(120% 90% at 50% -10%, #1f74ff 0%, #0b5ad6 26%, var(--blueprint) 52%, #00255f 82%, #04122d 100%);
  border: 1px solid rgba(120,160,240,.25); box-shadow: 0 20px 60px rgba(0,40,120,.35); }}
.rw-grid {{ position: absolute; left: -50%; right: -50%; bottom: -55%; height: 120%;
  background-image: linear-gradient(rgba(205,226,255,.5) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(205,226,255,.5) 1px, transparent 1px);
  background-size: 46px 46px; transform: perspective(420px) rotateX(64deg); transform-origin: top;
  animation: rw-move 6s linear infinite; mask-image: linear-gradient(to top, #000 25%, transparent 85%);
  -webkit-mask-image: linear-gradient(to top, #000 25%, transparent 85%); }}
@keyframes rw-move {{ from {{ background-position: 0 0; }} to {{ background-position: 0 46px; }} }}
@media (prefers-reduced-motion: reduce) {{ .rw-grid {{ animation: none; }} }}
.rw-hero::after {{ content: ""; position: absolute; inset: auto 0 0 0; height: 38%;
  background: linear-gradient(to bottom, transparent, rgba(6,7,9,.92)); pointer-events: none; }}
.rw-hud {{ position: absolute; z-index: 3; font-family: {MONO}; font-size: 10.5px; letter-spacing: .09em;
  text-transform: uppercase; color: rgba(224,235,253,.78); line-height: 1.55; }}
.rw-hud b {{ color: #fff; font-weight: 500; }}
.rw-hud.tl {{ top: 14px; left: 18px; }} .rw-hud.tr {{ top: 14px; right: 18px; text-align: right; }}
.rw-hud.bl {{ bottom: 14px; left: 18px; }} .rw-hud.br {{ bottom: 14px; right: 18px; text-align: right; }}
.rw-glass {{ position: absolute; z-index: 2; left: 50%; top: 46%; transform: translate(-50%, -50%);
  padding: 22px 40px 18px; border-radius: 18px; text-align: center; min-width: 560px;
  background: linear-gradient(180deg, rgba(255,255,255,.14), rgba(255,255,255,.04));
  border: 1px solid rgba(255,255,255,.28); backdrop-filter: blur(16px) saturate(150%); -webkit-backdrop-filter: blur(16px);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.35), 0 18px 50px rgba(0,20,70,.45); }}
.rw-logo {{ font-family: {SANS}; font-weight: 600; font-size: 54px; letter-spacing: -0.045em; color: #fff; line-height: 1; }}
.rw-sub {{ white-space: nowrap; margin-top: 8px; font-family: {SANS}; font-weight: 500; font-size: 14.5px; letter-spacing: -0.01em; color: rgba(224,235,253,.88); }}
.rw-cross {{ position: absolute; z-index: 3; width: 14px; height: 14px; opacity: .55; }}
.rw-cross::before, .rw-cross::after {{ content: ""; position: absolute; background: #cfe0ff; }}
.rw-cross::before {{ left: 6px; top: 0; width: 1px; height: 14px; }} .rw-cross::after {{ top: 6px; left: 0; height: 1px; width: 14px; }}
@media (max-width: 900px) {{ .rw-hero {{ height: 250px; }} .rw-glass {{ min-width: 0; width: 86%; }} .rw-sub {{ white-space: normal; }} .rw-logo {{ font-size: 40px; }}
  .rw-hud.tr, .rw-hud.br {{ display: none; }} }}
</style>
"""


def inject_css(st) -> None:
    st.html(CSS)


def section(st, eyebrow: str, title: str) -> None:
    """A section heading with a monospace eyebrow label above it (lab-notebook style)."""
    import html
    st.html(f'<div class="rw-section"><div class="rw-label">{html.escape(eyebrow)}</div>'
            f'<div class="rw-h">{html.escape(title)}</div></div>')


def status_line(st, parts: list[str]) -> None:
    import html
    st.html('<div class="rw-status">' + '<span class="rw-dot"></span>' +
            ' <span class="rw-sep">/</span> '.join(html.escape(p) for p in parts) + '</div>')


def plan_card(st, label: str, text: str, accent: str | None = None) -> None:
    """The plan sentence on a Signal Blue tile, with a monospace label above it."""
    import html
    style = f' style="border-color:{accent}66"' if accent else ""
    st.html(f'<div class="rw-plan"{style}><div class="rw-label">{html.escape(label)}</div>'
            f'<div class="rw-plan-text">{html.escape(text)}</div></div>')


def hero(st, readouts: dict[str, str]) -> None:
    """readouts: keys tl, tr, bl, br -> short HUD text (may contain <b>)."""
    r = {k: readouts.get(k, "") for k in ("tl", "tr", "bl", "br")}
    st.html(f"""
<div class="rw-hero">
  <div class="rw-grid"></div>
  <div class="rw-cross" style="left:47%;top:20%"></div><div class="rw-cross" style="left:22%;top:58%"></div>
  <div class="rw-cross" style="right:20%;top:30%"></div>
  <div class="rw-hud tl">{r['tl']}</div><div class="rw-hud tr">{r['tr']}</div>
  <div class="rw-hud bl">{r['bl']}</div><div class="rw-hud br">{r['br']}</div>
  <div class="rw-glass"><div class="rw-logo">Rewire</div>
    <div class="rw-sub">A simulated Alzheimer's brain that finds its own stimulation plan</div></div>
</div>""")
