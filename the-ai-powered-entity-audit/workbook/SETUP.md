# Setting up the Entity Audit Workbook

## 1. Pick your copy

- **To see how it works:** `entity-audit-workbook.xlsx`, filled with the course's demo site. The numbers match the videos.
- **For your own site, the easy way:** run the [master notebook](../entity_audit_master.ipynb) with `MODE = "own"`. Its last step builds a filled workbook from your data and downloads it.
- **For your own site, by hand:** `entity-audit-workbook-blank.xlsx`, then paste your exports as in step 3.

## 2. Open it

**Google Sheets:** in Google Drive choose **New > File upload**, open the file with Google Sheets, then **File > Save as Google Sheets**. Formulas, dropdowns and the coloured flags carry over.

**Excel:** open it directly.

Check it worked: the Scorecard tab of the demo copy shows **1** in every score cell and **5** as the total. If you see `#NAME?` anywhere, tell us which cell (open an issue on the repository).

## 3. Paste your exports

Every paste tab has the export's own column names in row 1. Paste each CSV **with its header row at cell A1**, using **Edit > Paste special > Values only** so the purple formula columns on the right stay intact. In Google Sheets you can also use **File > Import > Upload > Replace data at selected cell** with A1 selected.

| Tab | Paste | From |
|---|---|---|
| Corpus | `corpus.csv` | The notebook, Part 1. By hand: Screaming Frog's Address, Status Code, Title 1, Meta Description 1, H1-1, Word Count, then the length of your Content column (`=LEN()`), the template, include (y/n) and the exclusion reason |
| Duplicates | `duplicate_content.csv` | The notebook, Part 1 |
| Page profiles | `page_entity_profiles.csv` | The [Entity Extractor](https://academy.mlforseo.com/tools/entity-extractor-salience-profiler/) or the notebook, Part 3 |
| KG reconciliation | `kg_reconciliation.csv` | The [Knowledge Graph Reconciler](https://academy.mlforseo.com/tools/knowledge-graph-reconciler/) or the notebook, Part 4 |
| Clusters | `consistency_clusters.csv` | The [Entity Consistency Checker](https://academy.mlforseo.com/tools/entity-consistency-checker/) or the notebook, Part 5 |
| Naming table | `naming_table.csv` | The notebook's draft, Part 5. Then agree every row with whoever owns the copy |
| Gap matrix | `entity_gap_matrix.csv` | The notebook, Part 8 (filtered corpora). The [Gap Matrix](https://academy.mlforseo.com/tools/entity-gap-matrix/) tool's export has one pair of columns per site: paste its first four columns, then each site's pages and salience by hand, or use the notebook |
| Link plan | `link_plan.csv` | `link_map.py` (Practical 5.5) or the notebook, Part 10 |

Then type in the yellow cells:

1. **Scorecard:** site, audit date, the brand name exactly as it appears in the KG tab, the number of brand surface forms (Lesson 3.3) and the number of types the NLP API gave the brand.
2. **Corroboration:** the results of the four checks in Lesson 3.5's practical. These drive the Corroboration score.
3. **Scorecard, column C:** once your first audit is finished, type its five scores here and leave them. Every later re-run shows the change next to them.

## 4. Work the backlog (Lesson 4.5)

On the Backlog tab, for each row:

- **Page it changes:** a URL, or "sitewide". A row without one says *Not ready: name the page*.
- **Impact 1-3:** would closing it change what the site is understood to be about?
- **Effort 1-3:** 1 = a paragraph on a page that already exists, 3 = a campaign.
- **Confidence 1-3:** one point each for two or more competitors, two or more of their pages, and surviving the filters. The suggested value sits in the purple column next to it.

Score = impact ÷ effort × confidence, ranked highest first. The formula ranks; you decide. Then give each row a fix pattern (Lesson 5.1), a phase (Lesson 7.1) and an owner.

## 5. The roadmap and the re-runs (Lesson 7.1)

Fill the three yellow cells on the Roadmap tab: when the roadmap starts, who owns the naming table, and the corroboration task you started. The re-run dates fill themselves. At day 30, run the audit again (the notebook does it in one go), paste the new exports, and type the new scores into the Roadmap's movement table.

## More rows

The Scorecard counts whole columns, so it keeps working with any number of rows. The purple per-row columns are filled for 3,000 rows (6,000 on the KG tab, 1,000 on Link plan and Clusters, 200 on Backlog). For more, select the last formula row and drag it down.
