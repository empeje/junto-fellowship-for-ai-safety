#!/usr/bin/env python3
"""Render the social share card (og-image.png, 1200x630) from tools/og-image.html.

Link previews (Slack, WhatsApp, X, LinkedIn, iMessage) do not accept SVG, so the card is
committed as a PNG. Rerun this after changing the template or the hero copy.

Needs Playwright with Chromium and network access for Google Fonts:
    pip install playwright && playwright install chromium

Usage (from the site root):
    python3 tools/build_og_image.py
"""

from __future__ import annotations

import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "tools" / "og-image.html"
HERO_LINES = ROOT / "hero-lines.svg"
OUT = ROOT / "og-image.png"

# hero-lines.svg draws its lines in with a CSS animation; the card needs them fully drawn.
DRAWN = "path{animation:none!important;stroke-dashoffset:0!important}"


def card_html() -> str:
    svg = HERO_LINES.read_text(encoding="utf-8")
    svg = svg.replace("</style>", DRAWN + "</style>", 1)
    svg = re.sub(r"<svg ", '<svg width="100%" height="100%" ', svg, count=1)
    return TEMPLATE.read_text(encoding="utf-8").replace("{{HERO_LINES}}", svg)


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        page.set_content(card_html(), wait_until="networkidle")
        page.evaluate("document.fonts.ready.then(() => true)")
        page.screenshot(path=str(OUT))
        browser.close()
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
