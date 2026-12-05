import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, mkdtempSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { insertContentfulLink, insertSanityLink, insertStoryblokLink, findAnchor } from "../write-back/insert-link.ts";
import { entryMapFromCDA, renderDocument } from "../contentful/resolve.ts";
import { renderBlocks, documentMapFrom } from "../sanity/resolve.ts";
import { renderRichtext, linkMapFromLinksApi } from "../storyblok/resolve.ts";

const json = (p: string) => JSON.parse(readFileSync(p, "utf8"));
const routes = json("sample_data/routes.json");
const cda = json("sample_data/contentful-cda-response.json");
const sanityDocs = json("sample_data/sanity-documents.json");
const story = json("sample_data/storyblok-story.json").story;
const sbLinks = json("sample_data/storyblok-links.json");

test("findAnchor matches whole words only, any capitalisation", () => {
  assert.deepEqual(findAnchor("the K-means and DBSCAN you", "dbscan"), [16, 22]);
  assert.equal(findAnchor("DBSCANs", "DBSCAN"), null);
});

test("Contentful: adds an entry-hyperlink node, keeps the text, leaves the input untouched", () => {
  const doc = cda.items[0].fields.body;
  const before = JSON.stringify(doc);
  const r = insertContentfulLink(doc, "DBSCAN", "6dbscanTerm");
  assert.equal(r.status, "inserted");
  assert.equal(JSON.stringify(doc), before);
  assert.match(r.after!, /K-means and \[DBSCAN\] you would use/);
  const entries = entryMapFromCDA({ items: [...json("sample_data/contentful-link-targets.json").items] });
  const html = renderDocument(r.doc, { entries, routes: routes.contentful });
  assert.match(html, /K-means and <a href="\/glossary-term\/dbscan\/">DBSCAN<\/a> you would use on numbers/);
});

test("Contentful: never links inside a heading or an existing link", () => {
  const doc = cda.items[0].fields.body;
  assert.equal(insertContentfulLink(doc, "Where clustering fits", "x").status, "anchor-only-in-excluded-text");
  assert.equal(insertContentfulLink(doc, "K-means", "4kMeansTerm").status, "already-links-to-target");
});

test("Sanity: adds a span + internalLink markDef that the resolver renders", () => {
  const post = sanityDocs.find((d: any) => d._id === "post-ml-clustering");
  const r = insertSanityLink(post.body, "spectral clustering", "glossary-spectral", { key: "test1" });
  assert.equal(r.status, "inserted");
  const html = renderBlocks(r.doc, { routes: routes.sanity, documents: documentMapFrom(sanityDocs) });
  assert.match(html, /on text, <a href="\/glossary-term\/spectral-clustering\/">spectral clustering<\/a>, hierarchical/);
});

test("Storyblok: adds a story link mark with the uuid that the resolver renders", () => {
  const uuid = "8b3c4d5e-1f2a-4b3c-9d4e-5f6a7b8c9d88"; // DBSCAN in storyblok-links.json
  const r = insertStoryblokLink(story.content.body, "DBSCAN", uuid, "glossary-term/dbscan");
  assert.equal(r.status, "inserted");
  const html = renderRichtext(r.doc, { links: linkMapFromLinksApi(sbLinks) });
  assert.match(html, /K-means and <a href="\/glossary-term\/dbscan\/">DBSCAN<\/a> you would use/);
});

test("dry run CLI: two inserts, four skips, backups and an undo log, nothing sent", () => {
  for (const cms of ["contentful", "sanity", "storyblok"]) {
    const out = mkdtempSync(join(tmpdir(), "wb-"));
    const stdout = execFileSync(process.execPath, ["write-back/dry-run.ts", "--cms", cms, "--out", out], { encoding: "utf8" });
    assert.match(stdout, /2 {2}would insert \(dry run\)/);
    assert.match(stdout, /1 {2}skipped: anchor only in a heading/);
    assert.match(stdout, /Dry run only, nothing sent/);
    assert.equal(readdirSync(join(out, "backups")).length, 1);
    const log = readFileSync(join(out, "undo_log.csv"), "utf8").trim().split("\n");
    assert.equal(log.length, 7);
  }
});
