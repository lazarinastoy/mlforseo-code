import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { renderRichtext, linkMapFromLinksApi, hrefForMultilink, normalisePath } from "../storyblok/resolve.ts";
import type { LinkRecord } from "../shared/html.ts";

const story = JSON.parse(readFileSync("sample_data/storyblok-story.json", "utf8")).story;
const links = linkMapFromLinksApi(JSON.parse(readFileSync("sample_data/storyblok-links.json", "utf8")));
const body = story.content.body;

test("story links resolve by uuid to an absolute path, not the saved relative slug", () => {
  const html = renderRichtext(body, { links });
  assert.match(html, /<a href="\/glossary-term\/k-means-clustering\/">K-means<\/a>/);
  assert.doesNotMatch(html, /href="glossary-term\//);
});

test("a renamed story gets its current path, not the slug saved in the link", () => {
  const html = renderRichtext(body, { links });
  assert.match(html, /<a href="\/glossary-term\/cosine-similarity\/">cosine similarity<\/a>/);
  assert.doesNotMatch(html, /cosine-sim\//);
});

test("anchors are kept as fragments", () => {
  assert.match(renderRichtext(body, { links }), /href="\/glossary-term\/k-means-clustering\/#choosing-k"/);
});

test("unpublished targets stay plain text; unknown uuids fall back to the saved slug and are flagged", () => {
  const found: Omit<LinkRecord, "cms" | "source">[] = [];
  const html = renderRichtext(body, { links, onLink: (r) => found.push(r) });
  assert.match(html, /spectral clustering, hierarchical clustering, LDA/);
  assert.equal(found.find((r) => r.anchor === "hierarchical clustering")?.status, "unresolved");
  assert.equal(found.find((r) => r.anchor === "old clustering notes")?.status, "fallback");
  const strict = renderRichtext(body, { links, allowCachedFallback: false });
  assert.doesNotMatch(strict, /old-clustering-notes/);
});

test("multilink (related) fields resolve the same way", () => {
  assert.equal(hrefForMultilink(story.content.related, { links }), "/blog/keyword-clustering-serp-vs-semantic/");
});

test("normalisePath handles slashes both ways", () => {
  assert.equal(normalisePath("blog//post", true), "/blog/post/");
  assert.equal(normalisePath("/blog/post/", false), "/blog/post");
});
