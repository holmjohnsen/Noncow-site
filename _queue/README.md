# Article queue (auto-publishing)

Files in this folder are **not published** (folders starting with `_` are skipped by GitHub Pages).

A GitHub Action (`.github/workflows/publish-queue.yml`) runs every Tuesday at 07:17 UTC and publishes
**one** article every other week, counted from 2027-01-05. You can also publish the next one right away:
GitHub → Actions → "Publish next queued article" → Run workflow.

## How an article moves through the queue

1. Each article is two files with the same name: `NN-slug.html` (the finished page) and `NN-slug.json` (metadata).
2. New articles start with `"approved": false`. Read the page, edit what you like, then set `"approved": true`.
   Only approved articles are published, lowest number first. Unapproved ones are skipped, not deleted.
3. On publish day `_tools/publish_next.py`:
   - fills in the date (`__PUB_ISO__`, `__PUB_HUMAN__`) and removes `<!-- EDITOR: ... -->` notes
   - moves the page to `blog/<slug>.html`
   - adds a card to `blog/index.html` and to "Latest from the Blog" on the home page
   - adds the URL to `sitemap.xml` (and updates lastmod for `/` and `/blog/`) and a line to `llms.txt`
   - adds a related-article card to the existing articles listed in `link_from` (markup only, no date change)
   - deletes the two queue files
4. The workflow commits, pushes, asks GitHub Pages to rebuild and notifies IndexNow.

After an automatic publish, run `git pull` before you work locally.

## Rules for queued articles

- Internal links in an article may only point to pages that are live, or to queued articles with a **lower** number
  (they will be published first). Links "forward" to later articles go in that later article's `link_from`.
- Test locally without changing anything: `python3 _tools/publish_next.py --dry-run`

## JSON fields

`approved`, `num`, `slug`, `emoji`, `card_title` (blog card), `card_title_short` (related-article card),
`excerpt`, `image` / `image_w` / `image_h` / `image_alt` (card image in `images/`), `read_min`,
`llms_section` / `llms_title` / `llms_desc` (line in llms.txt; the section is created if missing),
`link_from` (list of `{slug, blurb}`: existing articles that get a related card linking here).
