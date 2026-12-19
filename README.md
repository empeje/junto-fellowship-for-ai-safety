# Junto Fellowship for AI Safety

Static landing page for a three-month fellowship. Placeholder content; the interest form is not connected yet.

## Run locally

Open `index.html` in a browser, or serve the folder:

```bash
python3 -m http.server 8000
```

## Link previews

`index.html` and every handbook page carry Open Graph and Twitter card tags, so links shared in Slack, WhatsApp, X, LinkedIn and iMessage show a title, a description and the share card `og-image.png` (1200×630). Handbook pages get their tags from `tools/build_handbook.py`; each chapter's description is its first paragraph.

The card is rendered from `tools/og-image.html`. After changing it or the hero copy, regenerate the PNG (needs Playwright with Chromium):

```bash
pip install playwright && playwright install chromium
python3 tools/build_og_image.py
```

Platforms cache previews, so an old card can linger after a change. The [LinkedIn Post Inspector](https://www.linkedin.com/post-inspector/) and the [Facebook Sharing Debugger](https://developers.facebook.com/tools/debug/) force a refetch.

## Deploy

GitHub Actions (`.github/workflows/pages.yml`) builds the handbook and comics and publishes the site to the `gh-pages` branch:

- Every push to `main` updates the live site.
- Every pull request from a branch of this repository gets a preview at `https://empeje.github.io/junto-fellowship-for-ai-safety/pr-preview/pr-<number>/`. A bot comment on the pull request links to it, and the preview is removed when the pull request closes. Pull requests from forks get no preview.

In the repo settings, set **Pages → Source** to *Deploy from a branch*, branch `gh-pages`, folder `/ (root)`. Do this only after the workflow has deployed `main` to `gh-pages` at least once (on a fresh setup, start it from **Actions → Pages → Run workflow** on `main`); before that the branch has no site at its root and the live site would return 404. A `.nojekyll` file is included so Pages serves the files as-is.

To edit the handbook without a local setup, edit a chapter in `handbook/book/` on GitHub, choose *Create a new branch … and start a pull request*, and open the preview link from the bot comment.

## TODO

- Replace the placeholder form `action` with the real endpoint.
- Confirm the working name (see below).
