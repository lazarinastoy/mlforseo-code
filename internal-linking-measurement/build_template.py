"""Build internal-linking-measurement-template.xlsx: a before/after workbook for one internal linking change.

The workbook joins two Screaming Frog crawls (inlinks before and after) and two Search Console Pages
exports (before and after) to a list of test and control pages, then reports, per page group:
  1. did the links ship? (inlinks change, test vs control)
  2. clicks per day, before vs after, test vs control, and a simple difference-in-differences
  3. impressions per day, the same way
  4. impression-weighted average position, the same way

Formulas only use INDEX/MATCH, SUMIFS, COUNTIFS, AVERAGEIFS, IF, IFERROR, TEXT and text functions, so the
file behaves the same in Google Sheets and Excel. This script is the single source of truth for the formulas.

Run:  python build_template.py                       (sample data from sample_data/, 1,000 pages / 5,000 rows)
      python build_template.py --empty                (no sample rows)
      python build_template.py --max-pages 60 --max-rows 120 --out small.xlsx   (small copy, used by check_template.py)
"""
import argparse
import csv
import datetime as dt
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter as L

import brand_style as bs

HERE = Path(__file__).parent
SAMPLE = HERE / "sample_data"
POST_URL = "https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/internal-links-at-scale/"
COURSE_URL = "https://www.mlforseo.com/courses/ai-powered-internal-linking-audit-and-automation/"
REPO_URL = "https://github.com/lazarinastoy/mlforseo-code/tree/main/internal-linking-measurement"

# ---------------------------------------------------------------- layout constants
SET = "Settings"
PAGES = "Pages"
CB, CA = "Crawl before", "Crawl after"
GB, GA = "GSC before", "GSC after"
LOG = "Change log"
RES = "Results"

# Settings cells
S = {
    "name": "B4", "change": "B5", "b_start": "B6", "b_end": "B7", "a_start": "B8", "a_end": "B9",
    "buffer": "B10", "tol": "B11", "min": "B12",
    "b_days": "B15", "a_days": "B16",
}
GROUP_ROWS = list(range(20, 28))        # Settings!B20:B27, up to 8 page groups
MAP_FIRST = 31                          # header map starts here
MAP = [  # (tab, header, key)
    (CB, "Address", "cb_addr"), (CB, "Unique Inlinks", "cb_inl"),
    (CA, "Address", "ca_addr"), (CA, "Unique Inlinks", "ca_inl"),
    (GB, "Top pages", "gb_url"), (GB, "Clicks", "gb_clk"), (GB, "Impressions", "gb_imp"), (GB, "Position", "gb_pos"),
    (GA, "Top pages", "ga_url"), (GA, "Clicks", "ga_clk"), (GA, "Impressions", "ga_imp"), (GA, "Position", "ga_pos"),
]
MAPCELL = {key: f"$C${MAP_FIRST + i}" for i, (_, _, key) in enumerate(MAP)}

# Helper columns in the paste tabs (far right, purple headers)
CRAWL_PASTE_LAST = "BZ"                 # Screaming Frog Internal HTML has ~75 columns
CRAWL_H = ["CB", "CC", "CD", "CE", "CF"]  # raw URL, host stripped, query stripped, key, inlinks
GSC_PASTE_LAST = "Z"
GSC_H = ["AB", "AC", "AD", "AE", "AF", "AG", "AH"]  # raw, host stripped, query stripped, key, clicks, impressions, position

P0 = 5                                  # first data row on Pages


def sref(key):
    """Absolute reference to a Settings cell."""
    c = S[key]
    return f"{SET}!${c[0]}${c[1:]}"


def mref(key):
    return f"{SET}!{MAPCELL[key]}"


def q(tab):
    return f"'{tab}'"


def strip_host(x):
    return f'IF({x}="","",IF(ISNUMBER(FIND("//",{x})),IFERROR(MID({x},FIND("/",{x},FIND("//",{x})+2),2000),"/"),{x}))'


def strip_query(x):
    return f'LEFT({x},MIN(FIND("?",{x}&"?"),FIND("#",{x}&"#"))-1)'


def key_of(x):
    return f'IF({x}="","",LOWER(IF(RIGHT({x},1)="/",{x},{x}&"/")))'


# ---------------------------------------------------------------- sample data
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def to_number(v):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return v


# ---------------------------------------------------------------- sheets
def build_start(ws):
    ws.sheet_view.showGridLines = False
    bs.widths(ws, {"A": 26, "B": 110})
    bs.title(ws, "A1", "Measure an internal linking change: before/after template")
    bs.note(ws, "A2", "Free template by Lazarina Stoy, MLforSEO. Search Console + two crawls → did the links ship, and did test pages move more than control?")
    r = 4
    ws.cell(row=r, column=1, value="What it does").font = bs.font(12, True, bs.DARK)
    r = bs.lines(ws, r + 1, [
        "You add internal links to some pages (the test group) and leave similar pages alone (the control group).",
        "Paste a crawl from before and after the change, and a Search Console Pages export for a window before and after it.",
        "The workbook checks the links actually shipped (inlinks change), then compares clicks, impressions and position per day,",
        "test against control. Seasonality, algorithm updates and site-wide changes hit both groups, so the difference between",
        "the two changes (difference-in-differences) is a fairer read than a plain before/after.",
    ])
    r += 1
    ws.cell(row=r, column=1, value="Steps").font = bs.font(12, True, bs.DARK)
    r = bs.lines(ws, r + 1, [
        "1. BEFORE you ship: list the pages in scope on the Pages tab (URL + page group). Name the groups on Settings.",
        "2. Paste a Search Console Pages export for the before window into GSC before. Pages then suggests a Test/Control split.",
        "3. Copy the Suggested arm column and paste it as VALUES into Arm, so the split never changes. Override any page you need to.",
        "4. Crawl the site (Screaming Frog > Internal > HTML > Export) and paste it into Crawl before.",
        "5. Ship the links to the Test pages only. Write the date on Settings (Change shipped on). Log anything else you change on Change log.",
        "6. Wait for recrawling. Leave a buffer (7 days by default) before the after window starts, then let the after window run",
        "   as long as the before window (28 days is a good default; longer for low-traffic pages).",
        "7. Crawl again into Crawl after, export Search Console for the after window into GSC after, and read Results.",
    ])
    r += 1
    ws.cell(row=r, column=1, value="Exports it expects").font = bs.font(12, True, bs.DARK)
    r = bs.lines(ws, r + 1, [
        "Crawl before / Crawl after: Screaming Frog SEO Spider > Internal > HTML > Export (headers used: Address, Unique Inlinks).",
        "GSC before / GSC after: Search Console > Performance > Pages > Export > CSV, use Pages.csv (headers: Top pages, Clicks, Impressions, Position).",
        "Any crawler or export works if you type its header names on Settings: the 'Column # found' cells must show a number.",
        "URLs are matched on their path: host, query string, #fragment, trailing slash and letter case are ignored, so ?ref= variants are folded in.",
    ])
    r += 1
    ws.cell(row=r, column=1, value="Read it honestly").font = bs.font(12, True, bs.DARK)
    r = bs.lines(ws, r + 1, [
        "This is a simple difference-in-differences on two windows. It is a sanity check, not proof: small groups, uneven traffic,",
        "other releases and content edits all move it. Pick the split before you ship, change nothing else on test pages, log what you do change,",
        "and treat a result from fewer than ~10 pages per arm (Settings) as a direction only.",
        "Control pages that gain links during the test muddy the comparison: the Pages and Results tabs flag them.",
        "Search Console exports are capped at 1,000 rows in the UI; for bigger sites, export through the API or Looker Studio.",
        "For holdout design, daily series and significance, see Module 7 of AI-powered Internal Linking Audit and Automation (Sam Torres).",
    ])
    r += 1
    r = bs.legend(ws, r)
    r += 1
    bs.sample_banner(ws, f"A{r}", "SAMPLE DATA: a fictional site (fieldnotes-example.com) with planted effects. Delete the rows on Pages, the four paste tabs and Change log, then add your own.")
    r += 2
    bs.credits(ws, r, "Read the guide this template pairs with on MLforSEO", POST_URL,
               "AI-powered Internal Linking Audit and Automation (course by Sam Torres, MLforSEO Academy)", COURSE_URL,
               extra=[("Code, sample data and setup notes on GitHub", REPO_URL)])


def build_settings(ws, empty):
    ws.sheet_view.showGridLines = False
    bs.widths(ws, {"A": 34, "B": 30, "C": 18, "D": 70})
    bs.title(ws, "A1", "Settings")
    bs.note(ws, "A2", "Yellow cells are yours to edit. Dates as dates (e.g. 2026-09-01).")
    rows = [
        ("name", "Test name", "Glossary + guide link blocks (sample)", "Free text, shown on Results."),
        ("change", "Change shipped on", dt.date(2026, 9, 1), "The applied_at date: the day the links went live on the test pages."),
        ("b_start", "Before window: start", dt.date(2026, 8, 4), "Match the dates of your GSC before export."),
        ("b_end", "Before window: end", dt.date(2026, 8, 31), "Ends before the change date."),
        ("a_start", "After window: start", dt.date(2026, 9, 8), "Starts after the recrawl buffer."),
        ("a_end", "After window: end", dt.date(2026, 10, 5), "Same length as the before window is best."),
        ("buffer", "Recrawl buffer (days)", 7, "Days to skip after the change so the new links can be crawled."),
        ("tol", "Control inlinks tolerance", 2, "Flag a control page whose unique inlinks moved by more than this."),
        ("min", "Minimum pages per arm", 10, "Below this, Results says to treat the group as a direction only."),
    ]
    for key, label, val, hint in rows:
        cell = S[key]
        r = int(cell[1:])
        ws.cell(row=r, column=1, value=label).font = bs.font(10, True)
        c = ws[cell]
        c.value = None if (empty and key == "name") else val
        if empty and key == "name":
            c.value = "My internal linking test"
        c.fill = bs.F_HI
        c.font = bs.font(10)
        if isinstance(val, dt.date):
            c.number_format = "yyyy-mm-dd"
        ws.cell(row=r, column=4, value=hint).font = bs.font(9, False, bs.GREY, True)

    ws["A14"] = "Calculated"
    ws["A14"].font = bs.font(11, True, bs.ACCENT)
    ws["A15"], ws["A16"] = "Days in before window", "Days in after window"
    ws[S["b_days"]] = f'=IF(OR({S["b_start"]}="",{S["b_end"]}=""),"",{S["b_end"]}-{S["b_start"]}+1)'
    ws[S["a_days"]] = f'=IF(OR({S["a_start"]}="",{S["a_end"]}=""),"",{S["a_end"]}-{S["a_start"]}+1)'
    for c in ("A15", "A16"):
        ws[c].font = bs.font(10, True)

    ws["A18"] = "Page groups"
    ws["A18"].font = bs.font(11, True, bs.DARK)
    ws["A19"] = "Name each group of comparable pages once (same template, similar traffic). Pages uses these names."
    ws["A19"].font = bs.font(9, False, bs.GREY, True)
    groups = [] if empty else ["Glossary", "Guides"]
    for i, r in enumerate(GROUP_ROWS):
        ws.cell(row=r, column=1, value=f"Group {i + 1}").font = bs.font(10)
        c = ws.cell(row=r, column=2, value=groups[i] if i < len(groups) else None)
        c.fill = bs.F_HI
        c.font = bs.font(10)

    ws.cell(row=MAP_FIRST - 2, column=1, value="Column map").font = bs.font(11, True, bs.DARK)
    bs.header_row(ws, MAP_FIRST - 1, ["Tab", "Header in row 1 of that tab", "Column # found"], kind="input", height=22)
    ws.cell(row=MAP_FIRST - 1, column=3).fill = bs.F_ACCENT
    for i, (tab, header, key) in enumerate(MAP):
        r = MAP_FIRST + i
        ws.cell(row=r, column=1, value=tab).font = bs.font(10)
        c = ws.cell(row=r, column=2, value=header)
        c.fill = bs.F_HI
        c.font = bs.font(10)
        ws.cell(row=r, column=3, value=f'=IFERROR(MATCH(B{r},{q(tab)}!$1:$1,0),"NOT FOUND")').font = bs.font(10, True)
    last = MAP_FIRST + len(MAP) - 1
    bs.flag_rule(ws, f"C{MAP_FIRST}:C{last}", f'C{MAP_FIRST}="NOT FOUND"', fill=bs.F_RED, bold=True)
    ws.cell(row=last + 1, column=1, value="If a cell says NOT FOUND, type the exact header your export uses.").font = bs.font(9, False, bs.GREY, True)


def build_paste(ws, kind, rows, max_rows):
    """kind: 'crawl' or 'gsc'. rows: list of lists including header row (or None)."""
    is_crawl = kind == "crawl"
    tab = ws.title
    last_paste = CRAWL_PASTE_LAST if is_crawl else GSC_PASTE_LAST
    H = CRAWL_H if is_crawl else GSC_H
    if rows:
        for r_i, row in enumerate(rows, start=1):
            for c_i, v in enumerate(row, start=1):
                ws.cell(row=r_i, column=c_i, value=to_number(v) if r_i > 1 else v)
    else:
        default = ["Address", "Unique Inlinks"] if is_crawl else ["Top pages", "Clicks", "Impressions", "CTR", "Position"]
        for c_i, v in enumerate(default, start=1):
            ws.cell(row=1, column=c_i, value=v)
    for c in range(1, 8 if not is_crawl else 3):
        ws.cell(row=1, column=c).font = bs.font(10, True)
    if is_crawl:
        addr_key = "cb_addr" if tab == CB else "ca_addr"
        val_keys = [("cb_inl" if tab == CB else "ca_inl", "Unique inlinks (helper)")]
        labels = ["URL (helper)", "No host (helper)", "No query (helper)", "Match key (helper)"]
    else:
        addr_key = "gb_url" if tab == GB else "ga_url"
        pre = "gb" if tab == GB else "ga"
        val_keys = [(f"{pre}_clk", "Clicks (helper)"), (f"{pre}_imp", "Impressions (helper)"), (f"{pre}_pos", "Position (helper)")]
        labels = ["URL (helper)", "No host (helper)", "No query (helper)", "Match key (helper)"]
    labels = labels + [v[1] for v in val_keys]
    for col, lab in zip(H, labels):
        c = ws[f"{col}1"]
        c.value = lab
        c.fill = bs.F_ACCENT
        c.font = bs.font(9, True, "FFFFFF")
        ws.column_dimensions[col].width = 16
    rng = f"$A{{r}}:${last_paste}{{r}}"
    for r in range(2, max_rows + 2):
        row = rng.format(r=r)
        raw, host, qry, key = (f"{H[0]}{r}", f"{H[1]}{r}", f"{H[2]}{r}", f"{H[3]}{r}")
        ws[raw] = f'=IFERROR(TRIM(INDEX({row},1,{mref(addr_key)}))&"","")'
        ws[host] = "=" + strip_host(raw)
        ws[qry] = "=" + strip_query(host)
        ws[key] = "=" + key_of(qry)
        for j, (vk, _) in enumerate(val_keys):
            col = H[4 + j]
            if vk.endswith("_pos"):
                ws[f"{col}{r}"] = f'=IF({key}="","",IFERROR(--INDEX({row},1,{mref(vk)}),""))'
            else:
                ws[f"{col}{r}"] = f'=IF({key}="","",IFERROR(--INDEX({row},1,{mref(vk)}),0))'
    ws.freeze_panes = "A2"
    ws.column_dimensions["A"].width = 60


def build_pages(ws, rows, max_pages, max_rows):
    ws.sheet_view.showGridLines = False
    bs.title(ws, "A1", "Pages in the test")
    bs.note(ws, "A2", "One row per page you're measuring. Dark headers are yours; purple headers are formulas. Before you ship, paste Suggested arm into Arm as values.")
    headers_in = ["URL", "Page group", "Arm (Test / Control / Exclude)", "Notes"]
    headers_calc = ["Match key", "Suggested arm", "Arm used", "Inlinks before", "Inlinks after", "Inlinks change",
                    "Clicks before", "Clicks after", "Impressions before", "Impressions after", "Position before", "Position after",
                    "Clicks / day before", "Clicks / day after", "Click change", "Flags"]
    bs.header_row(ws, 4, headers_in, 1, "input")
    bs.header_row(ws, 4, headers_calc, 5, "calc")
    helpers = ["URL (helper)", "No host (helper)", "No query (helper)", "Group used (helper)",
               "Pos × impr before (helper)", "Pos × impr after (helper)", "Rank in group (helper)", "Has flag (helper)"]
    bs.header_row(ws, 4, helpers, 22, "calc")      # V..AB
    bs.group_label(ws, 3, 1, 4, "Your inputs", "input")
    bs.group_label(ws, 3, 5, 20, "Calculated", "calc")
    bs.widths(ws, {"A": 58, "B": 14, "C": 16, "D": 30, "E": 34, "F": 12, "G": 11, "H": 10, "I": 10, "J": 10,
                   "K": 10, "L": 10, "M": 12, "N": 12, "O": 10, "P": 10, "Q": 11, "R": 11, "S": 10, "T": 60})
    for c in ("V", "W", "X", "Y", "Z", "AA", "AB", "AC"):
        ws.column_dimensions[c].width = 14
        ws.column_dimensions[c].hidden = True

    end = P0 + max_pages - 1
    cb_key, cb_val = f"{q(CB)}!${CRAWL_H[3]}$2:${CRAWL_H[3]}${max_rows + 1}", f"{q(CB)}!${CRAWL_H[4]}$2:${CRAWL_H[4]}${max_rows + 1}"
    ca_key, ca_val = f"{q(CA)}!${CRAWL_H[3]}$2:${CRAWL_H[3]}${max_rows + 1}", f"{q(CA)}!${CRAWL_H[4]}$2:${CRAWL_H[4]}${max_rows + 1}"
    gb = {n: f"{q(GB)}!${c}$2:${c}${max_rows + 1}" for n, c in zip(("key", "clk", "imp", "pos"), GSC_H[3:])}
    ga = {n: f"{q(GA)}!${c}$2:${c}${max_rows + 1}" for n, c in zip(("key", "clk", "imp", "pos"), GSC_H[3:])}
    grp_list = f"{SET}!$B${GROUP_ROWS[0]}:$B${GROUP_ROWS[-1]}"

    for i in range(max_pages):
        r = P0 + i
        if rows and i < len(rows):
            for c_i, v in enumerate(rows[i], start=1):
                ws.cell(row=r, column=c_i, value=v if v != "" else None)
        f = {}
        f["V"] = f'=TRIM(A{r})&""'
        f["W"] = "=" + strip_host(f"V{r}")
        f["X"] = "=" + strip_query(f"W{r}")
        f["E"] = "=" + key_of(f"X{r}")
        f["Y"] = f'=IF(A{r}="","",IF(B{r}="","Ungrouped",B{r}))'
        f["AB"] = (f'=IF(A{r}="","",COUNTIFS($Y${P0}:$Y${end},Y{r},$K${P0}:$K${end},">"&K{r})'
                   f'+COUNTIFS($Y${P0}:Y{r},Y{r},$K${P0}:K{r},K{r}))')
        f["F"] = f'=IF(A{r}="","",IF(MOD(AB{r},2)=1,"Test","Control"))'
        f["G"] = f'=IF(A{r}="","",IF(C{r}<>"",C{r},F{r}))'
        f["H"] = f'=IF(A{r}="","",IFERROR(INDEX({cb_val},MATCH(E{r},{cb_key},0)),""))'
        f["I"] = f'=IF(A{r}="","",IFERROR(INDEX({ca_val},MATCH(E{r},{ca_key},0)),""))'
        f["J"] = f'=IF(OR(H{r}="",I{r}=""),"",I{r}-H{r})'
        f["K"] = f'=IF(A{r}="","",SUMIFS({gb["clk"]},{gb["key"]},E{r}))'
        f["L"] = f'=IF(A{r}="","",SUMIFS({ga["clk"]},{ga["key"]},E{r}))'
        f["M"] = f'=IF(A{r}="","",SUMIFS({gb["imp"]},{gb["key"]},E{r}))'
        f["N"] = f'=IF(A{r}="","",SUMIFS({ga["imp"]},{ga["key"]},E{r}))'
        f["O"] = f'=IF(A{r}="","",IFERROR(INDEX({gb["pos"]},MATCH(E{r},{gb["key"]},0)),""))'
        f["P"] = f'=IF(A{r}="","",IFERROR(INDEX({ga["pos"]},MATCH(E{r},{ga["key"]},0)),""))'
        f["Z"] = f'=IF(OR(O{r}="",M{r}=""),0,O{r}*M{r})'
        f["AA"] = f'=IF(OR(P{r}="",N{r}=""),0,P{r}*N{r})'
        f["AC"] = f'=IF(LEN(T{r})>0,1,0)'
        f["Q"] = f'=IF(A{r}="","",IFERROR(K{r}/{sref("b_days")},""))'
        f["R"] = f'=IF(A{r}="","",IFERROR(L{r}/{sref("a_days")},""))'
        f["S"] = f'=IF(OR(A{r}="",Q{r}="",R{r}=""),"",IF(Q{r}=0,"",R{r}/Q{r}-1))'
        f["T"] = (f'=IF(A{r}="","",TRIM('
                  f'IF(H{r}="","Not in crawl before. ","")'
                  f'&IF(I{r}="","Not in crawl after. ","")'
                  f'&IF(ISNA(MATCH(E{r},{gb["key"]},0)),"No Search Console row before (counted as 0). ","")'
                  f'&IF(ISNA(MATCH(E{r},{ga["key"]},0)),"No Search Console row after (counted as 0). ","")'
                  f'&IF(AND(G{r}="Control",J{r}<>""),IF(ABS(N(J{r}))>{sref("tol")},"Control page inlinks moved by "&J{r}&". ",""),"")'
                  f'&IF(AND(G{r}="Test",J{r}<>""),IF(N(J{r})<=0,"Test page gained no links. ",""),"")'
                  f'&IF(AND(B{r}<>"",ISNA(MATCH(B{r},{grp_list},0))),"Group not listed on Settings. ","")))')
        for col, formula in f.items():
            ws[f"{col}{r}"] = formula
        for col in ("Q", "R"):
            ws[f"{col}{r}"].number_format = "0.0"
        ws[f"S{r}"].number_format = "0.0%"
    bs.list_validation(ws, f"C{P0}:C{end}", '"Test,Control,Exclude"', "Leave empty to use the suggested arm.")
    bs.list_validation(ws, f"B{P0}:B{end}", grp_list, "Pick a group named on Settings.", strict=False)
    bs.band(ws, f"A{P0}:T{end}", "A", P0)
    bs.flag_rule(ws, f"T{P0}:T{end}", f'LEN(T{P0})>0')
    bs.flag_rule(ws, f"G{P0}:G{end}", f'G{P0}="Exclude"', fill=bs.PatternFill("solid", fgColor="E6E3EC"))
    ws.freeze_panes = f"B{P0}"
    ws.auto_filter.ref = f"A4:T{end}"


def build_log(ws, empty):
    ws.sheet_view.showGridLines = False
    bs.title(ws, "A1", "Change log")
    bs.note(ws, "A2", "Everything else that changed during the test: content edits, redesigns, migrations, campaigns. Results counts the Yes/Maybe rows in the after window.")
    bs.header_row(ws, 4, ["Date", "What changed", "Pages or section", "Could it affect the test?"], 1, "input")
    bs.widths(ws, {"A": 14, "B": 60, "C": 30, "D": 22})
    if not empty:
        sample = [(dt.date(2026, 9, 1), "Link blocks switched on for the test pages (the change itself)", "Test pages", "No"),
                  (dt.date(2026, 9, 15), "Rewrote the intro paragraph on 3 glossary terms", "Glossary (2 test, 1 control)", "Maybe"),
                  (dt.date(2026, 9, 20), "Pagination guide redirected to the crawl budget guide", "Guides", "Yes")]
        for i, (d, w, p, a) in enumerate(sample):
            r = 5 + i
            ws.cell(row=r, column=1, value=d).number_format = "yyyy-mm-dd"
            ws.cell(row=r, column=2, value=w)
            ws.cell(row=r, column=3, value=p)
            ws.cell(row=r, column=4, value=a)
    bs.list_validation(ws, "D5:D504", '"Yes,Maybe,No"')
    for r in range(5, 505):
        ws.cell(row=r, column=1).number_format = "yyyy-mm-dd"
    ws.freeze_panes = "A5"


def build_results(ws, max_pages):
    ws.sheet_view.showGridLines = False
    bs.widths(ws, {"A": 30, "B": 14, "C": 14, "D": 14, "E": 14, "F": 14, "G": 14, "H": 16, "I": 16, "J": 18, "K": 70})
    bs.title(ws, "A1", "Results")
    ws["A2"] = f'="Test: "&{sref("name")}'
    ws["A2"].font = bs.font(11, True, bs.ACCENT)

    end = P0 + max_pages - 1
    pr = lambda col: f"{PAGES}!${col}${P0}:${col}${end}"   # noqa: E731
    GRP, ARM = pr("Y"), pr("G")
    ch, bst, ben, ast, aen = (sref(k) for k in ("change", "b_start", "b_end", "a_start", "a_end"))
    bd, ad, buf, tol, mn = sref("b_days"), sref("a_days"), sref("buffer"), sref("tol"), sref("min")

    checks = [
        ("Change shipped on", f'=IF({ch}="","Set the date on Settings",TEXT({ch},"d mmm yyyy"))'),
        ("Before window", f'=IF({bd}="","Set the dates on Settings",TEXT({bst},"d mmm yyyy")&" to "&TEXT({ben},"d mmm yyyy")&" ("&{bd}&" days)")'),
        ("After window", f'=IF({ad}="","Set the dates on Settings",TEXT({ast},"d mmm yyyy")&" to "&TEXT({aen},"d mmm yyyy")&" ("&{ad}&" days)")'),
        ("Check: windows vs change", f'=IF(OR({ch}="",{bd}="",{ad}=""),"",IF({ben}>={ch},"Check: the before window runs into the change date",'
                                     f'IF({ast}-{ch}<{buf},"Check: the after window starts "&({ast}-{ch})&" days after the change (buffer is "&{buf}&")","OK: after window starts "&({ast}-{ch})&" days after the change")))'),
        ("Check: window lengths", f'=IF(OR({bd}="",{ad}=""),"",IF({bd}={ad},"OK: both windows are "&{bd}&" days","Windows differ ("&{bd}&" vs "&{ad}&" days): per-day figures adjust for length, not for the mix of weekdays"))'),
        ("Check: other changes", f'=IF({ad}="","",COUNTIFS(\'{LOG}\'!$A$5:$A$504,">="&{ast},\'{LOG}\'!$A$5:$A$504,"<="&{aen},\'{LOG}\'!$D$5:$D$504,"Yes")'
                                 f'+COUNTIFS(\'{LOG}\'!$A$5:$A$504,">="&{ast},\'{LOG}\'!$A$5:$A$504,"<="&{aen},\'{LOG}\'!$D$5:$D$504,"Maybe")&" Yes/Maybe change(s) logged in the after window")'),
        ("Pages", f'=COUNTIFS({ARM},"Test")&" test, "&COUNTIFS({ARM},"Control")&" control, "&COUNTIFS({ARM},"Exclude")&" excluded"'),
        ("Pages with flags", f'=SUM({pr("AC")})&" (see the Flags column on Pages)"'),
    ]
    for i, (label, formula) in enumerate(checks):
        r = 4 + i
        ws.cell(row=r, column=1, value=label).font = bs.font(10, True)
        ws.cell(row=r, column=2, value=formula).font = bs.font(10)
    bs.flag_rule(ws, "B4:B11", 'LEFT(B4,6)="Check:"', fill=bs.F_HI, bold=True)

    def group_cell(i):
        return f'={SET}!$B${GROUP_ROWS[i]}&""' if i < len(GROUP_ROWS) else None

    def crit(arm, a):
        """SUMIFS/COUNTIFS criteria pairs for a group row (a = cell with the group name, or None = all pages)."""
        return (f'{GRP},{a},{ARM},"{arm}"' if a else f'{ARM},"{arm}"')

    def section(top, title, headers, row_builder):
        ws.cell(row=top, column=1, value=title).font = bs.font(12, True, bs.DARK)
        bs.header_row(ws, top + 1, headers, 1, "calc", height=44)
        for i in range(len(GROUP_ROWS) + 1):
            r = top + 2 + i
            is_all = i == len(GROUP_ROWS)
            if is_all:
                ws.cell(row=r, column=1, value="All pages").font = bs.font(10, True)
            else:
                ws.cell(row=r, column=1, value=group_cell(i)).font = bs.font(10)
            a = None if is_all else f"$A{r}"
            for c_i, formula in enumerate(row_builder(r, a), start=2):
                cell = ws.cell(row=r, column=c_i, value=formula)
                cell.font = bs.font(10, is_all)
        bs.band(ws, f"A{top + 2}:K{top + 2 + len(GROUP_ROWS)}", "A", top + 2)
        return top + 2 + len(GROUP_ROWS)

    def guard(a, expr):
        return f'=IF({a}="","",{expr})' if a else f"={expr}"

    # 1. Did the links ship?
    def links_row(r, a):
        inl_b, inl_c = pr("H"), pr("J")
        return [
            guard(a, f'COUNTIFS({crit("Test", a)})'),
            guard(a, f'COUNTIFS({crit("Control", a)})'),
            guard(a, f'IFERROR(AVERAGEIFS({inl_b},{crit("Test", a)}),"")'),
            guard(a, f'IFERROR(AVERAGEIFS({inl_c},{crit("Test", a)}),"")'),
            guard(a, f'IFERROR(AVERAGEIFS({inl_c},{crit("Control", a)}),"")'),
            guard(a, f'COUNTIFS({crit("Control", a)},{pr("T")},"*Control page inlinks moved*")'),
            guard(a, f'IF(B{r}=0,"",IF(E{r}="","No crawl data for test pages",IF(E{r}<1,"Check: test pages gained under 1 link on average. Did the links ship?",'
                     f'IF(G{r}>0,"Links shipped, but "&G{r}&" control page(s) moved too: see Pages","Links shipped: test pages gained "&TEXT(E{r},"0.0")&" unique inlinks on average"))))'),
        ]
    top = 14
    end1 = section(top, "1. Did the links ship? (unique inlinks from the two crawls)",
                   ["Page group", "Test pages", "Control pages", "Test inlinks before (avg)", "Test inlinks change (avg)",
                    "Control inlinks change (avg)", "Control pages that moved", "Read-out"], links_row)
    for r in range(top + 2, end1 + 1):
        for c in ("D", "E", "F"):
            ws[f"{c}{r}"].number_format = "0.0"
    # read-out sits in column H here; widen
    ws.column_dimensions["H"].width = 16

    # 2/3. Clicks and impressions per day
    def perday_row(before_col, after_col):
        def builder(r, a):
            tb = f'IFERROR(SUMIFS({pr(before_col)},{crit("Test", a)})/{bd},"")'
            ta = f'IFERROR(SUMIFS({pr(after_col)},{crit("Test", a)})/{ad},"")'
            cbf = f'IFERROR(SUMIFS({pr(before_col)},{crit("Control", a)})/{bd},"")'
            caf = f'IFERROR(SUMIFS({pr(after_col)},{crit("Control", a)})/{ad},"")'
            return [
                guard(a, tb), guard(a, ta), guard(a, f'IF(OR(B{r}="",B{r}=0,C{r}=""),"",C{r}/B{r}-1)'),
                guard(a, cbf), guard(a, caf), guard(a, f'IF(OR(E{r}="",E{r}=0,F{r}=""),"",F{r}/E{r}-1)'),
                guard(a, f'IF(OR(D{r}="",G{r}=""),"",D{r}-G{r})'),
                guard(a, f'IF(OR(D{r}="",G{r}=""),"",C{r}-B{r}*(1+G{r}))'),
                guard(a, f'IF(I{r}="","",I{r}*{ad})'),
                guard(a, f'IF(OR(COUNTIFS({crit("Test", a)})=0,COUNTIFS({crit("Control", a)})=0),"",'
                         f'IF(H{r}="","Not enough data yet",'
                         f'IF(OR(COUNTIFS({crit("Test", a)})<{mn},COUNTIFS({crit("Control", a)})<{mn}),"Fewer than "&{mn}&" pages in an arm: a direction only. ","")'
                         f'&"Test pages "&IF(H{r}>=0,"grew "&TEXT(H{r}*100,"0.0")&" points more","fell "&TEXT(-H{r}*100,"0.0")&" points further")&" than control"))'),
            ]
        return builder

    hdr = lambda what: ["Page group", f"Test {what}/day before", f"Test {what}/day after", "Test change",   # noqa: E731
                        f"Control {what}/day before", f"Control {what}/day after", "Control change",
                        "Difference in differences (points)", f"Extra {what}/day vs control (est.)",
                        f"Extra {what} over the after window (est.)", "Read-out"]
    top2 = end1 + 3
    end2 = section(top2, "2. Clicks per day: test vs control", hdr("clicks"), perday_row("K", "L"))
    top3 = end2 + 3
    end3 = section(top3, "3. Impressions per day: test vs control", hdr("impressions"), perday_row("M", "N"))
    for rng in ((top2 + 2, end2), (top3 + 2, end3)):
        for r in range(rng[0], rng[1] + 1):
            for c in ("B", "C", "E", "F", "I"):
                ws[f"{c}{r}"].number_format = "0.0"
            for c in ("D", "G", "H"):
                ws[f"{c}{r}"].number_format = "+0.0%;-0.0%;0.0%"
            ws[f"J{r}"].number_format = "+0;-0;0"
        bs.flag_rule(ws, f"H{rng[0]}:H{rng[1]}", f'AND(ISNUMBER(H{rng[0]}),H{rng[0]}>0)', fill=bs.F_GREEN)
        bs.flag_rule(ws, f"H{rng[0]}:H{rng[1]}", f'AND(ISNUMBER(H{rng[0]}),H{rng[0]}<0)', fill=bs.F_RED)

    # 4. Average position (impression-weighted)
    def pos_row(r, a):
        def wpos(arm, num, den):
            return f'IFERROR(SUMIFS({pr(num)},{crit(arm, a)})/SUMIFS({pr(den)},{crit(arm, a)}),"")'
        return [
            guard(a, wpos("Test", "Z", "M")), guard(a, wpos("Test", "AA", "N")), guard(a, f'IF(OR(B{r}="",C{r}=""),"",C{r}-B{r})'),
            guard(a, wpos("Control", "Z", "M")), guard(a, wpos("Control", "AA", "N")), guard(a, f'IF(OR(E{r}="",F{r}=""),"",F{r}-E{r})'),
            guard(a, f'IF(OR(D{r}="",G{r}=""),"",D{r}-G{r})'),
            guard(a, f'IF(H{r}="","",IF(H{r}<0,"Test pages moved "&TEXT(-H{r},"0.0")&" positions higher than control","Test pages moved "&TEXT(H{r},"0.0")&" positions lower than control"))'),
        ]
    top4 = end3 + 3
    end4 = section(top4, "4. Average position, weighted by impressions (lower is better)",
                   ["Page group", "Test before", "Test after", "Test change", "Control before", "Control after", "Control change",
                    "Difference in differences (positions)", "Read-out"], pos_row)
    for r in range(top4 + 2, end4 + 1):
        for c in ("B", "C", "D", "E", "F", "G", "H"):
            ws[f"{c}{r}"].number_format = "0.0"
    r = end4 + 2
    bs.lines(ws, r, [
        "How to read it: 'Test change' and 'Control change' compare per-day averages, so windows of different lengths still compare.",
        "Difference in differences = test change minus control change. Positive for clicks and impressions means test pages did better than control.",
        "'Extra clicks/day vs control' = test after minus what test would have done if it had moved like control. It's an estimate, not a measurement.",
        "Position: a negative difference means test pages moved up more than control. Average position also drops when pages start showing for new, longer queries.",
        "Not proof. Read it with the Change log, the flags on Pages, and the number of pages per arm. Module 7 of the course covers holdouts and significance.",
    ], size=9)
    ws.freeze_panes = "A4"
    return {"links": top, "clicks": top2, "impr": top3, "pos": top4}


def build(out, empty=False, max_pages=1000, max_rows=5000):
    wb = Workbook()
    ws_start = wb.active
    ws_start.title = "Start here"
    names = [SET, PAGES, RES, CB, CA, GB, GA, LOG]
    sheets = {n: wb.create_sheet(n) for n in names}
    wb._sheets = [ws_start, sheets[SET], sheets[PAGES], sheets[RES], sheets[CB], sheets[CA], sheets[GB], sheets[GA], sheets[LOG]]

    build_start(ws_start)
    build_settings(sheets[SET], empty)
    pages_rows = None if empty else [row for row in read_csv(SAMPLE / "pages.csv")[1:]]
    build_pages(sheets[PAGES], pages_rows, max_pages, max_rows)
    for tab, fname, kind in ((CB, "crawl_before_internal_html.csv", "crawl"), (CA, "crawl_after_internal_html.csv", "crawl"),
                             (GB, "gsc_pages_before.csv", "gsc"), (GA, "gsc_pages_after.csv", "gsc")):
        rows = None if empty else read_csv(SAMPLE / fname)
        if rows and len(rows) - 1 > max_rows:
            raise SystemExit(f"{fname} has more rows than --max-rows")
        build_paste(sheets[tab], kind, rows, max_rows)
    build_log(sheets[LOG], empty)
    layout = build_results(sheets[RES], max_pages)
    for ws in wb.worksheets:
        ws.sheet_properties.tabColor = {"Start here": bs.ACCENT, RES: bs.HIGHLIGHT}.get(ws.title, bs.DARK)
    wb.active = 0
    wb.save(out)
    return layout


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "internal-linking-measurement-template.xlsx"))
    ap.add_argument("--empty", action="store_true")
    ap.add_argument("--max-pages", type=int, default=1000)
    ap.add_argument("--max-rows", type=int, default=5000)
    a = ap.parse_args()
    build(a.out, a.empty, a.max_pages, a.max_rows)
    print("Wrote", a.out)
