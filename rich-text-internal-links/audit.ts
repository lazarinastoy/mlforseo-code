// Render rich text from Contentful, Sanity or Storyblok to HTML and list every link in it,
// with the href each one gets and whether it resolved. Runs on the sample data with no account.
//
//   node audit.ts --cms all --out out
//   node audit.ts --cms contentful --file sample_data/contentful-cda-response.json --field body
//   node audit.ts --cms contentful-graphql --file sample_data/contentful-graphql-response.json
//   node audit.ts --cms sanity --file sample_data/sanity-groq-result.json
//   node audit.ts --cms sanity-raw --file sample_data/sanity-documents.json
//   node audit.ts --cms storyblok --file sample_data/storyblok-story.json --links sample_data/storyblok-links.json
//
// Writes <out>/<cms>.html (the rendered body) and <out>/links_audit.csv (one row per link).

import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { toCsv } from "./shared/html.ts";
import type { LinkRecord, Routes } from "./shared/html.ts";
import * as cf from "./contentful/resolve.ts";
import * as sn from "./sanity/resolve.ts";
import * as sb from "./storyblok/resolve.ts";

const { values: args } = parseArgs({
  options: {
    cms: { type: "string", default: "all" },
    file: { type: "string" },
    links: { type: "string", default: "sample_data/storyblok-links.json" },
    routes: { type: "string", default: "sample_data/routes.json" },
    field: { type: "string", default: "body" },
    out: { type: "string", default: "out" },
  },
});

const readJson = (p: string) => JSON.parse(readFileSync(p, "utf8"));
const routesFile = readJson(args.routes as string);
const field = args.field as string;

type Job = { name: string; run: () => { source: string; html: string; links: LinkRecord[] } };

function collect(cms: LinkRecord["cms"], source: string) {
  const links: LinkRecord[] = [];
  return { links, onLink: (r: Omit<LinkRecord, "cms" | "source">) => links.push({ cms, source, ...r }) };
}

const jobs: Record<string, (file?: string) => Job> = {
  contentful: (file = "sample_data/contentful-cda-response.json") => ({ name: "contentful", run: () => {
    const resp = readJson(file);
    const entries = cf.entryMapFromCDA(resp);
    const item = resp.items[0];
    const source = item.fields.slug ?? item.sys.id;
    const c = collect("contentful", source);
    const html = cf.renderDocument(item.fields[field], { entries, routes: routesFile.contentful as Routes, onLink: c.onLink });
    return { source, html, links: c.links };
  } }),
  "contentful-graphql": (file = "sample_data/contentful-graphql-response.json") => ({ name: "contentful-graphql", run: () => {
    const resp = readJson(file);
    const item = Object.values<any>(resp.data)[0].items[0];
    const entries = cf.entryMapFromGraphQL(item[field].links);
    const c = collect("contentful", item.slug);
    const html = cf.renderDocument(item[field].json, { entries, routes: routesFile.contentful as Routes, onLink: c.onLink });
    return { source: item.slug, html, links: c.links };
  } }),
  sanity: (file = "sample_data/sanity-groq-result.json") => ({ name: "sanity", run: () => {
    const resp = readJson(file);
    const post = resp.result ?? resp;
    const c = collect("sanity", post.slug);
    const html = sn.renderBlocks(post[field], { routes: routesFile.sanity as Routes, onLink: c.onLink });
    return { source: post.slug, html, links: c.links };
  } }),
  "sanity-raw": (file = "sample_data/sanity-documents.json") => ({ name: "sanity-raw", run: () => {
    const docs = readJson(file);
    const documents = sn.documentMapFrom(docs);
    const post = docs.find((d: any) => Array.isArray(d[field]) && !d._id.startsWith("drafts."));
    const c = collect("sanity", post.slug.current);
    const html = sn.renderBlocks(post[field], { routes: routesFile.sanity as Routes, documents, onLink: c.onLink });
    return { source: post.slug.current, html, links: c.links };
  } }),
  storyblok: (file = "sample_data/storyblok-story.json") => ({ name: "storyblok", run: () => {
    const story = readJson(file).story;
    const links = sb.linkMapFromLinksApi(readJson(args.links as string));
    const c = collect("storyblok", story.full_slug);
    const opts = { links, onLink: c.onLink };
    let html = sb.renderRichtext(story.content[field], opts);
    const related = sb.hrefForMultilink(story.content.related, { links });
    if (related) html += `\n<!-- related (multilink field) -> ${related} -->`;
    return { source: story.full_slug, html, links: c.links };
  } }),
};

const names = args.cms === "all" ? ["contentful", "contentful-graphql", "sanity", "sanity-raw", "storyblok"] : [args.cms as string];
const all: LinkRecord[] = [];
mkdirSync(args.out as string, { recursive: true });
for (const name of names) {
  if (!jobs[name]) { console.error(`Unknown --cms "${name}". Use one of: all, ${Object.keys(jobs).join(", ")}`); process.exit(1); }
  const { source, html, links } = jobs[name](args.file as string | undefined).run();
  writeFileSync(join(args.out as string, `${name}.html`), html + "\n");
  all.push(...links);
  const count = (s: string) => links.filter((l) => l.status === s).length;
  console.log(`\n${name}: ${source}`);
  console.log(`  ${links.length} links: ${count("ok")} ok, ${count("fallback")} fallback, ${count("unresolved")} unresolved, ${count("no-route")} no route, ${count("external")} external`);
  for (const l of links) console.log(`  [${l.status.padEnd(10)}] "${l.anchor}" -> ${l.href ?? "(plain text, no link)"}${l.note ? `   ${l.note}` : ""}`);
}
writeFileSync(join(args.out as string, "links_audit.csv"), toCsv(all));
console.log(`\nWrote ${names.length} HTML file(s) and ${all.length} rows to ${join(args.out as string, "links_audit.csv")}`);
