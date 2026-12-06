"""Screenshots of the demo for the README and the Devpost gallery -> docs/img/*.jpg.

    .venv/bin/streamlit run app.py --server.headless true --server.port 8501   # in another terminal
    .venv/bin/python scripts/screenshots.py [--url http://localhost:8501] [--dark]

Opens each tab in headless Chromium (Playwright, installed by scripts/record_demo.py's setup), waits for the
app to finish drawing, and saves one picture per view. No captions: the README text explains them.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "img"


def settle(page, extra: float = 1.5):
    """Wait until Streamlit is done running and every visible chart has drawn, then a little longer."""
    page.wait_for_load_state("networkidle")
    for _ in range(120):
        if not page.locator("[data-testid='stStatusWidget']").count():
            break
        time.sleep(0.5)
    try:                                   # every Vega chart has its canvas/svg (empty cards otherwise)
        page.wait_for_function("""() => [...document.querySelectorAll('[data-testid="stVegaLiteChart"]')]
            .every(c => c.querySelector('canvas, svg'))""", timeout=30000)
    except Exception:
        pass
    time.sleep(extra)


def open_tab(page, words: str):
    page.get_by_role("tab", name=words).first.click() if page.get_by_role("tab", name=words).count() \
        else page.get_by_text(words, exact=False).first.click()
    settle(page)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8501")
    ap.add_argument("--dark", action="store_true", help="dark theme instead of light")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1,
                                color_scheme="dark" if a.dark else "light")
        page.goto(a.url)
        settle(page, 4)

        def shot(name: str, full: bool = False):
            page.screenshot(path=str(OUT / f"{name}.jpg"), type="jpeg", quality=85, full_page=full)
            print("saved", OUT / f"{name}.jpg")

        # 1. 3D brain (opens first). Plotly 3D needs a few seconds and the app's camera fix.
        settle(page, 6)
        page.locator(".js-plotly-plot").first.scroll_into_view_if_needed()
        time.sleep(3)
        shot("1_3d_brain")

        # 2. Patient: year 24 (the default), maps and the 30-year chart.
        open_tab(page, "Patient")
        shot("2_patient")

        # 3. Treat: press Recommend, show plan, targets and spectra.
        open_tab(page, "Treat")
        page.get_by_role("button", name="Recommend a plan").click()
        settle(page, 2)
        page.get_by_text("Where to stimulate").first.evaluate("e => e.scrollIntoView({block: 'start'})")
        page.mouse.wheel(0, -330)                      # plan sentence + metrics above, map and spectra below
        time.sleep(1.5)
        shot("3_treat")

        # 3b. Same memory before/after, and the device version on a 3D head.
        el = page.get_by_text("One memory, before and after", exact=False)
        if el.count():
            el.first.evaluate("e => e.scrollIntoView({block: 'start'})")
            page.mouse.wheel(0, -120)
            time.sleep(1.5)
            shot("6_memory_before_after")
        tog = page.get_by_text("Show the electrodes on the head (3D)", exact=False)
        if tog.count():
            tog.first.click()
            settle(page, 6)
            page.locator(".js-plotly-plot").last.evaluate("e => e.scrollIntoView({block: 'center'})")
            time.sleep(3)
            shot("7_device_on_head")

        # 4. Compare: every patient side by side.
        open_tab(page, "Compare")
        el = page.get_by_text("Every patient in this demo", exact=False)
        if el.count():
            el.first.scroll_into_view_if_needed()
            page.mouse.wheel(0, -120)
            time.sleep(1)
        shot("4_compare")

        # 5. Under the hood: the pipeline diagram and the model table.
        open_tab(page, "Under the hood")
        shot("5_under_the_hood")
        browser.close()


if __name__ == "__main__":
    main()
