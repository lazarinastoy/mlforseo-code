// Renders every snippet and the section against the JSON in ../sample_data with LiquidJS,
// checks the links that should (and should not) appear, and writes the HTML to ../sample_output/.
//
//   cd shopify-internal-links/liquid/test && npm install && npm test
//
// LiquidJS is a JavaScript implementation of Liquid, not Shopify's own renderer. It catches syntax
// errors and logic mistakes; it does not prove a theme will behave identically. The Shopify-only
// pieces are stubbed below: the handleize filter and the {% schema %} tag.
import { Liquid, Tag } from 'liquidjs';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const engine = new Liquid({
  root: [join(root, 'snippets'), join(root, 'sections')],
  extname: '.liquid',
  strictFilters: true,            // an unknown filter is an error, so a typo can't pass silently
});

// Shopify's handleize: lower case, non-alphanumerics become single hyphens.
engine.registerFilter('handleize', (s) =>
  String(s ?? '').toLowerCase().replace(/['’]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, ''));

// {% schema %} ... {% endschema %} holds JSON for the theme editor and prints nothing.
// The stub also checks that the JSON parses.
engine.registerTag('schema', class extends Tag {
  constructor(token, remainTokens, liquid) {
    super(token, remainTokens, liquid);
    this.raw = '';
    while (remainTokens.length) {
      const t = remainTokens.shift();
      if (t.name === 'endschema') return;
      this.raw += t.getText();
    }
    throw new Error('schema tag not closed');
  }
  * render() { JSON.parse(this.raw); return ''; }
});

const data = (f) => JSON.parse(readFileSync(join(root, 'sample_data', f), 'utf8'));
const section = (name) => readFileSync(join(root, 'sections', name), 'utf8');

const cases = [
  { name: 'related-products', data: 'product_full.json',
    tpl: "{% render 'mlfs-related-products', product: product %}",
    has: ['href="/products/toasted-genmaicha"', 'href="/products/shade-grown-gyokuro"', 'href="/products/roasted-hojicha"', '<h2 class="mlfs-links__heading">Related products</h2>'],
    not: ['href="/products/first-flush-sencha"', 'href="/products/autumn-bancha"'],     // itself; the 5th link is over the limit of 4
    links: 4 },
  { name: 'related-products-skip-sold-out', data: 'product_full.json',
    tpl: "{% render 'mlfs-related-products', product: product, limit: 3, heading: 'Pairs well with', skip_sold_out: true %}",
    has: ['Pairs well with', 'href="/products/ceremonial-matcha"'],
    not: ['shade-grown-gyokuro', 'first-flush-sencha'], links: 3 },
  { name: 'related-products-empty', data: 'product_no_metafields.json',
    tpl: "{% render 'mlfs-related-products', product: product %}", empty: true },
  { name: 'related-collections-product', data: 'product_full.json',
    tpl: "{% render 'mlfs-related-collections', resource: product %}",
    has: ['href="/collections/matcha"', 'href="/collections/teaware"'], not: ['loose-leaf-sampler'], links: 2 },
  { name: 'related-collections-collection-page', data: 'collection_page.json',
    tpl: "{% render 'mlfs-related-collections', resource: collection, current: collection %}",
    has: ['href="/collections/matcha"', 'href="/collections/teaware"'],
    not: ['href="/collections/japanese-green-tea"', 'loose-leaf-sampler'], links: 2 },
  { name: 'product-collections', data: 'product_full.json',
    tpl: "{% render 'mlfs-product-collections', product: product, exclude: 'all,frontpage,summer-sale' %}",
    has: ['Shop more in', 'href="/collections/japanese-green-tea"'],
    not: ['/collections/all"', 'frontpage', 'summer-sale', 'loose-leaf-sampler', '/products/'], links: 1 },
  { name: 'product-collections-nothing', data: 'product_nothing_to_link.json',
    tpl: "{% render 'mlfs-product-collections', product: product %}", empty: true },
  { name: 'vendor-type', data: 'product_full.json',
    tpl: "{% render 'mlfs-vendor-type-links', product: product %}",
    has: ['href="/collections/hilltop-estates"', 'Category:', 'Green tea'],
    not: ['?q=', 'vendors', 'types'], links: 1 },               // no "green-tea" collection, so the type stays plain text
  { name: 'vendor-type-prefix-miss', data: 'product_full.json',
    tpl: "{% render 'mlfs-vendor-type-links', product: product, vendor_prefix: 'brand-', show_type: false %}",
    has: ['Brand:', 'Hilltop Estates'], not: ['href=', 'Category'], links: 0 },
  { name: 'vendor-type-no-collection', data: 'product_nothing_to_link.json',
    tpl: "{% render 'mlfs-vendor-type-links', product: product %}",
    has: ['Hilltop Tea Co'], not: ['href=', 'Category'], links: 0 },
  { name: 'article-products', data: 'article.json',
    tpl: "{% render 'mlfs-article-products', article: article %}",
    has: ['Shop the products in this post', 'href="/products/first-flush-sencha"', 'href="/products/tokoname-kyusu-teapot"'], links: 3 },
  { name: 'article-products-empty', data: 'article_no_products.json',
    tpl: "{% render 'mlfs-article-products', article: article %}", empty: true },
  { name: 'section-metafield-override', data: 'product_full.json', file: 'mlfs-more-from-collection.liquid',
    has: ['More from <a href="/collections/japanese-green-tea">Japanese Green Tea</a>', 'href="/products/toasted-genmaicha"'],
    not: ['href="/products/first-flush-sencha"', 'href="/products/autumn-bancha"', 'summer-sale'], links: 6 },  // 2 collection links + 4 products
  { name: 'section-fallback-first-collection', data: 'product_no_metafields.json', file: 'mlfs-more-from-collection.liquid',
    has: ['href="/collections/japanese-green-tea"', 'href="/products/first-flush-sencha"'],
    not: ['summer-sale', 'href="/products/toasted-genmaicha"', '/collections/all"'], links: 5 },  // 2 + 3 products
  { name: 'section-nothing', data: 'product_nothing_to_link.json', file: 'mlfs-more-from-collection.liquid', empty: true },
];

mkdirSync(join(root, 'sample_output'), { recursive: true });
let failed = 0;
for (const c of cases) {
  const tpl = c.file ? section(c.file) : c.tpl;
  let html;
  try {
    const scope = data(c.data);
    // In Shopify, `collections` is a global object that snippets can read even inside {% render %}.
    html = (await engine.parseAndRender(tpl, scope, { globals: { collections: scope.collections || {} } })).trim();
  } catch (e) {
    console.log(`FAIL ${c.name}: ${e.message}`); failed++; continue;
  }
  const problems = [];
  if (c.empty && html.replace(/\s+/g, '') !== '') problems.push('expected no output');
  for (const s of c.has || []) if (!html.includes(s)) problems.push(`missing ${s}`);
  for (const s of c.not || []) if (html.includes(s)) problems.push(`should not contain ${s}`);
  const n = (html.match(/<a href=/g) || []).length;
  if (c.links !== undefined && n !== c.links) problems.push(`expected ${c.links} links, got ${n}`);
  if (html.includes('<a href=""')) problems.push('empty href');
  writeFileSync(join(root, 'sample_output', `${c.name}.html`), html + '\n');
  if (problems.length) { failed++; console.log(`FAIL ${c.name}: ${problems.join('; ')}`); }
  else console.log(`ok   ${c.name} (${n} links${c.empty ? ', prints nothing' : ''})`);
}
console.log(failed ? `\n${failed} of ${cases.length} failed` : `\nAll ${cases.length} cases passed`);
process.exit(failed ? 1 : 0);
