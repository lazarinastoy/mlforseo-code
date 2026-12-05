# Shopify related products and collection links: Liquid snippets

Free Liquid snippets that add crawlable internal links to a Shopify theme, with no app: related products and related collections from reference metafields, links from a product back to its collections, brand and category links that point at real collections instead of `?q=` pages, and "shop the products in this post" on blog articles.

Every snippet prints plain `<a href>` links on the server. They are in the page source, so any crawler can follow them, including the ones that don't run JavaScript. Shopify's own recommendations section is filled in by JavaScript from `/recommendations/products`, a path the default robots.txt disallows; these snippets are the server-rendered companion to it.

Part of [`shopify-internal-links`](../README.md). Written for the MLforSEO guide [Shopify related products with metafields, no app](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/shopify-related-products-metafields/).

## What's in here

| File | Shows | Reads |
|---|---|---|
| `snippets/mlfs-related-products.liquid` | Related products on a product page | `product.metafields.custom.related_products` (list of products) |
| `snippets/mlfs-related-collections.liquid` | Related collections on a product or collection page | `custom.related_collections` (list of collections) |
| `snippets/mlfs-product-collections.liquid` | "Shop more in" links to the collections a product belongs to | `product.collections`, no metafield |
| `snippets/mlfs-vendor-type-links.liquid` | Brand and category links to real collections | `product.vendor`, `product.type`, `collections[handle]` |
| `snippets/mlfs-article-products.liquid` | "Shop the products in this post" on an article | `article.metafields.custom.featured_products` (list of products) |
| `sections/mlfs-more-from-collection.liquid` | A theme section: the product's collection plus a few products from it, with a metafield override | `custom.primary_collection` (one collection), then `product.collections` |
| `sample_data/*.json`, `sample_output/*.html` | The test data and what each snippet rendered from it | |
| `test/render_test.mjs` | Renders every snippet with LiquidJS and checks the links | |

Safeguards in every snippet: never links a page to itself, skips empty collections, uses the canonical `/products/<handle>` URL (never a `/collections/<x>/products/<handle>` duplicate), and prints nothing at all when there is nothing to link, so no empty heading appears.

## Install

**Work on a copy of your theme.** Online Store › Themes › your theme › ⋯ › Duplicate. Make every change below on the copy, preview it, then publish. Undo is switching back.

### 1. Create the metafield definitions (only for the snippets that use them)

Settings › Metafields and metaobjects, or the Metafields section of any product, then **Add definition**:

| For | Name | Namespace and key | Type |
|---|---|---|---|
| Products | Related products | `custom.related_products` | Product, list of values |
| Products and/or collections | Related collections | `custom.related_collections` | Collection, list of values |
| Products | Primary collection | `custom.primary_collection` | Collection, one value |
| Blog posts | Featured products | `custom.featured_products` | Product, list of values |

Liquid can read metafields but can't create them, so this step comes first. You can use other keys; change the one line near the top of the snippet that reads the metafield.

### 2. Add the files

Online Store › Themes › (your copy) › ⋯ › **Edit code**.

- In **snippets**, click **Add a new snippet**, name it exactly as the file (for example `mlfs-related-products`), and paste the file's contents. Repeat for each snippet you want.
- For the section, in **sections**, click **Add a new section**, name it `mlfs-more-from-collection`, and paste the file.

### 3. Place them

**With the theme editor (no template code):** on the product template, add a **Custom Liquid** block or section where you want the links, and type the render line:

```liquid
{% render 'mlfs-related-products', product: product, limit: 4 %}
{% render 'mlfs-product-collections', product: product, exclude: 'all,frontpage,sale' %}
```

On the article template: `{% render 'mlfs-article-products', article: article %}`. On the collection template: `{% render 'mlfs-related-collections', resource: collection, current: collection %}`.

The section appears in the theme editor's **Add section** list on product templates as **More from this collection**.

**Vendor and type links** replace your theme's own output. Find where the product template prints the vendor (search the theme code for `product.vendor`, `link_to_vendor` or `url_for_vendor`) and swap that line for:

```liquid
{% render 'mlfs-vendor-type-links', product: product, vendor_prefix: 'brand-' %}
```

Use `vendor_prefix` if your brand collections have a prefix in their handle (`/collections/brand-hilltop-estates`). With no matching collection, the name prints as plain text.

### 4. Fill in the metafields

Open a product, scroll to **Metafields**, and pick the related products or collections. Bulk editor or CSV import works too. Products with an empty field show nothing (the section falls back to the product's first collection).

### 5. Check it

1. Preview two products, one with the metafields set and one without.
2. **View page source** (not Inspect) and search for one of the new link targets. It must be there.
3. Crawl a handful of product URLs with JavaScript rendering off and confirm the new inlinks.

### Styling

The snippets use your theme's styles. Add this to your theme's CSS if you want a simple list:

```css
.mlfs-links{margin:2rem 0}
.mlfs-links__list{list-style:none;padding:0;display:grid;gap:.4rem}
.mlfs-links__list--inline{display:flex;flex-wrap:wrap;gap:.4rem 1rem}
```

## Parameters

| Snippet | Parameters (defaults) |
|---|---|
| `mlfs-related-products` | `product`, `limit` (4), `heading` ("Related products"), `skip_sold_out` (false) |
| `mlfs-related-collections` | `resource`, `current`, `limit` (6), `heading` ("Related categories") |
| `mlfs-product-collections` | `product`, `exclude` ("all,frontpage"), `limit` (4), `label` ("Shop more in") |
| `mlfs-vendor-type-links` | `product`, `vendor_prefix`, `type_prefix`, `show_vendor` (true), `show_type` (true), `vendor_label` ("Brand"), `type_label` ("Category") |
| `mlfs-article-products` | `article`, `limit` (4), `heading` ("Shop the products in this post") |
| section | heading, products to link (2–8), collections to skip: set in the theme editor |

## Tested how, and what isn't

`test/render_test.mjs` renders every snippet and the section with [LiquidJS](https://github.com/harttle/liquidjs) against the JSON in `sample_data/` (objects shaped like Shopify's Liquid `product`, `collection`, `article` and `metafield` objects) and checks 15 cases: the links that must appear, the ones that must not (the page itself, excluded and empty collections, `?q=` URLs), the link count, and that empty data prints nothing. All 15 pass. The HTML each case produced is in `sample_output/`.

```bash
cd test && npm install && npm test
```

LiquidJS is a separate implementation of Liquid, so this proves the syntax and the logic, not identical behaviour in a Shopify theme. Shopify-only parts are stubbed in the test (`handleize`, the `{% schema %}` tag, `collections` as a global). The snippets have not yet been run on a live Shopify theme: try them on a development store or a theme copy first.

Lazarina Stoy, [MLforSEO](https://www.mlforseo.com/). MIT licence.
