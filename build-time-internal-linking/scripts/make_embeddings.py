#!/usr/bin/env python3
"""Write embeddings.json for the related-links score (optional).

Reads every Markdown file in a folder, embeds the title, description and body with a small
open sentence-transformers model, and writes {"slug": [numbers, ...]} to a JSON file that the
build reads. Run it when content changes (or in CI before the build); the build itself never
calls a model.

    pip install -r scripts/requirements.txt
    python scripts/make_embeddings.py --content examples/content/posts --out examples/content/embeddings.json

The slug is the file name without .md, which is what the examples use. If your slugs come
from front matter instead, pass --slug-field slug.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.S)


def read_page(path: Path, slug_field: str | None) -> tuple[str, str]:
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    m = FM.match(text)
    if m:
        body = m.group(2)
        for line in m.group(1).splitlines():
            kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
            if kv:
                meta[kv.group(1)] = kv.group(2).strip().strip("\"'")
    slug = meta.get(slug_field) if slug_field else None
    slug = slug or path.stem
    # Strip Markdown link URLs and code so they don't count as content.
    body = re.sub(r"```.*?```", " ", body, flags=re.S)
    body = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", body)
    doc = ". ".join(x for x in [meta.get("title", ""), meta.get("description", ""), body] if x)
    return slug, re.sub(r"\s+", " ", doc).strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--content", required=True, help="folder of .md/.mdx files (searched recursively)")
    ap.add_argument("--out", required=True, help="where to write embeddings.json")
    ap.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    ap.add_argument("--slug-field", default=None, help="front matter field to use as the slug")
    ap.add_argument("--decimals", type=int, default=5, help="round numbers to keep the file small")
    args = ap.parse_args()

    from sentence_transformers import SentenceTransformer  # imported late so --help is fast

    files = sorted(p for p in Path(args.content).rglob("*") if p.suffix in {".md", ".mdx"})
    if not files:
        raise SystemExit(f"No .md or .mdx files under {args.content}")
    pages = [read_page(p, args.slug_field) for p in files]
    model = SentenceTransformer(args.model)
    vectors = model.encode([doc for _, doc in pages], normalize_embeddings=True, show_progress_bar=False)
    out = {slug: [round(float(x), args.decimals) for x in vec] for (slug, _), vec in zip(pages, vectors)}
    Path(args.out).write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(out)} embeddings ({len(vectors[0])} dimensions, {args.model}) to {args.out}")


if __name__ == "__main__":
    main()
