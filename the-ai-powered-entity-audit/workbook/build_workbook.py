#!/usr/bin/env python3
"""Build the Entity Audit Workbook (The AI-powered Entity Audit, MLforSEO Academy, Lazarina Stoy).

    pip install openpyxl
    python build_workbook.py                                   # blank workbook
    python build_workbook.py --data ../audit-output --out entity-audit-workbook.xlsx
                                                               # filled from the master notebook's output folder

One tab per job in the audit. You paste the CSVs the course tools and the master notebook export (the column
names are the same everywhere), and the formula columns, the 5C Scorecard, the cost calculator and the 30/60/90
roadmap fill themselves. The 5C rubric is the Entity Audit Scorecard tool's, cell for cell.

Plain formulas only (COUNTIF(S), SUMPRODUCT, INDEX/MATCH, IF, ROUND, TEXT): no XLOOKUP, FILTER, LET or LAMBDA,
so it behaves the same in Google Sheets and Excel.
"""
import argparse
import csv
import datetime
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, PatternFill
from openpyxl.utils import get_column_letter as L

from brand_style import (ACCENT, DARK, F_GREEN, F_HI, F_LAV, F_RED, band, esc, font, header_row, legend,
                         list_validation, note, number_validation, title, widths)

csv.field_size_limit(sys.maxsize)
HERE = Path(__file__).resolve().parent
COURSE = "https://www.mlforseo.com/courses/the-ai-powered-entity-audit/"
REPO = "https://github.com/lazarinastoy/mlforseo-code/tree/main/the-ai-powered-entity-audit"
COLAB = ("https://colab.research.google.com/github/lazarinastoy/mlforseo-code/blob/main/"
         "the-ai-powered-entity-audit/entity_audit_master.ipynb")
SCORECARD_TOOL = "https://academy.mlforseo.com/tools/entity-audit-scorecard/"

# Rows pre-filled with formulas, per tab. The Scorecard counts whole columns, so it keeps working past these;
# only the per-row formula columns need dragging down for more rows.
CAP = {"Corpus": 3000, "Page profiles": 3000, "KG reconciliation": 6000, "Clusters": 1000, "Naming table": 300,
       "Gap matrix": 3000, "Backlog": 200, "Link plan": 1000}

DIMS = ["Clarity", "Coverage", "Consistency", "Connection", "Corroboration"]
PATTERNS = ["Disambiguation", "Canonical naming", "Attribute completion", "Entity-first, extractable structure",
            "Internal entity linking", "Off-site corroboration"]
PHASES = ["0-30 days", "31-60 days", "61-90 days"]
STATUSES = ["To do", "In progress", "Done", "Declined"]
KINDS = ["Adding an entity", "Earning recognition", "Site-wide fix"]
YESNO = ["yes", "no"]

F_SCORE0 = PatternFill("solid", fgColor="FBE3E4")
F_SCORE2 = PatternFill("solid", fgColor="FFF4C2")
F_CALCBG = PatternFill("solid", fgColor="FAF8FE")


# ---------------------------------------------------------------- helpers
def q(name):
    """Sheet reference prefix: 'Page profiles'!"""
    return f"'{name}'!"


def paste_tab(wb, name, inputs, calcs, widths_in, widths_calc, cap, tip):
    """A tab you paste a CSV into at A1: dark headers = the export's columns, purple headers = formulas."""
    ws = wb.create_sheet(name)
    header_row(ws, 1, inputs, 1, "input")
    header_row(ws, 1, [c[0] for c in calcs], len(inputs) + 1, "calc")
    for i, w in enumerate(widths_in + widths_calc):
        ws.column_dimensions[L(i + 1)].width = w
    for r in range(2, cap + 2):
        for j, (_, f) in enumerate(calcs):
            c = ws.cell(row=r, column=len(inputs) + 1 + j, value=f(r))
            c.font = font(9, False, "3B2A60")
    ws.freeze_panes = "B2"
    ws.cell(row=1, column=1).comment = None
    last = L(len(inputs) + len(calcs))
    band(ws, f"A2:{last}{cap + 1}", "A", 2)
    ws.sheet_properties.tabColor = "251046" if not calcs else "8448EF"
    TIPS[name] = tip
    return ws


TIPS = {}


def write_rows(ws, rows, cols, start_row=2):
    """Write CSV rows into the paste zone (values only, numbers as numbers)."""
    for i, r in enumerate(rows):
        for j, k in enumerate(cols):
            v = r.get(k, "")
            ws.cell(row=start_row + i, column=j + 1, value=num(v))


def num(v):
    if v is None:
        return ""
    if isinstance(v, (int, float)):
        return v
    s = str(v)
    if s in ("True", "False"):
        return "yes" if s == "True" else "no"
    try:
        if s.strip() != "" and s.strip().lstrip("-").replace(".", "", 1).isdigit():
            return int(s) if s.strip().lstrip("-").isdigit() else float(s)
    except ValueError:
        pass
    return s


def as_date(v):
    try:
        return datetime.date.fromisoformat(v) if v else ""
    except (TypeError, ValueError):
        return v


def read_csv(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- build
def build(data_dir=None):
    D = Path(data_dir) if data_dir else None
    S = json.loads((D / "audit_summary.json").read_text()) if D and (D / "audit_summary.json").exists() else {}

    wb = Workbook()
    start = wb.active
    start.title = "Start here"

    # ---- Lists (hidden): dropdown sources
    li = wb.create_sheet("Lists")
    for col, (head, vals) in enumerate([("5C dimension", DIMS), ("Fix pattern", PATTERNS), ("Phase", PHASES),
                                         ("Status", STATUSES), ("Kind of work", KINDS), ("yes/no", YESNO),
                                         ("Score 1-3", [1, 2, 3])], start=1):
        li.cell(row=1, column=col, value=head).font = font(10, True)
        for i, v in enumerate(vals, start=2):
            li.cell(row=i, column=col, value=v)
    li.sheet_state = "hidden"
    LIST = {"dim": "=Lists!$A$2:$A$6", "pattern": "=Lists!$B$2:$B$7", "phase": "=Lists!$C$2:$C$4",
            "status": "=Lists!$D$2:$D$5", "kind": "=Lists!$E$2:$E$4", "yn": "=Lists!$F$2:$F$3"}

    # ================================================================ Corpus (Lesson 2.1)
    CN = CAP["Corpus"]
    corpus = paste_tab(
        wb, "Corpus",
        ["url", "status_code", "title", "meta_description", "h1", "word_count", "content_chars", "template",
         "include", "exclusion_reason"],
        [("thin page?", lambda r: f'=IF(A{r}="","",IF(AND(B{r}&""="200",N(G{r})<400),"thin",""))'),
         ("duplicate group", lambda r: f'=IF(A{r}="","",IFERROR(INDEX(Duplicates!$A:$A,MATCH("*"&{esc(f"A{r}")}&"*",Duplicates!$C:$C,0)),""))'),
         ("dominant entity", lambda r: f"=IF(A{r}=\"\",\"\",IFERROR(INDEX({q('Page profiles')}$C:$C,MATCH(A{r},{q('Page profiles')}$A:$A,0)),\"\"))"),
         ("NLP units", lambda r: f'=IF(OR(A{r}="",I{r}<>"y",N(G{r})=0),0,ROUNDUP(MIN(G{r},60000)/1000,0))')],
        [48, 8, 34, 34, 28, 9, 10, 16, 8, 26], [8, 10, 24, 8], CN,
        "Lesson 2.1. One row per crawled URL. The notebook writes it; or paste your Screaming Frog export's columns "
        "into A-G and fill template, include (y/n) and the exclusion reason yourself.")
    list_validation(corpus, f"I2:I{CN + 1}", '"y,n"', "y = in the audit, n = excluded (say why in the next column)")

    # ================================================================ Duplicates (Lesson 2.1)
    dup = paste_tab(wb, "Duplicates", ["content_group", "url_count", "urls"], [], [14, 10, 140], [], 500,
                    "Paste duplicate_content.csv: groups of URLs whose extracted content is identical.")

    # ================================================================ Page profiles (Lessons 2.3, 5.2)
    PN = CAP["Page profiles"]
    PP = q("Page profiles")
    pp = paste_tab(
        wb, "Page profiles",
        ["url", "entity_count", "dominant_entity", "dominant_type", "dominant_salience", "dominant_mid",
         "has_dominant_entity", "dominant_in_title", "dominant_in_h1", "dominant_in_meta", "intended_entity",
         "intent_match"],
        [("weak subject (salience < 0.12)", lambda r: f'=IF(A{r}="","",IF(AND(G{r}="yes",N(E{r})<0.12),"weak",""))'),
         ("placements (title, H1, meta)", lambda r: f'=IF(A{r}="","",(H{r}="yes")+(I{r}="yes")+(J{r}="yes"))'),
         ("Clarity fix", lambda r: (f'=IF(A{r}="","",IF(G{r}="no","Give the page one clear subject",'
                                    f'IF(J{r}="no","Name "&C{r}&" in the meta description",'
                                    f'IF(H{r}="no","Name "&C{r}&" in the title",""))))'))],
        [48, 8, 26, 14, 9, 14, 9, 9, 9, 9, 18, 10], [12, 12, 44], PN,
        "Paste page_entity_profiles.csv (Entity Extractor or notebook). Add intended_entity yourself before you "
        "read the detected one (Lesson 2.2).")
    pp.conditional_formatting.add(f"M2:M{PN + 1}", CellIsRule(operator="equal", formula=['"weak"'], fill=F_HI))

    # ================================================================ KG reconciliation (Lesson 3.2)
    KN = CAP["KG reconciliation"]
    KG = q("KG reconciliation")
    kg = paste_tab(
        wb, "KG reconciliation",
        ["entity", "entity_norm", "corpus_frequency", "nlp_type", "status", "flag", "kg_mid", "kg_name", "kg_types",
         "kg_description", "kg_result_score", "candidate_count"],
        [("next step", lambda r: (f'=IF(A{r}="","",IF(E{r}="matched",IF(F{r}="type_conflict",'
                                  f'"Check the type: the NLP API says "&D{r}&", the graph says "&I{r},'
                                  f'"Matched: keep "&G{r}&" for your registry"),'
                                  f'IF(E{r}="ambiguous","Ambiguous: more than one candidate, add context",'
                                  f'"Unreconciled: decide it in the 3.3 report")))'))],
        [28, 22, 9, 13, 11, 12, 16, 24, 22, 30, 9, 9], [52], KN,
        "Paste kg_reconciliation.csv (Knowledge Graph Reconciler or notebook). kg_result_score is lookup relevance, "
        "not authority.")
    kg.conditional_formatting.add(f"E2:E{KN + 1}", CellIsRule(operator="equal", formula=['"unmatched"'], fill=F_RED))
    kg.conditional_formatting.add(f"F2:F{KN + 1}", CellIsRule(operator="equal", formula=['"type_conflict"'], fill=F_HI))

    # ================================================================ Clusters (Lesson 3.3)
    CLN = CAP["Clusters"]
    cl = paste_tab(
        wb, "Clusters",
        ["cluster_key", "cluster_type", "severity", "suggested_canonical", "variant_count", "variants",
         "pages_affected", "note"],
        [("in naming table?", lambda r: f"=IF(A{r}=\"\",\"\",IF(COUNTIF({q('Naming table')}$A:$A,D{r})>0,\"yes\",\"add it\"))")],
        [16, 18, 9, 26, 8, 60, 9, 40], [14], CLN,
        "Paste consistency_clusters.csv (Entity Consistency Checker or notebook). High severity first.")

    # ================================================================ Naming table (Lesson 3.3)
    NN = CAP["Naming table"]
    nt = paste_tab(
        wb, "Naming table",
        ["canonical", "variants", "owner_url", "why", "cluster_type", "severity", "agreed", "copy owner"],
        [("forms", lambda r: f'=IF(A{r}="","",IF(B{r}="",1,LEN(B{r})-LEN(SUBSTITUTE(B{r},"|",""))+2))')],
        [26, 50, 40, 36, 16, 9, 9, 16], [8], NN,
        "The table your writers use. Columns A-C are the naming_table.csv that link_map.py reads (variants separated "
        "by |). Agree every row with whoever owns the copy.")
    list_validation(nt, f"G2:G{NN + 1}", LIST["yn"], "Agreed with the copy owner?")

    # ================================================================ Gap matrix (Lesson 4.4)
    GN = CAP["Gap matrix"]
    GM = q("Gap matrix")
    gm = paste_tab(
        wb, "Gap matrix",
        ["entity", "normalised", "verdict", "competitors_with_it", "your_pages", "your_salience",
         "best_competitor_pages", "best_competitor_salience", "competitor_weight"],
        [("missing rank", lambda r: (f'=IF(C{r}="missing",COUNTIFS($C:$C,"missing",$D:$D,">"&D{r})'
                                     f'+COUNTIFS($C:$C,"missing",$D:$D,D{r},$I:$I,">"&I{r})+1,"")')),
         ("top 10?", lambda r: f'=IF(J{r}="","",IF(J{r}<=10,"top 10",""))'),
         ("suggested confidence", lambda r: f'=IF(A{r}="","",(N(D{r})>=2)+(N(G{r})>=2)+1)'),
         ("in backlog?", lambda r: f'=IF(A{r}="","",IF(COUNTIF(Backlog!$B:$B,A{r})>0,"yes",""))')],
        [28, 24, 10, 10, 9, 9, 10, 10, 10], [9, 8, 11, 9], GN,
        "Paste entity_gap_matrix.csv from the notebook (filtered corpora). Missing rank sorts like the Gap Matrix tool: "
        "most competitors first, then weight. Suggested confidence is Lesson 4.5's "
        "mechanical rule: one point each for 2+ competitors, 2+ of their pages, and surviving the filters.")
    gm.conditional_formatting.add(f"K2:K{GN + 1}", CellIsRule(operator="equal", formula=['"top 10"'], fill=F_HI))

    # ================================================================ Backlog (Lesson 4.5)
    BN = CAP["Backlog"]
    bl = wb.create_sheet("Backlog")
    heads_in = ["#", "entity or finding", "page it changes (URL, or 'sitewide')", "fix (one sentence a writer can act on)",
                "5C dimension", "fix pattern", "kind of work", "impact 1-3", "effort 1-3 (1 = a paragraph)",
                "confidence 1-3", "phase", "owner", "status", "notes"]
    heads_calc = ["verdict in matrix", "suggested confidence", "score", "rank", "ready?"]
    header_row(bl, 1, heads_in, 1, "input")
    header_row(bl, 1, heads_calc, len(heads_in) + 1, "calc")
    widths(bl, {"A": 5, "B": 30, "C": 40, "D": 50, "E": 13, "F": 22, "G": 17, "H": 8, "I": 11, "J": 10, "K": 11,
                "L": 14, "M": 11, "N": 30, "O": 11, "P": 11, "Q": 8, "R": 6, "S": 22})
    for r in range(2, BN + 2):
        bl[f"O{r}"] = f"=IF(B{r}=\"\",\"\",IFERROR(INDEX({GM}$C:$C,MATCH(B{r},{GM}$A:$A,0)),\"\"))"
        bl[f"P{r}"] = f"=IF(B{r}=\"\",\"\",IFERROR(INDEX({GM}$L:$L,MATCH(B{r},{GM}$A:$A,0)),\"\"))"
        bl[f"Q{r}"] = f'=IF(COUNT(H{r},I{r},J{r})<3,"",ROUND(H{r}/I{r}*J{r},2))'
        bl[f"R{r}"] = f'=IF(Q{r}="","",COUNTIF($Q:$Q,">"&Q{r})+1)'
        bl[f"S{r}"] = f'=IF(B{r}="","",IF(C{r}="","Not ready: name the page",IF(Q{r}="","Score it","Ready")))'
        for col in "OPQRS":
            bl[f"{col}{r}"].font = font(9, False, "3B2A60")
    for rng, key, tip in [(f"E2:E{BN + 1}", "dim", "Which of the five Cs it moves"),
                          (f"F2:F{BN + 1}", "pattern", "Lesson 5.1: every row is one of six fix patterns"),
                          (f"G2:G{BN + 1}", "kind", "Lesson 4.5: adding an entity (hours, a writer) or earning recognition (months)"),
                          (f"K2:K{BN + 1}", "phase", "Lesson 7.1: which window of the 30/60/90 roadmap"),
                          (f"M2:M{BN + 1}", "status", None)]:
        list_validation(bl, rng, LIST[key], tip)
    number_validation(bl, f"H2:J{BN + 1}", 1, 3, decimal=False)
    bl.freeze_panes = "C2"
    band(bl, f"A2:S{BN + 1}", "B", 2)
    bl.conditional_formatting.add(f"S2:S{BN + 1}", FormulaRule(formula=[f'LEFT($S2,3)="Not"'], fill=F_RED))
    bl.conditional_formatting.add(f"R2:R{BN + 1}", CellIsRule(operator="between", formula=["1", "3"], fill=F_GREEN))
    bl.sheet_properties.tabColor = "8448EF"
    TIPS["Backlog"] = ("Lesson 4.5. Score impact, effort and confidence 1-3; score = impact / effort x confidence. "
                       "A row that cannot name the page it changes is not ready.")

    # ================================================================ Link plan (Lesson 5.5)
    LN = CAP["Link plan"]
    lp = paste_tab(
        wb, "Link plan",
        ["from_url", "to_url", "entity", "anchor", "from_salience", "to_is_orphan", "priority", "approved",
         "anchor you chose", "notes"],
        [("clears an orphan", lambda r: (f'=IF(OR(A{r}="",H{r}<>"yes"),"",IF(AND(OR(F{r}&""="yes",UPPER(F{r}&"")="TRUE"),'
                                         f'COUNTIFS(B$2:B{r},B{r},H$2:H{r},"yes")=1),1,""))'))],
        [44, 44, 22, 22, 9, 9, 7, 9, 22, 24], [10], LN,
        "Paste link_plan.csv (link_map.py, or the notebook) into A-G. Mark approved yes/no, adjust the anchor. "
        "Lesson 5.5: twenty pairs per round, orphans first.")
    list_validation(lp, f"H2:H{LN + 1}", LIST["yn"], "Approve this link?")
    lp["M1"] = "Summary"
    lp["M1"].font = font(11, True, DARK)
    for i, (lab, f) in enumerate([("Proposed links", "=MAX(COUNTA(A:A)-1,0)"),
                                  ("Approved", '=COUNTIF(H:H,"yes")'),
                                  ("Rounds of twenty", "=IFERROR(MAX(G:G),0)"),
                                  ("Orphan pages cleared (approved)", "=SUM(K:K)")], start=2):
        lp[f"M{i}"] = lab
        lp[f"M{i}"].font = font(10)
        lp[f"N{i}"] = f
        lp[f"N{i}"].font = font(10, True, ACCENT)
    lp.column_dimensions["M"].width = 30
    lp.column_dimensions["N"].width = 10

    # ================================================================ Corroboration (Lesson 3.5)
    co = wb.create_sheet("Corroboration")
    title(co, "A1", "Corroboration checks")
    note(co, "A2", "Lesson 3.5 and its practical. Third parties, not your own site. Repeat each quarter. "
                   "Rows 5-11 feed the Scorecard.")
    header_row(co, 4, ["check", "result", "evidence (URL, ID, exact wording)", "checked on", "how"], 1, "input")
    C0 = S.get("corroboration", {})
    checks = [
        ("Brand has a Wikidata item", C0.get("wikidata", ""), "", "", "Search wikidata.org for the brand. Record the QID, label, description, instance of."),
        ("Brand has a Wikipedia article", C0.get("wikipedia", ""), "", "", "Never create one for a brand that does not meet the notability guidelines."),
        ("Knowledge Graph Search results for the brand", C0.get("kg_results", ""), "", "", "Number of results. The notebook or the Reconciler looks this up."),
        ("Recognised by a model from its weights (cold test)", C0.get("llm_parametric", ""), "", "", "Web search genuinely switched off. The prompt is in the practical."),
        ("AI-search mentions via Google (AI Overviews)", C0.get("ai_google", ""), "", "", "Practical 4.3 report (DataForSEO llm_mentions, question scope). Label date and method."),
        ("AI-search mentions via ChatGPT", C0.get("ai_chatgpt", ""), "", "", "Same report. ChatGPT data is US English only."),
        ("AI-search mentions, total", '=IF(COUNT(B9:B10)=0,"",N(B9)+N(B10))', "", "", "Fills itself."),
    ]
    for i, row in enumerate(checks, start=5):
        for j, v in enumerate(row, start=1):
            co.cell(row=i, column=j, value=v).font = font(10, j == 1)
        co.cell(row=i, column=2).fill = F_HI if i != 11 else F_CALCBG
    for r in (5, 6, 8):
        list_validation(co, f"B{r}", LIST["yn"])
    co["A13"] = "Third-party profiles"
    co["A13"].font = font(12, True, DARK)
    note(co, "A14", "Practical 3.5, step 2. Compare each against the canonical name in your naming table. Every 'no' is a backlog row.")
    header_row(co, 15, ["source", "name used", "description / type", "matches canonical?", "fix"], 1, "input")
    list_validation(co, "D16:D60", LIST["yn"])
    co["G15"] = "Profiles that don't match"
    co["G15"].font = font(10, True, DARK)
    co["H15"] = '=COUNTIF(D16:D60,"no")'
    co["H15"].font = font(10, True, ACCENT)
    widths(co, {"A": 46, "B": 14, "C": 44, "D": 14, "E": 70, "G": 26, "H": 8})
    co.sheet_properties.tabColor = "251046"
    TIPS["Corroboration"] = "Lesson 3.5. The yellow results feed the Scorecard's Corroboration score."

    # ================================================================ Scorecard (Lessons 1.3, 7.1)
    sc = wb.create_sheet("Scorecard", 1)
    title(sc, "A1", "5C Entity Audit Scorecard")
    note(sc, "A2", "Lesson 1.3's rubric, the same thresholds as the Entity Audit Scorecard tool. Every number below "
                   "fills itself from the other tabs; yellow cells are yours to type.")
    settings = [("Site", S.get("site", "")), ("Audit date", as_date(S.get("audit_date", ""))),
                ("Brand name (as written in the KG tab)", S.get("brand", ""))]
    for i, (lab, v) in enumerate(settings, start=4):
        sc[f"A{i}"] = lab
        sc[f"A{i}"].font = font(10, True)
        sc[f"B{i}"] = v
        sc[f"B{i}"].fill = F_HI
        sc[f"B{i}"].font = font(10)
    sc["B5"].number_format = "yyyy-mm-dd"

    # metric rows from row 16 down; M[key] = cell address of the value
    M = {}
    r = 16
    sc[f"A{r - 1}"] = "The numbers behind the score"
    sc[f"A{r - 1}"].font = font(12, True, DARK)
    header_row(sc, r, ["metric", "value", "out of", "%", "where it comes from"], 1, "calc")
    r += 1

    def metric(key, label, value, out_of=None, src="", user=False, pct=True):
        nonlocal r
        sc[f"A{r}"] = label
        sc[f"A{r}"].font = font(10)
        sc[f"B{r}"] = value
        sc[f"B{r}"].font = font(10, True, DARK if user else ACCENT)
        if user:
            sc[f"B{r}"].fill = F_HI
        if out_of is not None:
            sc[f"C{r}"] = f"={M[out_of]}" if out_of in M else out_of
            sc[f"C{r}"].font = font(10)
            if pct:
                sc[f"D{r}"] = f"=IF(N(C{r})=0,0,ROUND(N(B{r})/N(C{r})*100,0))"
                sc[f"D{r}"].font = font(10)
        sc[f"E{r}"] = src
        sc[f"E{r}"].font = font(9, False, "6B6880", True)
        M[key] = f"$B${r}"
        M[key + "%"] = f"$D${r}"
        r += 1

    def section(name):
        nonlocal r
        sc[f"A{r}"] = name
        sc[f"A{r}"].font = font(10, True, "FFFFFF")
        for c in "ABCDE":
            sc[f"{c}{r}"].fill = PatternFill("solid", fgColor=DARK)
        r += 1

    section("Clarity: can a machine tell what each page is about?")
    metric("pages", "Pages profiled", f"=MAX(COUNTA({PP}$A:$A)-1,0)", None, "Page profiles tab")
    metric("in_title", "Dominant entity in the title", f'=COUNTIF({PP}$H:$H,"yes")', "pages", "Page profiles, dominant_in_title")
    metric("in_h1", "Dominant entity in the H1", f'=COUNTIF({PP}$I:$I,"yes")', "pages", "Page profiles, dominant_in_h1")
    metric("in_meta", "Dominant entity in the meta description", f'=COUNTIF({PP}$J:$J,"yes")', "pages", "Page profiles, dominant_in_meta")
    metric("no_dom", "No dominant entity at all", f'=COUNTIF({PP}$G:$G,"no")', "pages", "Page profiles, has_dominant_entity")
    metric("weak", "Weak subject (salience under 0.12)", f'=COUNTIF({PP}$M:$M,"weak")', "pages", "Page profiles, calculated")
    section("Coverage: are the right entities and attributes there at all?")
    metric("crawled", "Pages crawled", "=MAX(COUNTA(Corpus!$A:$A)-1,0)", None, "Corpus tab")
    metric("thin", "Pages under 400 characters (status 200)", '=COUNTIF(Corpus!$K:$K,"thin")', "crawled", "Corpus, calculated")
    metric("dup_groups", "Duplicate-content groups", "=MAX(COUNTA(Duplicates!$A:$A)-1,0)", None, "Duplicates tab")
    metric("dup_urls", "URLs sharing identical content", "=SUM(Duplicates!$B:$B)", "crawled", "Duplicates tab")
    metric("gap_missing", "Entities missing vs competitors (filtered matrix)", f'=COUNTIF({GM}$C:$C,"missing")', None,
           "Gap matrix tab. Reported, not scored: Coverage is scored on thin pages, as in the Scorecard tool")
    section("Consistency: is each entity named the same way everywhere?")
    metric("brand_forms", "Brand surface forms", S.get("brand_forms", ""), None,
           "You decide: count the forms in the notebook's brand table (Lesson 3.3)", user=True)
    metric("brand_types", "Entity types the NLP API gives the brand", S.get("brand_types", ""), None,
           "Notebook brand table: distinct types for the exact brand name", user=True)
    metric("mid_variant", "High-confidence variant clusters (same MID)", '=COUNTIF(Clusters!$B:$B,"mid_variant")', None, "Clusters tab")
    metric("overlink", "Suspected entity over-linking clusters", '=COUNTIF(Clusters!$B:$B,"mid_overlink_review")', None, "Clusters tab")
    sc[f"A{r}"] = "High-confidence clusters per 100 pages"
    sc[f"A{r}"].font = font(10)
    sc[f"B{r}"] = f"=IF(N({M['pages']})=0,0,N({M['mid_variant']})/N({M['pages']})*100)"
    sc[f"B{r}"].number_format = "0.0"
    sc[f"B{r}"].font = font(10, True, ACCENT)
    sc[f"E{r}"] = "Calculated"
    sc[f"E{r}"].font = font(9, False, "6B6880", True)
    M["per100"] = f"$B${r}"
    r += 1
    section("Connection: is it linked to a known node in the graph?")
    metric("queried", "Entities looked up in the Knowledge Graph", f"=MAX(COUNTA({KG}$A:$A)-1,0)", None, "KG reconciliation tab")
    metric("matched", "Matched", f'=COUNTIF({KG}$E:$E,"matched")', "queried", "KG reconciliation, status")
    metric("ambiguous", "Ambiguous", f'=COUNTIF({KG}$E:$E,"ambiguous")', "queried", "KG reconciliation, status")
    metric("unmatched", "Unmatched", f'=COUNTIF({KG}$E:$E,"unmatched")', "queried", "KG reconciliation, status")
    metric("conflicts", "NLP / Knowledge Graph type conflicts", f'=COUNTIF({KG}$F:$F,"type_conflict")', None, "KG reconciliation, flag")
    metric("brand_kg_override", "Brand status, if you checked it by hand", S.get("brand_status_override", ""), None,
           "Optional: matched / ambiguous / unmatched. Leave empty to use the KG tab", user=True)
    metric("brand_status", "Brand reconciled to the Knowledge Graph?",
           f"=IF({M['brand_kg_override']}<>\"\",{M['brand_kg_override']},IFERROR(INDEX({KG}$E:$E,MATCH($B$6,{KG}$A:$A,0)),\"not looked up\"))",
           None, "The brand's row in the KG tab (cell B6 names it)")
    metric("mentions", "Entity mentions extracted", S.get("mentions", ""), None, "Notebook (entity_mentions.csv row count)", user=True)
    metric("mentions_mid", "Mentions carrying a MID", S.get("mentions_with_mid", ""), "mentions", "Notebook", user=True)
    section("Corroboration: does the rest of the web agree you exist?")
    metric("llm", "Recognised by a model from its weights", "=Corroboration!$B$8", None, "Corroboration tab")
    metric("kg_results", "Knowledge Graph Search results for the brand", "=N(Corroboration!$B$7)", None, "Corroboration tab")
    metric("ai", "AI-search mentions", "=N(Corroboration!$B$11)", None, "Corroboration tab (Google + ChatGPT)")
    metric("wikidata", "Brand has a Wikidata item", "=Corroboration!$B$5", None, "Corroboration tab. Reported, not scored")

    # score table, rows 8-14
    header_row(sc, 8, ["dimension", "score now (0-3)", "saved score (before)", "change", "the number that drives it"], 1, "calc")
    P = lambda k: f"N({M[k + '%']})"
    score_f = {
        "Clarity": f"=IF(N({M['pages']})=0,\"\",IF(AND({P('in_title')}>=80,{P('weak')}<10),3,IF({P('in_title')}>=60,2,IF({P('in_title')}>=35,1,0))))",
        "Coverage": f"=IF(N({M['crawled']})=0,\"\",IF({P('thin')}<5,3,IF({P('thin')}<15,2,IF({P('thin')}<30,1,0))))",
        "Consistency": (f"=IF(OR(N({M['pages']})=0,{M['brand_forms']}=\"\"),\"\",IF(AND(N({M['brand_forms']})<=1,N({M['per100']})<2),3,IF(AND(N({M['brand_forms']})<=2,"
                        f"N({M['per100']})<8),2,IF(N({M['per100']})<20,1,0))))"),
        "Connection": (f"=IF(N({M['queried']})=0,\"\",IF(AND({M['brand_status']}=\"matched\",{P('matched')}>=60),3,IF({M['brand_status']}=\"matched\",2,"
                       f"IF({P('matched')}>=40,1,0))))"),
        "Corroboration": (f"=IF(COUNTA(Corroboration!$B$5:$B$10)=0,\"\",IF(AND({M['llm']}=\"yes\",N({M['kg_results']})>0),3,IF(OR(N({M['kg_results']})>0,"
                          f"N({M['ai']})>100),2,IF(N({M['ai']})>0,1,0))))"),
    }
    drive_f = {
        "Clarity": f"={P('in_title')}&\"% of pages name their dominant entity in the title; \"&{P('in_meta')}&\"% in the meta description\"",
        "Coverage": f"=N({M['thin']})&\" of \"&N({M['crawled']})&\" crawled pages hold under 400 characters (\"&{P('thin')}&\"%)\"",
        "Consistency": f"=\"The brand appears as \"&N({M['brand_forms']})&\" surface forms and is typed \"&N({M['brand_types']})&\" ways\"",
        "Connection": f"=\"Brand: \"&{M['brand_status']}&\"; \"&{P('mentions_mid')}&\"% of mentions carry a MID\"",
        "Corroboration": f"=\"Model weights: \"&{M['llm']}&\"; KG results: \"&N({M['kg_results']})&\"; AI-search mentions: \"&N({M['ai']})",
    }
    before = S.get("saved_scores", {})
    for i, d in enumerate(DIMS, start=9):
        sc[f"A{i}"] = d
        sc[f"A{i}"].font = font(11, True, DARK)
        sc[f"B{i}"] = score_f[d]
        sc[f"B{i}"].font = font(14, True, ACCENT)
        sc[f"B{i}"].alignment = Alignment(horizontal="center")
        sc[f"C{i}"] = before.get(d, "")
        sc[f"C{i}"].fill = F_HI
        sc[f"C{i}"].alignment = Alignment(horizontal="center")
        sc[f"D{i}"] = f'=IF(OR(C{i}="",B{i}=""),"",B{i}-C{i})'
        sc[f"D{i}"].alignment = Alignment(horizontal="center")
        sc[f"E{i}"] = drive_f[d]
        sc[f"E{i}"].font = font(10)
    sc["A14"] = "Total /15"
    sc["A14"].font = font(12, True, DARK)
    sc["B14"] = '=IF(COUNT(B9:B13)=0,"",SUM(B9:B13))'
    sc["B14"].font = font(18, True, ACCENT)
    sc["B14"].alignment = Alignment(horizontal="center")
    sc["C14"] = '=IF(COUNT(C9:C13)=0,"",SUM(C9:C13))'
    sc["C14"].alignment = Alignment(horizontal="center")
    sc["D14"] = '=IF(OR(C14="",B14=""),"",B14-C14)'
    sc["D14"].alignment = Alignment(horizontal="center")
    sc["E14"] = ('="Saved score: type your first audit\'s five scores in column C and keep them. '
                 'At each re-run the change column is the deliverable."')
    sc["E14"].font = font(9, False, "6B6880", True)
    sc.conditional_formatting.add("B9:B13", FormulaRule(formula=["AND(ISNUMBER(B9),B9<=1)"], fill=F_SCORE0))
    sc.conditional_formatting.add("B9:B13", CellIsRule(operator="equal", formula=["2"], fill=F_SCORE2))
    sc.conditional_formatting.add("B9:B13", CellIsRule(operator="equal", formula=["3"], fill=F_GREEN))
    number_validation(sc, "C9:C13", 0, 3, decimal=False)
    widths(sc, {"A": 46, "B": 22, "C": 18, "D": 10, "E": 90})
    sc.freeze_panes = "A9"
    sc.sheet_properties.tabColor = "8448EF"

    # ================================================================ Cost (Lesson 2.5)
    cs = wb.create_sheet("Cost")
    title(cs, "A1", "Cost and runtime calculator")
    note(cs, "A2", "Lesson 2.5. Price everything before you run anything. Prices change: check the official page and "
                   "write the date next to the price before you quote a client.")
    header_row(cs, 4, ["Google Natural Language API: entity analysis", "value", "notes"], 1, "calc")
    nlp = [
        ("Pages in the audit", '=COUNTIF(Corpus!$I:$I,"y")', "Corpus tab, include = y"),
        ("Billable units (1 unit = 1,000 characters, rounded up, per page)", "=SUM(Corpus!$N:$N)",
         "Corpus tab, NLP units column. Documents are capped at 60,000 characters"),
        ("Free units per month", 5000, "Verified 20 August 2026"),
        ("Price per unit, 5,001 to 1,000,000", 0.001, "That is $1.00 per 1,000 units"),
        ("Price per unit, 1,000,001 to 5,000,000", 0.0005, ""),
        ("Price per unit, above 5,000,000", 0.00025, ""),
        ("Units already used this month", 0, "Your other projects on the same billing account"),
        ("Cost of this run (USD)", None, ""),
    ]
    for i, (lab, v, n) in enumerate(nlp, start=5):
        cs[f"A{i}"], cs[f"B{i}"], cs[f"C{i}"] = lab, v, n
        cs[f"A{i}"].font = font(10)
        cs[f"C{i}"].font = font(9, False, "6B6880", True)
    # exact tiered cost, units U = this run, already used = B11
    cs["B12"] = ("=ROUND(MAX(MIN(B6+B11,1000000)-MAX(B7,MIN(B11,1000000)),0)*B8"
                 "+MAX(MIN(B6+B11,5000000)-MAX(1000000,MIN(B11,5000000)),0)*B9"
                 "+MAX(B6+B11-MAX(5000000,B11),0)*B10,2)")
    cs["C12"] = "Only the units above the free allowance are billed, tier by tier"
    for c in ("B7", "B8", "B9", "B10", "B11"):
        cs[c].fill = F_HI
    cs["B12"].font = font(12, True, ACCENT)
    cs["B12"].number_format = '"$"#,##0.00'
    for c in ("B8", "B9", "B10"):
        cs[c].number_format = "0.00000"

    header_row(cs, 14, ["Knowledge Graph Search API", "value", "notes"], 1, "calc")
    kgrows = [("Entities to look up", f"=MAX(COUNTA({KG}$A:$A)-1,0)", "KG reconciliation tab, or type a number"),
              ("Free calls per day", 100000, "Verified 20 August 2026"),
              ("Days needed", "=IF(B16=0,0,ROUNDUP(B15/B16,0))", "One call per entity"),
              ("Cost (USD)", 0, "Free within the daily quota")]
    for i, (lab, v, n) in enumerate(kgrows, start=15):
        cs[f"A{i}"], cs[f"B{i}"], cs[f"C{i}"] = lab, v, n
        cs[f"C{i}"].font = font(9, False, "6B6880", True)
    cs["B16"].fill = F_HI

    header_row(cs, 20, ["Claude (meta descriptions, rewrites, JSON-LD)", "value", "notes"], 1, "calc")
    cl_rows = [("Pages to send", "=B5", "Usually far fewer: start with --limit 5"),
               ("Input tokens per page", 3000, "Measure it: the count_tokens endpoint prices the job before you submit"),
               ("Output tokens per page", 300, "About 300 for a meta description; more for rewrites and JSON-LD"),
               ("Price per million input tokens (USD)", "", "From anthropic.com/pricing on the day you quote"),
               ("Price per million output tokens (USD)", "", "Same page"),
               ("Batch discount", 0.5, "Message Batches API, for work you do not watch in real time. Check the current rate"),
               ("Use batches? (yes/no)", "no", ""),
               ("Estimated cost (USD)", ('=IF(OR(B24="",B25=""),"enter the two prices",ROUND((B21*B22/1000000*B24'
                                         '+B21*B23/1000000*B25)*IF(B27="yes",1-B26,1),2))'), "Model tiering: the cheaper "
                                         "model for volume, the stronger one where judgement matters (Lesson 2.5)")]
    for i, (lab, v, n) in enumerate(cl_rows, start=21):
        cs[f"A{i}"], cs[f"B{i}"], cs[f"C{i}"] = lab, v, n
        cs[f"C{i}"].font = font(9, False, "6B6880", True)
    for c in ("B22", "B23", "B24", "B25", "B26", "B27"):
        cs[c].fill = F_HI
    cs["B28"].font = font(12, True, ACCENT)
    list_validation(cs, "B27", LIST["yn"])

    header_row(cs, 30, ["DataForSEO (Practical 4.3)", "value", "notes"], 1, "calc")
    for i, (lab, v, n) in enumerate([("Topics", 10, "One topic per call"),
                                     ("Approximate cost per topic (USD)", 0.2, "ai_citation_queries.py plan prints the exact estimate"),
                                     ("Estimated cost (USD)", "=ROUND(B31*B32,2)", "")], start=31):
        cs[f"A{i}"], cs[f"B{i}"], cs[f"C{i}"] = lab, v, n
        cs[f"C{i}"].font = font(9, False, "6B6880", True)
    cs["B31"].fill = cs["B32"].fill = F_HI
    header_row(cs, 35, ["Before you run", "", ""], 1, "input")
    for i, t in enumerate(["Screenshot the pricing page and the quota you used, with the date.",
                           "Write down who approved the spend, for client work or an organisation's API key.",
                           "Cache by content: identical pages cost one call, and the collapse is itself a finding."], start=36):
        cs[f"A{i}"] = t
        cs[f"A{i}"].font = font(10)
    widths(cs, {"A": 62, "B": 16, "C": 90})
    cs.sheet_properties.tabColor = "8448EF"
    TIPS["Cost"] = "Lesson 2.5. Fills itself from the Corpus and KG tabs; yellow cells are prices and assumptions."

    # ================================================================ Scope (Lesson 2.1)
    sp = wb.create_sheet("Scope", 2)
    title(sp, "A1", "Scope, exclusions and sampling")
    note(sp, "A2", "Lesson 2.1. Write down everything you sampled and why, before anyone asks. This tab goes to the "
                   "client with the audit.")
    header_row(sp, 4, ["scope", "value", "notes"], 1, "calc")
    scope = [("Site(s) audited", "=Scorecard!B4", ""), ("Crawled on", S.get("crawl_date", ""), ""),
             ("Crawler and extraction", S.get("crawler", ""), "e.g. Screaming Frog, custom extraction on the main content"),
             ("Pages crawled", "=MAX(COUNTA(Corpus!$A:$A)-1,0)", "Corpus tab"),
             ("Pages in the audit", '=COUNTIF(Corpus!$I:$I,"y")', "include = y"),
             ("Pages excluded", '=COUNTIF(Corpus!$I:$I,"n")', "Every one has a reason below")]
    for i, (lab, v, n) in enumerate(scope, start=5):
        sp[f"A{i}"], sp[f"B{i}"], sp[f"C{i}"] = lab, v, n
        sp[f"C{i}"].font = font(9, False, "6B6880", True)
    sp["B6"].fill = sp["B7"].fill = F_HI
    header_row(sp, 12, ["exclusion rule (exact text used in Corpus, column J)", "pages", "how it is matched", "why"], 1, "input")
    rules = S.get("exclusion_rules") or [{"rule": "", "how": "", "why": ""}]
    for i, ru in enumerate(rules + [{}] * (8 - len(rules)), start=13):
        sp[f"A{i}"] = ru.get("rule", "")
        sp[f"B{i}"] = f'=IF(A{i}="","",COUNTIF(Corpus!$J:$J,A{i}))'
        sp[f"C{i}"] = ru.get("how", "")
        sp[f"D{i}"] = ru.get("why", "")
    header_row(sp, 22, ["template", "pages", "audited", "method (all / 30 per template / by value)", "why"], 1, "input")
    temps = S.get("templates") or []
    for i in range(23, 23 + max(len(temps), 12)):
        t = temps[i - 23] if i - 23 < len(temps) else {}
        sp[f"A{i}"] = t.get("template", "")
        sp[f"B{i}"] = f'=IF(A{i}="","",COUNTIF(Corpus!$H:$H,A{i}))'
        sp[f"C{i}"] = f'=IF(A{i}="","",COUNTIFS(Corpus!$H:$H,A{i},Corpus!$I:$I,"y"))'
        sp[f"D{i}"] = t.get("method", "")
        sp[f"E{i}"] = t.get("why", "")
    lr = 23 + max(len(temps), 12) + 1
    header_row(sp, lr, ["date", "decision", "why", "who"], 1, "input")
    for i, d in enumerate(S.get("decisions", []), start=lr + 1):
        for j, k in enumerate(["date", "decision", "why", "who"], start=1):
            sp.cell(row=i, column=j, value=d.get(k, ""))
    widths(sp, {"A": 52, "B": 30, "C": 44, "D": 44, "E": 44})
    sp.sheet_properties.tabColor = "251046"
    TIPS["Scope"] = "Lesson 2.1. The exclusion list and sampling log, counted live from the Corpus tab."

    # ================================================================ Roadmap (Lesson 7.1)
    rm = wb.create_sheet("Roadmap")
    title(rm, "A1", "30/60/90 remediation roadmap")
    note(rm, "A2", "Lesson 7.1. Cheap and local first, except corroboration, which starts on day one. Canonical naming "
                   "before anybody writes anything.")
    header_row(rm, 4, ["the four things to record", "value", "notes"], 1, "input")
    rs = [("Roadmap starts on", as_date(S.get("roadmap_start", "")), "The day the first fix ships"),
          ("Naming table owner", "", "One person owns the canonical names"),
          ("Corroboration task started", "", "e.g. Wikidata item submitted, with the date"),
          ("Day-30 re-run of the Scorecard", '=IF(B5="","",B5+30)', "Diarise it before you close this file"),
          ("Day-60 re-reconcile the brand", '=IF(B5="","",B5+60)', "The first point the Knowledge Graph could move"),
          ("Day-90 full scorecard vs the saved one", '=IF(B5="","",B5+90)', "")]
    for i, (lab, v, n) in enumerate(rs, start=5):
        rm[f"A{i}"], rm[f"B{i}"], rm[f"C{i}"] = lab, v, n
        rm[f"A{i}"].font = font(10, True)
        rm[f"C{i}"].font = font(9, False, "6B6880", True)
        rm[f"B{i}"].number_format = "yyyy-mm-dd"
    for c in ("B5", "B6", "B7"):
        rm[c].fill = F_HI
    header_row(rm, 12, ["phase", "focus", "backlog rows", "done", "ready (names a page)", "success measure"], 1, "calc")
    focus = {"0-30 days": ("Clarity and Consistency: naming table, meta descriptions, the week-one schema fix",
                           "=\"Clarity \"&Scorecard!B9&\"/3, Consistency \"&Scorecard!B11&\"/3 at the day-30 re-run\""),
             "31-60 days": ("Coverage and Connection: rewrites from a brief, the link plan and link rules",
                            "=\"Coverage \"&Scorecard!B10&\"/3, Connection \"&Scorecard!B12&\"/3; links approved: \"&'Link plan'!N3"),
             "61-90 days": ("Corroboration, reconcile and re-score",
                            "=\"Corroboration \"&Scorecard!B13&\"/3; total \"&Scorecard!B14&\"/15\"")}
    for i, ph in enumerate(PHASES, start=13):
        rm[f"A{i}"] = ph
        rm[f"B{i}"] = focus[ph][0]
        rm[f"C{i}"] = f'=COUNTIF(Backlog!$K:$K,A{i})'
        rm[f"D{i}"] = f'=COUNTIFS(Backlog!$K:$K,A{i},Backlog!$M:$M,"Done")'
        rm[f"E{i}"] = f'=COUNTIFS(Backlog!$K:$K,A{i},Backlog!$S:$S,"Ready")'
        rm[f"F{i}"] = focus[ph][1]
    header_row(rm, 17, ["thirty-day list, by pattern"] + PHASES + ["done"], 1, "calc")
    for i, p in enumerate(PATTERNS, start=18):
        rm[f"A{i}"] = p
        for j, ph in enumerate(PHASES):
            rm.cell(row=i, column=2 + j, value=f'=COUNTIFS(Backlog!$F:$F,$A{i},Backlog!$K:$K,"{ph}")')
        rm[f"E{i}"] = f'=COUNTIFS(Backlog!$F:$F,$A{i},Backlog!$M:$M,"Done")'
    header_row(rm, 25, ["movement", "saved (before)", "day 30", "day 60", "day 90"], 1, "input")
    for i, d in enumerate(DIMS + ["Total /15"], start=26):
        rm[f"A{i}"] = d
        rm[f"B{i}"] = f"=Scorecard!C{9 + i - 26}" if d != "Total /15" else "=Scorecard!C14"
        for c in "CDE":
            rm[f"{c}{i}"].fill = F_HI
    note(rm, "A33", "Type each re-run's scores from the Scorecard. 'Knowledge Graph: no change' at day 30 is expected; "
                    "say so before anyone reads it as failure.")
    widths(rm, {"A": 40, "B": 66, "C": 14, "D": 10, "E": 18, "F": 60})
    rm.sheet_properties.tabColor = "8448EF"
    TIPS["Roadmap"] = "Lesson 7.1. Counts come from the Backlog's phase, pattern and status columns."

    # ================================================================ Start here
    st = start
    title(st, "A1", "Entity Audit Workbook", 20)
    st["A2"] = "The AI-powered Entity Audit · MLforSEO Academy · Lazarina Stoy"
    st["A2"].font = font(11, True, ACCENT)
    filled = bool(S)
    intro = [
        ("This workbook is the paper trail for one audit, from corpus to 30/60/90 roadmap. "
         "You paste the CSVs the course tools and the master notebook export, and everything purple fills itself: "
         "the 5C score, the cost, the backlog ranking and the roadmap counts."),
        (f"This copy is filled with: {S.get('site')} ({S.get('mode_label', '')}). Clear the paste zones (row 2 down) "
         "before you use it for your own site, or start from the blank copy." if filled else
         "This is the blank copy. The master notebook fills it for you, or paste your exports by hand (SETUP.md)."),
    ]
    for i, t in enumerate(intro, start=4):
        st[f"A{i}"] = t
        st[f"A{i}"].font = font(10)
        st[f"A{i}"].alignment = Alignment(wrap_text=True, vertical="top")
        st.merge_cells(f"A{i}:D{i}")
        st.row_dimensions[i].height = 42
    if filled:
        st["A5"].fill = F_HI
    header_row(st, 7, ["tab", "lesson", "what goes in it", "fills itself"], 1, "input")
    tabs = [
        ("Scorecard", "1.3, 7.1", "Site, audit date, brand name; your saved scores at each re-run", "The 5C score from every other tab"),
        ("Scope", "2.1", "Crawl date and crawler; exclusion rules; sampling method per template", "Page counts per rule and template"),
        ("Corpus", "2.1", "One row per crawled URL (the notebook writes it)", "Thin flag, duplicate group, dominant entity, NLP units"),
        ("Duplicates", "2.1", "duplicate_content.csv", ""),
        ("Cost", "2.5", "Prices and assumptions (yellow)", "Units, tiered cost, KG days, Claude estimate"),
        ("Page profiles", "2.3, 5.2", "page_entity_profiles.csv", "Weak subject, placements, the Clarity fix for each page"),
        ("KG reconciliation", "3.2", "kg_reconciliation.csv", "The next step for every entity"),
        ("Clusters", "3.3", "consistency_clusters.csv", "Whether each cluster is in your naming table yet"),
        ("Naming table", "3.3, 5.5", "Canonical name, variants, owner page; agreed with the copy owner", "Number of forms"),
        ("Corroboration", "3.5", "Wikidata, Wikipedia, KG results, cold test, AI-search mentions, profiles", "Feeds the Scorecard"),
        ("Gap matrix", "4.4", "entity_gap_matrix.csv (filtered)", "Missing rank, top 10, suggested confidence"),
        ("Backlog", "4.5, 5.1", "Fix, page, dimension, pattern, impact, effort, confidence, phase, owner", "Score, rank, ready?"),
        ("Link plan", "5.5", "link_plan.csv; your approvals and anchors", "Approved links, orphans cleared"),
        ("Roadmap", "7.1", "Start date, naming owner, corroboration task", "Re-run dates, rows per phase and pattern"),
    ]
    for i, row in enumerate(tabs, start=8):
        for j, v in enumerate(row, start=1):
            c = st.cell(row=i, column=j, value=v)
            c.font = font(10, j == 1)
            c.alignment = Alignment(wrap_text=True, vertical="top")
        st.cell(row=i, column=1).hyperlink = f"#'{row[0]}'!A1"
        st.cell(row=i, column=1).font = font(10, True, ACCENT, underline="single")
    r0 = 8 + len(tabs) + 1
    rr = legend(st, r0)
    st.cell(row=rr + 1, column=1, value="Rules that keep it honest").font = font(12, True, DARK)
    for i, t in enumerate([
        "Paste values only (Edit > Paste special > Values only) so the purple formula columns stay intact.",
        "Keep the export's column names: every tab reads the same names the course tools write.",
        "The 5C thresholds are the Entity Audit Scorecard tool's. Change them there and here together, or not at all.",
        "Score the backlog yourself: the formula ranks, you decide (Lesson 4.5).",
    ], start=rr + 2):
        st.cell(row=i, column=1, value=t).font = font(10)
        st.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4)
    cr = rr + 7
    st.cell(row=cr, column=1, value="Links").font = font(12, True, DARK)
    for i, (t, u) in enumerate([("The course: The AI-powered Entity Audit", COURSE),
                                ("Master notebook (Google Colab)", COLAB),
                                ("Course code on GitHub", REPO),
                                ("Entity Audit Scorecard tool", SCORECARD_TOOL)], start=cr + 1):
        c = st.cell(row=i, column=1, value=t)
        c.hyperlink = u
        c.font = font(10, False, ACCENT, underline="single")
    st.cell(row=cr + 6, column=1, value="Workbook by Lazarina Stoy · MLforSEO (mlforseo.com). MIT licence; please keep this credit.").font = font(9, False, "6B6880", True)
    widths(st, {"A": 26, "B": 12, "C": 70, "D": 52})
    st.sheet_properties.tabColor = "FFDE59"

    # ================================================================ fill from the notebook's output
    if D:
        fill(wb, D, S)

    order = ["Start here", "Scorecard", "Scope", "Corpus", "Duplicates", "Cost", "Page profiles", "KG reconciliation",
             "Clusters", "Naming table", "Corroboration", "Gap matrix", "Backlog", "Link plan", "Roadmap", "Lists"]
    wb._sheets = [wb[n] for n in order]
    wb.active = 0
    return wb


def fill(wb, D, S):
    files = {
        "Corpus": ("corpus.csv", ["url", "status_code", "title", "meta_description", "h1", "word_count",
                                  "content_chars", "template", "include", "exclusion_reason"]),
        "Duplicates": ("duplicate_content.csv", ["content_group", "url_count", "urls"]),
        "Page profiles": ("page_entity_profiles.csv", ["url", "entity_count", "dominant_entity", "dominant_type",
                                                       "dominant_salience", "dominant_mid", "has_dominant_entity",
                                                       "dominant_in_title", "dominant_in_h1", "dominant_in_meta",
                                                       "intended_entity", "intent_match"]),
        "KG reconciliation": ("kg_reconciliation.csv", ["entity", "entity_norm", "corpus_frequency", "nlp_type", "status",
                                                        "flag", "kg_mid", "kg_name", "kg_types", "kg_description",
                                                        "kg_result_score", "candidate_count"]),
        "Clusters": ("consistency_clusters.csv", ["cluster_key", "cluster_type", "severity", "suggested_canonical",
                                                  "variant_count", "variants", "pages_affected", "note"]),
        "Naming table": ("naming_table.csv", ["canonical", "variants", "owner_url", "why", "cluster_type", "severity",
                                              "agreed", "copy owner"]),
        "Gap matrix": ("entity_gap_matrix.csv", ["entity", "normalised", "verdict", "competitors_with_it", "your_pages",
                                                 "your_salience", "best_competitor_pages", "best_competitor_salience",
                                                 "competitor_weight"]),
        "Link plan": ("link_plan.csv", ["from_url", "to_url", "entity", "anchor", "from_salience", "to_is_orphan",
                                        "priority", "approved", "anchor you chose", "notes"]),
    }
    for tab, (fn, cols) in files.items():
        rows = read_csv(D / fn)
        limit = CAP.get(tab, 10 ** 6)
        if len(rows) > limit and tab in ("Gap matrix", "KG reconciliation"):
            print(f"  {tab}: {len(rows):,} rows; formulas pre-filled for {limit:,} (drag them down for the rest)")
        write_rows(wb[tab], rows, cols)
        print(f"  {tab:18} {len(rows):6,} rows  <- {fn}")
    bl = wb["Backlog"]
    for i, r in enumerate(read_csv(D / "backlog.csv"), start=2):
        bl[f"A{i}"] = i - 1
        for col, k in zip("BCDEFGHIJKLMN", ["entity", "page", "fix", "dimension", "pattern", "kind", "impact",
                                             "effort", "confidence", "phase", "owner", "status", "notes"]):
            bl[f"{col}{i}"] = num(r.get(k, ""))
    co = wb["Corroboration"]
    c = S.get("corroboration", {})
    for row, k in [(5, "wikidata"), (6, "wikipedia"), (7, "kg_results"), (8, "llm_parametric"), (9, "ai_google"),
                   (10, "ai_chatgpt")]:
        if k in c:
            co[f"B{row}"] = c[k]
        if k + "_evidence" in c:
            co[f"C{row}"] = c[k + "_evidence"]
        if c.get("checked_on"):
            co[f"D{row}"] = c["checked_on"]
    for i, p in enumerate(c.get("profiles", []), start=16):
        for j, k in enumerate(["source", "name", "description", "matches", "fix"], start=1):
            co.cell(row=i, column=j, value=p.get(k, ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", help="the master notebook's output folder (audit_summary.json + CSVs)")
    ap.add_argument("--out", default=str(HERE / "entity-audit-workbook-blank.xlsx"))
    a = ap.parse_args()
    wb = build(a.data)
    wb.save(a.out)
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
