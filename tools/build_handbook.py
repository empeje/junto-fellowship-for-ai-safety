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

CSS = """
:root { --paper:#f4ecd8; --ink:#231f1a; --muted:#6a5f52; --accent:#6e2a1a; --rule:#c9b99a; --card:#faf5e6; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { font-family: Georgia, "Times New Roman", serif; background: var(--paper); color: var(--ink); line-height: 1.65; }
.wrap { max-width: 760px; margin: 0 auto; padding: 0 24px; }
main.wrap { padding-top: 48px; }
header { padding: 20px 0 14px; border-top: 4px double var(--ink); border-bottom: 1px solid var(--ink); text-align: center; }
header .wrap { display: flex; flex-direction: column; align-items: center; gap: 6px; }
header .ornament { color: var(--accent); font-size: 20px; line-height: 1; }
header .brand { font-weight: bold; letter-spacing: 0.04em; color: var(--ink); text-decoration: none; }
.site-nav { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px 22px; font-size: 15px; margin-top: 8px; }
.site-nav a { color: var(--muted); text-decoration: none; }
.site-nav a:hover { color: var(--accent); }
.cover { padding: 56px 0 24px; }
.eyebrow { font-size: 13px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--accent); margin: 0 0 12px; }
h1 { font-size: clamp(2.2rem, 5vw, 2.8rem); line-height: 1.15; margin: 0 0 16px; font-weight: normal; }
h2 { font-size: 1.55rem; font-weight: normal; font-variant: small-caps; letter-spacing: 0.04em; margin: 40px 0 14px; color: var(--accent); }
h3 { font-size: 1.15rem; font-weight: bold; margin: 28px 0 10px; }
h4 { font-size: 1rem; margin: 22px 0 8px; }
p { margin: 0 0 16px; }
ul, ol { margin: 0 0 16px; padding-left: 24px; }
li { margin-bottom: 6px; }
blockquote { margin: 16px 0; padding: 4px 0 4px 18px; border-left: 3px solid var(--accent); color: var(--muted); font-style: italic; }
a { color: var(--accent); }
code { font-family: ui-monospace, Menlo, monospace; font-size: 0.92em; background: var(--card); border: 1px solid var(--rule); padding: 1px 5px; border-radius: 3px; }
pre { background: var(--card); border: 1px solid var(--rule); border-radius: 4px; padding: 14px 16px; overflow-x: auto; }
pre code { background: none; border: 0; padding: 0; }
table { width: 100%; border-collapse: collapse; margin: 18px 0; font-size: 15px; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--rule); vertical-align: top; }
th { color: var(--accent); font-weight: bold; }
hr { border: 0; border-top: 1px solid var(--rule); margin: 32px 0; }
.toc ol { columns: 1; }
.toc li { margin-bottom: 8px; }
.status { font-size: 14px; color: var(--muted); border: 1px dashed var(--rule); padding: 10px 14px; border-radius: 4px; background: var(--card); }
.pager { display: flex; justify-content: space-between; gap: 16px; margin: 48px 0 0; padding: 24px 0; border-top: 1px solid var(--rule); font-size: 15px; }
.pager a { text-decoration: none; }
.comments { padding-top: 32px; }
.comments .note { font-size: 14px; color: var(--muted); }
.comic { margin: 0 0 32px; }
.improve { margin: 40px 0 0; padding: 16px 18px; border: 1px dashed var(--rule); border-radius: 4px; background: var(--card); font-size: 15px; color: var(--muted); }
.improve a { font-weight: bold; }
.comic img { display: block; width: 100%; height: auto; border: 1px solid var(--rule); background: var(--paper); }
footer { padding: 32px 0 56px; border-top: 1px solid var(--rule); color: var(--muted); font-size: 14px; }
@media (max-width: 600px) { header nav { font-size: 14px; } .pager { flex-direction: column; gap: 10px; } }
table { display: block; overflow-x: auto; max-width: 100%; }
.pager { flex-wrap: wrap; }
"""

HEADER = """<header>
  <div class="wrap">
    <span class="ornament" aria-hidden="true">&#10086;</span>
    <a class="brand" href="{site_root}">Junto Fellowship for AI Safety</a>
      <nav class="site-nav" aria-label="Site">
        <a href="{site_root}#about">About</a>
        <a href="{site_root}#how">How it works</a>
        <a href="{site_root}#format">Format</a>
        <a href="{site_root}handbook/">Handbook</a>
        <a href="{site_root}handbook/10-offer-and-ask.html">Offer and Ask</a>
        <a href="{site_root}#interest">Apply</a>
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


def page(title: str, body: str, *, depth: int) -> str:
    """Wrap rendered body HTML in the shared page shell.

    depth is 0 for handbook/index.html, 0 for chapter pages too (they sit in handbook/),
    so both use the same relative roots.
    """
    site_root = "../"
    handbook_root = "./"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <link rel="icon" href="{site_root}favicon.svg" type="image/svg+xml" />
  <title>{html.escape(title)} · Junto Fellowship for AI Safety</title>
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
        doc = page(ch["title"], body_html + feedback + pager, depth=0)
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
    (OUT / "index.html").write_text(page("Handbook", body, depth=0), encoding="utf-8")


def main() -> None:
    chapters = read_chapters()
    if not chapters:
        raise SystemExit(f"No chapters found in {SRC}")
    build_chapter_pages(chapters)
    build_index(chapters)
    print(f"Built {len(chapters)} chapters into {OUT}")


if __name__ == "__main__":
    main()
