# Measure an internal linking change: Search Console before/after template

A free Google Sheets / Excel template by **Lazarina Stoy, MLforSEO**. You add internal links to a group of pages (the test group) and leave a similar group alone (the control group). Paste two crawls and two Search Console exports, and the workbook tells you:

1. **Did the links ship?** Unique inlinks before and after, per page and per group, with a flag on any control page that gained links by accident.
2. **Did clicks move?** Clicks per day before vs after, for test and control, and a simple **difference-in-differences**: how much more (or less) the test pages changed than the control pages.
3. **Did impressions move?** The same, for impressions.
4. **Did position move?** Impression-weighted average position, the same way.

Seasonality, algorithm updates and site-wide changes hit both groups, so comparing the *change* in test against the *change* in control is a fairer read than a plain before/after on the pages you touched.

**Get it:** download [`internal-linking-measurement-template.xlsx`](internal-linking-measurement-template.xlsx) and open it in Excel, or import it to Google Sheets (see [SETUP.md](SETUP.md)).

## What's inside

| File | What it is |
|---|---|
| `internal-linking-measurement-template.xlsx` | The workbook, pre-filled with a synthetic sample site so every result and flag shows up |
| `sample_data/` | The sample exports in their real formats: Search Console Pages CSV (before and after), Screaming Frog `internal_html.csv` (before and after), and the page list |
| `make_sample_data.py` | Regenerates `sample_data/` (fixed seed; the planted effects are listed at the top of the file) |
| `build_template.py`, `brand_style.py` | Rebuild the workbook. `build_template.py` is the single source of truth for every formula; `--empty` builds a blank copy |
| `check_template.py` | Recalculates a copy of the workbook and checks every Results number against an independent Python calculation |
| `requirements.txt` | `openpyxl` (build), `formulas` (check, only if LibreOffice isn't installed) |

| Tab | What it does |
|---|---|
| Start here | Steps, exports, how to read it honestly, legend, credits |
| Settings | Change date, before and after windows, recrawl buffer, control tolerance, minimum pages per arm, page group names, and the column map (the sheet finds each column by its header) |
| Pages | One row per page in the test: URL, page group, arm. A suggested Test/Control split, then inlinks, clicks, impressions and position before and after, and flags |
| Results | Checks on the set-up, then the four tables above for each page group and for all pages, each with a plain-English read-out |
| Crawl before, Crawl after | Paste a Screaming Frog Internal > HTML export (uses `Address`, `Unique Inlinks`) |
| GSC before, GSC after | Paste a Search Console Performance > Pages export (uses `Top pages`, `Clicks`, `Impressions`, `Position`) |
| Change log | Everything else that changed during the test. Results counts the Yes/Maybe rows in the after window |

## How to use it

1. **Before you ship**, list the pages in scope on Pages (URL and page group). Groups are comparable pages: same template, similar traffic.
2. Paste a Search Console Pages export for the before window into GSC before. The Suggested arm column splits each group into Test and Control: it ranks pages by clicks and alternates, so both arms start with similar traffic.
3. Copy Suggested arm and paste it **as values** into Arm, so the split never changes. Override any page you need to, or mark it Exclude.
4. Crawl the site and paste the export into Crawl before.
5. Ship the links to the Test pages only. Put the date on Settings. Log anything else you change on Change log.
6. Leave a recrawl buffer (7 days by default), then let the after window run as long as the before window.
7. Crawl again into Crawl after, export Search Console for the after window into GSC after, and read Results.

URLs are matched on their path: host, query string, `#fragment`, trailing slash and letter case are ignored, so `?ref=` variants in a Search Console export are added to their page.

## The sample

A fictional learning site (`fieldnotes-example.com`) adds link blocks to half of its glossary terms and half of its guides on 1 September 2026. Before window 4 to 31 August, after window 8 September to 5 October (28 days each, 7-day buffer). The generator plants a site-wide dip of about 8% in clicks, an extra lift on test pages, and one control guide that an editor linked to by accident. What the recalculated workbook shows:

| Group | Pages (test / control) | Inlinks change (test / control, avg) | Clicks/day, test | Clicks/day, control | Difference in differences, clicks | Difference in differences, impressions |
|---|---|---|---|---|---|---|
| Glossary | 12 / 12 | +11.0 / +0.0 | 23.3 → 26.8 (+14.9%) | 21.2 → 20.5 (−3.4%) | +18.2 points | +39.2 points |
| Guides | 10 / 11 | +7.2 / +0.4 | 54.2 → 56.0 (+3.3%) | 58.8 → 55.1 (−6.3%) | +9.5 points | +13.5 points |
| All pages | 22 / 23 | +9.3 / +0.2 | 77.6 → 82.8 (+6.8%) | 80.0 → 75.6 (−5.5%) | +12.3 points | +21.7 points |

A plain before/after on the test pages would say "+6.8% clicks". Against control, which fell 5.5% over the same weeks, the test pages did about 12 points better. Results also flags the control guide that gained 4 inlinks, and Change log shows two Yes/Maybe changes in the after window (an intro rewrite on three glossary terms, and a redirect). Those are exactly the things that make a real result less clean than this one.

These numbers come from synthetic data with planted effects. They show how the sheet reads, not what links will do on your site.

## Formulas

`INDEX`/`MATCH`, `SUMIFS`, `COUNTIFS`, `AVERAGEIFS`, `IF`, `IFERROR`, `TEXT` and text functions only, so it behaves the same in Google Sheets and Excel (no `XLOOKUP`, `LET`, `LAMBDA`, `FILTER` or array formulas). Room for 1,000 pages on Pages and 5,000 rows on each paste tab; rebuild with `python build_template.py --max-pages 3000 --max-rows 20000` for more. Purple-headed columns are formulas; hidden helper columns on Pages and on the paste tabs do the URL matching.

## Limits

* This is a two-window difference-in-differences: a sanity check, not proof. Small groups, uneven traffic, other releases and content edits all move it. Treat a result from fewer than about 10 pages per arm as a direction only (the threshold is on Settings).
* It can't randomise for you after the fact. Pick the split before you ship, and don't touch control pages.
* Search Console's interface exports up to 1,000 rows. On bigger sites, export through the Search Console API or Looker Studio, then paste.
* Average position falls when pages start showing for new, longer queries, so read it alongside impressions.
* For holdout design, daily series and significance testing, see Module 7 of **AI-powered Internal Linking Audit and Automation** (Sam Torres, MLforSEO Academy).

## Tested

Built with openpyxl 3.1.5 (Python 3.9, December 2026). LibreOffice wasn't installed, so `check_template.py` recalculated a small copy of the workbook (same formulas, 60 page rows and 120 paste rows) with the Python [`formulas`](https://pypi.org/project/formulas/) engine 1.3.4: no error values in any calculated cell, and all 104 checked Results numbers, labels and arm assignments match an independent Python calculation from the CSVs. Not yet opened in a live Google Sheet: run the checks in SETUP.md after import.

## Related

* [Three ways to add internal links at scale](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/internal-links-at-scale/) on MLforSEO, the guide this template pairs with
* [10 ways to automate internal linking with AI](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/automate-internal-linking-ai/) and its script's `measure` command in [`internal-link-audit-topic-clustering/`](../internal-link-audit-topic-clustering/), which runs the same comparison on daily Search Console data
* [AI-powered Internal Linking Audit and Automation](https://www.mlforseo.com/courses/ai-powered-internal-linking-audit-and-automation/) (MLforSEO Academy course by Sam Torres)

MIT licence. Credit: Lazarina Stoy, MLforSEO.
