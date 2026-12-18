#!/usr/bin/env python3
"""Generate sitemap-writings.xml (and robots.txt) for the writings repo.

Run from the root of the writings repo:

    python3 tools/make-sitemap.py --dry-run          # count the pages, write nothing
    python3 tools/make-sitemap.py                    # lists pages under https://quirq.ai
    python3 tools/make-sitemap.py --host quirq.xyz   # if the pages declare quirq.xyz

It lists every page that declares a canonical address on the chosen host, using the
address the page itself declares, so the sitemap and the canonicals always agree.
Partials (files or folders starting with "_") and hidden folders are skipped.
robots.txt is only written if the repo does not have one. The last modified date is the
day of the last commit to touch the page, because file times change on every checkout.
"""
import argparse, os, re, subprocess, sys
from xml.sax.saxutils import escape


def commit_days():
    log = subprocess.run(["git", "-c", "core.quotepath=off", "log", "--format=@%cs", "--name-only"],
                         capture_output=True, text=True, check=True).stdout
    day, days = None, {}
    for line in log.splitlines():
        if line.startswith("@"):
            day = line[1:]
        elif line:
            days.setdefault(line, day)  # newest commit comes first
    return days


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="quirq.ai")
    ap.add_argument("--out", default="sitemap-writings.xml")
    ap.add_argument("--dry-run", action="store_true", help="count the pages and write nothing")
    args = ap.parse_args()
    if not os.path.exists("feed.xml"):
        sys.exit("run this from the writings repo root (feed.xml not found)")

    urls, days = {}, commit_days()
    for root, dirs, names in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith((".", "_")) and d != "node_modules"]
        if "index.html" not in names:
            continue
        path = os.path.join(root, "index.html")
        head = open(path, encoding="utf-8").read(6000)
        m = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', head, re.I)
        if not m:
            continue
        url = m.group(1)
        if re.match(r"https://(www\.)?%s/" % re.escape(args.host), url):
            urls[url] = days.get(os.path.relpath(path, "."))

    if args.dry_run:
        print("would write %s with %d pages on %s (dry run, nothing written)" % (args.out, len(urls), args.host))
        return

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url in sorted(urls):
        stamp = "<lastmod>%s</lastmod>" % urls[url] if urls[url] else ""
        lines.append("  <url><loc>%s</loc>%s</url>" % (escape(url), stamp))
    lines.append("</urlset>")
    open(args.out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("wrote %s with %d pages on %s" % (args.out, len(urls), args.host))

    if not os.path.exists("robots.txt"):
        open("robots.txt", "w", encoding="utf-8").write(
            "User-agent: *\nAllow: /\n\nSitemap: https://%s/%s\n" % (args.host, args.out))
        print("wrote robots.txt")
    else:
        print("robots.txt exists, left alone. Make sure it lists https://%s/%s" % (args.host, args.out))


if __name__ == "__main__":
    main()
