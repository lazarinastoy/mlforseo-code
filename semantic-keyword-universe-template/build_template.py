"""Builds semantic-keyword-universe-template.xlsx: the blank Semantic Keyword Universe sheet.
Tab names and columns match what the Content Briefs Generator reads (academy.mlforseo.com/tools/content-briefs-generator/).
    python3 build_template.py
"""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

ROWS = 1000  # formula rows pre-filled in Keyword Categorisation and Keyword Suggestions
HEAD = PatternFill("solid", fgColor="251046")
WHITE = Font(bold=True, color="FFFFFF")

TABS = [
    ("Keyword Categorisation", ["Keyword Text", "Search Volume", "Competition", "Competition Index", "Low Top Page Bid", "High Top Page Bid", "Short-Tail vs Long-Tail", "Branded vs Non-branded", "Search Intent", "Desired Content Format", "Desired content Depth", "User Persona (for query)", "Topic", "Entity (Core)", "Entity (Sub)", "Core n-gram", "Core bi-gram"],
     "Your primary keywords with volume, competition and bids, plus intent, format, depth, persona, topic and entity columns. Columns G to K, N and O fill themselves."),
    ("Topics and Descriptions", ["Topic", "Description"], "Your topic clusters, one row each, with a one or two sentence description. The Content Briefs Generator lists topics from this tab."),
    ("Keywords to Topics with sBERT", ["Keywords", "Assigned Topic", "Similarity Score"], "The output of the keyword-to-topic mapping notebook: each keyword, its topic and the similarity score."),
    ("SERP Features Analysis", ["Source", "Seed Keyword", "Suggested keyword", "Topic", "Keyword Difficulty", "Search Volume", "Competition Index (0-100 inclusive)", "CPC", "Search Intent (main)", "Search Intent (secondary)", "SERP features", "Desired Content Formats"], "SERP features and intent per keyword, from your keyword tool or SERP API export."),
    ("Entity Sentiment Data", ["ID", "Entity", "Type", "Salience", "Sentiment Score", "Sentiment Magnitude", "Number of mentions", "Metadata", "Mentions"], "Entity analysis per keyword (Google Natural Language API). Put the keyword in the ID column so the Entity (Core) and Entity (Sub) formulas can find it."),
    ("Semantic Entity Relationships", ["Entity", "Related Entity"], "Pairs of related entities, for example from the Knowledge Graph."),
    ("Keyword Suggestions", ["Suggested keyword", "Seed Keyword", "Topic", "Keyword Difficulty", "Search Volume", "Competition Index (0-100 inclusive)", "CPC", "Search Intent (main)", "Search Intent (secondary)", "SERP features"], "Related keyword suggestions per seed keyword. The Topic column looks the seed up in Keywords to Topics with sBERT."),
    ("GoogleYouTube Autosuggest Terms", ["Seed Keyword", "Keyword", "Common Keyword From Suggestions", "Source"], "Google and YouTube autocomplete suggestions per seed keyword. Rename this tab to Google/YouTube Autosuggest Terms after you import the file (see SETUP.md)."),
    ("Query Paths - PAA", ["seed_keyword", "question", "snippet", "title", "link", "displayed_link"], "People Also Ask questions and their snippets per seed keyword."),
    ("Query Paths - Suggested Topics", ["Keyword/Query", "query", "link"], "Related searches and suggested topics per keyword."),
    ("Bulk Google SERP", ["Keyword", "Language", "Location", "Task ID", "Status"] + [f"{i}. {f}" for i in range(1, 11) for f in ("Type", "Rank in group", "Absolute rank", "Domain", "Title", "Description", "URL", "Breadcrumb")], "The top ten organic results per keyword (DataForSEO SERP API export)."),
]

def F(r):
    """Keyword Categorisation formulas for row r (Google Sheets syntax)."""
    a = f"A{r}"
    return {
        "G": f'=IF({a}="","",IF(LEN(TRIM({a}))-LEN(SUBSTITUTE(TRIM({a})," ",""))+1<=2,"Short-Tail","Long-Tail"))',
        "H": f'=IF({a}="","",IF(AND(Settings!$B$2<>"",REGEXMATCH(LOWER({a}),LOWER(Settings!$B$2))),"Branded","Non-branded"))',
        "I": f'=IF({a}="","",IFNA(IFS(REGEXMATCH(LOWER({a}),"how|what|why|guide|tips"),"Informational",REGEXMATCH(LOWER({a}),"buy|purchase|order|deal|discount|price"),"Transactional",REGEXMATCH(LOWER({a}),"best|compare|review|top|vs"),"Commercial",REGEXMATCH(LOWER({a}),"near me|location|address|hours|directions"),"Localized"),"Unclassified"))',
        "J": f'=IF({a}="","",IFNA(IFS(REGEXMATCH(LOWER({a}),"youtube|video|watch|short|tiktok|reel"),"Video",REGEXMATCH(LOWER({a}),"blog|article|post|write"),"Blog",REGEXMATCH(LOWER({a}),"instagram|pinterest|image|photo"),"Image",REGEXMATCH(LOWER({a}),"podcast|audio|listen"),"Podcast",REGEXMATCH(LOWER({a}),"ebook|pdf|whitepaper|template"),"Downloadable"),"Unclassified"))',
        "K": f'=IF({a}="","",IFNA(IFS(REGEXMATCH(LOWER({a}),"beginner|introduction|basic|simple|first-time|101"),"Beginner",REGEXMATCH(LOWER({a}),"intermediate|detailed|step-by-step"),"Intermediate",REGEXMATCH(LOWER({a}),"advanced|expert|comprehensive"),"Advanced"),"Unclassified"))',
        "N": f"=IF({a}=\"\",\"\",IFERROR(INDEX(FILTER('Entity Sentiment Data'!B:B,'Entity Sentiment Data'!A:A={a},'Entity Sentiment Data'!D:D=MAX(FILTER('Entity Sentiment Data'!D:D,'Entity Sentiment Data'!A:A={a}))),1),\"No Entity (Core)\"))",
        "O": f"=IF({a}=\"\",\"\",IFERROR(INDEX(FILTER('Entity Sentiment Data'!B:B,'Entity Sentiment Data'!A:A={a},'Entity Sentiment Data'!D:D=MAX(FILTER('Entity Sentiment Data'!D:D,'Entity Sentiment Data'!A:A={a},'Entity Sentiment Data'!D:D<>MAX(FILTER('Entity Sentiment Data'!D:D,'Entity Sentiment Data'!A:A={a}))))),1),\"No Entity (Sub)\"))",
    }

wb = Workbook()
toc = wb.active; toc.title = "ToC"
toc.append(["Tab", "What goes in it"])
for name, cols, desc in TABS:
    toc.append([name, desc])
toc.append(["Settings", "Your brand terms, as one pattern separated by | (for example: mlforseo|ml for seo). Used by the Branded vs Non-branded column."])
for c in toc[1]: c.fill, c.font = HEAD, WHITE
toc.column_dimensions["A"].width = 34; toc.column_dimensions["B"].width = 120
for row in toc.iter_rows(min_row=2):
    row[1].alignment = Alignment(wrap_text=True, vertical="top")

for name, cols, desc in TABS:
    ws = wb.create_sheet(name)
    ws.append(cols)
    for c in ws[1]: c.fill, c.font = HEAD, WHITE
    ws.freeze_panes = "A2"
    for i, _ in enumerate(cols):
        ws.column_dimensions[ws.cell(1, i + 1).column_letter].width = 22
    if name == "Keyword Categorisation":
        ws.column_dimensions["A"].width = 36
        for r in range(2, ROWS + 2):
            for col, f in F(r).items():
                ws[f"{col}{r}"] = f
    if name == "Keyword Suggestions":
        for r in range(2, ROWS + 2):
            ws[f"C{r}"] = f"=IF(B{r}=\"\",\"\",IFERROR(VLOOKUP(B{r},'Keywords to Topics with sBERT'!A:B,2,FALSE),\"\"))"

st = wb.create_sheet("Settings")
st.append(["Setting", "Value", "Notes"])
st.append(["Brand terms", "", "Your brand and product names as one pattern, separated by | . Lower case. Leave empty and every keyword counts as non-branded."])
for c in st[1]: c.fill, c.font = HEAD, WHITE
st.column_dimensions["A"].width = 18; st.column_dimensions["B"].width = 50; st.column_dimensions["C"].width = 90

wb.save("semantic-keyword-universe-template.xlsx")
print("saved")
