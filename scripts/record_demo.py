"""Unit 10e: make the ~70-second backup demo video automatically (no person needed).

    .venv/bin/python scripts/record_demo.py              # -> results/video/rewire_demo.mp4 and .webm
    .venv/bin/python scripts/record_demo.py --keep-frames  # also keep the screenshots in results/video/frames/

Starts its own Streamlit server on port 8502 (file watcher off), drives headless Chromium through the click
path in docs/PITCH.md ("60-second backup demo video") and takes a screenshot of each step once the app has
finished drawing, with an on-screen caption so the video explains itself without sound. The screenshots are
then joined at fixed durations (ffmpeg), so the video length doesn't depend on how fast the laptop is.
Needs: pip install playwright imageio-ffmpeg && python -m playwright install chromium-headless-shell
"""
from __future__ import annotations

import argparse
import os
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "results" / "video"
PORT = 8502
URL = f"http://localhost:{PORT}"
W, H = 1440, 900
PATIENT = 46
os.environ.setdefault("PW_TEST_SCREENSHOT_NO_FONTS_READY", "1")   # a webfont that never settles stalled screenshots

CAPTION_JS = """(text) => {
  let d = document.getElementById('rewire-caption');
  if (!d) {
    d = document.createElement('div'); d.id = 'rewire-caption';
    Object.assign(d.style, {position: 'fixed', left: '50%', bottom: '28px', transform: 'translateX(-50%)',
      maxWidth: '1000px', padding: '14px 22px', borderRadius: '10px', zIndex: 999999,
      background: 'rgba(0,0,0,0.82)', color: '#fff', font: '600 21px/1.35 Helvetica, Arial, sans-serif',
      textAlign: 'center', boxShadow: '0 4px 18px rgba(0,0,0,0.35)', pointerEvents: 'none'});
    document.body.appendChild(d);
  }
  d.textContent = text; d.style.display = text ? 'block' : 'none';
}"""
TOP_JS = """(el) => { el.scrollIntoView({block: 'start'});
  let p = el.parentElement;
  while (p && !(p.scrollHeight > p.clientHeight && ['auto', 'scroll'].includes(getComputedStyle(p).overflowY))) p = p.parentElement;
  (p || document.scrollingElement).scrollBy(0, -100); }"""


def start_server() -> subprocess.Popen:
    proc = subprocess.Popen([str(ROOT / ".venv" / "bin" / "streamlit"), "run", "app.py", "--server.headless", "true",
                             "--server.port", str(PORT), "--browser.gatherUsageStats", "false",
                             "--server.fileWatcherType", "none"],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            urllib.request.urlopen(URL, timeout=2)
            return proc
        except Exception:
            time.sleep(1)
    proc.terminate()
    sys.exit("Streamlit did not start on port 8502")


def settle(page, extra: float = 0.0):
    """Wait until Streamlit has finished rerunning the script, then a little longer for charts to draw."""
    page.wait_for_timeout(500)
    try:
        page.wait_for_function("() => { const w = document.querySelector('[data-testid=\"stStatusWidget\"]');"
                               " return !w || w.innerText.trim() === ''; }", timeout=120000)
    except Exception:
        pass
    page.wait_for_timeout(int(800 + extra * 1000))


def capture(frames_dir: Path) -> list[tuple[Path, float]]:
    """Drive the app; return (screenshot, seconds to show it) in order."""
    from playwright.sync_api import sync_playwright
    shots: list[tuple[Path, float]] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": W, "height": H}, color_scheme="light")

        def frame(caption: str, seconds: float, top=None):
            if top is not None:
                page.evaluate(TOP_JS, top.element_handle())
                page.wait_for_timeout(500)
            page.evaluate(CAPTION_JS, caption)
            path = frames_dir / f"{len(shots):03d}.png"
            page.screenshot(path=str(path))
            shots.append((path, seconds))

        text = lambda s: page.get_by_text(s).first  # noqa: E731

        def tab(word: str, wait_for: str | None = None):
            """Open a tab by its words (numbers in the labels may change); tabs render only when opened."""
            page.get_by_role("tab", name=re.compile(re.escape(word))).first.click()
            settle(page, 1.0)
            if wait_for:
                try:
                    text(wait_for).wait_for(timeout=60000)
                except Exception:
                    pass
                settle(page)

        page.goto(URL)
        text("Rewire").wait_for(timeout=120000)
        settle(page, 1.0)
        page.locator('[data-testid="stSidebar"] [data-testid="stSelectbox"]').get_by_role("combobox").click()
        page.get_by_role("option", name=f"Patient {PATIENT}").click()
        settle(page, 1.0)

        # 3D brain first (Agent A's tab 1). Opening suggested by Agent A: orbit, then "Play the decline" with the
        # camera orbiting, then "Compare with healthy" at year 24, then highlight the uncinate fasciculus.
        tab("3D brain")
        try:                                             # first load spreads the disease for this patient (~10 s)
            text("Pathways working").wait_for(timeout=180000)
        except Exception:
            pass
        settle(page, 1.0)
        page.wait_for_timeout(4000)                     # figure draw + camera fix

        def plot_n(i=0):
            return page.locator(".js-plotly-plot").nth(i)

        def menu_button(label: str, i=0):
            """A Plotly updatemenu button (drawn in SVG) inside plot i."""
            return plot_n(i).locator("g.updatemenu-button").filter(has_text=re.compile(rf"^{re.escape(label)}$")).first

        def step(name, fn):
            try:
                fn()
            except Exception as e:                       # the video must still come out if the 3D tab changes
                print(f"3D step skipped ({name}): {type(e).__name__}: {e}")

        def opening():
            plot = plot_n()
            plot.wait_for(timeout=60000)
            frame("Rewire: a simulated brain with Alzheimer's, and a model that plans where to stimulate it", 3.5,
                  top=plot)
            menu_button("Orbit").click()
            for k in range(3):
                page.wait_for_timeout(1100)
                frame("Pathways working, weakened or lost; named tracts drawn from the simulated connections", 1.4)
        step("opening", opening)

        def decline():
            text("Play the decline: years 0 to 30").click()
            settle(page, 1.0)
            text("Show the animation").click()
            settle(page, 2.0)
            page.wait_for_timeout(4000)
            plot = page.locator(".js-plotly-plot").last
            plot.scroll_into_view_if_needed()
            frame("Play the decline: 30 years of Alzheimer's in one simulated brain", 1.6, top=plot)
            plot.locator("g.updatemenu-button").filter(has_text="Play decline").first.click()
            for k in range(9):                           # one frame about every second while it plays
                page.wait_for_timeout(950)
                frame("Amyloid first, then overactivity, then tau; the tracts fade from cyan to red" if k < 6 else
                      "By year 30 most long-range pathways are weakened or lost", 1.1)
            text("Show the animation").click()           # hide it again so the main figure is on top
            settle(page, 1.0)
        step("decline", decline)

        def compare():
            text("Compare with healthy").click()
            settle(page, 1.0)
            page.wait_for_timeout(4000)
            frame("The same brain before the disease (left) and at year 24 (right)", 3.2, top=plot_n())
            text("Compare with healthy").click()
            settle(page, 1.0)
        step("compare", compare)

        def highlight():
            box = page.locator('[data-testid="stSelectbox"]').filter(has_text="Highlight one tract").first
            box.get_by_role("combobox").click()
            page.get_by_role("option", name=re.compile("uncinate", re.I)).first.click()
            settle(page, 1.0)
            page.wait_for_timeout(3500)
            frame("Highlight one tract: the uncinate fasciculus, reduced in Alzheimer's", 2.6, top=plot_n())
        step("highlight", highlight)

        # Patient: 30 years of disease.
        tab("Patient", wait_for="Disease year")
        slider = page.get_by_role("slider").first
        slider.focus()
        slider.press("Home")
        settle(page, 1.0)
        frame("A simulated brain develops Alzheimer's over 30 years: amyloid first, then tau", 1.4)
        for k in range(10):
            slider.press("ArrowRight")
            settle(page, 0.8)
            frame("A simulated brain develops Alzheimer's over 30 years: amyloid first, then tau" if k < 5 else
                  "Regions turn hyperactive, then fail, and the alpha rhythm slows", 0.9 if k < 9 else 2.5)
        frame("The rhythm slows, and memory recall drops once tau reaches the memory regions", 4.5,
              top=text("Brain rhythm: healthy vs this year"))

        # Treat.
        tab("Treat", wait_for="Recommend a plan")
        text("year 24").click()
        settle(page)
        page.get_by_role("button", name="Recommend a plan").click()
        settle(page, 2.0)
        frame("Press Recommend: the optimizer's plan for this brain, in plain words. Doses are model units.", 5.0)
        frame("Where to stimulate, and the spectrum moving back toward the healthy rhythm", 5.0,
              top=text("Where to stimulate"))
        mem_caption = "One memory, 200 model neurons: untreated vs with the plan"
        try:                                            # numbers from the patient's bundle, never hard-coded
            mp = json.loads((ROOT / "results" / "demo" / f"p{PATIENT}.json").read_text())["memory_picture"]
            before = min(mp["years"], key=lambda y: abs(y["year"] - 24))
            mem_caption = (f"One memory, 200 model neurons: {len(before['wrong'])} recalled wrong untreated, "
                           f"{len(mp['treated']['24']['wrong'])} with the plan")
        except Exception:
            pass
        mem = text("One memory, before and after")
        if mem.count():
            frame(mem_caption, 5.0, top=mem)
        dev = text("Show the electrodes on the head (3D)")
        if dev.count():
            dev.click()
            settle(page, 2.0)
            page.wait_for_timeout(4000)                 # 3D draw + camera fix
            frame("The plan as real scalp electrodes: pins, current direction, and the field on the cortex", 5.0,
                  top=page.locator(".js-plotly-plot").last)
        why = text("Why this target?")
        why.click()
        settle(page, 1.5)
        frame("Why this target: every region was first tried alone; the chosen ones are starred", 5.0, top=why)
        text("Patient or caregiver (plain words)").click()
        settle(page, 1.0)
        frame("A spoken briefing (ElevenLabs) in plain words for patients and caregivers", 5.0,
              top=text("Spoken briefing"))

        # Compare.
        tab("Compare", wait_for="personalized plan vs one-size-fits-all")
        frame("Against four one-size-fits-all treatments, scored on noise the optimizer never saw", 4.5,
              top=text("personalized plan vs one-size-fits-all"))
        frame("Across held-out patients: personalized plans vs every fixed plan", 4.5, top=text("Across patients"))

        # Under the hood.
        tab("Under the hood", wait_for="Limits we know about")
        frame("Under the hood: the model, block by block", 2.5)
        frame("Limits are stated up front. Doses are model units, not milliamps. Not medical advice.", 4.0,
              top=text("Limits we know about"))
        log = text("AI use log (AI_LOG.md)")
        log.click()
        settle(page, 1.0)
        frame("Every AI session that built this is logged: what was asked, which files changed", 4.0, top=log)
        page.evaluate("() => document.querySelectorAll('*').forEach(e => { if (e.scrollTop) e.scrollTop = 0; })")
        page.wait_for_timeout(500)
        frame("Rewire · NeuroHack Fall 2026 · Implementation & Design", 3.0)
        browser.close()
    return shots


def encode(shots: list[tuple[Path, float]], frames_dir: Path) -> list[Path]:
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    lst = frames_dir / "list.txt"
    lines = []
    for p, sec in shots:
        lines += [f"file '{p.name}'", f"duration {sec:.2f}"]
    lines.append(f"file '{shots[-1][0].name}'")                      # concat demuxer needs the last one twice
    lst.write_text("\n".join(lines) + "\n")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    outs = []
    for out, codec in ((OUT_DIR / "rewire_demo.mp4", ["-c:v", "libx264", "-crf", "24", "-preset", "medium",
                                                     "-movflags", "+faststart"]),
                       (OUT_DIR / "rewire_demo.webm", ["-c:v", "libvpx-vp9", "-crf", "36", "-b:v", "0"])):
        subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-vf", "fps=25,format=yuv420p", *codec, str(out)], check=True)
        outs.append(out)
    return outs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-frames", action="store_true", help="keep the screenshots in results/video/frames/")
    a = ap.parse_args()
    frames_dir = OUT_DIR / "frames"
    shutil.rmtree(frames_dir, ignore_errors=True)
    frames_dir.mkdir(parents=True, exist_ok=True)
    server = start_server()
    try:
        shots = capture(frames_dir)
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
    outs = encode(shots, frames_dir)
    if not a.keep_frames:
        shutil.rmtree(frames_dir, ignore_errors=True)
    print(f"{len(shots)} frames, {sum(s for _, s in shots):.0f} s")
    for o in outs:
        print(f"saved {o} ({o.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
