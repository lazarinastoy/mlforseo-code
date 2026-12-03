#!/usr/bin/env python3
"""Build the "Where this term shows up" index for [lb_mentions] (link-blocks.php).

For every term (a glossary entry, or any post in a category you choose) the script finds the
posts and pages that mention it, scores them, and stores the best ones as JSON in the term's
post meta, where the [lb_mentions] shortcode renders them. Nothing is computed on page load.

    # dry run (default): prints a table and writes mentions_preview.csv. Writes nothing to the site.
    python build_mentions.py --site https://www.example.com --terms-type glossary

    # terms are ordinary posts in one category
    python build_mentions.py --site https://www.example.com --terms-type posts --terms-category glossary

    # search more content types, give a group its own name: REST base[=group]
    python build_mentions.py --site https://www.example.com --terms-type glossary \
        --sources posts,pages,resource=resources

    # write the meta (needs link-blocks.php installed and an application password)
    export WP_USER=you WP_APP_PASSWORD="xxxx xxxx xxxx xxxx xxxx xxxx"
    python build_mentions.py --site https://www.example.com --terms-type glossary --apply

Matching rules (the same as the MLforSEO glossary):
  * a term is found by its title, its title without the part in brackets, an acronym or long
    form inside the brackets, and any aliases you list in aliases.csv (columns: term, alias);
  * whole words only, so "NER" never matches "partner";
  * short acronyms and mixed-case names (NER, BERT, kNN) match case-sensitively; everything
    else is case-insensitive;
  * a mention in a page's title counts 3 times; a page needs --min-score to be listed;
  * the longest name wins where names overlap, so "Named Entity Recognition (NER)" counts once.

Only the Python standard library and `requests` are used.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import os
import re
import sys
import time

UA = "link-blocks/1.0 (+build_mentions.py)"

# Words that can sit in brackets but are too generic to count as a name of the term.
GENERIC = {
    "search", "volume", "model", "models", "api", "ml", "ai", "seo", "data", "tool", "tools",
    "google", "openai", "method", "example", "algorithm", "score", "metric", "index",
}


# --------------------------------------------------------------------------------- matching

def names_for(title: str, aliases: list[str] | None = None) -> set[str]:
    """Every name a term can appear under."""
    title = html.unescape(title).strip()
    names = {title}
    base = re.sub(r"\s*\(.*?\)\s*", " ", title).strip()
    base = re.sub(r"\s{2,}", " ", base)
    if len(base) > 2:
        names.add(base)
    for inner in re.findall(r"\(([^)]+)\)", title):
        for part in re.split(r"[,/;]| or ", inner):
            part = part.strip()
            low = part.lower()
            if not part or low in GENERIC or low.startswith(("e.g", "i.e", "via ", "and ", "aka ")):
                continue
            if len(part) <= 8 and re.fullmatch(r"[A-Za-z]{0,2}[A-Z][A-Za-z0-9\-]{1,6}", part) and any(c.isupper() for c in part):
                names.add(part)  # acronym-ish: LDA, sBERT, KG, GPT-4
            elif len(part.split()) >= 2 and len(part) <= 60:
                names.add(part)  # multi-word long form: "Latent Dirichlet Allocation"
    for a in aliases or []:
        a = a.strip()
        if len(a) >= 2:
            names.add(a)
    return names


def is_case_sensitive(name: str) -> bool:
    """Short single tokens with a capital after the first letter (NER, BERT, kNN, GPT-4) must match
    exactly. "Python" or "Pandas" (capital only because it starts the title) stay case-insensitive."""
    return " " not in name and len(name) <= 6 and any(c.isupper() for c in name[1:])


def compile_matcher(names: set[str]) -> re.Pattern | None:
    """One regex for all names: whole words, longest first, case rules per name."""
    alts = []
    for n in sorted(names, key=len, reverse=True):
        if is_case_sensitive(n):
            alts.append(re.escape(n))
        elif len(n) >= 4:
            alts.append("(?i:" + re.escape(n) + ")")
        # 1-3 letter lowercase names are too ambiguous and are dropped
    if not alts:
        return None
    return re.compile(r"(?<!\w)(?:" + "|".join(alts) + r")(?!\w)")


def count(rx: re.Pattern | None, text: str) -> int:
    return len(rx.findall(text)) if rx and text else 0


def score(rx: re.Pattern | None, title: str, text: str) -> int:
    """Title mentions weigh 3x."""
    return count(rx, title) * 3 + count(rx, text)


_DROP = re.compile(r"<!--.*?-->|<(script|style|pre|code|noscript|svg)\b.*?</\1\s*>", re.S | re.I)


def strip_html(s: str) -> str:
    """Visible text only: no comments, code, scripts or tags; entities decoded; one-line."""
    s = _DROP.sub(" ", s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def rank(rx, items: list[dict], min_score: int, top: int, skip_id: int | None = None) -> list[tuple[int, dict]]:
    """Best-scoring items first (ties A to Z), at least min_score, at most top."""
    hits = []
    for it in items:
        if skip_id is not None and it["id"] == skip_id:
            continue
        s = score(rx, it["title"], it["text"])
        if s >= min_score:
            hits.append((s, it))
    hits.sort(key=lambda x: (-x[0], x[1]["title"].lower()))
    return hits[:top]


def load_aliases(path: str | None) -> dict[str, list[str]]:
    """aliases.csv: term,alias (term = title or post id). Several rows per term are fine."""
    out: dict[str, list[str]] = {}
    if not path or not os.path.exists(path):
        return out
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            term, alias = (row.get("term") or "").strip(), (row.get("alias") or "").strip()
            if term and alias:
                out.setdefault(term.lower(), []).append(alias)
    return out


# --------------------------------------------------------------------------------- WordPress REST

class WP:
    def __init__(self, site: str, delay: float = 0.3):
        import requests  # imported here so the tests run without it

        self.base = site.rstrip("/") + "/wp-json/wp/v2/"
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        user, pw = os.environ.get("WP_USER"), os.environ.get("WP_APP_PASSWORD")
        self.authed = bool(user and pw)
        if self.authed:
            self.s.auth = (user, pw)
        self.delay = delay

    def _get(self, path: str, params: dict):
        r = self.s.get(self.base + path, params=params, timeout=60)
        time.sleep(self.delay)
        if r.status_code == 401 and not self.authed:
            sys.exit(f"{r.url}\n401: this site's REST API needs a login (common on staging sites and with security "
                     "plugins). Set WP_USER and WP_APP_PASSWORD and run again.")
        if r.status_code == 404 and "rest_no_route" in r.text:
            sys.exit(f"{r.url}\n404: no REST route '{path}'. Check the REST base (it is often not the post type "
                     "name: open /wp-json/wp/v2/types and use the 'rest_base' value), and that the type has show_in_rest.")
        return r

    def fetch_all(self, rest_base: str, fields: str, extra: dict | None = None) -> list[dict]:
        """Every published item, 100 per page, following X-WP-TotalPages. Raw content when we can."""
        params = {"per_page": 100, "status": "publish", "_fields": fields, **(extra or {})}
        if self.authed:
            params["context"] = "edit"  # raw title/content: shortcodes and plugin output not expanded
        out, page, pages = [], 1, 1
        while page <= pages:
            r = self._get(rest_base, {**params, "page": page})
            if r.status_code in (401, 403) and params.get("context") == "edit":
                params.pop("context")  # this user cannot edit this type: read the public view
                continue
            if r.status_code == 400 and page > 1:
                break
            r.raise_for_status()
            pages = int(r.headers.get("X-WP-TotalPages", "1") or 1)
            out.extend(r.json())
            page += 1
        return out

    def category_id(self, slug_or_id: str) -> int:
        if slug_or_id.isdigit():
            return int(slug_or_id)
        r = self._get("categories", {"slug": slug_or_id, "_fields": "id"})
        r.raise_for_status()
        if not r.json():
            sys.exit(f"No category with slug '{slug_or_id}'.")
        return r.json()[0]["id"]

    def write_meta(self, rest_base: str, post_id: int, key: str, value: str):
        r = self.s.post(f"{self.base}{rest_base}/{post_id}", json={"meta": {key: value}}, timeout=60)
        time.sleep(self.delay)
        return r


def field(item: dict, name: str) -> str:
    """REST fields are {"raw": ..., "rendered": ...} in edit context, {"rendered": ...} in view."""
    v = item.get(name) or {}
    if isinstance(v, dict):
        return v.get("raw") if v.get("raw") is not None else v.get("rendered", "")
    return str(v)


def to_item(raw: dict) -> dict:
    return {
        "id": raw["id"],
        "title": strip_html(field(raw, "title")),
        "url": raw.get("link", ""),
        "text": strip_html(field(raw, "content")),
    }


# --------------------------------------------------------------------------------- main

def parse_sources(spec: str) -> list[tuple[str, str]]:
    """'posts,pages,resource=resources' -> [(rest_base, group), ...]"""
    out = []
    for part in spec.split(","):
        part = part.strip()
        if part:
            base, _, group = part.partition("=")
            out.append((base.strip(), (group or base).strip()))
    return out


def build(terms: list[dict], sources: dict[str, list[dict]], aliases: dict[str, list[str]],
          min_score: int, top: int, terms_base: str) -> dict[int, dict]:
    """term id -> {group: [{id,title,url,score}]}, groups without hits left out."""
    index = {}
    for t in terms:
        al = aliases.get(t["title"].lower(), []) + aliases.get(str(t["id"]), [])
        rx = compile_matcher(names_for(t["title"], al))
        groups = {}
        for (base, group), items in sources.items():
            skip = t["id"] if base == terms_base else None  # never list a term on its own page
            hits = rank(rx, items, min_score, top, skip_id=skip)
            if hits:
                groups.setdefault(group, []).extend(
                    {"id": it["id"], "title": it["title"], "url": it["url"], "score": s} for s, it in hits)
        for g in groups.values():  # two sources may feed one group: re-sort and trim
            g.sort(key=lambda x: (-x["score"], x["title"].lower()))
            del g[top:]
        index[t["id"]] = groups
    return index


def meta_value(groups: dict) -> str:
    """What is stored in post meta: no scores, empty string when nothing was found."""
    if not groups:
        return ""
    return json.dumps({g: [{k: r[k] for k in ("id", "title", "url")} for r in rows] for g, rows in groups.items()},
                      ensure_ascii=False, separators=(",", ":"))


def fingerprint(value: str):
    """What matters in a stored value: which ids/urls are listed, per group, in order.
    (WordPress cleans titles and urls on save, so comparing raw JSON would always differ.)"""
    try:
        data = json.loads(value) if value else {}
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    return {g: [r.get("id") or r.get("url") for r in rows if isinstance(r, dict)]
            for g, rows in data.items() if isinstance(rows, list)}


def same_json(a: str, b: str) -> bool:
    return fingerprint(a) == fingerprint(b)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", required=True, help="https://www.example.com")
    ap.add_argument("--terms-type", required=True, help="REST base of the terms, e.g. glossary, ai_glossary or posts")
    ap.add_argument("--terms-category", help="with --terms-type posts: category slug or id that holds the terms")
    ap.add_argument("--sources", default="posts,pages", help="REST bases to search, comma list; base=group renames a group")
    ap.add_argument("--min-score", type=int, default=2, help="minimum score to list a page (title hit = 3, body hit = 1)")
    ap.add_argument("--top", type=int, default=6, help="max items per group")
    ap.add_argument("--meta-key", default="_lb_mentions")
    ap.add_argument("--aliases", default="aliases.csv", help="CSV with columns term,alias (optional)")
    ap.add_argument("--out", default="mentions_preview.csv")
    ap.add_argument("--delay", type=float, default=0.3, help="seconds between requests")
    ap.add_argument("--apply", action="store_true", help="write the meta to the site (default: dry run)")
    args = ap.parse_args(argv)

    wp = WP(args.site, args.delay)
    if args.apply and not wp.authed:
        sys.exit("--apply needs WP_USER and WP_APP_PASSWORD in the environment.")
    print(f"Reading {args.site} ({'authenticated, raw content' if wp.authed else 'public, rendered content'})")

    extra = {"categories": wp.category_id(args.terms_category)} if args.terms_category else None
    raw_terms = wp.fetch_all(args.terms_type, "id,link,title,meta", extra)
    terms = [{"id": r["id"], "title": strip_html(field(r, "title")), "url": r.get("link", ""),
              "meta": (r.get("meta") or {})} for r in raw_terms]
    print(f"  {len(terms)} terms from /{args.terms_type}")

    sources = {}
    for base, group in parse_sources(args.sources):
        sources[(base, group)] = [to_item(r) for r in wp.fetch_all(base, "id,link,title,content")]
        print(f"  {len(sources[(base, group)])} items from /{base} -> group '{group}'")

    index = build(terms, sources, load_aliases(args.aliases), args.min_score, args.top, args.terms_type)

    # Preview: table on screen + CSV
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["term_id", "term", "group", "rank", "score", "title", "url"])
        for t in terms:
            for g, rows in index[t["id"]].items():
                for i, r in enumerate(rows, 1):
                    w.writerow([t["id"], t["title"], g, i, r["score"], r["title"], r["url"]])
    groups = sorted({g for (_, g) in sources})
    print()
    print(f"{'term':40} " + " ".join(f"{g[:9]:>9}" for g in groups) + "  top match")
    for t in sorted(terms, key=lambda x: x["title"].lower()):
        m = index[t["id"]]
        best = max((r for rows in m.values() for r in rows), key=lambda r: r["score"], default=None)
        print(f"{t['title'][:40]:40} " + " ".join(f"{len(m.get(g, [])):>9}" for g in groups)
              + (f"  {best['title'][:45]} ({best['score']})" if best else "  -"))
    empty = sum(1 for t in terms if not index[t["id"]])
    print(f"\n{len(terms)} terms, {len(terms) - empty} with mentions, {empty} with none. Preview: {args.out}")

    if not args.apply:
        print("Dry run: nothing written. Add --apply to save the meta.")
        return 0

    if terms and args.meta_key not in terms[0]["meta"]:
        sys.exit(f"The REST API does not show '{args.meta_key}' for /{args.terms_type}. Is link-blocks.php installed, "
                 "and is this post type in lb_meta_post_types()?")
    changed = same = failed = 0
    for t in terms:
        new = meta_value(index[t["id"]])
        if same_json(new, t["meta"].get(args.meta_key, "")):
            same += 1
            continue  # unchanged: no write, so the post's modified date is left alone
        r = wp.write_meta(args.terms_type, t["id"], args.meta_key, new)
        if r.ok and same_json(new, (r.json().get("meta") or {}).get(args.meta_key, "")):
            changed += 1
        else:
            failed += 1
            print(f"  ! {t['title']}: HTTP {r.status_code} {r.text[:160]}")
    print(f"Written: {changed} updated, {same} unchanged, {failed} failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
