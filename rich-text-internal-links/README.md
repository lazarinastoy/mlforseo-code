# Rich text internal links: Contentful, Sanity and Storyblok

A cheat sheet and small resolvers that turn an internal link stored in headless CMS rich text into a real, crawlable `<a href="/path/">`, plus an audit that lists every link in a body with the href it gets and whether it resolved. By [Lazarina Stoy](https://www.mlforseo.com/experts/lazarina-stoy/) for [MLforSEO](https://www.mlforseo.com/). Checked 5 December 2026.

**Cheat sheet (PDF, 2 pages):** [`rich-text-internal-links-cheat-sheet.pdf`](rich-text-internal-links-cheat-sheet.pdf)

## Why this exists

In a headless CMS, a link inside the body text is data that points at another entry, not HTML. Your front end has to turn it into an `<a href>`, and the defaults don't always do that. With the sample data in this folder, the official renderers produce:

| CMS | Stored as | What the official renderer outputs without a custom link renderer |
|---|---|---|
| Contentful | `entry-hyperlink` node with `data.target.sys.id` | `<span>type: entry-hyperlink id: 4kMeansTerm</span>`: no link, and the anchor text is gone |
| Sanity | an `internalLink` annotation in `markDefs` with a `reference` | `<span class="unknown__pt__mark__internalLink">K-means</span>`: no link |
| Storyblok | a `link` mark with `linktype: "story"`, a `uuid` and an `href` | `<a href="glossary-term/k-means-clustering">`: a relative link built from the slug saved with the link, which resolves against the current folder and can be out of date |

Checked with `@contentful/rich-text-html-renderer` 17.2.3, `@portabletext/to-html` 6.0.0 and `@storyblok/richtext` 5.5.2 (see `test/official-renderers.test.ts`). Google only follows links that are an `<a>` element with an `href` ([Make your links crawlable](https://developers.google.com/search/docs/crawling-indexing/links-crawlable)), so each of these is an internal link your editors added and crawlers never see.

## What's inside

| File | What it does |
|---|---|
| `contentful/resolve.ts` | Renders a Contentful rich text document to HTML with zero dependencies. Builds an id → entry map from a REST response (`includes.Entry`) or from GraphQL (`links.entries.hyperlink`) |
| `sanity/resolve.ts` | Renders Portable Text with zero dependencies. Resolves `internalLink` annotations from a GROQ projection (`sanity/queries.groq`) or from documents you already fetched; drafts don't count as published |
| `storyblok/resolve.ts` | Renders Storyblok richtext with zero dependencies. Resolves story links by `uuid` against the Links API, keeps `#anchor`s, and resolves multilink fields too |
| `*/official-renderer.ts` | The same fix using each CMS's own renderer: Contentful `renderNode`, Portable Text `components.marks`, Storyblok `renderers.link` |
| `audit.ts` | Renders the sample (or your exported JSON) and writes `out/links_audit.csv`: one row per link with anchor, target, href and status |
| `sample_data/` | Mock responses shaped like each documented API response: Contentful REST and GraphQL (plus a list of link targets), a Sanity GROQ result and raw documents, a Storyblok story and Links API response, `routes.json`, and `pair_links_sample.csv` (six link-menu rows) |
| `write-back/insert-link.ts` | Adds one approved link to a Contentful, Sanity or Storyblok body by splitting a text node (never a string replace): paragraphs and list items only, first whole-word match, skips headings, code, existing links and pages that already link to the target |
| `write-back/dry-run.ts` | Reads approved link-menu rows (the course's `pair_links.csv` columns), finds source and target by URL, prints a before/after per row, and saves a backup, the proposed JSON and an undo log. It never calls an API |
| `test/` | 28 tests with Node's built-in test runner |
| `cheat-sheet/` | The HTML source of the PDF and `build_pdf.sh` (headless Chrome) |

## Run it

You need [Node.js](https://nodejs.org/) 22.18 or later: the files are TypeScript that Node runs directly, with no build step.

```bash
cd rich-text-internal-links
node audit.ts --cms all          # zero dependencies: renders all samples and writes out/links_audit.csv
npm install                      # only for the official-renderer examples and their tests
npm test                         # 28 tests
```

Part of the output on the sample data:

```
storyblok: blog/what-ml-clustering-is-and-where-it-fits-in-seo
  7 links: 4 ok, 1 fallback, 1 unresolved, 0 no route, 1 external
  [ok        ] "K-means" -> /glossary-term/k-means-clustering/   resolved by uuid
  [ok        ] "cosine similarity" -> /glossary-term/cosine-similarity/   resolved by uuid
  [unresolved] "hierarchical clustering" -> (plain text, no link)   target story is not published
  [ok        ] "choosing k" -> /glossary-term/k-means-clustering/#choosing-k   resolved by uuid
  [external  ] "scikit-learn clustering guide" -> https://scikit-learn.org/stable/modules/clustering.html
  [ok        ] "SERP vs semantic keyword clustering" -> /blog/keyword-clustering-serp-vs-semantic/   resolved by uuid
  [fallback  ] "old clustering notes" -> /blog/old-clustering-notes/   uuid not in the Links API map: used the saved slug, check it
```

### Statuses

| Status | Meaning | What to do |
|---|---|---|
| `ok` | Resolved to a path | Nothing |
| `unresolved` | The target isn't in the response: unpublished, deleted, or the Contentful `include` depth is too low. The words render as plain text | Publish the target, fix the link in the CMS, or raise `include` |
| `no-route` | The target's content type has no URL pattern in your route map | Add the pattern to `routes.json` (or your own map). The resolver never guesses a URL |
| `fallback` | Storyblok only: the uuid wasn't in the Links API map, so the slug saved with the link was used | Check the URL. Set `allowCachedFallback: false` to render plain text instead |
| `external` | A link to another site | Nothing |

## Use it on your own content

1. **Write your route map.** One pattern per content type, e.g. `{ "glossaryTerm": "/glossary-term/{slug}/", "blogPost": "/blog/{slug}/" }`, matching your canonical URLs (trailing slash included). Storyblok needs none: paths come from the Links API.
2. **Fetch the body and its targets.**
   - Contentful REST: `GET /spaces/{space}/environments/{env}/entries?content_type=blogPost&include=1`. GraphQL: request `body { json links { entries { hyperlink { sys { id } __typename ... on GlossaryTerm { slug } } } } }`.
   - Sanity: run `sanity/queries.groq`. If your annotation isn't called `internalLink`, change it there and pass `internalLinkTypes` to `renderBlocks`.
   - Storyblok: the story from `GET /v2/cdn/stories/{slug}` and the link map from `GET /v2/cdn/links` (paginate on big spaces; with `version=draft` unpublished stories come back with `published: false`).
3. **Save the JSON** and run `node audit.ts --cms contentful --file your.json` (or `sanity`, `sanity-raw`, `storyblok --links your-links.json`). Read every `unresolved`, `no-route` and `fallback` row.
4. **Fix the renderer** in your front end: copy the `official-renderer.ts` for your CMS (or the zero-dependency `resolve.ts`) into your link component. In React, return `next/link` or your router's link: both render a real `<a href>`.
5. **Check the built HTML**: `curl -s https://your-site/page/ | grep -o 'href="[^"]*"'` should show the path, in the server response, before any JavaScript runs.

## Write approved links back (dry run)

When a link should live in the content itself (editors see it, it survives a change of front end), add it to the stored JSON through the CMS's management API. Do the dry run first:

```bash
node write-back/dry-run.ts --cms contentful --rows sample_data/pair_links_sample.csv
node write-back/dry-run.ts --cms sanity --rows your_pair_links.csv --content your-export.json
node write-back/dry-run.ts --cms storyblok --rows your_pair_links.csv --content story.json --targets links.json
```

On the sample (the same six rows for each CMS):

```
=== https://www.example.com/blog/what-ml-clustering-is-and-where-it-fits-in-seo/ (contentful 1mlClusteringPost) ===
- This is why the algorithms you reach for on text, spectral clustering, hierarchical clustering, LDA, and neural or transformer-based approaches, differ from the K-means and DBSCAN you would use on numbers.
+ This is why the algorithms you reach for on text, spectral clustering, hierarchical clustering, LDA, and neural or transformer-based approaches, differ from the K-means and [DBSCAN] you would use on numbers.
  -> https://www.example.com/glossary-term/dbscan/
...
6 rows:
    2  would insert (dry run)
    1  skipped: anchor only in a heading, an existing link or code
    1  skipped: the page already links to the target
    1  skipped: status proposed
    1  skipped: target URL not found (unpublished, or no route for its type)
Dry run only, nothing sent. 1 entry changed in memory.
```

It writes three receipts to `out/write-back/`: `backups/` (the original field and the version you read, per entry), `proposed/` (the new field value and how to send it; for Sanity, a ready mutations body that patches a draft copy) and `undo_log.csv` (one line per row, every run). To undo a write, send the backup's `original` value back the same way, or restore the entry from the CMS's own version history.

Sending is up to you, one reviewed batch at a time: Contentful `PUT` the whole entry with `X-Contentful-Version`, Sanity `POST /data/mutate` with `dryRun=true` first, Storyblok `PUT` with `"publish": false`. Those calls are documented on page 2 of the cheat sheet and were not run against a live space.

## Limits

- **No live API calls were made.** The sample responses follow the shapes in each CMS's documentation (linked in each `resolve.ts`), and the official renderers were run on them. Field and annotation names are set per project: check your own schema.
- The zero-dependency renderers cover paragraphs, headings, lists, quotes, decorators and links. Embedded entries, bloks, images, tables in Storyblok and custom block types are skipped on purpose: render them with your own components. Nested Portable Text lists are flattened to one level.
- Contentful asset hyperlinks and cross-space resource links are rendered as text.
- `write-back/` prepares changes and never sends them. The management API calls on page 2 of the cheat sheet come from each CMS's documentation and are untested here.

## Go deeper

Read the companion post on [internal linking in a headless CMS](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/headless-cms-internal-linking/). The full build, from an approved link menu to links written through the CMS API with a dry run and an undo log, is Module 5 of [AI-powered Internal Linking Audit and Automation](https://www.mlforseo.com/courses/ai-powered-internal-linking-audit-and-automation/) on MLforSEO Academy, led by Sam Torres.

## Sources

[Contentful rich text](https://www.contentful.com/developers/docs/concepts/rich-text/), [Contentful links](https://www.contentful.com/developers/docs/concepts/links/), [Contentful GraphQL schema generation](https://www.contentful.com/developers/docs/references/graphql/schema-generation/), [contentful/rich-text](https://github.com/contentful/rich-text); [Sanity: internal and external links](https://www.sanity.io/guides/portable-text-internal-and-external-links), [Presenting Portable Text](https://www.sanity.io/docs/developer-guides/presenting-block-text), [Perspectives](https://www.sanity.io/docs/content-lake/perspectives), [portabletext/to-html](https://github.com/portabletext/to-html); [Storyblok fields](https://www.storyblok.com/docs/concepts/fields), [Links API](https://www.storyblok.com/docs/api/content-delivery/v2/links/retrieve-multiple-links), [@storyblok/richtext](https://github.com/storyblok/monoblok/tree/main/packages/richtext), [monoblok issue #146](https://github.com/storyblok/monoblok/issues/146); Google Search Central, [Make your links crawlable](https://developers.google.com/search/docs/crawling-indexing/links-crawlable).

## Credit and licence

Created by Lazarina Stoy · MLforSEO. MIT licence (see the repository root). Free to use and adapt; please keep the credit.
