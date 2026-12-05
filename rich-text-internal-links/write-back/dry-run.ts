// Dry run for writing approved link-menu rows into headless CMS rich text.
// Reads approved rows (the link menu or pair_links.csv from the course, same columns), finds each
// source and target by URL, adds the link as a node or mark, and shows a before/after per row.
// It saves a backup of every field it would change, the proposed new JSON, and an undo log.
// It never calls an API: sending the proposed JSON is a separate, reviewed step.
//
//   node write-back/dry-run.ts --cms contentful --rows sample_data/pair_links_sample.csv
//   node write-back/dry-run.ts --cms sanity     --rows sample_data/pair_links_sample.csv
//   node write-back/dry-run.ts --cms storyblok  --rows sample_data/pair_links_sample.csv

import { readFileSync, writeFileSync, mkdirSync, existsSync, appendFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import { pathFor } from "../shared/html.ts";
import { insertContentfulLink, insertSanityLink, insertStoryblokLink } from "./insert-link.ts";

const { values: a } = parseArgs({ options: {
  cms: { type: "string" }, rows: { type: "string", default: "sample_data/pair_links_sample.csv" },
  content: { type: "string" }, targets: { type: "string" }, field: { type: "string", default: "body" },
  routes: { type: "string", default: "sample_data/routes.json" }, out: { type: "string", default: "out/write-back" },
} });
const cms = a.cms as string;
if (!["contentful", "sanity", "storyblok"].includes(cms)) { console.error("--cms must be contentful, sanity or storyblok"); process.exit(1); }
const readJson = (p: string) => JSON.parse(readFileSync(p, "utf8"));
const routes = readJson(a.routes as string)[cms] ?? {};
const field = a.field as string;

/** Minimal CSV reader (quoted fields, commas, doubled quotes). */
function readCsv(path: string): Record<string, string>[] {
  const text = readFileSync(path, "utf8").replace(/\r\n/g, "\n");
  const rows: string[][] = []; let row: string[] = [], cell = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') q = false; else cell += c; }
    else if (c === '"') q = true; else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; } else cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  const [head, ...body] = rows.filter((r) => r.some((x) => x.trim()));
  return body.map((r) => Object.fromEntries(head.map((h, i) => [h.trim(), (r[i] ?? "").trim()])));
}
const pathOf = (url: string) => { const p = new URL(url, "https://x.invalid").pathname; return p.endsWith("/") ? p : p + "/"; };

// ---- Build "URL path -> item" indexes for sources (what we edit) and targets (what we link to)
type Source = { id: string; version: string; doc: any; full?: any };
const sources = new Map<string, Source>();
const targets = new Map<string, { id: string; slug: string }>();

if (cms === "contentful") {
  const content = readJson((a.content as string) ?? "sample_data/contentful-cda-response.json");
  const list = readJson((a.targets as string) ?? "sample_data/contentful-link-targets.json");
  for (const e of content.items) {
    const p = pathFor(e.sys.contentType.sys.id, e.fields.slug, routes);
    if (p) sources.set(pathOf(p), { id: e.sys.id, version: String(e.sys.version ?? e.sys.revision ?? ""), doc: e.fields[field] });
  }
  for (const e of list.items) { const p = pathFor(e.sys.contentType.sys.id, e.fields.slug, routes); if (p) targets.set(pathOf(p), { id: e.sys.id, slug: e.fields.slug }); }
} else if (cms === "sanity") {
  const docs = readJson((a.content as string) ?? "sample_data/sanity-documents.json");
  for (const d of docs) {
    if (d._id.startsWith("drafts.")) continue; // link only to published documents
    const p = pathFor(d._type, d.slug?.current, routes);
    if (!p) continue;
    targets.set(pathOf(p), { id: d._id, slug: d.slug.current });
    if (Array.isArray(d[field])) sources.set(pathOf(p), { id: d._id, version: d._rev, doc: d[field], full: d });
  }
} else {
  const story = readJson((a.content as string) ?? "sample_data/storyblok-story.json").story;
  const links = readJson((a.targets as string) ?? "sample_data/storyblok-links.json").links;
  for (const l of Object.values<any>(links)) if (!l.is_folder && l.published !== false) targets.set(pathOf("/" + (l.real_path || l.slug).replace(/^\/+/, "")), { id: l.uuid, slug: l.slug });
  sources.set(pathOf("/" + story.full_slug), { id: String(story.id), version: story.published_at ?? "", doc: story.content[field] });
}

const REASONS: Record<string, string> = {
  "already-links-to-target": "the page already links to the target",
  "anchor-not-found": "anchor not found on the page (check the words)",
  "anchor-only-in-excluded-text": "anchor only in a heading, an existing link or code",
};
const HOW_TO_SEND: Record<string, string> = {
  contentful: "Read the entry from the Content Management API (it carries sys.version), replace fields.<field>.<locale> with `value`, and PUT the whole entry with the X-Contentful-Version header. The change stays a draft until a separate publish call.",
  sanity: "POST `mutations` to /{apiVersion}/data/mutate/{dataset}?dryRun=true first, then without dryRun. It creates a draft copy if none exists and patches the draft; publish in Studio. Re-read the document first: if its _rev is no longer version_read, run the dry run again.",
  storyblok: "Read the story from the Management API, replace content.<field> with `value`, and PUT it to /v1/spaces/{space_id}/stories/{story_id} with \"publish\": false. Publish after review.",
};

// ---- Apply approved rows in order, to an in-memory copy of each source
const runId = new Date().toISOString().replace(/[:.]/g, "-");
mkdirSync(join(a.out as string, "backups"), { recursive: true });
mkdirSync(join(a.out as string, "proposed"), { recursive: true });
const working = new Map<string, any>();
const log: string[] = [];
const counts: Record<string, number> = {};
const rows = readCsv(a.rows as string);
for (const r of rows) {
  let result: string;
  const src = sources.get(pathOf(r.source_url ?? ""));
  const tgt = targets.get(pathOf(r.target_url ?? ""));
  if ((r.status ?? "").toLowerCase() !== "approved") result = `skipped: status ${r.status || "empty"}`;
  else if (!src) result = "skipped: source page not found in the content export";
  else if (!tgt) result = "skipped: target URL not found (unpublished, or no route for its type)";
  else {
    const current = working.get(src.id) ?? src.doc;
    const res = cms === "contentful" ? insertContentfulLink(current, r.anchor, tgt.id)
      : cms === "sanity" ? insertSanityLink(current, r.anchor, tgt.id)
      : insertStoryblokLink(current, r.anchor, tgt.id, tgt.slug);
    result = res.status === "inserted" ? "would insert (dry run)" : `skipped: ${REASONS[res.status]}`;
    if (res.status === "inserted") {
      working.set(src.id, res.doc);
      console.log(`\n=== ${r.source_url} (${cms} ${src.id}) ===\n- ${res.before}\n+ ${res.after}\n  -> ${r.target_url}`);
    }
  }
  counts[result] = (counts[result] ?? 0) + 1;
  log.push([runId, cms, src?.id ?? "", src?.version ?? "", r.anchor, r.target_url, result].map((x) => `"${String(x).replace(/"/g, '""')}"`).join(","));
}

// ---- Receipts: a backup of the original field and the proposed JSON, per changed source
for (const [id, doc] of working) {
  const src = [...sources.values()].find((s) => s.id === id)!;
  const safe = id.replace(/[^\w.-]/g, "_");
  writeFileSync(join(a.out as string, "backups", `${cms}-${safe}-${runId}.json`), JSON.stringify({ cms, id, version: src.version, field, original: src.doc }, null, 2));
  const proposed: any = { cms, id, version_read: src.version, field, value: doc, how_to_send: HOW_TO_SEND[cms] };
  if (cms === "sanity") {
    const draftId = `drafts.${id.replace(/^drafts\./, "")}`;
    proposed.mutations = [
      { createIfNotExists: { ...Object.fromEntries(Object.entries(src.full).filter(([k]) => !["_rev", "_createdAt", "_updatedAt"].includes(k))), _id: draftId } },
      { patch: { id: draftId, set: { [field]: doc } } },
    ];
  }
  writeFileSync(join(a.out as string, "proposed", `${cms}-${safe}.json`), JSON.stringify(proposed, null, 2));
}
const logPath = join(a.out as string, "undo_log.csv");
if (!existsSync(logPath)) writeFileSync(logPath, "run_id,cms,entry_id,version_read,anchor,target_url,result\n");
appendFileSync(logPath, log.join("\n") + "\n");

console.log(`\n${rows.length} rows:`);
for (const [k, v] of Object.entries(counts)) console.log(`  ${String(v).padStart(3)}  ${k}`);
console.log(`Dry run only, nothing sent. ${working.size} entr${working.size === 1 ? "y" : "ies"} changed in memory.`);
console.log(`Backups: ${join(a.out as string, "backups")}/  Proposed JSON: ${join(a.out as string, "proposed")}/  Log: ${logPath}`);
