"""Tests for menu_to_rules.py (lesson 5.4) and the apply / rollback commands of
automate_internal_linking.py (lesson 5.5). No network: WordPress is faked with unittest.mock.

    python -m unittest test_module5_tools.py -v
"""
import copy
import csv
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "internal-link-audit-topic-clustering"))

import menu_to_rules as m2r  # noqa: E402
import automate_internal_linking as aim  # noqa: E402

SITE = "https://example.com"
COLS = m2r.MENU_COLUMNS


def row(status, src, tgt, anchor, batch="b1", score="0.9"):
    return {"batch_id": batch, "generated_at": "2026-11-20T09:00:00Z", "status": status,
            "source_url": f"{SITE}/{src}/", "target_url": f"{SITE}/{tgt}/", "anchor": anchor,
            "priority_score": score, "rationale": "", "similarity": "0.8", "qa_flags": ""}


def write_csv(path, rows, cols=COLS):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------------------------------
# menu_to_rules.py
# ------------------------------------------------------------------------------------------
class MenuToRulesTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            row("approved", "a", "entity-seo", "Entity SEO"),
            row("Approved ", "b", "entity-seo", "entity SEO", batch="b2"),   # same anchor, other casing
            row("APPROVED", "c", "entity-seo", "Entity SEO"),
            row("approved", "a", "entity-seo", "entity seo course"),        # single source: a pair link
            row("approved", "d", "kg", "knowledge graph"),
            row("approved", "e", "kg", "knowledge graph"),
            row("approved", "f", "kg-course", "Knowledge Graph"),           # same anchor, other target
            row("proposed", "g", "kg", "knowledge graph"),
            row("rejected", "h", "kg", "knowledge graph"),
            row("applied", "i", "kg", "knowledge graph"),
            row("approved", "j", "j", "self link"),
        ]

    def test_only_approved_rows_and_skip_counts(self):
        rules, pairs, rep = m2r.build(self.rows)
        self.assertEqual(rep["approved"], 7)
        self.assertEqual(rep["skipped"]["proposed"], 1)
        self.assertEqual(rep["skipped"]["rejected"], 1)
        self.assertEqual(rep["skipped"]["applied"], 1)
        self.assertEqual(rep["skipped"]["approved but a self-link"], 1)
        used = {r["source_url"] for r in pairs} | {f"{SITE}/{s}/" for s in "abcde"}
        self.assertNotIn(f"{SITE}/g/", used)

    def test_rule_vs_pair_split(self):
        rules, pairs, _ = m2r.build(self.rows)
        by_url = {r["url"]: r for r in rules}
        self.assertEqual(set(by_url), {f"{SITE}/entity-seo/", f"{SITE}/kg/"})
        self.assertEqual(by_url[f"{SITE}/entity-seo/"]["keywords"], ["Entity SEO"])  # most common casing
        self.assertEqual(sorted((p["source_url"][-2], p["anchor"]) for p in pairs),
                         [("a", "entity seo course"), ("f", "Knowledge Graph")])

    def test_min_sources_raises_the_bar(self):
        rules, pairs, _ = m2r.build(self.rows, min_sources=3)
        self.assertEqual([r["url"] for r in rules], [f"{SITE}/entity-seo/"])
        self.assertEqual(len(pairs), 4)

    def test_conflict_gives_disabled_rule_naming_other_target(self):
        rules, _, _ = m2r.build(self.rows)
        kg = next(r for r in rules if r["url"] == f"{SITE}/kg/")
        self.assertFalse(kg["enabled"])
        self.assertIn("/kg-course/", kg["note"])
        es = next(r for r in rules if r["url"] == f"{SITE}/entity-seo/")
        self.assertTrue(es["enabled"])
        self.assertIn("3 source pages", es["note"])
        self.assertIn("b1, b2", es["note"])

    def test_min_score_disables(self):
        rows = [row("approved", "a", "t", "term", score="0.9"), row("approved", "b", "t", "term", score="0.4")]
        self.assertTrue(m2r.build(rows)[0][0]["enabled"])                  # off by default
        rule = m2r.build(rows, min_score=0.5)[0][0]
        self.assertFalse(rule["enabled"])
        self.assertIn("below priority score 0.5", rule["note"])

    def test_keywords_longest_first_and_id_is_path_slug(self):
        rows = [row("approved", s, "blog/entity-seo", k) for s, k in
                [("a", "SEO"), ("b", "seo"), ("c", "entity SEO guide"), ("d", "Entity SEO Guide"),
                 ("e", "entity SEO guide")]]
        rule = m2r.build(rows)[0][0]
        self.assertEqual(rule["keywords"], ["entity SEO guide", "SEO"])
        self.assertEqual(rule["id"], "blog-entity-seo")

    def test_json_matches_auto_links_import_format(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        rules, pairs, _ = m2r.build(self.rows, max_links=2)
        paths = m2r.write_outputs(tmp, COLS, rules, pairs)
        data = json.load(open(paths["link_rules.json"], encoding="utf-8"))
        self.assertIsInstance(data, list)          # DSFM_AL_Store::import accepts a bare list of rules
        for r in data:
            self.assertEqual(list(r), ["id", "keywords", "url", "type", "case_sensitive", "max", "enabled", "note"])
            self.assertRegex(r["id"], r"^[a-z0-9-]+$")
            self.assertTrue(r["keywords"] and all(isinstance(k, str) and k for k in r["keywords"]))
            self.assertIn(r["type"], ("internal", "affiliate", "external"))
            self.assertIs(r["case_sensitive"], False)   # explicit: the plugin defaults a missing value to true
            self.assertEqual(r["max"], 2)               # explicit: the plugin defaults a missing value to 0
            self.assertIsInstance(r["enabled"], bool)
            self.assertIsInstance(r["note"], str)
        flat = read_csv(paths["link_rules.csv"])
        self.assertEqual(list(flat[0]), ["keyword", "url", "max_per_page"])
        self.assertEqual({f["url"] for f in flat}, {f"{SITE}/entity-seo/"})   # disabled rules left out
        self.assertEqual(list(read_csv(paths["pair_links.csv"])[0]), COLS)

    def test_rules_preview_with_apply_link_rules(self):
        sys.path.insert(0, os.path.join(HERE, "..", "..", "the-ai-powered-entity-audit", "module-5"))
        import apply_link_rules as alr
        rules, _, _ = m2r.build(self.rows)
        by_id = {r["id"]: r for r in rules}
        doc = "<h2>Entity SEO</h2><p>Entity SEO and the knowledge graph. Entity SEO again.</p>"
        out, found = alr.link_page(doc, f"{SITE}/z/", alr.compile_rules(rules), by_id)
        self.assertEqual([f[1] for f in found], ["Entity SEO"])            # once, not in the heading
        self.assertNotIn('href="https://example.com/kg/"', out)            # disabled rule is ignored
        self.assertIn('<h2>Entity SEO</h2>', out)


# ------------------------------------------------------------------------------------------
# automate_internal_linking.py apply / rollback, against a fake WordPress
# ------------------------------------------------------------------------------------------
class FakeResp:
    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data

    def json(self):
        if self._data is None:
            raise ValueError("no JSON")
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise aim.requests.HTTPError(f"{self.status_code}")


class FakeWP:
    """Just enough of /wp-json/wp/v2/ for apply and rollback."""

    def __init__(self, posts, revisions=None, links=True):
        self.posts = posts                      # {rest_base: [post, ...]}
        self.revisions = revisions or {}        # {post_id: [ {id: ...} ]}
        self.links = links                      # include _links.predecessor-version in POST responses
        self.gets, self.writes = [], []

    def _route(self, url):
        parts = url[len(SITE + "/wp-json/wp/v2/"):].strip("/").split("/")
        return parts[0], parts[1:]

    def get(self, url, params=None, **kw):
        self.gets.append(url)
        base, rest = self._route(url)
        if base not in self.posts:
            return FakeResp(404, {"code": "rest_no_route"})
        if not rest:
            return FakeResp(200, [copy.deepcopy(p) for p in self.posts[base] if p["slug"] == params["slug"]])
        post = next((p for p in self.posts[base] if str(p["id"]) == rest[0]), None)
        if post is None:
            return FakeResp(404, {"code": "rest_post_invalid_id"})
        if rest[1:] == ["revisions"]:
            return FakeResp(200, self.revisions.get(post["id"], []))
        return FakeResp(200, copy.deepcopy(post))

    def post(self, url, json=None, **kw):
        base, rest = self._route(url)
        p = next(p for p in self.posts[base] if str(p["id"]) == rest[0])
        p["content"]["raw"] = json["content"]
        p["modified_gmt"] = f"2026-11-27T10:00:{len(self.writes):02d}"
        self.writes.append((url, json["content"]))
        data = copy.deepcopy(p)
        if self.links:
            data["_links"] = {"predecessor-version": [{"id": 900 + len(self.writes)}]}
        return FakeResp(200, data)


def wp_post(pid, slug, ptype, raw, base_path="blog"):
    return {"id": pid, "slug": slug, "type": ptype, "link": f"{SITE}/{base_path}/{slug}/",
            "modified_gmt": "2026-11-01T08:00:00", "content": {"raw": raw}}


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.menu = os.path.join(self.tmp, "link_menu.csv")
        self.log = os.path.join(self.tmp, "apply_log.csv")
        self.backups = os.path.join(self.tmp, "apply_backups")
        rows = [
            row("approved", "blog/query-context", "ai-search-hub", "AI search"),
            row("approved", "about", "entity-seo", "entity SEO"),                 # lives in pages
            row("proposed", "blog/query-context", "kg", "session context"),       # not approved
            row("approved", "blog/missing-post", "kg", "knowledge graph"),        # not on the site
            row("approved", "blog/query-context", "kg", "words not in the post"),  # anchor not found
        ]
        write_csv(self.menu, rows)
        self.wp = FakeWP({
            "posts": [wp_post(11, "query-context", "post",
                              "<p>Session context matters. AI search changes everything.</p>")],
            "pages": [wp_post(22, "about", "page", "<p>I teach entity SEO and automation.</p>", base_path="")],
        })
        for p in self.wp.posts["pages"]:
            p["link"] = f"{SITE}/about/"
        env = mock.patch.dict(os.environ, {"WP_USER": "tester", "WP_APP_PASSWORD": "test-app-pass"})
        env.start()
        self.addCleanup(env.stop)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with mock.patch.object(aim.requests, "get", side_effect=self.wp.get), \
                mock.patch.object(aim.requests, "post", side_effect=self.wp.post) as post, redirect_stdout(buf):
            aim.main(list(argv))
        return post, buf.getvalue()

    def apply(self, *extra):
        return self.run_cli("apply", "--site", SITE, "--suggestions", self.menu, "--log", self.log,
                            "--backup-dir", self.backups, *extra)

    def test_dry_run_never_posts_or_touches_the_menu(self):
        before = open(self.menu, encoding="utf-8").read()
        post, out = self.apply()
        post.assert_not_called()
        self.assertEqual(open(self.menu, encoding="utf-8").read(), before)
        self.assertFalse(os.path.exists(self.menu + ".bak"))
        self.assertFalse(os.path.exists(self.backups))
        self.assertIn('+<p>Session context matters. <a href="https://example.com/ai-search-hub/">AI search</a>', out)
        log = read_csv(self.log)
        self.assertIn("would insert (dry run)", {r["result"] for r in log})
        self.assertEqual({r["mode"] for r in log}, {"dry run"})

    def test_write_backs_up_logs_and_marks_menu_applied(self):
        post, out = self.apply("--write")
        self.assertEqual(post.call_count, 2)
        # backups: one JSON per post, with the ORIGINAL content
        files = sorted(os.listdir(self.backups))
        self.assertEqual(len(files), 2)
        b = json.load(open(os.path.join(self.backups, next(f for f in files if f.startswith("posts-11-")))))
        self.assertEqual(b["content_raw"], "<p>Session context matters. AI search changes everything.</p>")
        for key in ("post_id", "type", "url", "modified", "run_at", "rest_base"):
            self.assertIn(key, b)
        self.assertEqual((b["post_id"], b["type"], b["modified"]), (11, "post", "2026-11-01T08:00:00"))
        # log: post id, type, revision id, backup path
        log = read_csv(self.log)
        ins = [r for r in log if r["result"] == "inserted"]
        self.assertEqual(len(ins), 2)
        self.assertEqual(sorted((r["post_id"], r["type"]) for r in ins), [("11", "post"), ("22", "page")])
        for r in ins:
            self.assertTrue(r["revision_id"] and os.path.exists(r["backup_file"]))
        self.assertIn("not found in posts, pages", {r["result"] for r in log})
        # menu: applied + applied_at only on rows that went in; a .bak of the old menu
        self.assertTrue(os.path.exists(self.menu + ".bak"))
        menu = read_csv(self.menu)
        today = aim.pd.Timestamp.now(tz="UTC").date().isoformat()
        self.assertEqual([r["status"] for r in menu], ["applied", "applied", "proposed", "approved", "approved"])
        self.assertEqual([r["applied_at"] for r in menu], [today, today, "", "", ""])
        self.assertEqual(list(menu[0])[:len(COLS)], COLS)

    def test_page_lookup_falls_back_from_posts_to_pages(self):
        post, _ = self.apply("--write")
        urls = [c.args[0] for c in post.call_args_list]
        self.assertIn(f"{SITE}/wp-json/wp/v2/pages/22", urls)
        self.assertIn(f"{SITE}/wp-json/wp/v2/posts", self.wp.gets)          # posts were tried first

    def test_custom_types_are_searched_after_pages(self):
        self.wp.posts["ai_glossary"] = [wp_post(33, "missing-post", "ai_glossary",
                                                "<p>A knowledge graph stores entities.</p>")]
        post, _ = self.apply("--write", "--types", "ml_resource,ai_glossary")
        self.assertIn(f"{SITE}/wp-json/wp/v2/ai_glossary/33", [c.args[0] for c in post.call_args_list])
        self.assertIn(f"{SITE}/wp-json/wp/v2/ml_resource", self.wp.gets)   # a 404 route is skipped, not fatal

    def test_revision_id_from_revisions_endpoint_or_blank(self):
        self.wp.links = False
        self.wp.revisions = {11: [{"id": 4242}]}
        self.apply("--write")
        log = {r["post_id"]: r for r in read_csv(self.log) if r["result"] == "inserted"}
        self.assertEqual(log["11"]["revision_id"], "4242")
        self.assertEqual(log["22"]["revision_id"], "")                      # no revisions: left blank

    def test_legacy_approve_column_still_works(self):
        legacy = os.path.join(self.tmp, "link_suggestions.csv")
        write_csv(legacy, [{"approve": "yes", "source_url": f"{SITE}/blog/query-context/",
                            "target_url": f"{SITE}/ai-search-hub/", "anchor": "AI search"},
                           {"approve": "", "source_url": f"{SITE}/about/",
                            "target_url": f"{SITE}/entity-seo/", "anchor": "entity SEO"}],
                  cols=["approve", "source_url", "target_url", "anchor"])
        before = open(legacy, encoding="utf-8").read()
        post, _ = self.run_cli("apply", "--site", SITE, "--suggestions", legacy, "--log", self.log,
                               "--backup-dir", self.backups, "--write")
        self.assertEqual(post.call_count, 1)
        self.assertEqual(open(legacy, encoding="utf-8").read(), before)    # no status column: not rewritten

    def test_rollback_restores_backup(self):
        self.apply("--write")
        linked = self.wp.posts["posts"][0]["content"]["raw"]
        self.assertIn("<a href", linked)
        post, out = self.run_cli("rollback", "--site", SITE, "--backup-dir", self.backups, "--posts", "11")
        post.assert_not_called()                                            # dry run by default
        self.assertEqual(self.wp.posts["posts"][0]["content"]["raw"], linked)
        post, out = self.run_cli("rollback", "--site", SITE, "--backup-dir", self.backups, "--posts", "11", "--write")
        self.assertEqual(post.call_count, 1)
        self.assertEqual(self.wp.posts["posts"][0]["content"]["raw"],
                         "<p>Session context matters. AI search changes everything.</p>")
        self.assertEqual(self.wp.posts["pages"][0]["content"]["raw"].count("<a href"), 1)  # not in --posts
        self.assertTrue(os.listdir(os.path.join(self.backups, "before-rollback")))

    def test_rollback_skips_posts_edited_since_unless_forced(self):
        self.apply("--write")
        self.wp.posts["posts"][0]["modified_gmt"] = "2026-11-28T12:00:00"      # someone edited it later
        post, out = self.run_cli("rollback", "--site", SITE, "--backup-dir", self.backups, "--posts", "11", "--write")
        post.assert_not_called()
        self.assertIn("SKIPPED", out)
        post, _ = self.run_cli("rollback", "--site", SITE, "--backup-dir", self.backups, "--posts", "11",
                               "--write", "--force")
        self.assertEqual(post.call_count, 1)

    def test_rollback_ignores_backups_from_another_site(self):
        self.apply("--write")
        with self.assertRaises(SystemExit):
            self.run_cli("rollback", "--site", "https://other.example", "--backup-dir", self.backups)


if __name__ == "__main__":
    unittest.main()
