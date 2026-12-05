// Related pages, scored at build time.
//
// Every page is a plain object, whatever your framework loads it from:
//   { slug, url, title, tags: [], category, date, aliases: [], body }
// Only `slug`, `url` and `title` are required. The score uses tags, category and
// (optionally) an embeddings file. Pinned links from an approved link menu come first.
//
// No dependencies. Works in Node 18+, Next.js, Astro, Eleventy, or any build script.

export const DEFAULT_WEIGHTS = Object.freeze({ tags: 0.5, category: 0.2, embedding: 0.3 });

/** Jaccard similarity of two tag lists: shared tags / all distinct tags. 0 when either is empty. */
export function jaccard(a = [], b = []) {
  const A = new Set(a.map(normTag));
  const B = new Set(b.map(normTag));
  if (A.size === 0 || B.size === 0) return 0;
  let shared = 0;
  for (const t of A) if (B.has(t)) shared += 1;
  return shared / (A.size + B.size - shared);
}

/** Cosine similarity of two equal-length vectors. Returns null if either is missing or empty. */
export function cosine(a, b) {
  if (!Array.isArray(a) || !Array.isArray(b) || a.length === 0 || a.length !== b.length) return null;
  let dot = 0;
  let na = 0;
  let nb = 0;
  for (let i = 0; i < a.length; i += 1) {
    dot += a[i] * b[i];
    na += a[i] * a[i];
    nb += b[i] * b[i];
  }
  if (na === 0 || nb === 0) return null;
  return dot / (Math.sqrt(na) * Math.sqrt(nb));
}

function normTag(t) {
  return String(t).trim().toLowerCase();
}

/**
 * Score one candidate page against a source page. Returns the parts as well as the total,
 * so you can print or log why a link was chosen.
 *
 * If either page has no embedding, the embedding weight is left out and the other weights
 * are rescaled, so scores stay between 0 and 1 and stay comparable.
 */
export function scorePair(source, candidate, { weights = DEFAULT_WEIGHTS, embeddings = null } = {}) {
  const w = { ...DEFAULT_WEIGHTS, ...weights };
  const tagScore = jaccard(source.tags, candidate.tags);
  const sharedTags = (source.tags || [])
    .map(normTag)
    .filter((t) => (candidate.tags || []).map(normTag).includes(t));
  const sameCategory = Boolean(
    source.category && candidate.category && normTag(source.category) === normTag(candidate.category),
  );
  const similarity = embeddings ? cosine(embeddings[source.slug], embeddings[candidate.slug]) : null;

  const parts = [
    [w.tags, tagScore],
    [w.category, sameCategory ? 1 : 0],
  ];
  if (similarity !== null) parts.push([w.embedding, Math.max(0, similarity)]);
  const totalWeight = parts.reduce((s, [wt]) => s + wt, 0);
  const score = totalWeight === 0 ? 0 : parts.reduce((s, [wt, v]) => s + wt * v, 0) / totalWeight;

  return {
    score: round(score),
    sharedTags,
    sameCategory,
    similarity: similarity === null ? null : round(similarity),
  };
}

function round(x, places = 4) {
  const f = 10 ** places;
  return Math.round(x * f) / f;
}

function reasonFor(parts) {
  const bits = [];
  if (parts.sharedTags.length) bits.push(`shared tags: ${parts.sharedTags.join(', ')}`);
  if (parts.sameCategory) bits.push('same category');
  if (parts.similarity !== null) bits.push(`similarity ${parts.similarity.toFixed(2)}`);
  return bits.join('; ') || 'no overlap';
}

function byScoreThenDate(a, b) {
  if (b.score !== a.score) return b.score - a.score;
  const da = a.date ? String(a.date) : '';
  const db = b.date ? String(b.date) : '';
  if (da !== db) return db.localeCompare(da); // newer first
  return a.slug.localeCompare(b.slug); // stable, so builds don't reshuffle
}

/**
 * Pick up to `n` related pages for one page.
 *
 * options:
 *   n          how many links in the block (default 3)
 *   weights    { tags, category, embedding }
 *   embeddings { [slug]: number[] } or null
 *   pinned     [{ slug, anchor, priority }] from the approved link menu, shown first
 *   minScore   candidates scoring below this are never shown (default 0.1)
 *   exclude    slugs that must never appear (drafts, legal pages...)
 */
export function relatedFor(pages, slug, options = {}) {
  const { n = 3, weights, embeddings = null, pinned = [], minScore = 0.1, exclude = [] } = options;
  const bySlug = new Map(pages.map((p) => [p.slug, p]));
  const source = bySlug.get(slug);
  if (!source) throw new Error(`relatedFor: no page with slug "${slug}"`);
  const blocked = new Set([slug, ...exclude]);

  const out = [];
  for (const pin of pinned) {
    if (out.length >= n) break;
    const target = bySlug.get(pin.slug);
    if (!target || blocked.has(pin.slug) || out.some((o) => o.slug === pin.slug)) continue;
    const parts = scorePair(source, target, { weights, embeddings });
    out.push({
      slug: target.slug,
      url: target.url,
      title: target.title,
      anchor: pin.anchor || target.title,
      score: parts.score,
      pinned: true,
      reason: `approved in link menu${pin.batch_id ? ` (${pin.batch_id})` : ''}`,
    });
  }

  const scored = pages
    .filter((p) => !blocked.has(p.slug) && !out.some((o) => o.slug === p.slug))
    .map((p) => {
      const parts = scorePair(source, p, { weights, embeddings });
      return { page: p, slug: p.slug, date: p.date, score: parts.score, parts };
    })
    .filter((c) => c.score >= minScore)
    .sort(byScoreThenDate);

  for (const c of scored) {
    if (out.length >= n) break;
    out.push({
      slug: c.page.slug,
      url: c.page.url,
      title: c.page.title,
      anchor: c.page.title,
      score: c.score,
      pinned: false,
      reason: reasonFor(c.parts),
    });
  }
  return out;
}

/**
 * Related links for every page at once. Use this in your build: compute once, look up per page.
 *
 * options: everything relatedFor takes, plus
 *   pins  { [sourceSlug]: [{ slug, anchor, priority }] }, e.g. readLinkMenu(...).pins
 *
 * Returns { related: { [slug]: [...] }, warnings: [string] }. A warning means a pinned row
 * points at a page that is not in this build: that would have been a broken link.
 */
export function buildRelatedIndex(pages, options = {}) {
  const { pins = {}, ...rest } = options;
  const known = new Set(pages.map((p) => p.slug));
  const warnings = [];
  for (const [source, rows] of Object.entries(pins)) {
    if (!known.has(source)) warnings.push(`link menu: source "${source}" is not a page in this build`);
    for (const r of rows) {
      if (!known.has(r.slug)) warnings.push(`link menu: "${source}" -> "${r.slug}" points at a page that is not in this build (skipped)`);
    }
  }
  const related = {};
  for (const p of pages) {
    related[p.slug] = relatedFor(pages, p.slug, { ...rest, pinned: pins[p.slug] || [] });
  }
  return { related, warnings };
}
