"""Shopify bulk internal-link editor (MLforSEO).

Writes approved rows from an internal-link menu into Shopify product descriptions, collection
descriptions and blog articles through the GraphQL Admin API. Dry run by default.

    export    bulk-export every product, collection and article body (bulkOperationRunQuery)
    apply     link the first plain-text mention of each approved anchor; show the diff; --write saves
    rollback  restore the bodies from the backups that `apply --write` took; --write restores

Command line (the notebook calls the same functions):

    python shopify_link_editor.py apply --sample                                   # mock store, no key
    python shopify_link_editor.py apply --shop your-store --menu link_menu.csv     # dry run on your store
    python shopify_link_editor.py apply --shop your-store --menu link_menu.csv --write --limit 10
    python shopify_link_editor.py rollback --shop your-store                       # dry run
    python shopify_link_editor.py rollback --shop your-store --run 2026-12-05T10 --write

Credentials come from the environment, never from a file in this folder:
    SHOPIFY_ADMIN_TOKEN                          an Admin API access token you already have, or
    SHOPIFY_CLIENT_ID + SHOPIFY_CLIENT_SECRET    a Dev Dashboard app (client credentials grant, 24-hour tokens)

Built against the GraphQL Admin API 2026-10 docs (productUpdate, collectionUpdate, articleUpdate,
bulkOperationRunQuery, bulkOperation). Tested on mocked responses shaped like the documented ones;
the live calls have not been run against a store. Lazarina Stoy, MLforSEO. MIT licence.
"""
from __future__ import annotations

import argparse
import copy
import csv
import difflib
import glob
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import pandas as pd
import requests

API_VERSION = "2026-10"
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DIR = os.path.join(HERE, "sample_data")
UA = {"User-Agent": "mlforseo-shopify-link-editor/1.0"}

# One entry per content type: which connection exports it, which field holds the HTML,
# and which mutation writes it back.
TYPES = {
    "product": {"connection": "products", "field": "descriptionHtml", "mutation": "productUpdate"},
    "collection": {"connection": "collections", "field": "descriptionHtml", "mutation": "collectionUpdate"},
    "article": {"connection": "articles", "field": "body", "mutation": "articleUpdate"},
}

EXPORT_QUERIES = {
    "product": "{ products { edges { node { id handle title descriptionHtml updatedAt } } } }",
    "collection": "{ collections { edges { node { id handle title descriptionHtml updatedAt } } } }",
    "article": "{ articles { edges { node { id handle title body updatedAt blog { handle } } } } }",
}

RUN_EXPORT = """mutation RunExport($query: String!) {
  bulkOperationRunQuery(query: $query) {
    bulkOperation { id status type }
    userErrors { field message code }
  }
}"""

POLL_EXPORT = """query PollExport($id: ID!) {
  bulkOperation(id: $id) { id status errorCode createdAt completedAt objectCount fileSize url partialDataUrl }
}"""

READ_ONE = {
    "product": "query ProductBody($id: ID!) { product(id: $id) { id handle descriptionHtml updatedAt } }",
    "collection": "query CollectionBody($id: ID!) { collection(id: $id) { id handle descriptionHtml updatedAt } }",
    "article": "query ArticleBody($id: ID!) { article(id: $id) { id handle body updatedAt } }",
}

WRITE_ONE = {
    "product": """mutation ProductUpdateBody($product: ProductUpdateInput!) {
  productUpdate(product: $product) { product { id handle updatedAt } userErrors { field message } }
}""",
    "collection": """mutation CollectionUpdateBody($collection: CollectionUpdateInput!) {
  collectionUpdate(collection: $collection) { collection { id handle updatedAt } userErrors { field message } }
}""",
    "article": """mutation ArticleUpdateBody($id: ID!, $article: ArticleUpdateInput!) {
  articleUpdate(id: $id, article: $article) { article { id handle updatedAt } userErrors { code field message } }
}""",
}


def write_variables(kind: str, gid: str, html: str) -> dict:
    """The variables each mutation expects (shapes from the 2026-10 reference)."""
    if kind == "product":
        return {"product": {"id": gid, "descriptionHtml": html}}
    if kind == "collection":
        return {"collection": {"id": gid, "descriptionHtml": html}}
    return {"id": gid, "article": {"body": html}}


class ShopifyError(RuntimeError):
    pass


# --------------------------------------------------------------------------------------------
# 1. Talking to Shopify
# --------------------------------------------------------------------------------------------
def client_credentials_token(shop: str, client_id: str, client_secret: str) -> str:
    """Exchange a Dev Dashboard app's client ID and secret for an Admin API token (valid 24 hours).
    Works only when the app and the store are in the same Shopify organisation."""
    r = requests.post(f"https://{shop}.myshopify.com/admin/oauth/access_token",
                      headers={"Content-Type": "application/x-www-form-urlencoded", **UA},
                      data={"grant_type": "client_credentials", "client_id": client_id,
                            "client_secret": client_secret}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


class ShopifyAdmin:
    """A small GraphQL Admin API client: pins the API version, reads userErrors-free errors,
    and slows down when the cost bucket runs low."""

    def __init__(self, shop: str, token: str, api_version: str = API_VERSION, min_available: int = 200):
        shop = shop.replace("https://", "").replace(".myshopify.com", "").strip("/")
        self.shop = shop
        self.endpoint = f"https://{shop}.myshopify.com/admin/api/{api_version}/graphql.json"
        self.headers = {"Content-Type": "application/json", "X-Shopify-Access-Token": token, **UA}
        self.min_available = min_available
        self.last_cost = None

    def graphql(self, query: str, variables: dict | None = None) -> dict:
        for attempt in range(6):
            r = requests.post(self.endpoint, json={"query": query, "variables": variables or {}},
                              headers=self.headers, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()
            payload = r.json()
            errors = payload.get("errors") or []
            if any((e.get("extensions") or {}).get("code") == "THROTTLED" for e in errors):
                time.sleep(2 ** attempt)
                continue
            if errors:
                raise ShopifyError(json.dumps(errors)[:500])
            self._respect_throttle(payload)
            return payload["data"]
        raise ShopifyError("Gave up after repeated throttling or server errors.")

    def _respect_throttle(self, payload: dict):
        """Every response carries the bucket state under extensions.cost.throttleStatus."""
        cost = (payload.get("extensions") or {}).get("cost") or {}
        self.last_cost = cost
        status = cost.get("throttleStatus") or {}
        available, rate = status.get("currentlyAvailable"), status.get("restoreRate") or 50
        if available is not None and available < self.min_available:
            time.sleep((self.min_available - available) / rate)

    def download(self, url: str) -> str:
        r = requests.get(url, timeout=300, headers=UA)
        r.raise_for_status()
        return r.text


class MockShopify:
    """Stands in for a store in sample mode. It answers the same operations with responses built
    from the documented shapes in sample_data/responses/, keeps the bodies in memory, and
    changes updatedAt on every write, like Shopify does. Nothing leaves your computer."""

    def __init__(self, sample_dir: str = SAMPLE_DIR):
        self.dir = sample_dir
        self.shop = "mlfs-demo-tea"
        self.templates = {os.path.splitext(f)[0]: json.load(open(os.path.join(sample_dir, "responses", f)))
                          for f in os.listdir(os.path.join(sample_dir, "responses")) if f.endswith(".json")}
        self.store = {}
        for kind in TYPES:
            with open(os.path.join(sample_dir, f"export_{TYPES[kind]['connection']}.jsonl"), encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        node = json.loads(line)
                        self.store[node["id"]] = {"kind": kind, **node}
        self.clock = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)
        self.ops = {}
        self.calls = []
        self.last_cost = None

    def _tick(self) -> str:
        self.clock = self.clock.replace(second=0) + pd.Timedelta(minutes=1)
        return self.clock.strftime("%Y-%m-%dT%H:%M:%SZ")

    def _respond(self, name: str, data: dict) -> dict:
        payload = copy.deepcopy(self.templates[name])
        payload["data"] = data
        self.last_cost = payload.get("extensions", {}).get("cost")
        return payload["data"]

    def graphql(self, query: str, variables: dict | None = None) -> dict:
        variables = variables or {}
        op = re.search(r"(?:query|mutation)\s+(\w+)", query).group(1)
        self.calls.append(op)
        if op == "RunExport":
            kind = next(k for k, q in EXPORT_QUERIES.items() if q == variables["query"])
            t = copy.deepcopy(self.templates["bulkOperationRunQuery"]["data"])
            op_id = f"gid://shopify/BulkOperation/72091821{len(self.ops)}"
            t["bulkOperationRunQuery"]["bulkOperation"]["id"] = op_id
            self.ops[op_id] = kind
            return self._respond("bulkOperationRunQuery", t)
        if op == "PollExport":
            kind = self.ops[variables["id"]]
            t = copy.deepcopy(self.templates["bulkOperation"]["data"])
            b = t["bulkOperation"]
            b["id"] = variables["id"]
            b["objectCount"] = str(sum(1 for v in self.store.values() if v["kind"] == kind))
            b["url"] = f"mock://{TYPES[kind]['connection']}"
            return self._respond("bulkOperation", t)
        if op in ("ProductBody", "CollectionBody", "ArticleBody"):
            kind = op.replace("Body", "").lower()
            node = self.store.get(variables["id"])
            field = TYPES[kind]["field"]
            data = {kind: None if node is None else
                    {"id": node["id"], "handle": node["handle"], field: node[field], "updatedAt": node["updatedAt"]}}
            return self._respond(kind, data)
        if op in ("ProductUpdateBody", "CollectionUpdateBody", "ArticleUpdateBody"):
            kind = op.replace("UpdateBody", "").lower()
            if kind == "article":
                gid, html = variables["id"], variables["article"]["body"]
            else:
                gid, html = variables[kind]["id"], variables[kind]["descriptionHtml"]
            node = self.store[gid]
            node[TYPES[kind]["field"]] = html
            node["updatedAt"] = self._tick()
            mutation = TYPES[kind]["mutation"]
            data = {mutation: {kind: {"id": gid, "handle": node["handle"], "updatedAt": node["updatedAt"]},
                               "userErrors": []}}
            return self._respond(mutation, data)
        raise ShopifyError(f"The mock store doesn't know the operation {op}")

    def download(self, url: str) -> str:
        """The JSONL a real bulk operation would give you, built from the current in-memory store."""
        conn = url.replace("mock://", "")
        kind = next(k for k, t in TYPES.items() if t["connection"] == conn)
        lines = []
        for node in self.store.values():
            if node["kind"] == kind:
                lines.append(json.dumps({k: v for k, v in node.items() if k != "kind"}, ensure_ascii=False))
        return "\n".join(lines) + "\n"

    def simulate_edit(self, gid: str, extra_html: str):
        """Pretend a colleague edited this item in the admin after your write (for the rollback demo)."""
        node = self.store[gid]
        node[TYPES[node["kind"]]["field"]] += extra_html
        node["updatedAt"] = self._tick()


# --------------------------------------------------------------------------------------------
# 2. Export every body with bulk operations
# --------------------------------------------------------------------------------------------
def export_bodies(client, kinds=("product", "collection", "article"), poll_every: float = 5, timeout: float = 1800,
                  out_csv: str | None = None) -> pd.DataFrame:
    """Start one bulk query per content type (a bulk query takes a single top-level connection;
    API 2026-01+ lets an app run up to five at once), poll each until COMPLETED, download the JSONL."""
    running = {}
    for kind in kinds:
        data = client.graphql(RUN_EXPORT, {"query": EXPORT_QUERIES[kind]})["bulkOperationRunQuery"]
        if data["userErrors"]:
            raise ShopifyError(f"Could not start the {kind} export: {data['userErrors']}")
        running[kind] = data["bulkOperation"]["id"]
    rows, started = [], time.time()
    while running:
        for kind, op_id in list(running.items()):
            op = client.graphql(POLL_EXPORT, {"id": op_id})["bulkOperation"]
            if op["status"] in ("CREATED", "RUNNING"):
                continue
            del running[kind]
            if op["status"] != "COMPLETED":
                raise ShopifyError(f"The {kind} export ended as {op['status']} ({op.get('errorCode')}).")
            if not op.get("url"):                          # no results: Shopify returns url null
                continue
            for line in client.download(op["url"]).splitlines():
                if not line.strip():
                    continue
                node = json.loads(line)
                if "__parentId" in node:                   # nested connection rows (none in these queries)
                    continue
                rows.append(node_to_row(kind, node))
        if running:
            if time.time() - started > timeout:
                raise ShopifyError(f"Exports still running after {timeout} s: {list(running)}")
            time.sleep(poll_every)
    df = pd.DataFrame(rows, columns=["type", "id", "handle", "title", "path", "html", "updated_at"])
    if out_csv:
        df.to_csv(out_csv, index=False)
    return df


def node_to_row(kind: str, node: dict) -> dict:
    field = TYPES[kind]["field"]
    if kind == "product":
        path = f"/products/{node['handle']}"
    elif kind == "collection":
        path = f"/collections/{node['handle']}"
    else:
        path = f"/blogs/{(node.get('blog') or {}).get('handle', '')}/{node['handle']}"
    return {"type": kind, "id": node["id"], "handle": node["handle"], "title": node.get("title", ""),
            "path": path.lower(), "html": node.get(field) or "", "updated_at": node.get("updatedAt", "")}


# --------------------------------------------------------------------------------------------
# 3. Matching menu rows to store content
# --------------------------------------------------------------------------------------------
LOCALE = re.compile(r"^/[a-z]{2}(?:-[a-z]{2})?(?=/(?:products|collections|blogs|pages)/)")


def store_path(url: str) -> str:
    """The path that identifies a page: lower case, no trailing slash, no market/locale prefix,
    and /collections/<x>/products/<handle> folded into the canonical /products/<handle>."""
    path = urlparse(str(url).strip()).path.lower().rstrip("/") or "/"
    path = LOCALE.sub("", path)
    m = re.match(r"^/collections/[^/]+(/products/[^/]+)$", path)
    return m.group(1) if m else path


def approved_rows(menu: pd.DataFrame) -> pd.DataFrame:
    return menu[menu["status"].astype(str).str.strip().str.lower().eq("approved")]


# --------------------------------------------------------------------------------------------
# 4. Inserting a link safely
# --------------------------------------------------------------------------------------------
BLOCK = re.compile(r"<(p|li)(\s[^>]*)?>.*?</\1>", flags=re.S | re.I)
NO_LINK_INSIDE = ("a", "code", "button", "h1", "h2", "h3", "h4", "h5", "h6")
HREF = re.compile(r"""href\s*=\s*["']([^"']+)["']""", flags=re.I)


def links_to(html: str, target_path: str) -> bool:
    """True if the body already links to the target, relative or absolute, any host of the store."""
    return any(store_path(h) == target_path for h in HREF.findall(html) if not h.startswith(("#", "mailto:", "tel:")))


def insert_link(html: str, anchor: str, href: str):
    """Link the first plain-text mention of `anchor` inside a <p> or <li>. Never inside an existing
    link, code, a button or a heading. Returns (new_html, inserted?)."""
    # whole words only: a hyphen counts as part of a word, so "genmaicha" never links inside "genmaicha-style"
    pat = re.compile(r"(?<![\w-])" + re.escape(anchor) + r"(?![\w-])", flags=re.I)
    for m in BLOCK.finditer(html):
        parts = re.split(r"(<[^>]+>)", m.group(0))
        depth = 0
        for k, part in enumerate(parts):
            if part.startswith("<"):
                tag = re.match(r"</?\s*([a-zA-Z0-9]+)", part)
                if tag and tag.group(1).lower() in NO_LINK_INSIDE and not part.endswith("/>"):
                    depth += -1 if part.startswith("</") else 1
                continue
            if depth == 0:
                hit = pat.search(part)
                if hit:
                    parts[k] = part[:hit.start()] + f'<a href="{href}">{hit.group(0)}</a>' + part[hit.end():]
                    return html[:m.start()] + "".join(parts) + html[m.end():], True
    return html, False


def plan_changes(menu: pd.DataFrame, bodies: pd.DataFrame) -> tuple[list, pd.DataFrame]:
    """Dry run. Returns (changes, results): one change per store item with every approved row for it
    applied in order, and one result line per approved menu row."""
    by_path = {p: r for p, r in zip(bodies["path"], bodies.to_dict("records"))}
    changes, results = {}, []
    for idx, row in approved_rows(menu).iterrows():
        src, tgt = store_path(row["source_url"]), store_path(row["target_url"])
        base = {"menu_row": idx, "source_url": row["source_url"], "target_url": row["target_url"], "anchor": row["anchor"]}
        item = by_path.get(src)
        if item is None:
            why = ("not covered: only products, collections and blog articles"
                   if not src.startswith(("/products/", "/collections/", "/blogs/")) else "not found in the export")
            results.append({**base, "result": why})
            continue
        ch = changes.setdefault(item["id"], {"item": item, "before": item["html"], "after": item["html"], "rows": []})
        base.update({"type": item["type"], "id": item["id"]})
        if tgt == src:
            results.append({**base, "result": "skipped (links to itself)"})
            continue
        if links_to(ch["after"], tgt):
            results.append({**base, "result": "skipped (already links to the target)"})
            continue
        new, ok = insert_link(ch["after"], str(row["anchor"]), tgt)
        if ok:
            ch["after"] = new
            ch["rows"].append(idx)
            results.append({**base, "result": "would insert"})
        else:
            results.append({**base, "result": "skipped (anchor not found as plain text in a paragraph or list item)"})
    changes = [c for c in changes.values() if c["after"] != c["before"]]
    return changes, pd.DataFrame(results)


def diff_text(change: dict) -> str:
    item = change["item"]
    lines = difflib.unified_diff(item["html"].splitlines(), change["after"].splitlines(), lineterm="", n=0)
    return f"=== {item['path']} ({item['type']} {item['id'].rsplit('/', 1)[-1]}) ===\n" + "\n".join(list(lines)[2:])


# --------------------------------------------------------------------------------------------
# 5. Writing, with a backup first and a log that only grows
# --------------------------------------------------------------------------------------------
def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_one(client, kind: str, gid: str) -> dict | None:
    node = client.graphql(READ_ONE[kind], {"id": gid})[kind]
    if node is None:
        return None
    return {"id": node["id"], "handle": node["handle"], "html": node[TYPES[kind]["field"]], "updated_at": node["updatedAt"]}


def write_one(client, kind: str, gid: str, html: str) -> dict:
    """Send the new body. A 200 response can still carry userErrors and save nothing: check them."""
    data = client.graphql(WRITE_ONE[kind], write_variables(kind, gid, html))[TYPES[kind]["mutation"]]
    if data["userErrors"]:
        raise ShopifyError("; ".join(f"{e.get('field')}: {e.get('message')}" for e in data["userErrors"]))
    return data[kind]


def save_backup(backup_dir, shop, item, current, run_at, sub="") -> str:
    folder = os.path.join(backup_dir, sub) if sub else backup_dir
    os.makedirs(folder, exist_ok=True)
    num = item["id"].rsplit("/", 1)[-1]
    path = os.path.join(folder, f"{item['type']}-{num}-{run_at.replace(':', '').replace('-', '')}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"shop": shop, "type": item["type"], "id": item["id"], "handle": current["handle"],
                   "path": item["path"], "field": TYPES[item["type"]]["field"], "html": current["html"],
                   "updated_at_before": current["updated_at"], "run_at": run_at}, f, indent=2, ensure_ascii=False)
    return path


def append_log(log_path: str, entries: list):
    if not entries:
        return
    new = pd.DataFrame(entries, dtype=object)
    if os.path.exists(log_path):
        new = pd.concat([pd.read_csv(log_path, dtype=str, keep_default_na=False), new], ignore_index=True)
    new.to_csv(log_path, index=False)


def apply_changes(client, menu_path: str, changes: list, results: pd.DataFrame, write: bool = False,
                  limit: int | None = None, backup_dir: str = "backups", log_path: str = "apply_log.csv") -> pd.DataFrame:
    """Dry run unless write=True. With write: re-read each item, skip it if it changed since the
    export, back it up, send the mutation, record the new updatedAt, and mark the menu rows applied."""
    run_at = utc_now()
    results = results.copy()
    results["mode"], results["run_at"], results["shop"] = ("write" if write else "dry run"), run_at, client.shop
    results["backup_file"], results["updated_at_after"] = "", ""
    applied_rows, written = [], 0
    for ch in changes:
        item = ch["item"]
        mask = results["menu_row"].isin(ch["rows"])
        if not write:
            continue
        if limit is not None and written >= limit:
            results.loc[mask, "result"] = "not written (over --limit for this run)"
            continue
        current = read_one(client, item["type"], item["id"])
        if current is None:
            results.loc[mask, "result"] = "skipped (no longer exists)"
            continue
        if current["updated_at"] != item["updated_at"]:
            results.loc[mask, "result"] = "skipped (edited since the export: export again and re-check the diff)"
            continue
        backup = save_backup(backup_dir, client.shop, item, current, run_at)
        try:
            saved = write_one(client, item["type"], item["id"], ch["after"])
        except (ShopifyError, requests.RequestException) as e:
            results.loc[mask, "result"] = f"write failed: {str(e)[:120]}"
            results.loc[mask, "backup_file"] = backup
            continue
        with open(backup, encoding="utf-8") as f:
            b = json.load(f)
        b["updated_at_after"] = saved["updatedAt"]          # rollback checks nobody edited it since
        with open(backup, "w", encoding="utf-8") as f:
            json.dump(b, f, indent=2, ensure_ascii=False)
        results.loc[mask, ["result", "backup_file", "updated_at_after"]] = ["inserted", backup, saved["updatedAt"]]
        applied_rows += ch["rows"]
        written += 1
    append_log(log_path, results.drop(columns=["menu_row"]).to_dict("records"))
    if write and applied_rows:
        menu = pd.read_csv(menu_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        shutil.copy2(menu_path, menu_path + ".bak")
        if "applied_at" not in menu.columns:
            menu["applied_at"] = ""
        menu.loc[applied_rows, "status"] = "applied"
        menu.loc[applied_rows, "applied_at"] = run_at[:10]
        menu.to_csv(menu_path, index=False)
    return results


# --------------------------------------------------------------------------------------------
# 6. Rollback
# --------------------------------------------------------------------------------------------
def rollback(client, backup_dir: str = "backups", ids: list | None = None, run: str | None = None,
             write: bool = False, force: bool = False) -> pd.DataFrame:
    """Restore the newest backup per item (or only the ids / run you name). Dry run unless write=True.
    Skips items edited after your write unless force=True. Saves the current body first."""
    latest = {}
    for path in sorted(glob.glob(os.path.join(backup_dir, "*.json"))):
        b = json.load(open(path, encoding="utf-8"))
        if b.get("shop") != client.shop:
            continue                                           # never restore one store's content into another
        if ids and b["id"] not in ids and b["id"].rsplit("/", 1)[-1] not in ids:
            continue
        if run and not b["run_at"].startswith(run):
            continue
        if b["id"] not in latest or b["run_at"] > latest[b["id"]][1]["run_at"]:
            latest[b["id"]] = (path, b)
    out, now = [], utc_now()
    for gid, (path, b) in latest.items():
        row = {"type": b["type"], "id": gid, "path": b["path"], "backup_file": path}
        current = read_one(client, b["type"], gid)
        if current is None:
            out.append({**row, "result": "skipped (no longer exists)"})
            continue
        if current["html"] == b["html"]:
            out.append({**row, "result": "already matches the backup"})
            continue
        if b.get("updated_at_after") and current["updated_at"] != b["updated_at_after"] and not force:
            out.append({**row, "result": f"SKIPPED: edited since the links went in ({current['updated_at']}); "
                                         "check by hand or use force"})
            continue
        if not write:
            out.append({**row, "result": "would restore (dry run)"})
            continue
        item = {"type": b["type"], "id": gid, "path": b["path"]}
        save_backup(backup_dir, client.shop, item, current, now, sub="before-rollback")
        write_one(client, b["type"], gid, b["html"])
        out.append({**row, "result": "restored"})
    return pd.DataFrame(out, columns=["type", "id", "path", "backup_file", "result"])


# --------------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------------
def make_client(args):
    if args.sample:
        return MockShopify()
    if not args.shop:
        sys.exit("Give --shop (your myshopify subdomain), or --sample to try the mock store.")
    token = os.environ.get("SHOPIFY_ADMIN_TOKEN")
    if not token:
        cid, secret = os.environ.get("SHOPIFY_CLIENT_ID"), os.environ.get("SHOPIFY_CLIENT_SECRET")
        if not (cid and secret):
            sys.exit("Set SHOPIFY_ADMIN_TOKEN, or SHOPIFY_CLIENT_ID and SHOPIFY_CLIENT_SECRET.")
        token = client_credentials_token(args.shop, cid, secret)
    return ShopifyAdmin(args.shop, token, args.api_version)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("export", "apply", "rollback"):
        p = sub.add_parser(name)
        p.add_argument("--shop", help="your-store (the myshopify.com subdomain)")
        p.add_argument("--sample", action="store_true", help="use the mock store in sample_data/")
        p.add_argument("--api-version", default=API_VERSION)
        p.add_argument("--backup-dir", default="backups")
        if name == "apply":
            p.add_argument("--menu", help="link menu CSV (Lab 3.8 columns)")
            p.add_argument("--write", action="store_true", help="save the changes (default: dry run)")
            p.add_argument("--limit", type=int, help="write at most this many items in this run")
            p.add_argument("--log", default="apply_log.csv")
        if name == "rollback":
            p.add_argument("--ids", help="comma-separated item ids (numeric or gid)")
            p.add_argument("--run", help="only backups from this run (start of its timestamp)")
            p.add_argument("--write", action="store_true")
            p.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    client = make_client(args)
    if args.cmd == "export":
        df = export_bodies(client, out_csv="store_bodies.csv")
        print(df.groupby("type").size().to_string(), "\nSaved store_bodies.csv")
    elif args.cmd == "apply":
        menu_path = args.menu or os.path.join(SAMPLE_DIR, "link_menu_shopify_sample.csv")
        if args.sample and not args.menu:                       # never change the sample file itself
            shutil.copy2(menu_path, "link_menu_sample_copy.csv")
            menu_path = "link_menu_sample_copy.csv"
        menu = pd.read_csv(menu_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        bodies = export_bodies(client, poll_every=0 if args.sample else 5)
        changes, results = plan_changes(menu, bodies)
        for ch in changes:
            print(diff_text(ch) + "\n")
        res = apply_changes(client, menu_path, changes, results, write=args.write, limit=args.limit,
                            backup_dir=args.backup_dir, log_path=args.log)
        print(res["result"].value_counts().to_string())
        print(f"\n{'Wrote changes' if args.write else 'Dry run only, nothing saved'}. Log: {args.log}")
    else:
        ids = [s.strip() for s in (args.ids or "").split(",") if s.strip()]
        res = rollback(client, args.backup_dir, ids or None, args.run, args.write, args.force)
        print(res.to_string(index=False) if len(res) else "No backups match.")


if __name__ == "__main__":
    main()
