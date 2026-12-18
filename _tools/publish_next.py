#!/usr/bin/env python3
"""Publish the next approved article from _queue/.

Each queued article is two files with the same stem, e.g.
  _queue/01-best-milk-frother-for-plant-milk.html   (the finished page)
  _queue/01-best-milk-frother-for-plant-milk.json   (metadata, see _queue/README.md)

The page uses two placeholders that are filled in on publish day:
  __PUB_ISO__    -> 2027-01-05
  __PUB_HUMAN__  -> January 5, 2027

Only items with "approved": true are published, lowest number first.
Prints the published URL(s) on the last line, space-separated, for IndexNow.

Usage: python3 _tools/publish_next.py [--date YYYY-MM-DD] [--dry-run]
"""
import argparse
import datetime as dt
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUEUE = ROOT / "_queue"
SITE = "https://noncow.com"


def human(d):
    return f"{d:%B} {d.day}, {d.year}"


def next_item():
    for meta_path in sorted(QUEUE.glob("[0-9]*.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("approved") is True:
            return meta_path, meta
    return None, None


def insert_after(text, anchor_regex, block, what):
    m = re.search(anchor_regex, text)
    if not m:
        sys.exit(f"Could not find anchor for {what}: {anchor_regex}")
    return text[: m.end()] + block + text[m.end():]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="publish date (default: today)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    day = dt.date.fromisoformat(args.date) if args.date else dt.date.today()
    iso, hum = day.isoformat(), human(day)

    meta_path, m = next_item()
    if not meta_path:
        print("Queue empty (no approved items). Nothing to publish.")
        print("URLS:")
        return
    slug = m["slug"]
    src = meta_path.with_suffix(".html")
    dest = ROOT / "blog" / f"{slug}.html"
    url = f"{SITE}/blog/{slug}.html"
    if dest.exists():
        sys.exit(f"{dest} already exists")

    page = src.read_text(encoding="utf-8").replace("__PUB_ISO__", iso).replace("__PUB_HUMAN__", hum)
    # Editor notes (<!-- EDITOR: ... -->) are for review only, never published
    page = re.sub(r"[ \t]*<!-- EDITOR:.*?-->\n?", "", page, flags=re.S)
    if "__PUB_" in page:
        sys.exit("Unreplaced placeholder left in page")
    changed = {dest: page}

    # 1) Blog index: newest card first
    bi = ROOT / "blog" / "index.html"
    card = f"""
            <!-- {m['card_title']} -->
            <a href="/blog/{slug}.html" class="blog-card">
                <img width="{m['image_w']}" height="{m['image_h']}" src="/images/{m['image']}" alt="{m['image_alt']}" style="width: 100%; height: 400px; object-fit: cover; border-radius: 10px; margin-bottom: 15px;">
                <h2>{m['emoji']} {m['card_title']}</h2>
                <div class="blog-meta">📅 {hum} • ⏱️ {m['read_min']} min read</div>
                <p class="blog-excerpt">{m['excerpt']}</p>
                <span class="read-more">Read More →</span>
            </a>
"""
    changed[bi] = insert_after(bi.read_text(encoding="utf-8"), r'<div class="blog-list"[^>]*>\n', card, "blog index")

    # 2) Home page "Latest from the Blog"
    home = ROOT / "index.html"
    home_card = f"""
            <!-- Latest: {m['card_title']} -->
            <div style="background: #f8f9ff; padding: 20px; border-radius: 15px; margin-bottom: 20px; border: 2px solid #e0e0e0; position: relative;">
                <div style="display: flex; gap: 20px; align-items: flex-start;">
                    <img width="{m['image_w']}" height="{m['image_h']}" src="/images/{m['image']}" alt="{m['image_alt']}" style="width: 150px; height: 100px; object-fit: cover; border-radius: 10px; flex-shrink: 0;" loading="lazy">
                    <div>
                        <h3 style="margin: 0 0 8px 0; font-size: 1.2em;"><a href="/blog/{slug}.html" style="color: #333; text-decoration: none;">{m['emoji']} {m['card_title']}</a></h3>
                        <p style="color: #888; font-size: 0.85em; margin: 0 0 8px 0;">📅 {hum} | ⏱️ {m['read_min']} min read</p>
                        <p style="color: #666; font-size: 0.95em; margin: 0; line-height: 1.5;">{m['excerpt']}</p>
                    </div>
                </div>
            </div>
"""
    changed[home] = insert_after(home.read_text(encoding="utf-8"), r"Latest from the Blog</h2>\n", home_card, "home page")

    # 3) Sitemap: new URL + fresh lastmod for home and blog index
    sm = ROOT / "sitemap.xml"
    s = sm.read_text(encoding="utf-8")
    entry = f"""  <url>
    <loc>{url}</loc>
    <lastmod>{iso}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>
"""
    s = insert_after(s, r"<!-- Blog Articles -->\n", entry, "sitemap")
    for loc in (f"{SITE}/", f"{SITE}/blog/"):
        s = re.sub(rf"(<loc>{re.escape(loc)}</loc>\s*<lastmod>)[^<]*", rf"\g<1>{iso}", s)
    changed[sm] = s

    # 4) llms.txt: one line at the end of the right section
    ll = ROOT / "llms.txt"
    t = ll.read_text(encoding="utf-8")
    line = f"- [{m['llms_title']}]({url}): {m['llms_desc']}\n"
    sec = re.search(rf"^## {re.escape(m['llms_section'])}\n(?:\n|- .*\n)*", t, re.M)
    if sec:
        body = sec.group(0).rstrip("\n") + "\n"
        t = t[: sec.start()] + body + line + "\n" + t[sec.end():].lstrip("\n")
    else:
        opt = t.find("## Optional")
        block = f"## {m['llms_section']}\n\n{line}\n"
        t = t[:opt] + block + t[opt:] if opt >= 0 else t + "\n" + block
    changed[ll] = t

    # 5) Related-article cards in existing articles (markup only: no date changes)
    for rel in m.get("link_from", []):
        f = ROOT / "blog" / f"{rel['slug']}.html"
        if not f.exists():
            print(f"  skip link_from {rel['slug']}: not published yet")
            continue
        txt = changed.get(f, f.read_text(encoding="utf-8"))
        if f"/blog/{slug}.html" in txt:
            continue
        rc = f"""                <a href="/blog/{slug}.html" class="related-article-card">
                    <h3>{m['emoji']} {m['card_title_short']}</h3>
                    <p>{rel['blurb']}</p>
                </a>
"""
        changed[f] = insert_after(txt, r'<div class="related-articles-grid">\n', rc, f"related cards in {f.name}")

    if args.dry_run:
        print(f"[dry-run] would publish {slug} on {iso}; files: " + ", ".join(p.name for p in changed))
    else:
        for p, c in changed.items():
            p.write_text(c, encoding="utf-8")
        src.unlink()
        meta_path.unlink()
        print(f"Published {slug} ({iso}); updated {len(changed)} files")
    print("URLS: " + " ".join([url, f"{SITE}/blog/", f"{SITE}/"]))


if __name__ == "__main__":
    main()
