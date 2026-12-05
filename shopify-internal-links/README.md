# Shopify internal links

Free tools for adding internal links to a Shopify store where crawlers can see them: in the theme, in the content, and checked against where each kind of link actually ends up.

| Folder | What it is | Use it when |
|---|---|---|
| [`checklist/`](checklist/) | **Where internal links live on Shopify**: a printable 10-location checklist (PDF) with a crawlability flag for each location | You want to audit a store's links before changing anything |
| [`liquid/`](liquid/) | **Liquid snippets**: related products and collections from reference metafields, product-to-collection links, brand and category links to real collections, "shop the products in this post", and a "more from this collection" section | A link should appear on every product, collection or article of a type: put it in the theme |
| [`bulk-editor/`](bulk-editor/) | **Bulk internal-link editor** (Colab notebook + script): writes approved links into product, collection and article bodies through the GraphQL Admin API, with a dry run, backups, a log and rollback | A link belongs in one sentence on one page: write it into the content |

The rule of thumb behind the split: links that follow from the catalogue (this product's collection, its brand, its related products) belong in the theme, where one snippet covers every page and switching it off is one change. Links that depend on a particular sentence belong in the content, written once, with a record of what changed.

Shopify's native product recommendations are filled in by JavaScript from `/recommendations/products`, which the default robots.txt disallows. Keep them for shoppers and add a server-rendered block from `liquid/` for crawlers.

Guides on MLforSEO:
- [Shopify internal linking: where links live and how to add them](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/shopify-internal-linking/)
- [Shopify related products with metafields, no app](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/shopify-related-products-metafields/)

The approval step behind the link menu, the build for every platform and how to measure the result are covered in the course [AI-powered Internal Linking Audit and Automation](https://www.mlforseo.com/courses/ai-powered-internal-linking-audit-and-automation/).

**Testing status:** the Liquid snippets are rendered and checked with LiquidJS on sample data (15 cases), and the bulk editor runs end to end on mocked Admin API responses (16 tests plus the executed notebook). Neither has been run on a live Shopify store yet: use a development store or a theme copy first.

Lazarina Stoy, [MLforSEO](https://www.mlforseo.com/). MIT licence.
