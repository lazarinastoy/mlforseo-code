import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { renderBlocks, documentMapFrom } from "../sanity/resolve.ts";
import type { LinkRecord } from "../shared/html.ts";

const routes = JSON.parse(readFileSync("sample_data/routes.json", "utf8")).sanity;
const groq = JSON.parse(readFileSync("sample_data/sanity-groq-result.json", "utf8")).result;
const docs = JSON.parse(readFileSync("sample_data/sanity-documents.json", "utf8"));

test("internalLink annotation (dereferenced in GROQ) becomes <a href>", () => {
  const html = renderBlocks(groq.body, { routes });
  assert.match(html, /<a href="\/glossary-term\/k-means-clustering\/">K-means<\/a> is the flagship\./);
});

test("spans that share one annotation become one link, decorators kept inside", () => {
  const html = renderBlocks(groq.body, { routes });
  assert.match(html, /<a href="\/glossary-term\/cosine-similarity\/">cosine<strong> similarity<\/strong><\/a>/);
});

test("the same result from raw documents, resolving references client side", () => {
  const post = docs.find((d: any) => d._id === "post-ml-clustering");
  const html = renderBlocks(post.body, { routes, documents: documentMapFrom(docs) });
  assert.equal(html, renderBlocks(groq.body, { routes }));
});

test("a reference to a draft-only document stays plain text and is reported", () => {
  const found: Omit<LinkRecord, "cms" | "source">[] = [];
  const post = docs.find((d: any) => d._id === "post-ml-clustering");
  const html = renderBlocks(post.body, { routes, documents: documentMapFrom(docs), onLink: (r) => found.push(r) });
  assert.match(html, /spectral clustering, hierarchical clustering, LDA/);
  assert.equal(found.find((r) => r.anchor === "hierarchical clustering")?.status, "unresolved");
});

test("list blocks are grouped into one <ul>", () => {
  const html = renderBlocks(groq.body, { routes });
  assert.match(html, /<ul><li>Next: <a href="\/blog\/keyword-clustering-serp-vs-semantic\/">/);
});
