// Loads the sample Markdown, then computes related links and mentions ONCE per build.
// Swap loadPages() for your CMS query (Contentful, Sanity, Storyblok...): the scoring only needs
// { slug, url, title, tags, category, date, aliases, body } per page.
import fs from 'node:fs';
import path from 'node:path';
import matter from 'gray-matter';
import {
  buildMentionsIndex,
  buildRelatedIndex,
  readLinkMenu,
  slugFromUrl,
  type Mention,
  type Page,
  type RelatedLink,
} from '../../../lib/index.mjs';

const CONTENT = path.join(process.cwd(), '..', 'content');
const BASE_PATH = '/blog/';

export type Post = Page & { description: string };

function loadPages(): Post[] {
  const dir = path.join(CONTENT, 'posts');
  return fs
    .readdirSync(dir)
    .filter((f) => f.endsWith('.md'))
    .sort()
    .map((file) => {
      const { data, content } = matter(fs.readFileSync(path.join(dir, file), 'utf8'));
      const slug = file.replace(/\.md$/, '');
      return {
        slug,
        url: `${BASE_PATH}${slug}/`,
        title: String(data.title),
        description: String(data.description ?? ''),
        tags: (data.tags as string[]) ?? [],
        category: String(data.category ?? ''),
        // gray-matter turns YYYY-MM-DD into a Date; keep a plain string so sorting is stable
        date: data.date instanceof Date ? data.date.toISOString().slice(0, 10) : String(data.date ?? ''),
        aliases: (data.aka as string[]) ?? [], // 'aka' in front matter: other names this page goes by
        body: content,
      };
    });
}

function readOptional(file: string): string | null {
  const p = path.join(CONTENT, file);
  return fs.existsSync(p) ? fs.readFileSync(p, 'utf8') : null;
}

type Site = {
  posts: Post[];
  related: Record<string, RelatedLink[]>;
  mentions: Record<string, Mention[]>;
};

let cache: Site | null = null;

export function getSite(): Site {
  if (cache) return cache;
  const posts = loadPages();
  const embeddingsText = readOptional('embeddings.json');
  const menuText = readOptional('link_menu.csv');
  const pins = menuText ? readLinkMenu(menuText, { basePath: BASE_PATH }).pins : {};

  const { related, warnings } = buildRelatedIndex(posts, {
    n: 3,
    embeddings: embeddingsText ? JSON.parse(embeddingsText) : null,
    pins,
  });
  // A pinned row pointing at a page that isn't in the build would be a broken link: say so in the build log.
  for (const w of warnings) console.warn(`[internal-links] ${w}`);

  const mentions = buildMentionsIndex(posts, { toSlug: (href) => slugFromUrl(href, { basePath: BASE_PATH }) });
  cache = { posts, related, mentions };
  return cache;
}

export function getPost(slug: string): Post | undefined {
  return getSite().posts.find((p) => p.slug === slug);
}
