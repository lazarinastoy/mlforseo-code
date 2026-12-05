# Semantic Keyword Universe template (blank)

A blank copy of the Semantic Keyword Universe sheet from the **Semantic ML-enabled Keyword Research** course: one workbook that holds your keyword categorisation, topics, entity data, SERP data, autosuggest terms and query paths together.

It has the same tab names and columns as the course template, so it works straight away with the free [Content Briefs Generator](https://academy.mlforseo.com/tools/content-briefs-generator/), which turns the sheet into content briefs.

## What's in it

| File | What it is |
|---|---|
| `semantic-keyword-universe-template.xlsx` | The blank template: 11 data tabs with headers, a table of contents and a Settings tab. Built for Google Sheets. |
| `SETUP.md` | How to import it into Google Sheets and fill each tab. |
| `build_template.py` | Rebuilds the xlsx (`python3 build_template.py`, needs `openpyxl`). |

The Keyword Categorisation tab fills in seven columns by itself (short or long tail, branded or not, search intent, content format, content depth, core entity and sub-entity) with Google Sheets formulas. The rules are simple keyword patterns: read them, then adapt them to your market.

## Where it comes from

The course builds each tab step by step: pulling keyword data, mapping keywords to topics with sentence embeddings, entity analysis with the Natural Language API, SERP and query path collection with DataForSEO, and then the briefs. This template gives you the structure. The course gives you the notebooks and the method that fill it.

- Course: [Semantic ML-enabled Keyword Research](https://www.mlforseo.com/courses/semantic-ml-enabled-keyword-research/)
- Made by Lazarina Stoy, [MLforSEO](https://www.mlforseo.com/). MIT licence, like the rest of this repo.
