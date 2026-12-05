# Setting up the Semantic Keyword Universe template

## 1. Import it into Google Sheets

1. Download `semantic-keyword-universe-template.xlsx`.
2. In Google Drive, choose **New > File upload**, then open the file with **Google Sheets** and choose **File > Save as Google Sheets**. (Or in a new sheet: **File > Import > Upload**, and pick **Replace spreadsheet**.)
3. Rename the tab **GoogleYouTube Autosuggest Terms** to **Google/YouTube Autosuggest Terms**. Excel files can't have a slash in a tab name, and the Content Briefs Generator looks for the name with the slash.
4. Open the **Settings** tab and type your brand and product names in cell B2, separated by `|`, in lower case (for example `mlforseo|ml for seo`).

The formulas use Google Sheets functions (`REGEXMATCH`, `FILTER`, `IFS`). They work in Google Sheets. In Excel, those cells show an error.

## 2. Fill the tabs

Work roughly in this order. Each tab only needs the columns you have data for; empty columns are fine.

| Tab | Fill it with | Fills itself |
|---|---|---|
| Keyword Categorisation | Your keywords in column A, with volume, competition and bids (B to F) from Google Ads Keyword Planner or your keyword tool. Add the topic (M) and the core n-gram and bi-gram (P, Q) when you have them. | G to K, N and O |
| Topics and Descriptions | One row per topic cluster with a short description. | |
| Keywords to Topics with sBERT | Each keyword, its assigned topic and the similarity score from your keyword-to-topic mapping. | |
| Entity Sentiment Data | Entity analysis per keyword: put the keyword in the ID column, then entity, type and salience. | |
| Semantic Entity Relationships | Pairs of related entities. | |
| SERP Features Analysis | SERP features and intent per keyword from your keyword or SERP tool. | |
| Keyword Suggestions | Related keyword suggestions with their seed keyword. | Topic (C), from the sBERT tab |
| Google/YouTube Autosuggest Terms | Autocomplete suggestions per seed keyword. | |
| Query Paths - PAA | People Also Ask questions and snippets. | |
| Query Paths - Suggested Topics | Related searches per keyword. | |
| Bulk Google SERP | The top results per keyword from a SERP API export. | |

Paste values only (**Edit > Paste special > Values only**) so the formula columns stay intact. The formulas are filled down to row 1,001; for more keywords, select the last formula row in G to O and drag it down.

## 3. Adjust the rules

The intent, format and depth columns use keyword patterns such as `how|what|why|guide|tips` for informational queries. Click any cell in column I, J or K to see the pattern, edit it in row 2, and drag it down. The patterns are a starting point: check a sample of each label against the live results before you rely on it.

User Persona (column L) has no formula, because personas depend on your audience. Add your own `REGEXMATCH` rule there, following the same pattern as column I.

## 4. Generate briefs

1. Share the sheet as **Anyone with the link can view**.
2. Open the [Content Briefs Generator](https://academy.mlforseo.com/tools/content-briefs-generator/), paste the sheet URL and a Google API key with the Sheets API enabled, and load your topics.
