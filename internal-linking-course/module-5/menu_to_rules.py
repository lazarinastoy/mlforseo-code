#!/usr/bin/env python3
"""Lesson 5.4: from link menu to linking rules.

A row in your link menu is ONE link: this source page gets this anchor, pointing at this target.
A linking rule is much bigger: it fires on EVERY page that mentions the anchor. So before a menu
row becomes a rule, it has to earn it. This script reads the approved rows of a link menu (the
CSV from Lab 3.8, or your link_menu_master.csv) and splits them in two:

  Rule candidates  anchors that point to the same target from at least --min-sources different
                   source pages (default 2). Several people, on several pages, chose the same words
                   for the same page: that is a name or a term that should always link there.
  Pair links       everything else. One page, one link, placed by hand-picked position: these go to
                   pair_links.csv for lesson 5.5, where the REST API writer puts them in the posts.

Safeguards
  - Only rows with status "approved" are used (any capitalisation). Proposed, rejected and applied
    rows are counted and skipped.
  - An anchor that points to two or more different targets is a conflict: the rule is still written,
    but DISABLED, and its note names the competing targets. You pick one, then switch it on.
  - With --min-score, a rule is only enabled if every row behind it has a priority_score at or above
    that number. Off by default.
  - link_rules.csv (for other plugins, which have no "disabled" switch) only lists enabled rules.

Input columns (Lab 3.8 link menu)
  batch_id, generated_at, status, source_url, target_url, anchor, priority_score, rationale,
  similarity, qa_flags
Outputs (in --out-dir)
  link_rules.json  one rule per target page, in the format our Auto Links plugin imports
                   (wp auto-links import link_rules.json):
                   {id, keywords[], url, type, case_sensitive, max, enabled, note}
  link_rules.csv   keyword, url, max_per_page: the flat shape most other auto-linking plugins import
  pair_links.csv   the approved rows that stay single links, same columns as the menu

    python menu_to_rules.py --menu link_menu_master.csv
    python menu_to_rules.py --menu link_menu.csv --min-sources 3 --min-score 0.8 --out-dir rules/
    python apply_link_rules.py --rules rules/link_rules.json --html pages/     # preview what they'd do

No API calls and no website access: this step is counting.
"""
import argparse
import csv
import json
import os
import re
from collections import Counter, OrderedDict, defaultdict
from urllib.parse import urlparse

MENU_COLUMNS = ["batch_id", "generated_at", "status", "source_url", "target_url", "anchor",
                "priority_score", "rationale", "similarity", "qa_flags"]
NEEDED = {"status", "source_url", "target_url", "anchor"}
RULE_FIELDS = ["id", "keywords", "url", "type", "case_sensitive", "max", "enabled", "note"]


def norm_url(u):
    """Comparison key for a URL: no scheme, no www, no query or fragment, no trailing slash."""
    u = re.sub(r"^https?://", "", (u or "").strip().lower())
    u = re.sub(r"^www\.", "", u)
    return u.split("#")[0].split("?")[0].rstrip("/")


def anchor_key(a):
    """Anchors are compared case-insensitively, with runs of whitespace treated as one space."""
    return re.sub(r"\s+", " ", (a or "").strip()).lower()


def clean_anchor(a):
    return re.sub(r"\s+", " ", (a or "").strip())


def path_of(url):
    return urlparse(url.strip()).path or "/"


def slug_id(url):
    """Rule id: the target's path as a slug (/blog/entity-seo/ -> blog-entity-seo)."""
    s = re.sub(r"[^a-z0-9]+", "-", path_of(url).lower()).strip("-")
    return s or "home"


def score_of(row):
    try:
        return float(row.get("priority_score", ""))
    except (TypeError, ValueError):
        return None


def read_menu(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        missing = NEEDED - set(fields)
        if missing:
            raise SystemExit(f"{path} is missing column(s): {', '.join(sorted(missing))}. "
                             f"Expected the Lab 3.8 link menu: {', '.join(MENU_COLUMNS)}")
        return fields, list(reader)


def build(rows, min_sources=2, min_score=0.0, max_links=1):
    """Split approved menu rows into rules and pair links. Returns (rules, pair_rows, report)."""
    report = {"rows": len(rows), "skipped": Counter(), "approved": 0, "warnings": []}
    approved = []
    for r in rows:
        status = (r.get("status") or "").strip().lower()
        if status != "approved":
            report["skipped"][status or "(blank)"] += 1
            continue
        if not (r.get("anchor") or "").strip() or not (r.get("source_url") or "").strip() \
                or not (r.get("target_url") or "").strip():
            report["skipped"]["approved but incomplete (no anchor, source or target)"] += 1
            continue
        if norm_url(r["source_url"]) == norm_url(r["target_url"]):
            report["skipped"]["approved but a self-link"] += 1
            continue
        approved.append(r)
    report["approved"] = len(approved)

    sources = defaultdict(set)            # (anchor, target) -> source pages
    pair_rows = defaultdict(list)         # (anchor, target) -> menu rows
    targets_of = defaultdict(set)         # anchor -> every target it points to
    target_url = OrderedDict()            # target key -> the URL as written in the menu
    for r in approved:
        a, t = anchor_key(r["anchor"]), norm_url(r["target_url"])
        sources[(a, t)].add(norm_url(r["source_url"]))
        pair_rows[(a, t)].append(r)
        targets_of[a].add(t)
        target_url.setdefault(t, r["target_url"].strip())

    candidates = {k for k, s in sources.items() if len(s) >= min_sources}

    by_target = defaultdict(list)
    for a, t in candidates:
        by_target[t].append(a)

    rules, used_ids = [], set()
    for t in target_url:
        if t not in by_target:
            continue
        anchors = by_target[t]
        rows_here = [r for a in anchors for r in pair_rows[(a, t)]]

        keywords = []
        for a in anchors:
            casings = Counter(clean_anchor(r["anchor"]) for r in pair_rows[(a, t)])
            keywords.append(casings.most_common(1)[0][0])       # ties: the first one seen
        keywords.sort(key=lambda k: (-len(k), k.lower()))      # longest first, like the plugin

        conflicts = {a: sorted(targets_of[a] - {t}) for a in anchors if len(targets_of[a]) > 1}
        low = []
        if min_score > 0:
            low = [r for r in rows_here if (score_of(r) is None or score_of(r) < min_score)]

        n_sources = len(set().union(*(sources[(a, t)] for a in anchors)))
        batches = sorted({(r.get("batch_id") or "").strip() for r in rows_here} - {""})
        note = f"From the link menu: {n_sources} source pages"
        if batches:
            note += f", batch {', '.join(batches)}"
        note += "."
        for a, others in sorted(conflicts.items()):
            kw = next(k for k in keywords if anchor_key(k) == a)
            note += (f" Disabled: '{kw}' also points to "
                     + ", ".join(path_of(target_url[o]) for o in others)
                     + ". Pick one target, then enable.")
        if low:
            note += f" Disabled: {len(low)} row(s) below priority score {min_score:g}."

        rid, n = slug_id(target_url[t]), 2
        base = rid
        while rid in used_ids:                                  # the plugin would suffix it too
            rid, n = f"{base}-{n}", n + 1
        used_ids.add(rid)
        rules.append(OrderedDict([
            ("id", rid),
            ("keywords", keywords),
            ("url", target_url[t]),
            ("type", "internal"),
            ("case_sensitive", False),
            ("max", int(max_links)),
            ("enabled", not conflicts and not low),
            ("note", note),
        ]))
    rules.sort(key=lambda r: r["keywords"][0].lower())

    pairs = [r for r in approved if (anchor_key(r["anchor"]), norm_url(r["target_url"])) not in candidates]

    # Anchors used for different targets on different pages are fine as single links,
    # but they must never become a rule. Say so, so nobody adds one by hand later.
    for a, ts in sorted(targets_of.items()):
        if len(ts) > 1 and not any((a, t) in candidates for t in ts):
            report["warnings"].append(
                f"'{a}' points to {len(ts)} different pages ("
                + ", ".join(path_of(target_url[t]) for t in sorted(ts))
                + "): fine as pair links, never as a rule.")
    report["rule_rows"] = sum(len(pair_rows[k]) for k in candidates)
    return rules, pairs, report


def write_outputs(out_dir, fields, rules, pairs):
    os.makedirs(out_dir, exist_ok=True)
    paths = {k: os.path.join(out_dir, k) for k in ("link_rules.json", "link_rules.csv", "pair_links.csv")}
    with open(paths["link_rules.json"], "w", encoding="utf-8") as f:
        json.dump(rules, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(paths["link_rules.csv"], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["keyword", "url", "max_per_page"])
        for r in rules:
            if r["enabled"]:
                for k in r["keywords"]:
                    w.writerow([k, r["url"], r["max"]])
    with open(paths["pair_links.csv"], "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(pairs)
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--menu", default="link_menu_master.csv", help="link menu CSV (Lab 3.8 format)")
    ap.add_argument("--min-sources", type=int, default=2,
                    help="different source pages an anchor needs (same target) to become a rule")
    ap.add_argument("--min-score", type=float, default=0.0,
                    help="enable a rule only if every row behind it has priority_score >= this (0 = off)")
    ap.add_argument("--max", type=int, default=1, help="links per rule per page (0 = every mention)")
    ap.add_argument("--out-dir", default=".", help="where to write the three output files")
    a = ap.parse_args(argv)

    fields, rows = read_menu(a.menu)
    rules, pairs, rep = build(rows, a.min_sources, a.min_score, a.max)
    paths = write_outputs(a.out_dir, fields, rules, pairs)

    on = sum(r["enabled"] for r in rules)
    print(f"{rep['rows']} menu rows, {rep['approved']} approved and usable")
    for status, n in rep["skipped"].most_common():
        print(f"  skipped {n:>3}  {status}")
    print(f"{len(rules)} rules ({on} enabled, {len(rules) - on} disabled) from {rep['rule_rows']} rows "
          f"-> {paths['link_rules.json']} + {paths['link_rules.csv']} (enabled rules only)")
    for r in rules:
        flag = "on " if r["enabled"] else "OFF"
        print(f"  [{flag}] {', '.join(r['keywords'])}  ->  {path_of(r['url'])}")
        if not r["enabled"]:
            print(f"        {r['note']}")
    print(f"{len(pairs)} pair links -> {paths['pair_links.csv']} (for lesson 5.5, the REST API writer)")
    for w in rep["warnings"]:
        print(f"  note: {w}")
    if len(rules) - on:
        print("Disabled rules hold approved links too: check each note, fix it, then enable the rule.")


if __name__ == "__main__":
    main()
