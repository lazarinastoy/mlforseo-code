# Setup: publish the measurement template as a Google Sheet

These steps are for Lazarina (or whoever owns the MLforSEO Drive). No Google account was touched while building the template.

## 1. Import to Google Drive

1. Download `internal-linking-measurement-template.xlsx` from this folder (about 1.7 MB: it holds formulas for 1,000 pages and 5,000 rows per paste tab).
2. In Google Drive: **New > File upload**, pick the file.
3. Right-click it > **Open with > Google Sheets**, then **File > Save as Google Sheets**. The first recalculation can take 10 to 20 seconds.
4. Rename it to **Internal Linking Measurement Template (MLforSEO)**.

## 2. Check that everything recalculated

**Settings** tab: every "Column # found" cell shows a number (Crawl before and after: Address 1, Unique Inlinks 47; GSC before and after: Top pages 1, Clicks 2, Impressions 3, Position 5). None should say NOT FOUND. Days in before window and Days in after window both show 28.

**Results** with the sample data should show:

| Check | Expected |
|---|---|
| Check: windows vs change | OK: after window starts 7 days after the change |
| Check: window lengths | OK: both windows are 28 days |
| Check: other changes | 2 Yes/Maybe change(s) logged in the after window |
| Pages | 22 test, 23 control, 1 excluded |
| Pages with flags | 2 |

| Group | Test / control pages | Test inlinks change (avg) | Clicks: difference in differences | Impressions: difference in differences | Position: difference in differences |
|---|---|---|---|---|---|
| Glossary | 12 / 12 | 11.0 | +18.2% | +39.2% | −1.7 |
| Guides | 10 / 11 | 7.2 | +9.5% | +13.5% | −1.6 |
| All pages | 22 / 23 | 9.3 | +12.3% | +21.7% | −1.9 |

Section 1's read-out for Guides and All pages says "Links shipped, but 1 control page(s) moved too: see Pages".

Spot-check the **Pages** tab:

* `/guides/pagination-seo/` → Arm used "Exclude", flag "Not in crawl after. No Search Console row after (counted as 0)."
* One control guide → flag "Control page inlinks moved by 4."
* `https://www.fieldnotes-example.com/glossary/k-means` (typed without the trailing slash) still finds its crawl and Search Console rows.
* `/glossary/embeddings/` → Clicks after includes the 4 clicks from the `?ref=newsletter` row on GSC after.

If any cell shows `#NAME?`, `#REF!`, `#VALUE!`, `#N/A` or `#ERROR!`, note the cell and tell the lead session. Dates and percentages follow your Sheets locale; the read-out text uses `TEXT()`, which also follows it.

## 3. Share it as a copy link

1. **Share > General access > Anyone with the link > Viewer**.
2. Copy the link and replace `/edit?usp=sharing` with **`/copy`**: `https://docs.google.com/spreadsheets/d/<ID>/copy`.
3. Put the `/copy` link in the resource page's `resource_file` field (it points at this GitHub folder until then) and in this folder's README.md.

## 4. Optional

* Protect the purple (formula) columns on Pages and the helper columns on the paste tabs with **Data > Protect sheets and ranges > Show a warning**.
* Keep the sample data in the shared master: Start here tells people how to clear it.
