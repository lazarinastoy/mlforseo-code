"""Tests for the matching rules in build_mentions.py.  Run:  python -m unittest discover tests"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from build_mentions import (  # noqa: E402
    build, compile_matcher, count, load_aliases, meta_value, names_for, parse_sources, rank, same_json, score, strip_html,
)


def rx(title, aliases=None):
    return compile_matcher(names_for(title, aliases))


class Names(unittest.TestCase):
    def test_brackets_give_base_and_acronym(self):
        n = names_for("Named Entity Recognition (NER)")
        self.assertIn("Named Entity Recognition", n)
        self.assertIn("NER", n)

    def test_multi_word_long_form_in_brackets(self):
        self.assertIn("Latent Dirichlet Allocation", names_for("LDA (Latent Dirichlet Allocation)"))

    def test_generic_word_in_brackets_is_ignored(self):
        n = names_for("Keyword Difficulty (Search)")
        self.assertNotIn("Search", n)
        self.assertIn("Keyword Difficulty", n)

    def test_entities_in_title_are_decoded(self):
        self.assertIn("Zipf's law", names_for("Zipf&#039;s law"))


class WholeWords(unittest.TestCase):
    def test_ner_not_in_partner(self):
        r = rx("Named Entity Recognition (NER)")
        self.assertEqual(count(r, "Our partner runs a beginner course."), 0)

    def test_ner_as_word_and_before_hyphen(self):
        r = rx("Named Entity Recognition (NER)")
        self.assertEqual(count(r, "Run NER first. NER-based tagging, then (NER)."), 3)

    def test_long_name_case_insensitive_and_whole_word(self):
        r = rx("Topic Modeling")
        self.assertEqual(count(r, "topic modeling, TOPIC MODELING and Topic Modelling"), 2)
        self.assertEqual(count(r, "subtopic modelingx"), 0)

    def test_overlapping_names_count_once(self):
        r = rx("Named Entity Recognition (NER)")
        self.assertEqual(count(r, "Named Entity Recognition (NER) explained"), 1)


class AcronymCase(unittest.TestCase):
    def test_all_caps_acronym_is_case_sensitive(self):
        r = rx("Named Entity Recognition (NER)")
        self.assertEqual(count(r, "ner Ner nEr"), 0)

    def test_mixed_case_acronym_is_case_sensitive(self):
        r = rx("k-Nearest Neighbours (kNN)")
        self.assertEqual(count(r, "kNN works; KNN and knn are not matched"), 1)

    def test_capitalised_single_word_is_case_insensitive(self):
        self.assertEqual(count(rx("Python"), "I write python and Python"), 2)

    def test_tiny_lowercase_alias_is_dropped(self):
        self.assertIsNone(compile_matcher({"ab"}))

    def test_alias_from_csv(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("term,alias\nLarge Language Model (LLM),language models\n")
        try:
            al = load_aliases(f.name)
        finally:
            os.unlink(f.name)
        r = rx("Large Language Model (LLM)", al["large language model (llm)"])
        self.assertEqual(count(r, "LLMs? No: language models and an LLM."), 2)


class Scoring(unittest.TestCase):
    def test_title_counts_three_times(self):
        r = rx("Embeddings")
        self.assertEqual(score(r, "What are embeddings?", "Embeddings map text to vectors."), 4)

    def test_rank_threshold_top_and_skip(self):
        r = rx("Embeddings")
        items = [
            {"id": 1, "title": "Embeddings 101", "text": "embeddings"},          # 4
            {"id": 2, "title": "Vectors", "text": "embeddings, embeddings"},     # 2
            {"id": 3, "title": "Other", "text": "one embeddings mention"},       # 1 (below 2)
            {"id": 4, "title": "Embeddings glossary", "text": ""},               # 3, but skipped
        ]
        got = [it["id"] for s, it in rank(r, items, min_score=2, top=5, skip_id=4)]
        self.assertEqual(got, [1, 2])
        self.assertEqual(len(rank(r, items, min_score=1, top=1)), 1)

    def test_strip_html_drops_code_and_comments(self):
        t = strip_html('<p>NER &amp; more</p><!-- NER --><pre>NER</pre><code>NER</code><script>NER</script>')
        self.assertEqual(t, "NER & more")

    def test_build_and_meta_value(self):
        terms = [{"id": 10, "title": "Named Entity Recognition (NER)"}]
        sources = {("posts", "posts"): [
            {"id": 1, "title": "NER in Python", "url": "https://x.test/a/", "text": "NER NER"},
            {"id": 2, "title": "Partners", "url": "https://x.test/b/", "text": "partner partner"},
        ]}
        idx = build(terms, sources, {}, 2, 6, "glossary")
        self.assertEqual([r["id"] for r in idx[10]["posts"]], [1])
        stored = meta_value(idx[10])
        self.assertNotIn("score", stored)
        self.assertTrue(same_json(stored, '{"posts":[{"id":1,"title":"cleaned by WP","url":"https://x.test/a/"}]}'))
        self.assertEqual(meta_value({}), "")

    def test_parse_sources(self):
        self.assertEqual(parse_sources("posts, pages,resource=resources"),
                         [("posts", "posts"), ("pages", "pages"), ("resource", "resources")])


if __name__ == "__main__":
    unittest.main()
