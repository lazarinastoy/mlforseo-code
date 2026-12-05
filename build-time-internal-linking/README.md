# Build-time internal linking for Next.js and Astro

Related links, a "where this is mentioned" list and editor-pinned links, all picked when the site is **built** and written into the HTML as ordinary `<a href>` links. Nothing loads in the browser afterwards, so crawlers see every link on the first fetch, and there is no widget, script or API call at page view.

- **Related pages**: a small, transparent score from shared tags ([Jaccard similarity](https://www.mlforseo.com/glossary-term/jaccard-similarity/)), the same category and, optionally, [embeddings](https://www.mlforseo.com/glossary-term/embedding/) compared with [cosine similarity](https://www.mlforseo.com/glossary-term/cosine-similarity/). Picks the top N per page.
- **Where this is mentioned**: for every page, the other pages that name it (by title or the other names you list), and whether they already link to it. Those unlinked mentions are the easiest in-body links to add by hand.
- **Approved link menu (optional)**: a CSV of links you have already reviewed. Rows with status `approved` are pinned to the top of the related list. A pinned row that points at a page missing from the build is skipped and printed as a warning, so it can't become a broken link.
- **Two working examples**: Next.js 16 (App Router, static export) and Astro 7 (content collections), built from the same 10 sample posts and producing identical related links.

The scoring code is plain JavaScript with no dependencies (`lib/`), so it also fits Eleventy, a custom build script, or a nightly job that writes JSON for any CMS.

Written for the MLforSEO post [Build-time internal linking for Next.js and Astro](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/nextjs-astro-build-time-internal-linking/). To stop broken internal links on the same sites, see the companion folder [`static-site-link-checks/`](../static-site-link-checks/).

## What's in the folder

```
lib/                     the shared code (copy this folder into your project)
  related.mjs            scorePair, relatedFor, buildRelatedIndex
  mentions.mjs           buildMentionsIndex and its matching helpers
  link-menu.mjs          readLinkMenu: the approved-links CSV
  frontmatter.mjs        tiny front matter reader, only for the preview script
  index.mjs, index.d.mts entry point and TypeScript types
scripts/
  preview.mjs            preview every page's links as CSV, without building the site
  make_embeddings.py     optional: write embeddings.json with a small open model
test/                    node:test unit tests (25)
examples/
  content/posts/*.md     10 sample posts, shared by both examples
  content/embeddings.json  384-dimension vectors for the samples (all-MiniLM-L6-v2)
  content/link_menu.csv  a sample approved link menu
  nextjs/                Next.js 16 App Router example
  astro/                 Astro 7 content collections example
```

## Try it

```bash
cd build-time-internal-linking
npm test                       # 25 tests, no install needed (Node 18+)
npm run preview                # writes preview/related_preview.csv and preview/mentions_preview.csv

cd examples/nextjs && npm install && npm run build     # HTML in out/
cd ../astro       && npm install && npm run build      # HTML in dist/
```

The preview on the sample content prints:

```
Link menu: {"approved":6,"proposed":2,"rejected":1} rows by status; using approved
  skipped https://www.example.com/blog/k-means-for-seo/ -> https://www.example.com/courses/clustering/: target_url outside basePath
10 pages, 30 related links (4 pinned from the menu), embeddings: yes
19 mentions, 14 of them not linked yet
WARNING link menu: "topic-clusters" -> "site-architecture-guide" points at a page that is not in this build (skipped)
```

And three rows of `related_preview.csv`, for the "Finding orphan pages" post:

| source | position | target | score | pinned | reason |
|---|---|---|---|---|---|
| orphan-pages | 1 | topic-clusters | 0.2625 | true | approved in link menu (lab38-2026-11-20) |
| orphan-pages | 2 | internal-link-audit | 0.9146 | false | shared tags: internal-linking, audits, crawling; same category; similarity 0.72 |
| orphan-pages | 3 | related-posts-at-build-time | 0.4757 | false | shared tags: internal-linking; same category; similarity 0.50 |

That's exactly what ends up in the built page, in both examples:

```html
<nav aria-labelledby="related-heading" class="related"><h2 id="related-heading">Related reading</h2><ul>
<li data-pinned="true"><a href="/blog/topic-clusters/">Topic clusters and hub pages</a></li>
<li><a href="/blog/internal-link-audit/">How to run an internal link audit</a></li>
<li><a href="/blog/related-posts-at-build-time/">Related posts at build time</a></li></ul></nav>
```

Confirm it on your own build with `grep -o '<nav aria-labelledby="related-heading".*</nav>' out/blog/orphan-pages/index.html`.

## How the score works

For a source page and a candidate page:

```
score = (0.5 × tag overlap + 0.2 × same category + 0.3 × cosine similarity) / total weight used
```

- **Tag overlap** is Jaccard similarity: shared tags divided by all distinct tags on the two pages.
- **Same category** is 1 or 0.
- **Cosine similarity** comes from `embeddings.json` if you have one. If either page has no vector, that part and its weight are left out, so the score stays between 0 and 1 and pages without embeddings are still ranked fairly.

A candidate needs at least `minScore` (default 0.1) to be shown, a page never links to itself, and ties go to the newer page, then alphabetically, so the same content always gives the same links and builds don't reshuffle. Change the weights with `weights: { tags, category, embedding }`.

Every link comes back with a `reason` ("shared tags: internal-linking; same category; similarity 0.53"), so you can log or review why it was picked.

## Drop it into an existing site

1. **Copy `lib/` into your project**, for example as `src/lib/internal-links/`. It has no dependencies.
2. **Map your content to pages.** The code needs `{ slug, url, title }` per page, plus whatever you have of `tags`, `category`, `date`, `aliases` (other names the page goes by, for mentions) and `body` (raw Markdown or HTML, for mentions). The examples read an `aka:` front matter field into `aliases`, because Hugo reserves `aliases` for redirects.
3. **Compute once per build, look up per page.** Call `buildRelatedIndex(pages, { n: 3, embeddings, pins })` and `buildMentionsIndex(pages, { toSlug })` once, cache the result in a module variable, and read `related[slug]` and `mentions[slug]` in the page template. Both examples do this in one file: [`examples/nextjs/lib/content.ts`](examples/nextjs/lib/content.ts) and [`examples/astro/src/lib/links.ts`](examples/astro/src/lib/links.ts).
4. **Render ordinary links.** In Next.js, a server component with `next/link` (it renders `<a href>`). In Astro, a plain `<a href>`. Don't fetch related posts in the browser: links added after load may not be seen by crawlers that don't render JavaScript.
5. **Optional: embeddings.** `pip install -r scripts/requirements.txt`, then `python scripts/make_embeddings.py --content <your posts folder> --out embeddings.json`. Run it when content changes, or as a CI step before the build. The build only reads the file. It uses `sentence-transformers/all-MiniLM-L6-v2`, which runs on a laptop; any model works as long as the file is `{ "slug": [numbers] }`.
6. **Optional: pinned links.** Point `readLinkMenu(csvText, { basePath: '/blog/' })` at your approved link menu (columns below) and pass its `pins` to `buildRelatedIndex`. Print `warnings` in your build log.

### Next.js notes (App Router)

- Pages are generated with `generateStaticParams` and `dynamicParams = false`, so related links are computed at build time for every post. The example uses `output: 'export'` and writes HTML to `out/`; remove that line if you deploy a server, and the blocks still render on the server.
- hrefs from data are cast with `as Route` because the example switches on `typedRoutes`, which type-checks every literal `<Link href>` at `next build`.
- With a headless CMS, replace `loadPages()` with your CMS query (Contentful, Sanity, Storyblok...) and keep the rest. If a related link should change when content is published, trigger a rebuild from the CMS webhook.
- `turbopack.root` in the example's `next.config.ts` only exists so the example can import `../../lib`. Drop it once `lib/` lives inside your project.

### Astro notes

- The collection is defined in `src/content.config.ts` with the `glob()` loader; the page uses `getStaticPaths()` and `render()`. `entry.body` gives the raw Markdown for the mentions index.
- If you prefer hand-picked related posts in front matter, Astro's `reference('posts')` works alongside this: resolve them with `getEntries()` and pass them as `pinned`.

## The approved link menu

Columns (the link menu format from the **AI-powered Internal Linking Audit and Automation** course, Lab 3.8):

```
batch_id, generated_at, status, source_url, target_url, anchor, priority_score, rationale, similarity, qa_flags
```

Only rows with `status` = `approved` are used (case doesn't matter). Rows are matched to pages by URL path under `basePath`; anything outside it (a course page, another site) is skipped and listed. If you record `applied` back into the menu once links are live, pass `statuses: ['approved', 'applied']` so those links stay pinned on the next build.

The sample menu has 9 rows: 6 approved, 2 proposed, 1 rejected. Of the approved rows, 4 become pinned links, one points outside `/blog/` and one points at a page that isn't in the build (it shows up as the warning above).

## What was tested (5 December 2026)

- `npm test`: 25 unit tests pass (Node 26.8, `node --test`): scoring, ties, pins, CSV parsing (quotes, commas and newlines inside fields, BOM), URL-to-slug mapping, mentions (whole words, acronyms, overlapping names, link detection) and front matter.
- **Next.js 16.5.0**: `next build` with Turbopack and `output: 'export'` produced 10 post pages. The related and mentions blocks are in the HTML of every page as `<a href>` links. A literal `<Link href>` with a wrong route failed the build through `typedRoutes`.
- **Astro 7.4.14**: `astro build` produced the same 10 pages, and the related links in every page match the Next.js build exactly.
- **lychee 0.24.2**, offline, on both outputs: 92 links (Next.js) and 75 links (Astro) checked, 0 broken.
- `make_embeddings.py` with sentence-transformers 5.1.2 wrote the sample `embeddings.json`.

## Limits

- The score is deliberately simple. It's good at "more on this topic" and poor at "what to read next in a sequence"; for that, pin links or add a `series` field.
- Tags carry a lot of weight. If your tags are inconsistent, clean them first or lower the tag weight and lean on embeddings.
- Related blocks are template links: useful for discovery and for avoiding orphan pages, and no replacement for in-body links written in a sentence.
- Mentions are matched by name only. A page with a broad title such as "Clustering" matches every sentence that uses the word: give it a more specific title, or leave it out with the `exclude` option.

## Licence and credit

MIT, like the rest of this repository. Made by Lazarina Stoy, MLforSEO.

The course **AI-powered Internal Linking Audit and Automation** (led by Sam Torres; Module 5, "Shipping Links in Your CMS: WordPress and Beyond", is a guest module) builds the approved link menu in Lab 3.8 and covers headless and static implementation end to end in Lesson 5.7: <https://www.mlforseo.com/courses/ai-powered-internal-linking-audit-and-automation/>
