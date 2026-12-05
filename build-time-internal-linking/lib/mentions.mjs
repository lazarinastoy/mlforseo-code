// "Where this is mentioned": for every page, the other pages that mention it by name.
//
// A page is found by its title and its `aliases` (other names it goes by; the examples read them
// from an `aka` front matter field, because Hugo reserves `aliases` for redirects). Matching is whole-word,
// case-insensitive, except short all-caps names (NER, BERT, RAG), which must match exactly.
// Code blocks, inline code and link URLs are ignored, so a slug inside a URL never counts.
// Each mention says whether the mentioning page already links to this one: those are your
// unlinked mentions, the easiest in-body links to add by hand.

const ESC = /[.*+?^${}()|[\]\\]/g;

/** Every name a page can be mentioned by, longest first. */
export function namesFor(page) {
  const names = [page.title, ...(page.aliases || [])]
    .map((n) => String(n || '').trim())
    .filter((n) => n.length >= 2);
  return [...new Set(names)].sort((a, b) => b.length - a.length);
}

/** Markdown or HTML body -> plain text for matching (code and URLs removed, link text kept). */
export function plainText(body = '') {
  return String(body)
    .replace(/```[\s\S]*?```/g, ' ') // fenced code
    .replace(/<pre[\s\S]*?<\/pre>/gi, ' ')
    .replace(/<code[\s\S]*?<\/code>/gi, ' ')
    .replace(/`[^`\n]*`/g, ' ') // inline code
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ') // images
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1') // [text](url) -> text
    .replace(/<[^>]+>/g, ' ') // html tags (href values go with them)
    .replace(/https?:\/\/\S+/g, ' ') // bare URLs
    .replace(/\s+/g, ' ');
}

function isAcronym(name) {
  return name.length <= 5 && /^[A-Z0-9]+$/.test(name);
}

/** How many times any of `names` appears in `text`. Overlapping names count once (longest wins). */
export function countMentions(text, names) {
  let remaining = ` ${text} `;
  let count = 0;
  for (const name of names) {
    const flags = isAcronym(name) ? 'g' : 'gi';
    const re = new RegExp(`(?<![\\p{L}\\p{N}_-])${name.replace(ESC, '\\$&')}(?![\\p{L}\\p{N}_-])`, `${flags}u`);
    remaining = remaining.replace(re, () => {
      count += 1;
      return ' \u0000 '; // blank out the match so a shorter name can't count it again
    });
  }
  return count;
}

/** Every internal link target in a markdown/HTML body, as slugs (via toSlug). */
export function linkedSlugs(body = '', toSlug = () => null) {
  const out = new Set();
  const md = /\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/g;
  const html = /href\s*=\s*["']([^"']+)["']/gi;
  for (const re of [md, html]) {
    for (const m of String(body).matchAll(re)) {
      const slug = toSlug(m[1]);
      if (slug) out.add(slug);
    }
  }
  return out;
}

/**
 * Build the index for every page.
 *
 * options:
 *   toSlug   (href) => slug | null, used to see which pages already link to which
 *   minCount mentions needed to be listed (default 1)
 *   max      most pages listed per target (default 10)
 *   exclude  slugs never listed as a mentioning page
 *
 * Returns { [targetSlug]: [{ slug, url, title, count, linked }] }, most mentions first.
 */
export function buildMentionsIndex(pages, { toSlug = () => null, minCount = 1, max = 10, exclude = [] } = {}) {
  const skip = new Set(exclude);
  const prepared = pages.map((p) => ({ page: p, text: plainText(p.body), links: linkedSlugs(p.body, toSlug) }));
  const index = {};
  for (const target of pages) {
    const names = namesFor(target);
    const hits = [];
    for (const { page, text, links } of prepared) {
      if (page.slug === target.slug || skip.has(page.slug)) continue;
      const count = countMentions(text, names);
      if (count >= minCount) {
        hits.push({ slug: page.slug, url: page.url, title: page.title, count, linked: links.has(target.slug) });
      }
    }
    hits.sort((a, b) => b.count - a.count || a.title.localeCompare(b.title));
    index[target.slug] = hits.slice(0, max);
  }
  return index;
}
