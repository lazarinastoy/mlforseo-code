#!/usr/bin/env python3
"""Merge the per-query Excel files from the no-code SerpApi app into three tidy files.

The free no-code SerpApi app (Google search results scraper) downloads one Excel file per search query.
Each file has the organic results on one sheet, People Also Ask ("related questions") on another, related
searches on a third, and the search information on a fourth. That is neat to look at but awkward for
keyword research, so this script:

  1. takes the seed keyword from each file (the query on the search information sheet, else the file name),
  2. stacks every organic results sheet into one table, every related questions sheet into another
     and every related searches sheet into a third, each row tagged with its seed keyword and source file,
  3. writes all_organic_results.csv, all_related_questions.csv and all_related_searches.csv
     (and, with --xlsx, one serpapi_merged.xlsx with a tab each) into the same folder.

Usage (from a terminal):
    python merge_serpapi_exports.py                    # the folder you're in (or this script's folder)
    python merge_serpapi_exports.py path/to/download   # a specific folder
    python merge_serpapi_exports.py --xlsx             # also write one Excel workbook
    python merge_serpapi_exports.py --strip-prefix "google-search-"   # remove a fixed file-name prefix

Requires pandas and openpyxl:  pip install pandas openpyxl
Companion to the MLforSEO Semantic ML-enabled Keyword Research course (Practical/Lab: How to work with
DataForSEO for SERP collection). By Lazarina Stoy, MLforSEO. MIT licence.
"""
import argparse
import glob
import os
import re
import sys

import pandas as pd

# Which sheet goes where. Sheet names are matched loosely (lower case, any punctuation), so small
# changes in the app's naming still land in the right table.
TABLES = {
    'organic_results': ('organic',),
    'related_questions': ('related question', 'people also ask', 'questions'),
    'related_searches': ('related search',),
}
INFO_SHEET = ('search information', 'search info', 'search parameters', 'search metadata')
QUERY_FIELDS = ('q', 'query', 'search query', 'search_query', 'keyword')
OUTPUT_PREFIX = 'all_'
WORKBOOK = 'serpapi_merged.xlsx'


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', str(s).lower()).strip()


def keyword_from_name(path, strip_prefix=''):
    stem = os.path.splitext(os.path.basename(path))[0]
    if strip_prefix and stem.lower().startswith(strip_prefix.lower()):
        stem = stem[len(strip_prefix):]
    stem = re.sub(r'[_\-+]+', ' ', stem)
    stem = re.sub(r'\s*\(\d+\)$', '', stem)  # "keyword (1)" from repeated downloads
    return re.sub(r'\s+', ' ', stem).strip()


def query_from_info(df):
    """The query on the search information sheet: a 'q'/'query' column, or a key/value row."""
    if df is None or df.empty:
        return ''
    cols = {norm(c): c for c in df.columns}
    for f in QUERY_FIELDS:
        if f in cols:
            v = df[cols[f]].dropna()
            if len(v):
                return str(v.iloc[0]).strip()
    if df.shape[1] >= 2:  # two-column key/value layout
        for _, row in df.iterrows():
            if norm(row.iloc[0]) in QUERY_FIELDS and pd.notna(row.iloc[1]):
                return str(row.iloc[1]).strip()
    return ''


def which_table(sheet):
    n = norm(sheet)
    for table, keys in TABLES.items():
        if any(k in n for k in keys):
            return table
    return None


def find_files(folder):
    files = []
    for ext in ('*.xlsx', '*.xls'):
        files += glob.glob(os.path.join(folder, ext))
    return sorted(f for f in files
                  if not os.path.basename(f).startswith(('~$', '.', OUTPUT_PREFIX))
                  and os.path.basename(f) != WORKBOOK)


def merge(folder, strip_prefix=''):
    files = find_files(folder)
    if not files:
        sys.exit(f'No Excel files found in {folder}. Put this script in the folder you downloaded from the app, '
                 'or pass the folder as an argument.')
    parts = {t: [] for t in TABLES}
    skipped = []
    for path in files:
        try:
            sheets = pd.read_excel(path, sheet_name=None)
        except Exception as e:  # a corrupt or half-downloaded file shouldn't stop the run
            skipped.append(f'{os.path.basename(path)} ({e.__class__.__name__})')
            continue
        info = next((df for name, df in sheets.items() if any(k in norm(name) for k in INFO_SHEET)), None)
        seed = query_from_info(info) or keyword_from_name(path, strip_prefix)
        for name, df in sheets.items():
            table = which_table(name)
            if table is None or df.empty:
                continue
            df = df.dropna(how='all')
            df.insert(0, 'source_file', os.path.basename(path))
            df.insert(0, 'seed_keyword', seed)
            parts[table].append(df)
    merged = {t: (pd.concat(p, ignore_index=True, sort=False) if p else pd.DataFrame(columns=['seed_keyword', 'source_file']))
              for t, p in parts.items()}
    return files, merged, skipped


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('folder', nargs='?', help='folder with the downloaded Excel files (default: here)')
    ap.add_argument('--xlsx', action='store_true', help='also write serpapi_merged.xlsx with one tab per table')
    ap.add_argument('--strip-prefix', default='', help='fixed text to remove from the start of each file name')
    a = ap.parse_args()

    folder = a.folder
    if not folder:  # the lesson's setup: the script sits in the download folder
        here = os.getcwd()
        folder = here if find_files(here) else os.path.dirname(os.path.abspath(__file__))
    files, merged, skipped = merge(folder, a.strip_prefix)

    for table, df in merged.items():
        out = os.path.join(folder, f'{OUTPUT_PREFIX}{table}.csv')
        df.to_csv(out, index=False, encoding='utf-8-sig')  # utf-8-sig opens cleanly in Excel
        print(f'{os.path.basename(out)}: {len(df)} rows from {df["seed_keyword"].nunique()} keywords')
    if a.xlsx:
        with pd.ExcelWriter(os.path.join(folder, WORKBOOK)) as xw:
            for table, df in merged.items():
                df.to_excel(xw, sheet_name=table[:31], index=False)
        print(f'{WORKBOOK}: one tab per table')
    print(f'Read {len(files) - len(skipped)} of {len(files)} files.')
    for s in skipped:
        print('  skipped:', s)


if __name__ == '__main__':
    main()
