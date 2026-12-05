"""Check the workbook's formulas against an independent Python calculation on the sample data.

1. Builds a small copy of the template (same formulas, fewer empty rows) with build_template.py.
2. Recalculates it. Uses LibreOffice (soffice --headless --convert-to xlsx) when it's installed,
   otherwise the pure-Python `formulas` engine (pip install formulas).
3. Recomputes every Results number from the CSVs in sample_data/ in plain Python and compares.
4. Scans every calculated cell for #REF!, #NAME?, #VALUE!, #DIV/0! and #N/A.

Run:  python check_template.py
"""
import csv
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import build_template as bt  # noqa: E402

SAMPLE = HERE / "sample_data"
MAX_PAGES, MAX_ROWS = 60, 120


# ------------------------------------------------------------------ independent calculation
def key(url):
    u = url.strip().lower()
    if "//" in u:
        rest = u.split("//", 1)[1]
        u = rest[rest.index("/"):] if "/" in rest else "/"
    u = re.split(r"[?#]", u, maxsplit=1)[0]
    return u if u.endswith("/") else u + "/"


def expected():
    rd = lambda f: list(csv.DictReader(open(SAMPLE / f, encoding="utf-8-sig")))  # noqa: E731
    pages = rd("pages.csv")
    gsc = {}
    for name in ("before", "after"):
        agg = defaultdict(lambda: [0, 0, None])
        for row in rd(f"gsc_pages_{name}.csv"):
            k = key(row["Top pages"])
            agg[k][0] += float(row["Clicks"])
            agg[k][1] += float(row["Impressions"])
            if agg[k][2] is None:
                agg[k][2] = float(row["Position"])
        gsc[name] = agg
    crawl = {}
    for name in ("before", "after"):
        c = {}
        for row in rd(f"crawl_{name}_internal_html.csv"):
            c.setdefault(key(row["Address"]), float(row["Unique Inlinks"]))
        crawl[name] = c

    # suggested arm: rank in group by clicks before (desc), ties by row order, odd rank = Test
    for i, p in enumerate(pages):
        p["k"] = key(p["URL"])
        p["group"] = p["Page group"] or "Ungrouped"
        p["cb"] = gsc["before"].get(p["k"], [0, 0, None])[0]
    for i, p in enumerate(pages):
        same = [(j, s) for j, s in enumerate(pages) if s["group"] == p["group"]]
        rank = sum(1 for j, s in same if s["cb"] > p["cb"]) + sum(1 for j, s in same if s["cb"] == p["cb"] and j <= i)
        p["arm"] = p["Arm"] or ("Test" if rank % 2 == 1 else "Control")

    b_days, a_days = 28, 28   # sample windows: 4-31 Aug and 8 Sep-5 Oct 2026
    res = {}
    for g in ("Glossary", "Guides", None):
        sel = lambda arm: [p for p in pages if p["arm"] == arm and (g is None or p["group"] == g)]  # noqa: E731
        out = {}
        for arm in ("Test", "Control"):
            ps = sel(arm)
            out[f"{arm}_n"] = len(ps)
            deltas = [crawl["after"][p["k"]] - crawl["before"][p["k"]] for p in ps if p["k"] in crawl["before"] and p["k"] in crawl["after"]]
            out[f"{arm}_inl_change"] = sum(deltas) / len(deltas) if deltas else None
            for metric, idx in (("clk", 0), ("imp", 1)):
                bsum = sum(gsc["before"].get(p["k"], [0, 0])[idx] for p in ps) / b_days
                asum = sum(gsc["after"].get(p["k"], [0, 0])[idx] for p in ps) / a_days
                out[f"{arm}_{metric}_b"], out[f"{arm}_{metric}_a"] = bsum, asum
                out[f"{arm}_{metric}_chg"] = asum / bsum - 1
            for name, w in (("b", "before"), ("a", "after")):
                num = sum((gsc[w][p["k"]][2] or 0) * gsc[w][p["k"]][1] for p in ps if p["k"] in gsc[w])
                den = sum(gsc[w][p["k"]][1] for p in ps if p["k"] in gsc[w])
                out[f"{arm}_pos_{name}"] = num / den if den else None
        for metric in ("clk", "imp"):
            out[f"did_{metric}"] = out[f"Test_{metric}_chg"] - out[f"Control_{metric}_chg"]
            out[f"extra_{metric}"] = out[f"Test_{metric}_a"] - out[f"Test_{metric}_b"] * (1 + out[f"Control_{metric}_chg"])
        out["did_pos"] = (out["Test_pos_a"] - out["Test_pos_b"]) - (out["Control_pos_a"] - out["Control_pos_b"])
        res[g or "All pages"] = out
    return res, pages


# ------------------------------------------------------------------ recalculation
def recalc(xlsx):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        outdir = Path(tempfile.mkdtemp())
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(outdir), str(xlsx)],
                       check=True, capture_output=True)
        from openpyxl import load_workbook
        wb = load_workbook(outdir / xlsx.name, data_only=True)
        return "LibreOffice", lambda sheet, cell: wb[sheet][cell].value, wb
    import formulas
    model = formulas.ExcelModel().loads(str(xlsx)).finish()
    sol = model.calculate()
    book = xlsx.name.upper()
    vals = {}
    for k, v in sol.items():
        m = re.match(r"'\[(.+?)\](.+?)'!([A-Z]+\d+)$", k)
        if m and m.group(1).upper() == book:
            val = v.value[0, 0] if hasattr(v, "value") else v
            vals[(m.group(2), m.group(3))] = val
    return "formulas " + formulas.__version__, lambda sheet, cell: vals.get((sheet.upper(), cell)), vals


def norm(v):
    if v is None:
        return None
    try:
        import numpy as np
        if isinstance(v, np.generic):
            v = v.item()
    except ImportError:
        pass
    if isinstance(v, str) and v == "":
        return None
    return v


def main():
    tmp = Path(tempfile.mkdtemp()) / "check-small.xlsx"
    layout = bt.build(tmp, False, MAX_PAGES, MAX_ROWS)
    engine, get, raw = recalc(tmp)
    print(f"Recalculated a {MAX_PAGES}-page / {MAX_ROWS}-row copy with {engine}")

    # 1. error scan
    errors = []
    if isinstance(raw, dict):
        for (sheet, cell), v in raw.items():
            s = str(norm(v))
            if s.startswith("#") or "XlError" in s or s in ("#N/A", "#VALUE!", "#REF!", "#NAME?", "#DIV/0!"):
                errors.append((sheet, cell, s))
    print(f"Error values in calculated cells: {len(errors)}")
    for e in errors[:15]:
        print("   ", e)

    # 2. compare Results against the independent calculation
    exp, pages = expected()
    rows = {"Glossary": 0, "Guides": 1, "All pages": len(bt.GROUP_ROWS)}
    checks = 0
    fails = []

    def cmp(label, got, want, tol=1e-6):
        nonlocal checks
        checks += 1
        got = norm(got)
        if want is None and got is None:
            return
        try:
            ok = abs(float(got) - float(want)) <= tol * max(1, abs(float(want)))
        except (TypeError, ValueError):
            ok = False
        if not ok:
            fails.append((label, got, want))

    for g, i in rows.items():
        e = exp[g]
        r = layout["links"] + 2 + i
        cmp(f"{g} test pages", get("Results", f"B{r}"), e["Test_n"])
        cmp(f"{g} control pages", get("Results", f"C{r}"), e["Control_n"])
        cmp(f"{g} test inlinks change", get("Results", f"E{r}"), e["Test_inl_change"])
        cmp(f"{g} control inlinks change", get("Results", f"F{r}"), e["Control_inl_change"])
        for metric, sec in (("clk", "clicks"), ("imp", "impr")):
            r = layout[sec] + 2 + i
            cmp(f"{g} {metric} test before/day", get("Results", f"B{r}"), e[f"Test_{metric}_b"])
            cmp(f"{g} {metric} test after/day", get("Results", f"C{r}"), e[f"Test_{metric}_a"])
            cmp(f"{g} {metric} control before/day", get("Results", f"E{r}"), e[f"Control_{metric}_b"])
            cmp(f"{g} {metric} control after/day", get("Results", f"F{r}"), e[f"Control_{metric}_a"])
            cmp(f"{g} {metric} DiD", get("Results", f"H{r}"), e[f"did_{metric}"])
            cmp(f"{g} {metric} extra/day", get("Results", f"I{r}"), e[f"extra_{metric}"])
        r = layout["pos"] + 2 + i
        cmp(f"{g} test pos before", get("Results", f"B{r}"), e["Test_pos_b"])
        cmp(f"{g} control pos after", get("Results", f"F{r}"), e["Control_pos_a"])
        cmp(f"{g} position DiD", get("Results", f"H{r}"), e["did_pos"])
    # suggested arms on Pages
    for n, p in enumerate(pages):
        r = bt.P0 + n
        checks += 1
        if norm(get("Pages", f"G{r}")) != p["arm"]:
            fails.append((f"Pages arm row {r}", get("Pages", f"G{r}"), p["arm"]))

    checks += 1
    flags = norm(get("Results", "B11"))
    if not str(flags).startswith("2 "):
        fails.append(("Pages with flags", flags, "2 ..."))
    print(f"Compared {checks} numbers and labels: {checks - len(fails)} match, {len(fails)} differ")
    for f in fails[:20]:
        print("   ", f)

    # 3. print the sample read-outs, for the README
    print("\nSample Results (recalculated):")
    for g, i in rows.items():
        r1 = layout["links"] + 2 + i
        r2, r3, r4 = layout["clicks"] + 2 + i, layout["impr"] + 2 + i, layout["pos"] + 2 + i
        print(f"  {g}: {norm(get('Results', f'B{r1}'))} test / {norm(get('Results', f'C{r1}'))} control pages | "
              f"inlinks change test {float(norm(get('Results', f'E{r1}'))):+.1f}, control {float(norm(get('Results', f'F{r1}'))):+.1f}")
        for label, r in (("clicks", r2), ("impressions", r3)):
            print(f"     {label}/day: test {float(norm(get('Results', f'B{r}'))):.1f} -> {float(norm(get('Results', f'C{r}'))):.1f} "
                  f"({float(norm(get('Results', f'D{r}'))):+.1%}), control {float(norm(get('Results', f'E{r}'))):.1f} -> "
                  f"{float(norm(get('Results', f'F{r}'))):.1f} ({float(norm(get('Results', f'G{r}'))):+.1%}), "
                  f"DiD {float(norm(get('Results', f'H{r}'))) * 100:+.1f} pts, extra/day {float(norm(get('Results', f'I{r}'))):+.1f}")
            print(f"       read-out: {norm(get('Results', f'K{r}'))}")
        print(f"     position DiD {float(norm(get('Results', f'H{r4}'))):+.2f}: {norm(get('Results', f'I{r4}'))}")
        print(f"     links read-out: {norm(get('Results', f'H{r1}'))}")
    for c in range(4, 12):
        print(f"  {norm(get('Results', f'A{c}'))}: {norm(get('Results', f'B{c}'))}")
    flagged = [(bt.P0 + n, norm(get('Pages', f'T{bt.P0 + n}'))) for n in range(len(pages))]
    print("  Flags on Pages:")
    for r, fl in flagged:
        if fl:
            print(f"    row {r}: {fl}")
    sys.exit(1 if (fails or errors) else 0)


if __name__ == "__main__":
    main()
