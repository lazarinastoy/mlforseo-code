// Types for TypeScript projects (Next.js, Astro). The code itself is plain JavaScript.

export interface Page {
  slug: string;
  url: string;
  title: string;
  tags?: string[];
  category?: string;
  date?: string;
  aliases?: string[];
  body?: string;
}

export interface Weights {
  tags?: number;
  category?: number;
  embedding?: number;
}

export type Embeddings = Record<string, number[]>;

export interface Pin {
  slug: string;
  anchor?: string;
  priority?: number;
  batch_id?: string;
}

export interface RelatedLink {
  slug: string;
  url: string;
  title: string;
  anchor: string;
  score: number;
  pinned: boolean;
  reason: string;
}

export interface RelatedOptions {
  n?: number;
  weights?: Weights;
  embeddings?: Embeddings | null;
  pinned?: Pin[];
  minScore?: number;
  exclude?: string[];
}

export interface PairScore {
  score: number;
  sharedTags: string[];
  sameCategory: boolean;
  similarity: number | null;
}

export const DEFAULT_WEIGHTS: Readonly<Required<Weights>>;
export function jaccard(a?: string[], b?: string[]): number;
export function cosine(a?: number[], b?: number[]): number | null;
export function scorePair(source: Page, candidate: Page, options?: { weights?: Weights; embeddings?: Embeddings | null }): PairScore;
export function relatedFor(pages: Page[], slug: string, options?: RelatedOptions): RelatedLink[];
export function buildRelatedIndex(
  pages: Page[],
  options?: Omit<RelatedOptions, 'pinned'> & { pins?: Record<string, Pin[]> },
): { related: Record<string, RelatedLink[]>; warnings: string[] };

export const MENU_COLUMNS: readonly string[];
export function parseCsv(text: string): Record<string, string>[];
export function slugFromUrl(url: string, options?: { basePath?: string }): string | null;
export function readLinkMenu(
  csvText: string,
  options?: { basePath?: string; toSlug?: (url: string) => string | null; statuses?: string[] },
): {
  pins: Record<string, Pin[]>;
  counts: Record<string, number>;
  skipped: { row: Record<string, string>; reason: string }[];
};

export interface Mention {
  slug: string;
  url: string;
  title: string;
  count: number;
  linked: boolean;
}
export function namesFor(page: Pick<Page, 'title' | 'aliases'>): string[];
export function plainText(body?: string): string;
export function countMentions(text: string, names: string[]): number;
export function linkedSlugs(body?: string, toSlug?: (href: string) => string | null): Set<string>;
export function buildMentionsIndex(
  pages: Page[],
  options?: { toSlug?: (href: string) => string | null; minCount?: number; max?: number; exclude?: string[] },
): Record<string, Mention[]>;

export function parseFrontmatter(text: string): { data: Record<string, unknown>; content: string };
