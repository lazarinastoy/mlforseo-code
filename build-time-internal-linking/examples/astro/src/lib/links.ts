// Computes related links and mentions ONCE per build from the content collection.
import fs from 'node:fs';
import path from 'node:path';
import { getCollection } from 'astro:content';
import {
  buildMentionsIndex,
  buildRelatedIndex,
  readLinkMenu,
  slugFromUrl,
  type Mention,
  type Page,
  type RelatedLink,
} from '../../../../lib/index.mjs';

const BASE_PATH = '/blog/';
const CONTENT = path.join(process.cwd(), '..', 'content');

type Site = {
  pages: Page[];
  related: Record<string, RelatedLink[]>;
  mentions: Record<string, Mention[]>;
};

let cache: Promise<Site> | null = null;

function readOptional(file: string): string | null {
  const p = path.join(CONTENT, file);
  return fs.existsSync(p) ? fs.readFileSync(p, 'utf8') : null;
}

async function compute(): Promise<Site> {
  const entries = await getCollection('posts');
  const pages: Page[] = entries
    .map((e) => ({
      slug: e.id,
      url: `${BASE_PATH}${e.id}/`,
      title: e.data.title,
      tags: e.data.tags,
      category: e.data.category,
      date: e.data.date.toISOString().slice(0, 10),
      aliases: e.data.aka,
      body: e.body ?? '',
    }))
    .sort((a, b) => a.slug.localeCompare(b.slug));

  const embeddingsText = readOptional('embeddings.json');
  const menuText = readOptional('link_menu.csv');
  const { related, warnings } = buildRelatedIndex(pages, {
    n: 3,
    embeddings: embeddingsText ? JSON.parse(embeddingsText) : null,
    pins: menuText ? readLinkMenu(menuText, { basePath: BASE_PATH }).pins : {},
  });
  for (const w of warnings) console.warn(`[internal-links] ${w}`);
  const mentions = buildMentionsIndex(pages, { toSlug: (href) => slugFromUrl(href, { basePath: BASE_PATH }) });
  return { pages, related, mentions };
}

export function getSite(): Promise<Site> {
  cache ??= compute();
  return cache;
}
