# Entity Audit Workbook

The paper trail for one entity audit, from corpus to 30/60/90 roadmap, for **[The AI-powered Entity Audit](https://www.mlforseo.com/courses/the-ai-powered-entity-audit/)** by Lazarina Stoy, MLforSEO Academy.

You paste the CSVs the course tools and the [master notebook](../entity_audit_master.ipynb) export, and the purple columns fill themselves: the 5C score, the cost of the run, each page's Clarity fix, the backlog ranking and the roadmap counts. The quickest route is to run the notebook, which fills the whole workbook for you.

## What's in it

| File | What it is |
|---|---|
| `entity-audit-workbook.xlsx` | Filled with the course's demo site (mlforseo.com and academy.mlforseo.com, audited 20 August 2026), so every formula shows the numbers from the videos: 5/15 |
| `entity-audit-workbook-blank.xlsx` | The same workbook, empty, for your own site |
| `SETUP.md` | How to open it in Google Sheets or Excel, and what to paste where |
| `build_workbook.py`, `brand_style.py` | Rebuild either file (`python build_workbook.py`, needs `openpyxl`); the notebook runs this with `--data` |

## The tabs

| Tab | Lesson | You put in | Fills itself |
|---|---|---|---|
| Scorecard | 1.3, 7.1 | Site, audit date, brand name, brand surface forms; your saved scores | The 5C score, with the number behind each dimension |
| Scope | 2.1 | Crawl date and crawler, exclusion rules, sampling method | Pages per rule and per template |
| Corpus | 2.1 | One row per crawled URL | Thin flag, duplicate group, dominant entity, NLP units |
| Duplicates | 2.1 | `duplicate_content.csv` | |
| Cost | 2.5 | Prices and assumptions | Billable units, tiered cost, Knowledge Graph days, a Claude estimate |
| Page profiles | 2.3, 5.2 | `page_entity_profiles.csv`, your intended entities | Weak subject, placements, the Clarity fix for each page |
| KG reconciliation | 3.2 | `kg_reconciliation.csv` | The next step for each entity |
| Clusters | 3.3 | `consistency_clusters.csv` | Whether each cluster is in your naming table yet |
| Naming table | 3.3, 5.5 | Canonical name, variants, owner page, who agreed it | Number of forms. Columns A to C are the `naming_table.csv` that `link_map.py` reads |
| Corroboration | 3.5 | Wikidata, Wikipedia, KG results, the cold test, AI-search mentions, third-party profiles | Feeds the Scorecard |
| Gap matrix | 4.4 | `entity_gap_matrix.csv` | Missing rank, top 10, Lesson 4.5's mechanical confidence |
| Backlog | 4.5, 5.1 | The fix, the page it changes, dimension, fix pattern, impact, effort, confidence, phase, owner | Score (impact ÷ effort × confidence), rank, and "Not ready" when a row names no page |
| Link plan | 5.5 | `link_plan.csv`, your approvals and anchors | Approved links, orphan pages cleared |
| Roadmap | 7.1 | Start date, naming table owner, the corroboration task you started | Day-30/60/90 dates, backlog rows per phase and per fix pattern |

## How the score is calculated

The Scorecard uses the rubric from Lesson 1.3, with the same thresholds as the [Entity Audit Scorecard](https://academy.mlforseo.com/tools/entity-audit-scorecard/) tool:

| Dimension | 3 | 2 | 1 |
|---|---|---|---|
| Clarity | dominant entity in 80%+ of titles, and under 10% of pages with a weak subject | 60%+ in titles | 35%+ |
| Coverage | under 5% of crawled pages under 400 characters | under 15% | under 30% |
| Consistency | one brand form, and under 2 high-confidence variant clusters per 100 pages | up to two forms, under 8 per 100 | under 20 per 100 |
| Connection | brand matched in the Knowledge Graph, and 60%+ of entities matched | brand matched | 40%+ of entities matched |
| Corroboration | recognised from model weights, and Knowledge Graph results | KG results, or 100+ AI-search mentions | any AI-search mentions |

## Formulas

`COUNTIF(S)`, `SUMPRODUCT`, `INDEX`/`MATCH`, `IF`, `ROUND` and text functions only, so it behaves the same in Google Sheets and Excel (no `XLOOKUP`, `FILTER`, `LET` or `LAMBDA`). The per-row formula columns are filled for 3,000 rows on most tabs (6,000 for the Knowledge Graph tab); the Scorecard counts whole columns, so it keeps working past that.

## Tested

Built with openpyxl 3.1 on Python 3.9 (December 2026). The master notebook ran end to end in sample mode, checked its numbers against the course (266/192/128 placements, 163 weak subjects, 220 clusters, 2,917 units, 5/15) and built the filled copy from the demo dataset. LibreOffice wasn't available, so the formulas were recalculated with the Python [`formulas`](https://pypi.org/project/formulas/) engine on a 120-page slice of the demo data (with whole-column references bounded, because that engine is too slow on full columns): no `#REF!`, `#NAME?` or `#VALUE!` errors, and every Scorecard, Cost, Backlog, Gap matrix and Link plan value matched an independent calculation in Python. Not yet opened in a live Google Sheet: run the check in SETUP.md after you import it.

MIT licence, like the rest of this repository. Credit: Lazarina Stoy, [MLforSEO](https://www.mlforseo.com/).
