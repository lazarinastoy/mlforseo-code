"""Generate the synthetic sample exports for the internal linking measurement template.

A fictional learning site (www.fieldnotes-example.com) adds "where this term shows up" link blocks
to half of its glossary terms and half of its guides on 1 September 2026. The other half of each
group is the control. Everything here is made up: the numbers exist to show how the workbook reads,
not to predict what links will do on your site.

Planted effects (so the template's difference-in-differences has something to find):
  * a site-wide dip of about 8% in clicks between the two windows (it hits test and control alike);
  * test glossary pages get +25% clicks and +40% impressions on top of that, test guides +10% / +15%;
  * test pages gain 5-14 unique inlinks, control pages gain none, except one control guide
    that an editor linked by accident (+4), which the template flags.

Run:  python make_sample_data.py   (writes sample_data/*.csv; build_template.py reads them)
"""
import csv
import math
import random
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "sample_data"
SITE = "https://www.fieldnotes-example.com"
SEED = 20260901

GLOSSARY = [
    "anchor-text", "canonical-tag", "click-depth", "cosine-similarity", "crawl-budget", "embeddings",
    "entity", "entity-hub", "hreflang", "indexing", "internal-link", "k-means", "knowledge-graph",
    "link-equity", "named-entity-recognition", "orphan-page", "pagerank", "pillar-page", "query-fan-out",
    "rendering", "robots-txt", "search-intent", "topic-cluster", "xml-sitemap",
]
GUIDES = [
    "keyword-clustering-guide", "site-migration-checklist", "orphan-pages-audit", "anchor-text-guide",
    "javascript-seo-basics", "log-file-analysis", "content-audit-guide", "topical-map-guide",
    "search-console-api-guide", "faceted-navigation-seo", "schema-markup-guide", "image-seo-guide",
    "hreflang-guide", "core-web-vitals-guide", "redirect-mapping-guide", "breadcrumbs-seo",
    "pagination-seo", "duplicate-content-guide", "crawl-budget-guide", "entity-seo-guide",
    "internal-search-seo", "seo-forecasting-guide",
]
OTHER = ["", "about/", "courses/", "glossary/", "guides/", "newsletter/", "contact/", "tools/",
         "tools/link-checker/", "tools/serp-preview/", "privacy/", "glossary/category/technical/",
         "glossary/category/semantic/", "guides/category/audits/", "guides/category/content/"]

EXCLUDED = "guides/pagination-seo/"          # redirected mid-test, so the sample marks it Exclude


def page_url(group, slug):
    return f"{SITE}/{'glossary' if group == 'Glossary' else 'guides'}/{slug}/"


def suggested_arms(rows):
    """Same rule as the workbook: rank pages within their group by clicks before (highest first,
    ties by row order) and alternate Test, Control, Test, ..."""
    out = {}
    for i, r in enumerate(rows):
        same = [(j, s) for j, s in enumerate(rows) if s["group"] == r["group"]]
        rank = sum(1 for j, s in same if s["clicks_before"] > r["clicks_before"])
        rank += sum(1 for j, s in same if s["clicks_before"] == r["clicks_before"] and j <= i)
        out[r["url"]] = "Test" if rank % 2 == 1 else "Control"
    return out


def main():
    rnd = random.Random(SEED)
    OUT.mkdir(exist_ok=True)

    pages = []
    for group, slugs, base in (("Glossary", GLOSSARY, 55), ("Guides", GUIDES, 140)):
        for slug in slugs:
            clicks = max(3, int(rnd.lognormvariate(math.log(base), 0.7)))
            ctr = rnd.uniform(0.012, 0.045)
            impressions = int(clicks / ctr)
            pages.append({"group": group, "url": page_url(group, slug), "clicks_before": clicks,
                          "impr_before": impressions, "pos_before": round(rnd.uniform(6.0, 24.0), 1),
                          "inlinks_before": rnd.randint(3, 18)})

    arms = suggested_arms(pages)
    for p in pages:
        p["arm"] = arms[p["url"]]
        if p["url"].endswith(EXCLUDED):
            p["arm"] = "Exclude"
    # The first control guide is the page an editor linked to by accident during the test.
    leaked = next(p["url"] for p in pages if p["group"] == "Guides" and p["arm"] == "Control")

    rows_gsc_before, rows_gsc_after, crawl_before, crawl_after = [], [], [], []
    for p in pages:
        test = p["arm"] == "Test"
        lift_c = (1.25 if p["group"] == "Glossary" else 1.10) if test else 1.0
        lift_i = (1.40 if p["group"] == "Glossary" else 1.15) if test else 1.0
        season = 0.92
        clicks_after = max(0, round(p["clicks_before"] * season * lift_c * rnd.uniform(0.9, 1.1)))
        impr_after = max(1, round(p["impr_before"] * 0.95 * lift_i * rnd.uniform(0.92, 1.08)))
        pos_after = round(max(1.0, p["pos_before"] + (rnd.uniform(-2.5, -0.5) if test else rnd.uniform(-0.6, 0.6))), 1)
        gain = rnd.randint(8, 14) if (test and p["group"] == "Glossary") else rnd.randint(5, 9) if test else 0
        if p["url"] == leaked:
            gain = 4
        p.update(clicks_after=clicks_after, impr_after=impr_after, pos_after=pos_after,
                 inlinks_after=p["inlinks_before"] + gain)

        rows_gsc_before.append((p["url"], p["clicks_before"], p["impr_before"], p["pos_before"]))
        if not p["url"].endswith(EXCLUDED):   # redirected page: gone from the after export and crawl
            rows_gsc_after.append((p["url"], clicks_after, impr_after, pos_after))
        crawl_before.append((p["url"], p["inlinks_before"]))
        if not p["url"].endswith(EXCLUDED):
            crawl_after.append((p["url"], p["inlinks_after"]))

    # Pages outside the test: home, hubs, tools. They appear in the exports, never in the Pages tab.
    for slug in OTHER:
        url = f"{SITE}/{slug}"
        c = rnd.randint(20, 900)
        i = int(c / rnd.uniform(0.01, 0.06))
        pos = round(rnd.uniform(2.0, 15.0), 1)
        rows_gsc_before.append((url, c, i, pos))
        rows_gsc_after.append((url, round(c * 0.92 * rnd.uniform(0.9, 1.1)), round(i * 0.95), pos))
        inl = rnd.randint(40, 300)
        crawl_before.append((url, inl))
        crawl_after.append((url, inl + rnd.randint(0, 3)))
    # A query-string variant, as Search Console sometimes reports one: the template folds it into the page.
    rows_gsc_after.append((page_url("Glossary", "embeddings") + "?ref=newsletter", 4, 60, 9.0))

    def write_gsc(path, rows):
        rows = sorted(rows, key=lambda r: -r[1])
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Top pages", "Clicks", "Impressions", "CTR", "Position"])
            for url, c, i, pos in rows:
                w.writerow([url, c, i, f"{(c / i * 100 if i else 0):.2f}%", pos])

    write_gsc(OUT / "gsc_pages_before.csv", rows_gsc_before)
    write_gsc(OUT / "gsc_pages_after.csv", rows_gsc_after)

    header = next(csv.reader(open(HERE / "sample_data" / "sf_internal_html_header.csv", encoding="utf-8-sig")))
    idx = {h: n for n, h in enumerate(header)}

    def write_crawl(path, rows):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, quoting=csv.QUOTE_ALL)
            w.writerow(header)
            for url, inl in rows:
                row = [""] * len(header)
                row[idx["Address"]] = url
                row[idx["Content Type"]] = "text/html; charset=UTF-8"
                row[idx["Status Code"]] = "200"
                row[idx["Status"]] = "OK"
                row[idx["Indexability"]] = "Indexable"
                row[idx["Inlinks"]] = str(inl + rnd.randint(inl, inl * 3))
                row[idx["Unique Inlinks"]] = str(inl)
                row[idx["Crawl Depth"]] = str(1 if url.count("/") <= 4 else 2)
                w.writerow(row)

    write_crawl(OUT / "crawl_before_internal_html.csv", crawl_before)
    write_crawl(OUT / "crawl_after_internal_html.csv", crawl_after)

    with open(OUT / "pages.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["URL", "Page group", "Arm", "Notes"])
        for p in pages:
            arm = "Exclude" if p["arm"] == "Exclude" else ""
            note = "Redirected on 20 Sep: excluded" if arm else ""
            url = p["url"]
            if url.endswith("glossary/k-means/"):
                url = url.rstrip("/")   # no trailing slash: the template matches it anyway
                note = "Typed without the trailing slash on purpose"
            w.writerow([url, p["group"], arm, note])

    print(f"Wrote {len(pages)} test pages, {len(rows_gsc_before)}/{len(rows_gsc_after)} Search Console rows, "
          f"{len(crawl_before)}/{len(crawl_after)} crawl rows to {OUT}")


if __name__ == "__main__":
    main()
