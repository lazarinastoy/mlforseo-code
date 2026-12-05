"""Offline tests for shopify_link_editor.py. No store, no key:  python test_shopify_link_editor.py

The userErrors case uses a synthetic response in the documented shape (a 200 response whose
userErrors list is not empty); the message text is made up for the test.
"""
import json
import os
import shutil
import tempfile

import pandas as pd

import shopify_link_editor as sle

HERE = os.path.dirname(os.path.abspath(__file__))


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    return bool(cond)


def run():
    ok = True
    ins = sle.insert_link
    html = "<h2>Choosing a kyusu</h2>\n<p>A kyusu helps.</p>"
    new, done = ins(html, "kyusu", "/products/kyusu")
    ok &= check("skips the heading, links the paragraph", done and new.startswith("<h2>Choosing a kyusu</h2>")
                and '<p>A <a href="/products/kyusu">kyusu</a> helps.</p>' in new)
    new, done = ins('<p><a href="/x">green tea</a> and green tea</p>', "green tea", "/collections/g")
    ok &= check("never inside an existing link", done and new.endswith('and <a href="/collections/g">green tea</a></p>'))
    new, done = ins('<p><button>Shop whisks</button></p>', "whisks", "/products/w")
    ok &= check("never inside a button", not done)
    new, done = ins('<p>Use <code>matcha</code> here</p>', "matcha", "/m")
    ok &= check("never inside code", not done)
    new, done = ins("<p>genmaicha-style blends</p><p>Try genmaicha.</p>", "genmaicha", "/g")
    ok &= check("whole words only at word edges", done and "<p>Try <a href=\"/g\">genmaicha</a>.</p>" in new)
    ok &= check("store_path folds collection-scoped product URLs",
                sle.store_path("https://x.com/collections/a/products/b/") == "/products/b")
    ok &= check("store_path strips a market prefix", sle.store_path("https://x.com/fr-ca/products/b") == "/products/b")
    ok &= check("links_to sees absolute links to the same path",
                sle.links_to('<a href="https://tea.example.com/products/b">x</a>', "/products/b"))

    tmp = tempfile.mkdtemp()
    cwd = os.getcwd()
    os.chdir(tmp)
    try:
        shutil.copy2(os.path.join(HERE, "sample_data", "link_menu_shopify_sample.csv"), "menu.csv")
        menu = pd.read_csv("menu.csv", dtype=str, keep_default_na=False)

        # 1. userErrors on a 200 response: nothing is marked applied, the row says why
        client = sle.MockShopify(os.path.join(HERE, "sample_data"))
        real = client.graphql

        def failing(query, variables=None):
            if "ProductUpdateBody" in query:
                return {"productUpdate": {"product": None,
                                          "userErrors": [{"field": ["descriptionHtml"], "message": "synthetic test error"}]}}
            return real(query, variables)
        client.graphql = failing
        bodies = sle.export_bodies(client, poll_every=0)
        changes, results = sle.plan_changes(menu, bodies)
        rep = sle.apply_changes(client, "menu.csv", changes, results, write=True, backup_dir="b1", log_path="log.csv")
        failed = rep[rep["result"].str.startswith("write failed")]
        ok &= check("userErrors stop a write and are logged", len(failed) == 2 and
                    (rep["result"] == "inserted").sum() == 6)
        after = pd.read_csv("menu.csv", dtype=str, keep_default_na=False)
        ok &= check("only saved rows are marked applied", (after["status"] == "applied").sum() == 6)

        # 2. edited between export and write: skipped
        shutil.copy2(os.path.join(HERE, "sample_data", "link_menu_shopify_sample.csv"), "menu.csv")
        client = sle.MockShopify(os.path.join(HERE, "sample_data"))
        bodies = sle.export_bodies(client, poll_every=0)
        changes, results = sle.plan_changes(menu, bodies)
        client.simulate_edit("gid://shopify/Article/6020000000002", "<p>Edited.</p>")
        rep = sle.apply_changes(client, "menu.csv", changes, results, write=True, limit=3, backup_dir="b2", log_path="log.csv")
        ok &= check("an item edited after the export is skipped",
                    rep["result"].str.startswith("skipped (edited since the export").sum() == 1)
        ok &= check("limit stops the run after 3 items", rep["result"].str.startswith("not written (over").sum() >= 1
                    and len(os.listdir("b2")) == 3)

        # 3. rollback dry run changes nothing; a write restores the backup exactly
        dry = sle.rollback(client, "b2")
        ok &= check("rollback dry run", set(dry["result"]) == {"would restore (dry run)"})
        sle.rollback(client, "b2", write=True)
        b = json.load(open(os.path.join("b2", sorted(os.listdir("b2"))[0])))
        restored = sle.read_one(client, b["type"], b["id"])["html"]
        ok &= check("rollback restores the original body", restored == b["html"])
        ok &= check("rollback keeps a copy of what it replaced", os.path.isdir(os.path.join("b2", "before-rollback")))
        log = pd.read_csv("log.csv", dtype=str, keep_default_na=False)
        ok &= check("the log only grows", log["run_at"].nunique() >= 1 and len(log) == 24)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp)
    print("\nAll tests passed" if ok else "\nSome tests FAILED")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
