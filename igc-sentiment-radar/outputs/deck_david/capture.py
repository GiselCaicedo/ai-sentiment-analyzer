"""Capture real visuals of the working prototype (outputs/report.html) for the deck."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
REPORT = (ROOT / "outputs" / "report.html").as_uri()
IMG = Path(__file__).parent / "img"
SHOTS = {  # file -> CSS selector of the element to capture
    "simulator.png": "#sim",
    "early_warning.png": "#early .figure",
    "digest.png": "#radar .digest-doc",
    "releases_table.png": "#radar .releases",
    "flow.png": "#radar .figure.wide",
}

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    page = b.new_page(viewport={"width": 1100, "height": 900}, device_scale_factor=2, color_scheme="light")
    page.goto(REPORT)
    page.wait_for_timeout(800)
    page.add_style_tag(content=".digest-doc{max-height:none!important}")
    page.click('[data-preset="a"]')  # simulator showing the key moment: mute Author A
    page.wait_for_timeout(500)
    for name, sel in SHOTS.items():
        page.locator(sel).first.screenshot(path=str(IMG / name))
        print("saved", name)
    b.close()
