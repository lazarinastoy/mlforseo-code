import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { entryMapFromCDA, entryMapFromGraphQL, renderDocument, listLinks } from "../contentful/resolve.ts";
import type { LinkRecord } from "../shared/html.ts";

const routes = JSON.parse(readFileSync("sample_data/routes.json", "utf8")).contentful;
const cda = JSON.parse(readFileSync("sample_data/contentful-cda-response.json", "utf8"));
const gql = JSON.parse(readFileSync("sample_data/contentful-graphql-response.json", "utf8"));
const doc = cda.items[0].fields.body;

test("entry-hyperlink becomes a real <a href> with the anchor text kept", () => {
  const html = renderDocument(doc, { entries: entryMapFromCDA(cda), routes });
  assert.match(html, /<a href="\/glossary-term\/k-means-clustering\/">K-means<\/a> is the flagship\./);
  assert.match(html, /<a href="\/blog\/keyword-clustering-serp-vs-semantic\/">SERP vs semantic keyword clustering<\/a>/);
});

test("an entry missing from the response keeps its words and is reported, never a debug string", () => {
  const found: Omit<LinkRecord, "cms" | "source">[] = [];
  const html = renderDocument(doc, { entries: entryMapFromCDA(cda), routes, onLink: (r) => found.push(r) });
  assert.match(html, /spectral clustering, hierarchical clustering, LDA/);
  assert.doesNotMatch(html, /type: entry-hyperlink/);
  const row = found.find((r) => r.anchor === "hierarchical clustering");
  assert.equal(row?.status, "unresolved");
  assert.equal(row?.href, null);
});

test("GraphQL links.entries.hyperlink resolves to the same hrefs as REST includes", () => {
  const item = gql.data.blogPostCollection.items[0];
  const viaGql = renderDocument(item.body.json, { entries: entryMapFromGraphQL(item.body.links), routes });
  const viaRest = renderDocument(doc, { entries: entryMapFromCDA(cda), routes });
  assert.equal(viaGql, viaRest);
});

test("a content type with no URL pattern is reported as no-route, not guessed", () => {
  const found: Omit<LinkRecord, "cms" | "source">[] = [];
  renderDocument(doc, { entries: entryMapFromCDA(cda), routes: { glossaryTerm: routes.glossaryTerm }, onLink: (r) => found.push(r) });
  assert.equal(found.find((r) => r.anchor.startsWith("SERP vs"))?.status, "no-route");
});

test("listLinks finds every link without rendering", () => {
  const links = listLinks(doc);
  assert.equal(links.length, 6);
  assert.deepEqual(links[0], { nodeType: "entry-hyperlink", anchor: "K-means", target: "4kMeansTerm" });
});
