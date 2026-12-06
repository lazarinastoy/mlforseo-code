# Merge SerpApi no-code exports

A small script by Lazarina Stoy ([MLforSEO](https://www.mlforseo.com/)) for the free no-code SerpApi app (Google search results scraper). The app downloads **one Excel file per query**, with organic results, related questions (People Also Ask) and related searches on separate sheets. This script turns a folder of those files into **three tables** you can use for keyword research.

It's the merge script from the lab *How to work with DataForSEO for SERP collection* in the [Semantic ML-enabled Keyword Research course](https://www.mlforseo.com/courses/semantic-ml-enabled-keyword-research/).

## What you get

| File | One row per | Columns added |
|---|---|---|
| `all_organic_results.csv` | ranking result, every query | `seed_keyword`, `source_file` |
| `all_related_questions.csv` | People Also Ask question, every query | `seed_keyword`, `source_file` |
| `all_related_searches.csv` | related search, every query | `seed_keyword`, `source_file` |

Add `--xlsx` to also get `serpapi_merged.xlsx` with one tab per table, ready to import into Google Sheets.

The seed keyword comes from the query on each file's search information sheet. If a file has no such sheet, it comes from the file name, with dashes and underscores turned into spaces.

## Run it

1. `pip install -r requirements.txt` (pandas and openpyxl).
2. Put `merge_serpapi_exports.py` in the folder you downloaded from the app.
3. In a terminal, in that folder: `python merge_serpapi_exports.py`

You can also point it at a folder: `python merge_serpapi_exports.py ~/Downloads/serpapi-export --xlsx`.
If every file name starts with the same text (for example `google-search-`), remove it with `--strip-prefix "google-search-"`.

Sheets are matched by name loosely (any sheet with "organic", "related question" or "people also ask", "related search" in its name), so small changes in the app's export still work. Files it can't read are listed and skipped.

## Try it on the sample

`python merge_serpapi_exports.py sample_data` merges two made-up exports (`best running shoes`, `trail running shoes`) in the same layout. Tested 6 December 2026 with Python 3.9 and pandas 2.3.

## Notes

- The free SerpApi plan lists 250 searches a month (October 2026). Check the [pricing page](https://serpapi.com/pricing) before a project.
- For larger keyword sets and more SERP features, use the [DataForSEO SERP collection notebook](../dataforseo-serp-collection/).

MIT licence.
