#!/usr/bin/env python3
"""Regenerate search-index.json, the full-text index the viewer searches.

For every post in posts.json this reads <slug>/index.html and records:
  - sections: one [id, number, title] per <h2 id="…">, so a search result can
    link straight to the section whose heading matched
  - words:    the post's vocabulary — every distinct token of its prose, sorted
              and space-joined. Not the text itself: a vocabulary is ~4x smaller
              and is all a word/prefix search needs.

Prose means the article body only: <script>, <style> and <svg> are stripped
(figure labels are not prose), and so are the threadbar, the contents rail,
every <nav> and the footer, whose sibling-post links would otherwise make a
post match the names of the posts it links to. Sidenotes stay: they are prose.

The viewer (index.html) tokenizes queries with the same rule as tokens() below.
Change one, change both.

Run after adding or editing a post, then commit the result:

    python3 tools/build-search-index.py
"""

import html
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "posts.json"
OUT = ROOT / "search-index.json"

# Short, conservative list: words that would match nearly every post.
# Mirrored in index.html (STOP).
STOP = set(
    "a an and are as at be but by for from has have in is it its of on or "
    "that the their this to was were which with".split()
)

CHROME = re.compile(
    r"<(script|style|svg|footer|nav)\b.*?</\1\s*>"
    r'|<header class="threadbar".*?</header\s*>'
    r'|<aside class="contents-rail".*?</aside\s*>',
    flags=re.S | re.I,
)


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    return [t for t in re.split(r"[^a-z0-9]+", text) if len(t) > 1 and t not in STOP]


def plain(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def sections_of(source: str) -> list[list[str]]:
    out = []
    for m in re.finditer(r'<h2\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</h2>', source, flags=re.S | re.I):
        inner = m.group(2)
        num = re.search(r'<span class="secnum">(.*?)</span>', inner, flags=re.S)
        number = plain(num.group(1)) if num else ""
        title = plain(re.sub(r'<span class="secnum">.*?</span>', " ", inner, flags=re.S))
        if title:
            out.append([m.group(1), number, title])
    return out


def entry(slug: str) -> dict:
    path = ROOT / slug / "index.html"
    source = path.read_text(encoding="utf-8", errors="replace")
    body = plain(CHROME.sub(" ", source))
    return {
        "slug": slug,
        "sections": sections_of(source),
        "words": " ".join(sorted(set(tokens(body)))),
    }


def main() -> int:
    posts = json.loads(POSTS.read_text(encoding="utf-8"))["posts"]
    missing = [p["slug"] for p in posts if not (ROOT / p["slug"] / "index.html").exists()]
    if missing:
        print("missing index.html for: " + ", ".join(missing), file=sys.stderr)
        return 1
    index = {"version": 1, "posts": [entry(p["slug"]) for p in posts]}
    OUT.write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    words = sum(len(e["words"].split()) for e in index["posts"])
    print(f"{OUT.name}: {len(index['posts'])} posts, {words} terms, {OUT.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
