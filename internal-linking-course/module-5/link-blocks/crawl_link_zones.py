#!/usr/bin/env python3
"""Crawl the pages in a sitemap and label every internal link by the zone it sits in:
navigation, footer, breadcrumb, sidebar, the post content, or one of your link blocks.

Use it before and after you ship link-blocks.php: the "block: ..." rows are the links your
template blocks added, and the last list shows the pages that still get no links from
anything but menus and footers.

    python crawl_link_zones.py --sitemap https://www.example.com/sitemap_index.xml
    python crawl_link_zones.py --sitemap https://www.example.com/post-sitemap.xml --limit 50 --delay 1
    python crawl_link_zones.py --sitemap https://www.example.com/sitemap.xml --zones zones.json --out after.csv

Zones are CSS selectors tried in order; the first zone that contains a link wins. The defaults
fit most WordPress block themes and classic themes. To change them, write zones.json:

    [
      {"selector": ".my-related-posts", "label": "block: related"},
      {"selector": "header, nav",       "label": "nav",    "navigation": true},
      {"selector": "footer",            "label": "footer", "navigation": true},
      {"selector": "main, article",     "label": "content"}
    ]

("navigation": true marks zones that do not count as real, in-content links. A plain
[selector, label] pair works too.) Output: links.csv with source, target, zone, anchor.
Needs requests and beautifulsoup4.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import json
import re
import sys
import threading
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from urllib import robotparser
from urllib.parse import urljoin, urlparse, urlunparse

UA = "link-blocks/1.0 (+crawl_link_zones.py)"

DEFAULT_ZONES = [
    # Your link blocks first, so they are recognised wherever you place them.
    {"selector": ".lb-related", "label": "block: related"},
    {"selector": ".lb-card", "label": "block: topic card"},
    {"selector": ".lb-siblings", "label": "block: siblings"},
    {"selector": ".lb-mentions", "label": "block: mentions"},
    # Related-posts plugins (Jetpack, YARPP, Contextual Related Posts) and core Query Loop blocks
    {"selector": ".jp-relatedposts, .yarpp-related, .crp_related, .related-posts", "label": "block: other related"},
    {"selector": ".wp-block-query, .wp-block-latest-posts", "label": "block: query loop"},
    # Breadcrumbs (Rank Math, Yoast, generic)
    {"selector": ".rank-math-breadcrumb, .yoast-breadcrumbs, #breadcrumbs, .breadcrumbs, .breadcrumb, nav[aria-label*=readcrumb]",
     "label": "breadcrumb", "navigation": True},
    # Post title, date, author and category/tag links around the article
    {"selector": ".entry-header, .entry-meta, .wp-block-post-title, .wp-block-post-date, .wp-block-post-author, "
                 ".wp-block-post-author-name, .byline, .posted-on", "label": "post meta"},
    {"selector": ".entry-footer, .wp-block-post-terms, .tags-links, .cat-links, .post-tags", "label": "taxonomy"},
    {"selector": ".post-navigation, .wp-block-post-navigation-link, .nav-links, .navigation.pagination, .wp-block-query-pagination",
     "label": "prev/next"},
    {"selector": "#comments, .comments-area, .wp-block-comments", "label": "comments"},
    # Quotes in the article keep their links in "content" (a <footer> in a blockquote is not the site footer)
    {"selector": "main blockquote, article blockquote, .entry-content blockquote", "label": "content"},
    # Site chrome. Block themes wrap these in <div class="wp-block-template-part">, classic themes
    # use #masthead / #colophon; the post's own header/footer were caught above as post meta / taxonomy.
    {"selector": "header, .site-header, #masthead, [role=banner]", "label": "nav", "navigation": True},
    {"selector": "nav, [role=navigation], .wp-block-navigation, .main-navigation, .menu", "label": "nav", "navigation": True},
    {"selector": "footer, .site-footer, #colophon, [role=contentinfo]", "label": "footer", "navigation": True},
    {"selector": "aside, #secondary, .sidebar, .widget-area, .widget", "label": "sidebar", "navigation": True},
    # The article body last
    {"selector": ".entry-content, .wp-block-post-content, .post-content, article, main, [role=main]", "label": "content"},
]

NAV_LABELS = ("nav", "footer", "header", "breadcrumb", "sidebar", "menu")


def load_zones(path: str | None) -> list[dict]:
    if not path:
        return DEFAULT_ZONES
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    zones = []
    for z in raw:
        if isinstance(z, (list, tuple)):
            z = {"selector": z[0], "label": z[1]}
        z.setdefault("navigation", z["label"].lower().startswith(NAV_LABELS))
        zones.append(z)
    return zones


def norm(url: str, hosts: set[str], home: str) -> str:
    """Drop #fragment and ?query, put internal URLs on one host, add the trailing slash
    WordPress uses (not to files such as .pdf)."""
    p = urlparse(url)
    netloc = p.netloc.lower()
    if netloc in hosts:
        netloc = home
    path = p.path or "/"
    if not path.endswith("/") and "." not in path.rsplit("/", 1)[-1]:
        path += "/"
    return urlunparse((p.scheme.lower() or "https", netloc, path, "", "", ""))


def label_links(html: str, page_url: str, zones: list[dict], hosts: set[str], home: str) -> list[tuple[str, str, str]]:
    """[(target, zone, anchor)] for every internal <a href> on the page."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    zone_of: dict[int, str] = {}
    for z in zones:  # first zone in the list wins
        for el in soup.select(z["selector"]):
            for a in ([el] if el.name == "a" else []) + el.find_all("a", href=True):
                zone_of.setdefault(id(a), z["label"])
    out = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        target = urljoin(page_url, href)
        if urlparse(target).scheme not in ("http", "https") or urlparse(target).netloc.lower() not in hosts:
            continue
        anchor = a.get_text(" ", strip=True)
        if not anchor:  # image links: use alt text or aria-label
            img = a.find("img")
            anchor = a.get("aria-label") or (img.get("alt", "") if img else "")
        out.append((norm(target, hosts, home), zone_of.get(id(a), "other"), re.sub(r"\s+", " ", anchor)[:120]))
    return out


def read_sitemap(url: str, session, limit: int | None = None, seen: set | None = None) -> list[str]:
    """URLs from a sitemap or a sitemap index (followed recursively), stopping at limit."""
    seen = seen if seen is not None else set()
    if url in seen:
        return []
    seen.add(url)
    r = session.get(url, timeout=60)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    # Only <url><loc> / <sitemap><loc>: skip <image:loc>, <video:...> and hreflang extras.
    locs = []
    for entry in root:
        for el in entry:
            if el.tag.split("}")[-1] == "loc" and el.tag.split("}")[0] == entry.tag.split("}")[0] and el.text:
                locs.append(el.text.strip())
    if root.tag.endswith("sitemapindex"):
        out = []
        for child in locs:
            out += read_sitemap(child, session, None if limit is None else limit - len(out), seen)
            if limit is not None and len(out) >= limit:
                break
        return out if limit is None else out[:limit]
    return locs if limit is None else locs[:limit]


def main(argv=None):
    import requests

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sitemap", required=True, help="sitemap index or single sitemap URL")
    ap.add_argument("--zones", help="zones.json (default: built-in WordPress zones)")
    ap.add_argument("--out", default="links.csv")
    ap.add_argument("--limit", type=int, help="crawl only the first N URLs (try 5 first)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--delay", type=float, default=0.0, help="seconds each worker waits between pages")
    ap.add_argument("--hosts", default="", help="extra hostnames to treat as internal, comma list")
    ap.add_argument("--ignore-robots", action="store_true")
    args = ap.parse_args(argv)

    session = requests.Session()
    session.headers["User-Agent"] = UA
    home = urlparse(args.sitemap).netloc.lower()
    bare = home[4:] if home.startswith("www.") else home
    hosts = {home, bare, "www." + bare} | {h.strip().lower() for h in args.hosts.split(",") if h.strip()}
    zones = load_zones(args.zones)
    nav = {z["label"] for z in zones if z.get("navigation")}

    pages = [norm(u, hosts, home) for u in read_sitemap(args.sitemap, session, args.limit)]
    pages = list(dict.fromkeys(pages))
    if not args.ignore_robots:
        rp = robotparser.RobotFileParser()
        try:
            r = session.get(f"{urlparse(args.sitemap).scheme}://{home}/robots.txt", timeout=30)
            rp.parse(r.text.splitlines() if r.ok else [])
            pages = [u for u in pages if rp.can_fetch(UA, u)]
        except requests.RequestException:
            pass
    print(f"{len(pages)} pages from {args.sitemap}")

    local = threading.local()

    def fetch(url):
        s = getattr(local, "s", None)
        if s is None:
            s = local.s = requests.Session()
            s.headers["User-Agent"] = UA
        try:
            r = s.get(url, timeout=40)
            r.raise_for_status()
            links = label_links(r.text, r.url, zones, hosts, home)
            err = None
        except Exception as e:  # keep going; report at the end
            links, err = [], f"{type(e).__name__}: {e}"
        if args.delay:
            time.sleep(args.delay)
        return url, links, err

    rows, errors = [], []
    with cf.ThreadPoolExecutor(max(1, args.workers)) as ex:
        for url, links, err in ex.map(fetch, pages):
            if err:
                errors.append((url, err))
            rows += [(url, t, z, a) for t, z, a in links]

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "target", "zone", "anchor"])
        w.writerows(rows)

    by_zone = Counter(z for _, _, z, _ in rows)
    sources = defaultdict(set)
    for s, _, z, _ in rows:
        sources[z].add(s)
    print(f"\n{len(rows)} internal links -> {args.out}\n")
    print(f"{'zone':24} {'links':>7} {'share':>6} {'pages':>6}  navigation?")
    for z, n in by_zone.most_common():
        print(f"{z:24} {n:>7} {n / max(1, len(rows)):>6.0%} {len(sources[z]):>6}  {'yes' if z in nav else ''}")

    # Inlinks from other crawled pages, not counting menus/footers/breadcrumbs/sidebars or self-links.
    real_in = defaultdict(set)
    for s, t, z, _ in rows:
        if z not in nav and s != t:
            real_in[t].add(s)
    lonely = [p for p in pages if not real_in.get(p)]
    print(f"\n{len(lonely)} of {len(pages)} crawled pages get no non-navigation links from the other crawled pages:")
    for p in lonely[:50]:
        print("  " + p)
    if len(lonely) > 50:
        print(f"  ... and {len(lonely) - 50} more")
    if errors:
        print(f"\n{len(errors)} pages failed:")
        for u, e in errors[:20]:
            print(f"  {u}  {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
