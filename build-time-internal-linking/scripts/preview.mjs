#!/usr/bin/env node
// Preview the related links and mentions for a folder of Markdown files, without building the site.
// Writes related_preview.csv and mentions_preview.csv and prints a summary. Changes nothing.
//
//   node scripts/preview.mjs --content examples/content/posts \
//     --embeddings examples/content/embeddings.json --menu examples/content/link_menu.csv --out preview
//
// Options: --base-path /blog/  --n 3  --min-score 0.1  --statuses approved[,applied]
import { mkdirSync, readFileSync, readdirSync, writeFileSync, existsSync } from 'node:fs';
import { basename, join } from 'node:path';
import { parseArgs } from 'node:util';
import { buildMentionsIndex, buildRelatedIndex, parseFrontmatter, readLinkMenu, slugFromUrl } from '../lib/index.mjs';

const { values: a } = parseArgs({
  options: {
    content: { type: 'string' },
    embeddings: { type: 'string' },
    menu: { type: 'string' },
    out: { type: 'string', default: 'preview' },
    'base-path': { type: 'string', default: '/blog/' },
    n: { type: 'string', default: '3' },
    'min-score': { type: 'string', default: '0.1' },
    statuses: { type: 'string', default: 'approved' },
  },
});
if (!a.content) {
  console.error('Usage: node scripts/preview.mjs --content <folder of .md files> [--embeddings file] [--menu file] [--out dir]');
  process.exit(2);
}

const basePath = a['base-path'];
const pages = readdirSync(a.content)
  .filter((f) => /\.mdx?$/.test(f))
  .sort()
  .map((f) => {
    const { data, content } = parseFrontmatter(readFileSync(join(a.content, f), 'utf8'));
    const slug = data.slug || basename(f).replace(/\.mdx?$/, '');
    return {
      slug,
      url: `${basePath}${slug}/`,
      title: data.title || slug,
      tags: data.tags || [],
      category: data.category || '',
      date: data.date ? String(data.date) : '',
      aliases: data.aka || [],
      body: content,
    };
  });

const embeddings = a.embeddings && existsSync(a.embeddings) ? JSON.parse(readFileSync(a.embeddings, 'utf8')) : null;
let pins = {};
if (a.menu) {
  const menu = readLinkMenu(readFileSync(a.menu, 'utf8'), { basePath, statuses: a.statuses.split(',') });
  pins = menu.pins;
  console.log(`Link menu: ${JSON.stringify(menu.counts)} rows by status; using ${a.statuses}`);
  for (const s of menu.skipped) console.log(`  skipped ${s.row.source_url} -> ${s.row.target_url}: ${s.reason}`);
}

const { related, warnings } = buildRelatedIndex(pages, {
  n: Number(a.n),
  minScore: Number(a['min-score']),
  embeddings,
  pins,
});
const toSlug = (href) => slugFromUrl(href, { basePath });
const mentions = buildMentionsIndex(pages, { toSlug });

const csv = (rows) => rows.map((r) => r.map((v) => {
  const s = v === null || v === undefined ? '' : String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}).join(',')).join('\n') + '\n';

const relRows = [['source', 'position', 'target', 'score', 'pinned', 'reason']];
for (const p of pages) related[p.slug].forEach((r, i) => relRows.push([p.slug, i + 1, r.slug, r.score, r.pinned, r.reason]));
const menRows = [['target', 'mentioned_on', 'count', 'already_linked']];
for (const p of pages) for (const m of mentions[p.slug]) menRows.push([p.slug, m.slug, m.count, m.linked]);

mkdirSync(a.out, { recursive: true });
writeFileSync(join(a.out, 'related_preview.csv'), csv(relRows));
writeFileSync(join(a.out, 'mentions_preview.csv'), csv(menRows));

const pinnedCount = relRows.slice(1).filter((r) => r[4] === true).length;
const unlinked = menRows.slice(1).filter((r) => r[3] === false).length;
console.log(`${pages.length} pages, ${relRows.length - 1} related links (${pinnedCount} pinned from the menu), embeddings: ${embeddings ? 'yes' : 'no'}`);
console.log(`${menRows.length - 1} mentions, ${unlinked} of them not linked yet`);
for (const w of warnings) console.log(`WARNING ${w}`);
console.log(`Wrote ${join(a.out, 'related_preview.csv')} and ${join(a.out, 'mentions_preview.csv')}`);
