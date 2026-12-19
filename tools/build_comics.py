#!/usr/bin/env python3
"""Draw a three-panel engraved-style comic strip for each handbook chapter.

Output: handbook/comics/<chapter-slug>.svg, one SVG per chapter.
Run from the site root:  python3 tools/build_comics.py

Each panel is drawn from a small set of figures (a gentleman in a tricorn hat,
a lady in a bonnet, a printer in an apron) and props (door, table, book, clock,
quill, lantern, signpost, speech bubble). The captions are short, plain
sentences taken from the chapter.
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "handbook" / "comics"

INK = "#231f1a"
ACCENT = "#6e2a1a"
PAPER = "#faf5e6"
GROUND = 168

# ---------- figures ----------------------------------------------------------

def person(x, kind="gentleman", arm=None, face="neutral"):
    """Return SVG for a figure whose feet stand on GROUND at horizontal centre x."""
    head_cy = GROUND - 92
    parts = []
    # body (coat)
    parts.append(
        f'<path d="M{x-14} {head_cy+18} L{x+14} {head_cy+18} L{x+17} {GROUND-48} '
        f'L{x-17} {GROUND-48} Z" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>'
    )
    if kind == "printer":
        parts.append(
            f'<path d="M{x-14} {GROUND-70} L{x+14} {GROUND-70} L{x+12} {GROUND-40} L{x-12} {GROUND-40} Z" '
            f'fill="none" stroke="{INK}" stroke-width="1" />'
        )
    # legs
    parts.append(f'<path d="M{x-8} {GROUND-48} L{x-9} {GROUND} M{x+8} {GROUND-48} L{x+9} {GROUND}" stroke="{INK}" stroke-width="2"/>')
    # head
    parts.append(f'<circle cx="{x}" cy="{head_cy}" r="10" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>')
    # hair / hat
    if kind == "gentleman":
        parts.append(
            f'<path d="M{x-16} {head_cy-6} Q{x} {head_cy-24} {x+16} {head_cy-6} L{x+11} {head_cy-8} Q{x} {head_cy-16} {x-11} {head_cy-8} Z" '
            f'fill="{INK}" stroke="{INK}" stroke-width="1"/>'
        )
    elif kind == "lady":
        parts.append(
            f'<path d="M{x-13} {head_cy+2} Q{x} {head_cy-22} {x+13} {head_cy+2}" fill="none" stroke="{INK}" stroke-width="3"/>'
        )
    else:
        parts.append(f'<path d="M{x-10} {head_cy-2} Q{x} {head_cy-12} {x+10} {head_cy-2}" fill="{INK}"/>')
    # eyes (simple)
    if face == "question":
        parts.append(f'<text x="{x+12}" y="{head_cy-14}" font-size="16" fill="{ACCENT}" font-family="Georgia, serif">?</text>')
    # arms
    if arm == "raised":
        parts.append(f'<path d="M{x-14} {head_cy+22} L{x-26} {head_cy-4} M{x+14} {head_cy+22} L{x+22} {head_cy+4}" stroke="{INK}" stroke-width="2"/>')
    elif arm == "point":
        parts.append(f'<path d="M{x-14} {head_cy+22} L{x-26} {head_cy+46} M{x+14} {head_cy+22} L{x+34} {head_cy+18}" stroke="{INK}" stroke-width="2"/>')
    else:
        parts.append(f'<path d="M{x-14} {head_cy+22} L{x-22} {GROUND-40} M{x+14} {head_cy+22} L{x+22} {GROUND-40}" stroke="{INK}" stroke-width="2"/>')
    return "\n".join(parts)


def ground():
    return (
        f'<path d="M14 {GROUND} L286 {GROUND}" stroke="{INK}" stroke-width="1.2"/>'
        f'<path d="M30 {GROUND+4} L120 {GROUND+4} M150 {GROUND+4} L270 {GROUND+4}" stroke="{INK}" stroke-width="0.6" opacity="0.5"/>'
    )

# ---------- props ------------------------------------------------------------

def door(x, locked=False):
    s = (
        f'<rect x="{x}" y="{GROUND-96}" width="54" height="96" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
        f'<circle cx="{x+44}" cy="{GROUND-50}" r="2.5" fill="{INK}"/>'
    )
    if locked:
        s += (
            f'<rect x="{x+38}" y="{GROUND-66}" width="10" height="9" fill="{ACCENT}"/>'
            f'<path d="M{x+40} {GROUND-66} V{GROUND-72} Q{x+43} {GROUND-78} {x+46} {GROUND-72} V{GROUND-66}" fill="none" stroke="{ACCENT}" stroke-width="2"/>'
        )
    return s


def table(x, w=110):
    return (
        f'<rect x="{x}" y="{GROUND-44}" width="{w}" height="6" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>'
        f'<path d="M{x+8} {GROUND-38} V{GROUND} M{x+w-8} {GROUND-38} V{GROUND}" stroke="{INK}" stroke-width="2"/>'
    )


def books(x, n=3):
    s = ""
    for i in range(n):
        y = GROUND - 8 - i * 9
        s += f'<rect x="{x}" y="{y}" width="{40 - i*3}" height="8" fill="{ACCENT if i % 2 == 0 else PAPER}" stroke="{INK}" stroke-width="1.2"/>'
    return s


def clock(cx, cy, r=18):
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
        f'<path d="M{cx} {cy} L{cx} {cy-r+5} M{cx} {cy} L{cx+r-7} {cy+4}" stroke="{INK}" stroke-width="2"/>'
    )


def quill(x, y):
    return (
        f'<path d="M{x} {y} L{x+30} {y-40} Q{x+34} {y-46} {x+38} {y-40} Q{x+30} {y-30} {x+8} {y+4} Z" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>'
        f'<path d="M{x} {y} L{x-6} {y+8}" stroke="{INK}" stroke-width="1.4"/>'
    )


def lantern(x, y):
    return (
        f'<path d="M{x-8} {y} L{x+8} {y} L{x+10} {y+18} L{x-10} {y+18} Z" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>'
        f'<path d="M{x-6} {y+4} L{x+6} {y+4} M{x-6} {y+10} L{x+6} {y+10}" stroke="{ACCENT}" stroke-width="1"/>'
        f'<path d="M{x-4} {y-4} Q{x} {y-10} {x+4} {y-4}" fill="none" stroke="{INK}" stroke-width="1.4"/>'
    )


def signpost(x):
    return (
        f'<path d="M{x} {GROUND} V{GROUND-90}" stroke="{INK}" stroke-width="3"/>'
        f'<path d="M{x} {GROUND-82} H{x+46} L{x+54} {GROUND-76} L{x+46} {GROUND-70} H{x} Z" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>'
        f'<path d="M{x} {GROUND-56} H{x-40} L{x-48} {GROUND-50} L{x-40} {GROUND-44} H{x} Z" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>'
    )


def bubble(x, y, text):
    w = max(60, 7 * len(text) + 16)
    x = min(max(x, 18), 282 - w)  # keep the bubble inside the panel border
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="26" rx="4" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>'
        f'<path d="M{x+14} {y+26} L{x+8} {y+36} L{x+24} {y+26}" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>'
        f'<text x="{x+w/2}" y="{y+17}" text-anchor="middle" font-size="11" fill="{INK}" font-family="Georgia, serif">{escape(text)}</text>'
    )


def phases(x, y):
    """Three numbered boxes for the three phases."""
    s = ""
    for i, label in enumerate(["I", "II", "III"]):
        bx = x + i * 56
        s += f'<rect x="{bx}" y="{y}" width="46" height="34" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>'
        s += f'<text x="{bx+23}" y="{y+23}" text-anchor="middle" font-size="14" fill="{ACCENT}" font-family="Georgia, serif">{label}</text>'
    return s


def letter(x, y):
    return (
        f'<rect x="{x}" y="{y}" width="48" height="32" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>'
        f'<path d="M{x} {y} L{x+24} {y+18} L{x+48} {y}" fill="none" stroke="{INK}" stroke-width="1.2"/>'
    )


def tally(x, y, n):
    """Tally strokes for counting things."""
    s = ""
    for i in range(n):
        s += f'<path d="M{x+i*7} {y} V{y+22}" stroke="{INK}" stroke-width="1.6"/>'
    return s


def check(x, y):
    return f'<path d="M{x} {y} L{x+8} {y+9} L{x+22} {y-10}" fill="none" stroke="{ACCENT}" stroke-width="2.4"/>'


# ---------- panels -----------------------------------------------------------

def caption_block(caption, width=34, size=11.5):
    """Wrap a caption onto lines that fit inside a panel, centred at the bottom."""
    import textwrap
    lines = textwrap.wrap(caption, width=width)[:2]
    start = 214 - (len(lines) - 1) * 13
    out = []
    for i, line in enumerate(lines):
        out.append(
            f'<text x="150" y="{start + i*13}" text-anchor="middle" font-size="{size}" '
            f'font-style="italic" fill="{INK}" font-family="Georgia, serif">{escape(line)}</text>'
        )
    return "".join(out)


def panel_svg(index, body, caption):
    x0 = (index) * 300
    return (
        f'<g transform="translate({x0} 0)">'
        f'<rect x="4" y="4" width="292" height="232" fill="none" stroke="{INK}" stroke-width="2.4"/>'
        f'<rect x="10" y="10" width="280" height="220" fill="none" stroke="{INK}" stroke-width="0.7"/>'
        f'{body}'
        f'{caption_block(caption)}'
        f'</g>'
    )


def strip(title, panels):
    """panels: list of (body_svg, caption). Returns the full SVG strip."""
    w = 300 * len(panels)
    body = "".join(panel_svg(i, b, c) for i, (b, c) in enumerate(panels))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 240" role="img" '
        f'aria-label="{escape(title)}" width="100%">'
        f'<rect width="{w}" height="240" fill="{PAPER}"/>'
        f'{body}'
        f'</svg>'
    )

# ---------- the eleven strips ------------------------------------------------
# Each entry: slug, title, and three panels of (drawing, caption).

def P(*parts):
    return "\n".join(parts)


STRIPS = [
    ("01-why-this-fellowship", "Why this fellowship exists", [
        (P(ground(), door(120, locked=True), person(72, "gentleman", arm="point"), bubble(22, 40, "Introduction?")),
         "Capable people often stand outside the door."),
        (P(ground(), door(120, locked=True), person(72, "gentleman", face="question"), bubble(170, 46, "Who knows me?")),
         "Each door asks for a connection first."),
        (P(ground(), table(60, 170), person(100, "lady"), person(150, "gentleman"), person(200, "printer")),
         "So we set a table, with a regular time and room for everyone."),
    ]),
    ("02-the-junto-history", "The Junto: history", [
        (P(ground(), person(150, "gentleman", arm="raised"), bubble(118, 30, "Friday evening")),
         "Franklin invited about a dozen men to meet on Friday evenings."),
        (P(ground(), table(60, 170), person(90, "gentleman", face="question"), person(210, "printer", face="question")),
         "They brought questions, and they were asked each week."),
        (P(ground(), books(190, 4), person(90, "lady"), lantern(150, 80)),
         "Shared books outlived the club, and so did the habit."),
    ]),
    ("03-practices-we-learn-from", "Practices we learn from", [
        (P(ground(), signpost(150), person(80, "gentleman", arm="point"), person(230, "lady", arm="point")),
         "Other programs open doors in different shapes."),
        (P(ground(), clock(150, 80), person(70, "gentleman"), person(230, "printer")),
         "Sprints give speed. Cohorts give time."),
        (P(ground(), signpost(60), person(120, "gentleman"), person(190, "lady"), person(250, "printer")),
         "We take what works, and leave the gaps they leave open."),
    ]),
    ("04-format-and-duration", "Format and duration", [
        (P(ground(), phases(40, 60), person(260, "gentleman")),
         "Weeks 1 to 4: test the plan you brought, and cut it to fit."),
        (P(ground(), phases(40, 60), person(140, "lady"), person(230, "printer")),
         "Weeks 5 to 8: build it, with a midpoint review."),
        (P(ground(), phases(40, 60), person(90, "gentleman"), person(170, "lady"), person(240, "printer")),
         "Weeks 9 to 12: finish, hand off, and choose what comes next."),
    ]),
    ("05-the-weekly-junto", "The weekly Junto", [
        (P(ground(), table(70, 160), person(110, "gentleman"), person(200, "lady"), bubble(150, 30, "What did you commit to?")),
         "Check in: what did you commit to last week?"),
        (P(ground(), table(70, 160), person(110, "printer", arm="point"), person(200, "lady", face="question"), bubble(110, 30, "Why this step?")),
         "Present the work, then the group asks hard questions."),
        (P(ground(), table(70, 160), person(110, "gentleman", arm="raised"), person(200, "printer"), letter(118, 100)),
         "Close with a written commitment for the next week."),
    ]),
    ("06-roles-and-facilitation", "Roles and facilitation", [
        (P(ground(), table(70, 160), person(150, "gentleman", arm="raised"), bubble(110, 30, "Let us begin.")),
         "One member facilitates each week."),
        (P(ground(), clock(60, 90), table(110, 150), person(190, "lady")),
         "A timekeeper keeps the session honest."),
        (P(ground(), table(60, 170), person(90, "printer"), person(200, "gentleman"), quill(150, 130)),
         "A scribe writes down every commitment."),
    ]),
    ("07-standing-queries", "Standing queries", [
        (P(ground(), bubble(60, 40, "What did you finish?"), person(150, "gentleman", face="question")),
         "The same question is asked of everyone each week."),
        (P(ground(), person(90, "lady"), person(190, "printer"), bubble(120, 40, "Briefly.")),
         "Each person answers briefly, then passes it on."),
        (P(ground(), person(70, "gentleman"), person(150, "lady"), person(230, "printer"), tally(120, 110, 4)),
         "The list grows as members propose new questions."),
    ]),
    ("08-the-three-month-plan", "The three-month plan", [
        (P(ground(), person(150, "gentleman", face="question"), bubble(90, 40, "I want to do more.")),
         "A vague goal stays a wish."),
        (P(ground(), table(70, 160), person(110, "lady"), letter(150, 100), check(210, 110)),
         "A specific plan has a date and a deliverable."),
        (P(ground(), clock(90, 90), person(180, "gentleman"), check(230, 120), phases(40, 150)),
         "Checked at application, locked by week 4."),
    ]),
    ("09-accountability-and-shared-resources", "Accountability and shared resources", [
        (P(ground(), table(70, 160), person(110, "gentleman"), quill(160, 100), letter(170, 110)),
         "Write each commitment down."),
        (P(ground(), person(100, "lady", arm="raised"), person(200, "printer", face="question"), bubble(120, 36, "Missed a week.")),
         "A missed week is talked about, not hidden."),
        (P(ground(), books(70, 4), books(190, 3), person(140, "gentleman", arm="point")),
         "Share the library, and pool only what the group agrees."),
    ]),
    ("10-offer-and-ask", "The Offer and Ask board", [
        (P(ground(), signpost(150), person(70, "lady", arm="point"), bubble(150, 30, "I can offer feedback")),
         "Post what you can give."),
        (P(ground(), signpost(150), person(70, "gentleman", face="question"), bubble(150, 30, "I need an intro")),
         "Post what you need."),
        (P(ground(), table(70, 160), person(110, "lady", arm="raised"), person(200, "printer", arm="raised"), check(160, 100)),
         "Give first, then ask."),
    ]),
    ("11-terms-open-questions-and-contributing", "Terms, open questions, and contributing", [
        (P(ground(), person(150, "gentleman", face="question"), bubble(70, 36, "Dates? Cost? Size?")),
         "Some decisions are still open."),
        (P(ground(), table(70, 160), person(110, "lady", face="question"), person(200, "printer"), letter(150, 100)),
         "The first cohort will answer the open questions."),
        (P(ground(), person(70, "gentleman", arm="point"), lantern(170, 60), quill(200, 130)),
         "Anyone may suggest a change to this book."),
    ]),
    ("12-measuring-outcomes", "Measuring outcomes", [
        (P(ground(), signpost(150), person(70, "gentleman", arm="point"), bubble(150, 30, "An intro led to a contract")),
         "Count the roles, contracts, and grants the fellowship led to."),
        (P(ground(), table(70, 160), person(110, "lady"), letter(150, 100), tally(200, 110, 4)),
         "Fellows fill in a private record. Only totals are published."),
        (P(ground(), books(70, 3), person(170, "printer", arm="raised"), check(220, 110)),
         "Publish an honest report, including the \"none yet\" answers."),
    ]),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for slug, title, panels in STRIPS:
        svg = strip(title, [(body, cap) for body, cap in panels])
        (OUT / f"{slug}.svg").write_text(svg, encoding="utf-8")
    print(f"Wrote {len(STRIPS)} comic strips to {OUT}")


if __name__ == "__main__":
    main()
