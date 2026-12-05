# Where internal links live on Shopify: a 10-location checklist

A two-page printable checklist (PDF) of the ten places a Shopify store's internal links come from, with a crawlability flag for each:

- **In the source**: the server sends the link in the HTML, so every crawler can follow it.
- **Check**: depends on your theme or app; view the page source to confirm.
- **Not in the source**: added later by JavaScript, so crawlers that don't run it never see the link.

The ten locations: main menu, footer menu, breadcrumbs, rich text bodies (products, pages, blog posts), collection pages, theme sections and blocks, metafields and metaobjects, product recommendations, vendor and type links, and the blog. Page two adds the three ways apps add links (saved into the body, app block, app embed or script) and the one test that works for every location.

Part of [`shopify-internal-links`](../README.md). Pairs with the MLforSEO guide [Shopify internal linking: where links live and how to add them](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/shopify-internal-linking/).

| File | What it is |
|---|---|
| `shopify-internal-links-checklist.pdf` | The checklist, A4 |
| `shopify-internal-links-checklist.html` | The source |
| `build.sh` | Renders the HTML to PDF with headless Chrome |

Facts behind the flags, checked on 5 December 2026: the recommendations endpoint and the default robots.txt rules (Shopify Help Center, shopify.dev, and live stores' default robots.txt), the vendor and type `?q=` URLs (shopify.dev Liquid filter reference), app blocks and app embeds (shopify.dev theme app extensions), and crawlable links (Google Search Central).

Lazarina Stoy, [MLforSEO](https://www.mlforseo.com/). MIT licence.
