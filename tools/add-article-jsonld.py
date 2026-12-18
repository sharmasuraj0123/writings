#!/usr/bin/env python3
"""Add Article structured data, with Suraj Sharma as author, to the writings pages.

Run from the root of the writings repo:

    python3 tools/add-article-jsonld.py            # dry run: prints what would change, writes nothing
    python3 tools/add-article-jsonld.py --write    # writes the block into each page

Scope: only the pages listed in feed.xml (the published pieces), not the generated
explorer subpages. For each one it adds a single <script type="application/ld+json">
block before </head>, built from what the page and the feed already say:
headline and date from feed.xml, description and canonical from the page head.

The author is referenced by the same @id the entity home uses, so Google can join
the pages to one person. Change PERSON_HOME below if the entity home is not
suraj.quirq.ai.

Safe to run twice: a page that already has the block is rewritten in place, not doubled.
tools/assemble-post.py runs this for the page it rebuilds. A piece that is not in
feed.xml yet is left alone, so run it once more after adding the feed item.
"""
import argparse, html, json, os, re, sys
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

PERSON_HOME = "https://suraj.quirq.ai"
PERSON = {
    "@type": "Person",
    "@id": PERSON_HOME + "/#person",
    "name": "Suraj Sharma",
    "url": PERSON_HOME + "/",
}
PUBLISHER = {
    "@type": "Organization",
    "@id": "https://www.xo.builders/#organization",
    "name": "XO Labs",
    "url": "https://www.xo.builders/",
}
START, END = "<!-- kp:article start -->", "<!-- kp:article end -->"
BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)


def feed_items(path):
    text = open(path, encoding="utf-8").read()
    for raw in re.findall(r"<item>(.*?)</item>", text, re.S):
        def tag(name):
            m = re.search(r"<%s>(.*?)</%s>" % (name, name), raw, re.S)
            return html.unescape(m.group(1).strip()) if m else None
        yield {"title": tag("title"), "link": tag("link"), "date": tag("pubDate")}


def head_value(page, pattern):
    m = re.search(pattern, page, re.S | re.I)
    return html.unescape(m.group(1).strip()) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="write changes (default is a dry run)")
    ap.add_argument("--feed", default="feed.xml")
    ap.add_argument("--only", metavar="SLUG", help="one piece, such as chromium/blink (default is every piece)")
    args = ap.parse_args()
    if not os.path.exists(args.feed):
        sys.exit("run this from the writings repo root (feed.xml not found)")

    done = missing = unchanged = 0
    for item in feed_items(args.feed):
        if not item["link"]:
            continue
        rel = urlparse(item["link"]).path.strip("/")
        if args.only and rel != args.only.strip("/"):
            continue
        path = os.path.join(rel, "index.html") if rel else "index.html"
        if not os.path.exists(path):
            print("MISSING  %s (in feed, no page on disk)" % path)
            missing += 1
            continue
        page = open(path, encoding="utf-8").read()
        canonical = head_value(page, r'<link\s+rel="canonical"\s+href="([^"]+)"') or item["link"]
        description = head_value(page, r'<meta\s+name="description"\s+content="([^"]*)"')
        image = head_value(page, r'<meta\s+property="og:image"\s+content="([^"]+)"')
        node = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": item["title"],
            "url": canonical,
            "mainEntityOfPage": canonical,
            "inLanguage": "en",
            "author": PERSON,
            "publisher": PUBLISHER,
        }
        if description:
            node["description"] = description
        if image:
            node["image"] = image
        if item["date"]:
            try:
                node["datePublished"] = parsedate_to_datetime(item["date"]).date().isoformat()
            except (TypeError, ValueError):
                pass
        body = json.dumps(node, indent=2, ensure_ascii=False).replace("</", "<\\/")
        block = '%s\n<script type="application/ld+json">\n%s\n</script>\n%s\n' % (START, body, END)

        stripped = BLOCK.sub("", page)
        if "</head>" not in stripped:
            print("SKIP     %s (no </head>)" % path)
            continue
        new = stripped.replace("</head>", block + "</head>", 1)
        if new == page:
            unchanged += 1
            continue
        done += 1
        print("%s  %s  (%s)" % ("WROTE  " if args.write else "WOULD  ", path, node.get("datePublished", "no date")))
        if args.write:
            open(path, "w", encoding="utf-8").write(new)

    verb = "written" if args.write else "to write"
    print("\n%d pages %s, %d already up to date, %d in the feed with no page on disk." % (done, verb, unchanged, missing))
    if not args.write and done:
        print("Dry run. Pass --write to apply.")


if __name__ == "__main__":
    main()
