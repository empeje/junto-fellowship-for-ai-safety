#!/usr/bin/env python3
"""Build the Junto Fellowship handbook from Markdown chapters.

Source:  handbook/book/*.md   (one chapter per file, sorted by filename)
Output:  handbook/index.html  (cover and table of contents)
         handbook/<slug>.html (one page per chapter, with previous/next links)

Usage (from the site root):
    python3 tools/build_handbook.py
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "handbook" / "book"
OUT = ROOT / "handbook"
COMICS = OUT / "comics"

REPO = "https://github.com/empeje/junto-fellowship-for-ai-safety"
ISSUES = f"{REPO}/issues"
NEW_ISSUE = f"{REPO}/issues/new?template=handbook-feedback.yml&labels=handbook"
SITE_URL = "https://juntofellowship.org/"
SITE_NAME = "Junto Fellowship for AI Safety"
OG_IMAGE = f"{SITE_URL}og-image.png"
OG_IMAGE_ALT = "Junto Fellowship for AI Safety: A fellowship for AI safety builders. Coming soon."
HANDBOOK_DESCRIPTION = (
    "The open handbook of the Junto Fellowship for AI Safety: how the weekly peer groups run, "
    "the three-month plan, and the open questions. Anyone can read it and suggest changes."
)

FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
    '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
    '  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,300..500'
    '&family=Inter:wght@400..600&family=IBM+Plex+Mono:wght@500&display=swap" />'
)

CSS = """
:root {
  --paper:#f7f1e3; --card:#fbf7ec; --ink:#231f1a; --night:#1c1713; --muted:#6a5f52; --accent:#6e2a1a; --ember:#d9925f;
  --hairline:rgba(35,31,26,.14); --hairline-strong:rgba(35,31,26,.26);
  --serif:"Newsreader", Georgia, "Times New Roman", serif; --sans:"Inter", system-ui, -apple-system, sans-serif;
  --mono:"IBM Plex Mono", ui-monospace, "SF Mono", monospace; --gutter:clamp(20px, 4vw, 48px);
}
*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: var(--sans); font-size: 1.0625rem; background: var(--paper); color: var(--ink); line-height: 1.7; -webkit-font-smoothing: antialiased; }
::selection { background: rgba(110,42,26,.18); }
.wrap { max-width: 760px; margin: 0 auto; padding: 0 var(--gutter); }
main.wrap { padding-top: 56px; }
header { background: var(--night); color: var(--paper); }
header .bar { max-width: 1200px; margin: 0 auto; padding: 22px var(--gutter); display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px 32px; }
.brand { display: inline-flex; align-items: center; gap: .55em; font-family: var(--serif); font-size: 1.15rem; font-weight: 420; color: var(--paper); text-decoration: none; }
.brand .ornament { color: var(--ember); line-height: 1; }
.site-nav { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 26px; font-family: var(--mono); font-size: .72rem; letter-spacing: .12em; text-transform: uppercase; }
.site-nav a { color: rgba(244,236,216,.7); text-decoration: none; transition: color .25s; }
.site-nav a:hover { color: var(--paper); }
.site-nav .nav-cta { color: var(--paper); border: 1px solid rgba(244,236,216,.18); border-radius: 999px; padding: .55em 1.1em; transition: background .25s, color .25s, border-color .25s; }
.site-nav .nav-cta:hover { background: var(--paper); border-color: var(--paper); color: var(--night); }
.cover { padding: 32px 0 24px; }
.eyebrow { font-family: var(--mono); font-size: .75rem; font-weight: 500; letter-spacing: .16em; text-transform: uppercase; color: var(--accent); margin: 0 0 16px; }
.eyebrow::before { content: "\\2767"; font-family: var(--serif); letter-spacing: 0; margin-right: .6em; }
h1, h2, h3, h4 { font-family: var(--serif); letter-spacing: -.015em; line-height: 1.15; text-wrap: balance; }
h1 { font-size: clamp(2.3rem, 5vw, 3.4rem); font-weight: 300; line-height: 1.06; margin: 0 0 24px; }
h2 { font-size: clamp(1.5rem, 2.6vw, 1.9rem); font-weight: 360; margin: 56px 0 16px; padding-top: 20px; border-top: 1px solid var(--hairline-strong); }
h3 { font-size: 1.3rem; font-weight: 420; margin: 32px 0 10px; }
h4 { font-size: 1.1rem; font-weight: 450; margin: 24px 0 8px; }
p { margin: 0 0 18px; }
ul, ol { margin: 0 0 18px; padding-left: 24px; }
li { margin-bottom: 6px; }
li::marker { color: var(--accent); }
blockquote { margin: 24px 0; padding: 4px 0 4px 20px; border-left: 2px solid var(--accent); font-family: var(--serif); font-size: 1.15rem; color: var(--muted); font-style: italic; }
a { color: var(--accent); text-underline-offset: 3px; text-decoration-thickness: 1px; }
a:hover { color: var(--ink); }
a:focus-visible { outline: 2px solid var(--ember); outline-offset: 3px; }
code { font-family: var(--mono); font-size: .86em; background: var(--card); border: 1px solid var(--hairline); padding: 1px 5px; border-radius: 3px; }
pre { background: var(--card); border: 1px solid var(--hairline); padding: 14px 16px; overflow-x: auto; }
pre code { background: none; border: 0; padding: 0; }
table { display: block; overflow-x: auto; max-width: 100%; width: 100%; border-collapse: collapse; margin: 24px 0; font-size: .95rem; }
th, td { text-align: left; padding: 10px 12px 10px 0; border-bottom: 1px solid var(--hairline); vertical-align: top; }
th { font-family: var(--mono); font-size: .7rem; font-weight: 500; letter-spacing: .12em; text-transform: uppercase; color: var(--accent); border-bottom-color: var(--hairline-strong); }
hr { border: 0; border-top: 1px solid var(--hairline); margin: 40px 0; }
.toc h2 { font-family: var(--mono); font-size: .75rem; font-weight: 500; letter-spacing: .16em; text-transform: uppercase; color: var(--accent); }
.toc ol { list-style: none; padding: 0; counter-reset: ch; border-top: 1px solid var(--hairline-strong); }
.toc li { counter-increment: ch; margin: 0; border-bottom: 1px solid var(--hairline); }
.toc li a { display: flex; gap: 20px; align-items: baseline; padding: 16px 0; font-family: var(--serif); font-size: 1.2rem; color: var(--ink); text-decoration: none; transition: color .25s; }
.toc li a::before { content: counter(ch, decimal-leading-zero); font-family: var(--mono); font-size: .72rem; letter-spacing: .12em; color: var(--accent); min-width: 2em; }
.toc li a:hover { color: var(--accent); }
.status { font-size: .9rem; color: var(--muted); border-left: 2px solid var(--ember); padding: 4px 0 4px 16px; }
.pager { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 16px; margin: 56px 0 0; padding: 24px 0; border-top: 1px solid var(--hairline-strong); font-family: var(--mono); font-size: .75rem; letter-spacing: .08em; text-transform: uppercase; }
.pager a { text-decoration: none; }
.comments { padding-top: 40px; }
.comments h2 { border-top: 0; padding-top: 0; margin-top: 0; }
.comments .note { font-size: .85rem; color: var(--muted); }
.comic { margin: 0 0 40px; }
.comic img { display: block; width: 100%; height: auto; border: 1px solid var(--hairline); background: var(--paper); }
.improve { margin: 48px 0 0; padding: 18px 20px; background: var(--card); border: 1px solid var(--hairline); font-size: .92rem; color: var(--muted); }
.improve p { margin: 0; }
.improve a { font-weight: 600; }
footer { margin-top: 56px; background: var(--night); color: rgba(244,236,216,.65); font-size: .85rem; padding: 40px 0 56px; }
footer code { background: rgba(244,236,216,.08); border-color: rgba(244,236,216,.16); color: var(--paper); }
@media (max-width: 600px) { .pager { flex-direction: column; gap: 10px; } .site-nav { gap: 6px 14px; font-size: .68rem; letter-spacing: .08em; } }
"""

HEADER = """<header>
  <div class="bar">
    <a class="brand" href="{site_root}"><span class="ornament" aria-hidden="true">&#10086;</span>Junto Fellowship for AI Safety</a>
    <nav class="site-nav" aria-label="Site">
      <a href="{site_root}#who">Who it's for</a>
      <a href="{site_root}#how">How it works</a>
      <a href="{site_root}handbook/">Handbook</a>
      <a class="nav-cta" href="{site_root}#interest">Apply</a>
    </nav>
  </div>
</header>"""

FOOTER = """<footer>
  <div class="wrap">Junto Fellowship for AI Safety · Handbook draft · Built from Markdown in <code>handbook/book/</code>.</div>
</footer>"""


COMMENTS = """<section class="wrap comments" aria-label="Comments">
  <h2>Comments</h2>
  <p class="note">Discuss this page with GitHub. You need a GitHub account to comment.</p>
  <script src="https://giscus.app/client.js"
          data-repo="empeje/junto-fellowship-for-ai-safety"
          data-repo-id="R_kgDOWGAKfw"
          data-category="General"
          data-category-id="DIC_kwDOWGAKf84DMmns"
          data-mapping="pathname"
          data-strict="0"
          data-reactions-enabled="1"
          data-emit-metadata="0"
          data-input-position="bottom"
          data-theme="light"
          data-lang="en"
          crossorigin="anonymous"
          async></script>
</section>
"""


def social_meta(title: str, description: str, url: str) -> str:
    """Open Graph and Twitter card tags for link previews (Slack, WhatsApp, X, LinkedIn)."""
    t, d, u = (html.escape(s) for s in (title, description, url))
    alt = html.escape(OG_IMAGE_ALT)
    return f"""<meta name="description" content="{d}" />
  <meta name="theme-color" content="#1c1713" />
  <link rel="canonical" href="{u}" />
  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="{SITE_NAME}" />
  <meta property="og:url" content="{u}" />
  <meta property="og:title" content="{t}" />
  <meta property="og:description" content="{d}" />
  <meta property="og:locale" content="en_US" />
  <meta property="og:image" content="{OG_IMAGE}" />
  <meta property="og:image:type" content="image/png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="{alt}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{t}" />
  <meta name="twitter:description" content="{d}" />
  <meta name="twitter:image" content="{OG_IMAGE}" />
  <meta name="twitter:image:alt" content="{alt}" />"""


def summary(text: str, limit: int = 200) -> str:
    """First prose paragraph of a chapter as plain text, cut at a word boundary."""
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block or re.match(r"(#|\||[-*+>]\s|\d+\.\s|```)", block):
            continue
        plain = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", block)
        plain = re.sub(r"[*_`]", "", plain)
        plain = " ".join(plain.split())
        if len(plain) <= limit:
            return plain
        return plain[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return HANDBOOK_DESCRIPTION


def page(title: str, body: str, *, description: str, path: str) -> str:
    """Wrap rendered body HTML in the shared page shell.

    Every page sits in handbook/, so all use the same relative roots. path is the page's
    file name inside handbook/ ("" for the index), used for its absolute URL.
    """
    site_root = "../"
    full_title = f"{title} · {SITE_NAME}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  {social_meta(full_title, description, f"{SITE_URL}handbook/{path}")}
  <link rel="icon" href="{site_root}favicon.svg" type="image/svg+xml" />
  {FONTS}
  <title>{html.escape(full_title)}</title>
  <style>{CSS}</style>
</head>
<body>
{HEADER.format(site_root=site_root)}
<main class="wrap">
{body}
</main>
{COMMENTS}
{FOOTER}
</body>
</html>
"""


def read_chapters() -> list[dict]:
    chapters = []
    for path in sorted(SRC.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.search(r"^#\s+(.+)$", text, flags=re.M)
        title = m.group(1).strip() if m else path.stem
        slug = path.stem  # e.g. 01-why-this-fellowship
        chapters.append({"path": path, "slug": slug, "title": title, "text": text})
    return chapters


def render(text: str) -> str:
    return markdown.markdown(
        text,
        extensions=["tables", "fenced_code", "sane_lists"],
        output_format="html5",
    )


def build_chapter_pages(chapters: list[dict]) -> None:
    for i, ch in enumerate(chapters):
        body_html = render(ch["text"])
        comic = COMICS / f"{ch['slug']}.svg"
        if comic.exists():
            # Insert the strip directly after the chapter's H1.
            figure = (
                f'<figure class="comic"><img src="comics/{ch["slug"]}.svg" '
                f'alt="Three-panel engraved comic strip for this chapter" loading="lazy"></figure>'
            )
            body_html = body_html.replace("</h1>", "</h1>\n" + figure, 1)
        prev_ch = chapters[i - 1] if i > 0 else None
        next_ch = chapters[i + 1] if i + 1 < len(chapters) else None

        pager_parts = []
        if prev_ch:
            pager_parts.append(f'<a href="{prev_ch["slug"]}.html">&larr; {html.escape(prev_ch["title"])}</a>')
        else:
            pager_parts.append('<a href="./">&larr; Contents</a>')
        if next_ch:
            pager_parts.append(f'<a href="{next_ch["slug"]}.html">{html.escape(next_ch["title"])} &rarr;</a>')
        else:
            pager_parts.append('<span></span>')
        pager = '<div class="pager">' + "".join(f"<span>{p}</span>" for p in pager_parts) + "</div>"

        from urllib.parse import quote
        prefill = quote(f"[Handbook: {ch['title']}] ")
        feedback = (
            '<aside class="improve">'
            f'<p>Improve this chapter. <a href="{NEW_ISSUE}&amp;title={prefill}">Suggest a change</a> '
            f'or <a href="{ISSUES}?q=is%3Aissue+label%3Ahandbook">read the open discussion</a> on GitHub.</p>'
            '</aside>'
        )
        doc = page(
            ch["title"],
            body_html + feedback + pager,
            description=summary(ch["text"]),
            path=f"{ch['slug']}.html",
        )
        (OUT / f"{ch['slug']}.html").write_text(doc, encoding="utf-8")


def build_index(chapters: list[dict]) -> None:
    items = "\n".join(
        f'        <li><a href="{ch["slug"]}.html">{html.escape(ch["title"])}</a></li>'
        for ch in chapters
    )
    body = f"""<div class="cover">
  <p class="eyebrow">Open handbook</p>
  <h1>Junto Fellowship for AI Safety</h1>
  <p class="status">A working draft. Anyone can read it and suggest changes. Items marked <em>To be decided</em> are not final.</p>
</div>

<aside class="improve">
  <p>This handbook is open to change. <a href="{NEW_ISSUE}">Suggest a correction or a source</a>, or <a href="{ISSUES}?q=is%3Aissue+label%3Ahandbook">read the open discussion</a> on GitHub.</p>
</aside>

<nav class="toc" aria-label="Contents">
  <h2>Contents</h2>
  <ol>
{items}
  </ol>
</nav>"""
    doc = page("Handbook", body, description=HANDBOOK_DESCRIPTION, path="")
    (OUT / "index.html").write_text(doc, encoding="utf-8")


def main() -> None:
    chapters = read_chapters()
    if not chapters:
        raise SystemExit(f"No chapters found in {SRC}")
    build_chapter_pages(chapters)
    build_index(chapters)
    print(f"Built {len(chapters)} chapters into {OUT}")


if __name__ == "__main__":
    main()
