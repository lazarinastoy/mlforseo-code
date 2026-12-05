// Shows the default behaviour of each CMS's official renderer for an internal link, and that the
// override in */official-renderer.ts fixes it. Needs `npm install` first.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { documentToHtmlString } from "@contentful/rich-text-html-renderer";
import { toHTML } from "@portabletext/to-html";
import { renderRichText } from "@storyblok/richtext";
import { entryMapFromCDA, renderDocument } from "../contentful/resolve.ts";
import { renderBlocks } from "../sanity/resolve.ts";
import { linkMapFromLinksApi, renderRichtext } from "../storyblok/resolve.ts";
import { renderWithOfficialRenderer as cfOfficial } from "../contentful/official-renderer.ts";
import { renderWithOfficialRenderer as snOfficial } from "../sanity/official-renderer.ts";
import { renderWithOfficialRenderer as sbOfficial } from "../storyblok/official-renderer.ts";

// The official renderers warn about the sample's custom blocks (a course card); those aren't links, so keep the output quiet.
console.warn = () => {};

const routes = JSON.parse(readFileSync("sample_data/routes.json", "utf8"));
const cda = JSON.parse(readFileSync("sample_data/contentful-cda-response.json", "utf8"));
const groq = JSON.parse(readFileSync("sample_data/sanity-groq-result.json", "utf8")).result;
const story = JSON.parse(readFileSync("sample_data/storyblok-story.json", "utf8")).story;
const sbLinks = linkMapFromLinksApi(JSON.parse(readFileSync("sample_data/storyblok-links.json", "utf8")));

test("Contentful default: entry-hyperlink becomes a debug span and the anchor text is lost", () => {
  const html = documentToHtmlString(cda.items[0].fields.body);
  assert.match(html, /<span>type: entry-hyperlink id: 4kMeansTerm<\/span> is the flagship\./);
  assert.doesNotMatch(html, />K-means</);
});

test("Contentful with renderNode override: same links as the zero-dependency resolver", () => {
  const html = cfOfficial(cda.items[0].fields.body, entryMapFromCDA(cda), routes.contentful);
  assert.match(html, /<a href="\/glossary-term\/k-means-clustering\/">K-means<\/a>/);
  const ours = renderDocument(cda.items[0].fields.body, { entries: entryMapFromCDA(cda), routes: routes.contentful });
  const hrefs = (s: string) => [...s.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(hrefs(html), hrefs(ours));
});

test("Sanity default: an unknown annotation renders as a span, no link", () => {
  const html = toHTML(groq.body);
  assert.match(html, /<span class="unknown__pt__mark__internalLink">K-means<\/span>/);
  assert.doesNotMatch(html, /glossary-term\/k-means/);
});

test("Sanity with a mark component: same links as the zero-dependency resolver", () => {
  const html = snOfficial(groq.body, routes.sanity);
  const hrefs = (s: string) => [...s.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(hrefs(html), hrefs(renderBlocks(groq.body, { routes: routes.sanity })));
});

test("Storyblok default: story link href is the saved slug, relative and possibly stale", () => {
  const html = renderRichText(story.content.body);
  assert.match(html, /<a href="glossary-term\/k-means-clustering"[^>]*>K-means<\/a>/);
  assert.match(html, /href="glossary-term\/cosine-sim"/);
});

test("Storyblok with a link renderer: resolved by uuid, same links as the zero-dependency resolver", () => {
  const html = sbOfficial(story.content.body, sbLinks);
  assert.match(html, /<a href="\/glossary-term\/cosine-similarity\/">cosine similarity<\/a>/);
  const hrefs = (s: string) => [...s.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(hrefs(html), hrefs(renderRichtext(story.content.body, { links: sbLinks })));
});
