"""Tests for the zone labelling in crawl_link_zones.py.  Run:  python -m unittest discover tests"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawl_link_zones import DEFAULT_ZONES, label_links, load_zones, norm  # noqa: E402

HOME = "www.example.com"
HOSTS = {HOME, "example.com"}
PAGE = "https://www.example.com/blog/post-a/"

BLOCK_THEME = """
<html><body>
<div class="wp-block-template-part"><header class="wp-block-group"><p class="wp-block-site-title"><a href="/">Site</a></p>
  <nav class="wp-block-navigation"><a href="/about/">About</a></nav></header></div>
<main>
  <nav aria-label="Breadcrumbs" class="rank-math-breadcrumb"><a href="/">Home</a></nav>
  <h1 class="wp-block-post-title"><a href="/blog/post-a/">Post A</a></h1>
  <div class="entry-content wp-block-post-content">
    <p>Read <a href="/blog/post-b/#part-2">post B</a> and <a href="https://other.site/x">elsewhere</a>.</p>
    <blockquote><p>Quote</p><footer><a href="/quoted-source/">Source</a></footer></blockquote>
    <div class="wp-block-query"><ul><li><h3 class="wp-block-post-title"><a href="/blog/post-e/">Post E</a></h3></li></ul></div>
    <section class="lb-block lb-related"><h2>Related reading</h2><ul><li><a href="/blog/post-c">Post C</a></li></ul></section>
    <aside class="lb-block lb-card"><p class="lb-card__title"><a href="https://example.com/guide/?utm=x">Guide</a></p></aside>
    <section class="lb-block lb-siblings"><ul><li><a href="/glossary/ner/">NER</a></li></ul></section>
    <section class="lb-block lb-mentions"><ul><li><a href="/files/report.pdf"><img src="r.png" alt="Report"></a></li></ul></section>
  </div>
  <div class="wp-block-post-terms"><a href="/category/seo/">SEO</a></div>
</main>
<div class="wp-block-template-part"><footer class="wp-block-group"><a href="/privacy/">Privacy</a><a href="mailto:me@example.com">Mail</a></footer></div>
</body></html>
"""

CLASSIC_THEME = """
<html><body>
<header id="masthead" class="site-header"><ul class="menu"><li><a href="/services/">Services</a></li></ul></header>
<div id="primary"><article>
  <header class="entry-header"><a href="/category/news/" rel="category">News</a></header>
  <div class="entry-content"><p><a href="/blog/post-d/">post D</a></p></div>
  <footer class="entry-footer"><a href="/tag/links/">links</a></footer>
</article></div>
<aside id="secondary" class="widget-area"><a href="/popular/">Popular</a></aside>
<footer id="colophon" class="site-footer"><a href="/contact/">Contact</a></footer>
</body></html>
"""


def zones_by_target(html):
    return {t: z for t, z, _ in label_links(html, PAGE, DEFAULT_ZONES, HOSTS, HOME)}


class BlockTheme(unittest.TestCase):
    def setUp(self):
        self.z = zones_by_target(BLOCK_THEME)

    def test_link_blocks_win_over_content(self):
        self.assertEqual(self.z["https://www.example.com/blog/post-c/"], "block: related")
        self.assertEqual(self.z["https://www.example.com/guide/"], "block: topic card")
        self.assertEqual(self.z["https://www.example.com/glossary/ner/"], "block: siblings")
        self.assertEqual(self.z["https://www.example.com/files/report.pdf"], "block: mentions")

    def test_chrome(self):
        self.assertEqual(self.z["https://www.example.com/about/"], "nav")
        rows = label_links(BLOCK_THEME, PAGE, DEFAULT_ZONES, HOSTS, HOME)
        self.assertIn(("https://www.example.com/", "nav", "Site"), rows)  # site title inside the header template part
        self.assertEqual(self.z["https://www.example.com/privacy/"], "footer")
        self.assertEqual(self.z["https://www.example.com/category/seo/"], "taxonomy")
        self.assertEqual(self.z["https://www.example.com/blog/post-a/"], "post meta")

    def test_content_and_normalising(self):
        self.assertEqual(self.z["https://www.example.com/blog/post-b/"], "content")  # fragment dropped
        self.assertEqual(self.z["https://www.example.com/quoted-source/"], "content")  # blockquote footer

    def test_query_loop_beats_post_title(self):
        self.assertEqual(self.z["https://www.example.com/blog/post-e/"], "block: query loop")

    def test_breadcrumb(self):
        rows = label_links(BLOCK_THEME, PAGE, DEFAULT_ZONES, HOSTS, HOME)
        self.assertIn(("https://www.example.com/", "breadcrumb", "Home"), rows)

    def test_external_and_mailto_are_skipped(self):
        self.assertFalse(any("other.site" in t or "mailto" in t for t in self.z))

    def test_image_link_uses_alt_as_anchor(self):
        anchors = {t: a for t, _, a in label_links(BLOCK_THEME, PAGE, DEFAULT_ZONES, HOSTS, HOME)}
        self.assertEqual(anchors["https://www.example.com/files/report.pdf"], "Report")


class ClassicTheme(unittest.TestCase):
    def test_zones(self):
        z = zones_by_target(CLASSIC_THEME)
        self.assertEqual(z["https://www.example.com/services/"], "nav")
        self.assertEqual(z["https://www.example.com/category/news/"], "post meta")  # entry-header, not site nav
        self.assertEqual(z["https://www.example.com/blog/post-d/"], "content")
        self.assertEqual(z["https://www.example.com/tag/links/"], "taxonomy")       # entry-footer, not site footer
        self.assertEqual(z["https://www.example.com/popular/"], "sidebar")
        self.assertEqual(z["https://www.example.com/contact/"], "footer")


class CustomZones(unittest.TestCase):
    def test_order_first_match_wins_and_pairs(self):
        html = '<main><div class="box"><a href="/x/">x</a></div><a href="/y/">y</a></main><p><a href="/z/">z</a></p>'
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump([[".box", "block: box"], ["main", "content"], {"selector": "nav", "label": "menu"}], f)
        try:
            zones = load_zones(f.name)
        finally:
            os.unlink(f.name)
        z = {t: zz for t, zz, _ in label_links(html, PAGE, zones, HOSTS, HOME)}
        self.assertEqual(z["https://www.example.com/x/"], "block: box")
        self.assertEqual(z["https://www.example.com/y/"], "content")
        self.assertEqual(z["https://www.example.com/z/"], "other")
        self.assertTrue([zz for zz in zones if zz["label"] == "menu"][0]["navigation"])  # inferred from label

    def test_norm(self):
        self.assertEqual(norm("https://example.com/a?b=1#c", HOSTS, HOME), "https://www.example.com/a/")
        self.assertEqual(norm("https://example.com/f.pdf", HOSTS, HOME), "https://www.example.com/f.pdf")


if __name__ == "__main__":
    unittest.main()
