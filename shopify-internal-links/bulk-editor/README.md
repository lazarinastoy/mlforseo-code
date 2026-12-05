# Shopify bulk internal-link editor (Colab)

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/lazarinastoy/mlforseo-code/blob/main/shopify-internal-links/bulk-editor/shopify_bulk_link_editor.ipynb)

Writes approved internal links into the exact sentences of Shopify **product descriptions**, **collection descriptions** and **blog articles**, through the GraphQL Admin API. You give it a link menu (one row per link: source page, anchor, target); it exports every body, shows you each change as a diff, and only saves when you say so, with a backup, a log and a rollback.

Part of [`shopify-internal-links`](../README.md). Pairs with the MLforSEO guide [Shopify internal linking: where links live and how to add them](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/shopify-internal-linking/).

## What it does

1. **Exports** every product, collection and article body with three bulk queries (`bulkOperationRunQuery`, one per type; it polls `bulkOperation(id:)` and downloads the JSONL).
2. **Reads your link menu** and keeps only rows with `status = approved`.
3. **Dry run** (the default): for each row it finds the item by URL (`/products/…`, `/collections/…`, `/blogs/<blog>/…`; market prefixes and collection-scoped product URLs are folded into the canonical path) and links the **first plain-text mention** of the anchor inside a paragraph or list item. Never inside an existing link, a heading, a button or code; never a page to itself; skipped if the page already links to the target. Links are written as short paths (`/products/handle`).
4. **Write** (`WRITE = True` in the notebook, `--write` on the command line): re-reads each item and skips it if it was edited after the export, saves a backup, sends `productUpdate` / `collectionUpdate` / `articleUpdate`, checks `userErrors` (a 200 response can still save nothing), records the new `updatedAt`, appends to the log and marks the menu rows `applied` with a date. `LIMIT` / `--limit` keeps batches small.
5. **Rollback**: restores the newest backup per item, or only the items or run you name. Dry run unless you say write. It saves the current body first and won't overwrite an item someone edited after your links went in, unless you force it.

## The link menu

The Lab 3.8 columns from the course *AI-powered Internal Linking Audit and Automation*:

```
batch_id, generated_at, status, source_url, target_url, anchor, priority_score, rationale, similarity, qa_flags
```

Only `status`, `source_url`, `target_url` and `anchor` are used. `sample_data/link_menu_shopify_sample.csv` is a 14-row example for a mock tea shop.

## Run it

**Sample mode, no store, no key:** open the notebook in Colab and run all cells with `USE_SAMPLE = True`. Every step runs against a mock store built from `sample_data/`, including a write and a rollback. Or locally:

```bash
pip install -r requirements.txt
python shopify_link_editor.py apply --sample             # dry run on the mock store
python shopify_link_editor.py apply --sample --write     # writes to the in-memory mock only
python test_shopify_link_editor.py                       # 16 offline tests
```

**Your store:** you need an app installed on the store with the Admin API scopes `read_products`, `write_products` (products and collections) and `read_content`, `write_content` (blog articles). Then either:

- `SHOPIFY_ADMIN_TOKEN`: an Admin API access token you already have, or
- `SHOPIFY_CLIENT_ID` and `SHOPIFY_CLIENT_SECRET`: a Dev Dashboard app's credentials. The notebook exchanges them for a token with the client credentials grant (tokens last 24 hours). Shopify only allows this when the app and the store are in the same organisation.

In Colab, add them as secrets (key icon); locally, as environment variables. Never in a file.

```bash
export SHOPIFY_ADMIN_TOKEN=...            # or SHOPIFY_CLIENT_ID and SHOPIFY_CLIENT_SECRET
python shopify_link_editor.py apply --shop your-store --menu link_menu.csv                     # dry run
python shopify_link_editor.py apply --shop your-store --menu link_menu.csv --write --limit 10
python shopify_link_editor.py rollback --shop your-store                                       # dry run
python shopify_link_editor.py rollback --shop your-store --run 2026-12-05T10 --write
```

Start on a development store or with two or three items. The Admin API is free to call. It is rate-limited by query cost (on the Standard plan the bucket refills at 100 points a second and a mutation costs 10); the client reads the throttle status on every response and pauses when it runs low.

## What you get

| File | What's in it |
|---|---|
| `store_bodies.csv` | The export: type, id, handle, title, path, HTML, `updatedAt` |
| `backups/` | One JSON per item, saved before it was changed, with `updated_at_after` for the rollback check |
| `backups/before-rollback/` | What a rollback replaced, so even the undo has an undo |
| `apply_log.csv` | Every row of every run, dry runs included. It only grows |
| your menu | Rows that went in become `applied` with `applied_at`; the previous file is kept as `.bak` |
| `link_run_report.csv` | This run's results |

In the sample run, 12 approved rows give 8 links in 6 items; 2 anchors are skipped (one only appears on a button, one isn't in the text), 1 row is skipped because the page already links to the target, and 1 is a Shopify page, which this editor doesn't cover. After a simulated edit by a colleague, rollback restores 5 items and refuses the edited one.

## Limits

- Covers product descriptions, collection descriptions and blog articles. Shopify **pages** aren't included; link those in the admin.
- Only links inside `<p>` and `<li>`. Descriptions pasted as loose text or `<div>`/`<span>` with line breaks have no paragraph to link in: the row is skipped and says so.
- One link per row, on the first plain mention. It doesn't rewrite anchors or remove links.
- Translations (Translate & Adapt or other translation apps) are stored separately and aren't touched.
- **Tested on mocked responses only.** The mock answers with the shapes in Shopify's GraphQL Admin API 2026-10 reference (`sample_data/responses/`). The live calls follow the same docs but have not been run against a real store.

Lazarina Stoy, [MLforSEO](https://www.mlforseo.com/). MIT licence.
