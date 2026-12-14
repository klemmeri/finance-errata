#!/usr/bin/env python3
"""Add or refresh <link rel="canonical"> in every public HTML page.

Netlify serves both /page and /page.html, so Google sees duplicates
("Duplicate without user-selected canonical"). The canonical URL is the
.html form used in sitemap.xml; index.html maps to the site root.
Run after build.py and sitemap.py.
"""
import pathlib, re

SITE = "https://financeerrata.org/"
ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "tools", "data", "pages", "node_modules"}
TAG_RE = re.compile(r'[ \t]*<link rel="canonical"[^>]*>\n?')

n = 0
for p in sorted(ROOT.rglob("*.html")):
    rel = p.relative_to(ROOT)
    if rel.parts[0] in SKIP_DIRS or rel.name.startswith("google") or rel.name == "404.html":
        continue
    text = p.read_text(encoding="utf-8")
    if "<head" not in text:
        continue
    path = rel.as_posix()
    if path == "index.html":
        url = SITE
    elif path.endswith("/index.html"):
        url = SITE + path[: -len("index.html")]
    else:
        url = SITE + path
    tag = f'<link rel="canonical" href="{url}">\n'
    new = TAG_RE.sub("", text)
    new = re.sub(r"(<head[^>]*>\n?)", lambda m: m.group(1) + tag, new, count=1)
    if new != text:
        p.write_text(new, encoding="utf-8")
        n += 1
print(f"canonical: updated {n} pages")
