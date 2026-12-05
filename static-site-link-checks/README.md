# Stop broken internal links at build time

Settings, configs and a GitHub Actions workflow that fail your build (or your pull request) when an internal link points at a page or `#heading` that doesn't exist. Covers Hugo, Astro (Starlight and plain Astro), Eleventy, Next.js, Gatsby, Docusaurus and MkDocs.

The idea is simple: use the generator's own check where it has one, and run [lychee](https://github.com/lycheeverse/lychee) on the built HTML everywhere else. The built HTML is what crawlers and readers get, so it's the version worth checking.

Written for the MLforSEO post [Stop broken internal links at build time](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/broken-internal-links-build-time/). Companion folder: [`build-time-internal-linking/`](../build-time-internal-linking/), which adds related links at build time.

## What each generator does on its own

Versions are the ones I tested on 5 December 2026, except Gatsby (see "What was tested").

| Generator | Native check | What it catches | What to add |
|---|---|---|---|
| **Hugo** 0.171 | `refLinksErrorLevel = "ERROR"` (already the default) | Broken `ref` / `relref` shortcodes only. Plain Markdown links are passed through silently by the built-in render hook. | [`hugo/layouts/_markup/render-link.html`](hugo/layouts/_markup/render-link.html): fails the build on any unresolved Markdown link. Config in [`hugo/hugo.toml`](hugo/hugo.toml). |
| **Astro + Starlight** | [starlight-links-validator](https://github.com/HiDeoo/starlight-links-validator) plugin | Broken internal links and `#hashes` in Markdown and MDX, at `astro build` | [`astro-starlight/astro.config.mjs`](astro-starlight/astro.config.mjs) |
| **Astro** (no Starlight) 7.4 | None. A build with a broken link completed without a warning. | Nothing | lychee on `dist/` |
| **Eleventy** 3.1 | None | Nothing | lychee on `_site/` |
| **Next.js** 16.5 | `typedRoutes: true` | Literal `<Link href>` values that match no route, at `next build`. It can't tell which slugs exist under `/blog/[slug]`: `/blog/no-such-post` passes. | [`nextjs/next.config.ts`](nextjs/next.config.ts), then lychee on `out/` (static export) or linkinator against `next start` |
| **Gatsby** 5 | None found in the docs | Nothing | lychee on `public/` |
| **Docusaurus** 3.10 | `onBrokenLinks` (default `throw`), `onBrokenAnchors`, `markdown.hooks.onBrokenMarkdownLinks` | Broken routes, anchors and `.md` file links, at `docusaurus build` | [`docusaurus/docusaurus.config.js`](docusaurus/docusaurus.config.js): set all three to `throw` |
| **MkDocs** 1.6 | `strict: true` + `validation:` | Missing pages, missing anchors, unrecognised links | [`mkdocs/mkdocs.yml`](mkdocs/mkdocs.yml) |

Two defaults surprised me while testing. MkDocs prints a warning for a link to a missing page and still finishes the build with exit code 0 until you add `strict: true`. And Docusaurus only warns about broken anchors and broken `.md` links unless you set them to `throw`.

## Check a built site in one command

[`scripts/check-built-site.sh`](scripts/check-built-site.sh) runs lychee offline with [`lychee.toml`](lychee.toml) on any build folder:

```bash
# install lychee once: https://lychee.cli.rs/guides/getting-started/  (brew install lychee, cargo, or a release binary)
npm run build                                   # or hugo, npx @11ty/eleventy, ...
scripts/check-built-site.sh dist                # Astro / Starlight
scripts/check-built-site.sh out                 # Next.js static export
scripts/check-built-site.sh public              # Hugo, Gatsby
scripts/check-built-site.sh _site               # Eleventy
scripts/check-built-site.sh build               # Docusaurus
```

Try it on the fixture first. It has two broken links on purpose, a renamed post and a renamed heading:

```bash
scripts/check-built-site.sh fixtures/broken-site
```

```
[fixtures/broken-site/index.html]:
[ERROR] file:///.../fixtures/broken-site/blog/missing-post (at 9:18) | File not found. Check if file exists and path is correct
[ERROR] file:///.../fixtures/broken-site/blog/real-post#old-heading (at 10:18) | Cannot find fragment

🔍 6 Total (in 0s) 🔗 6 Unique ✅ 3 OK 🚫 2 Errors 👻 1 Excluded
```

Exit code 2 means broken links were found, so it stops a CI job or a `&&` chain. The external link is "Excluded" because the check runs offline.

What `lychee.toml` sets, and why:

| Setting | Why |
|---|---|
| `offline = true` | Internal links only. No network requests, so it's fast and never fails because someone else's site was down. |
| `include_fragments = "anchor-only"` | `/guide/#missing-heading` fails when no element has that `id`. |
| `index_files = ["index.html"]` | A folder link (`/blog/post/`) needs an `index.html`. Without this, lychee accepts any folder that exists and can't check `#fragments` inside folder links: in my tests it reported a valid heading as missing. |
| `# fallback_extensions = ["html"]` | Uncomment for clean URLs without a trailing slash (`/blog/post` served from `blog/post.html`), which a Next.js static export writes when `trailingSlash` is off. |

`--root-dir` has to be an absolute path, so the script passes it on the command line rather than in the config file.

## GitHub Actions

Copy [`workflows/link-check.yml`](workflows/link-check.yml) to `.github/workflows/` and `lychee.toml` to the root of your repository. Edit the three lines marked `EDIT` (output folder, toolchain, build command). Every pull request then builds the site and fails the check if an internal link or `#fragment` is broken. It uses [lychee-action](https://github.com/lycheeverse/lychee-action) v2, which fails the job on errors by default and writes the report to the job summary.

[`workflows/link-check-external.yml`](workflows/link-check-external.yml) is optional: a weekly run with network requests on, which opens an issue listing broken external links instead of blocking pull requests. External links break on someone else's schedule, so they shouldn't stop you merging.

MkDocs and Docusaurus users can skip lychee in CI entirely: their own build already fails. Hugo users with the render hook can too.

## lychee or linkinator?

Both work. They check different things.

- **lychee** checks every HTML file in the folder. That includes pages nothing links to, so a broken link on an orphan page is still caught.
- **[linkinator](https://github.com/JustinBeckwith/linkinator)** starts at one page and follows links (`--recurse`). Pages that nothing links to are never visited. It can also crawl a running server, which is the easiest check for a Next.js app that isn't a static export:

```bash
npx next build && npx next start -p 3000 &
npx linkinator http://localhost:3000/ --recurse --skip '^(?!http://localhost:3000)'
```

For a folder on disk, use [`linkinator.config.json`](linkinator.config.json):

```bash
npx linkinator ./dist --config linkinator.config.json
```

**A gotcha that makes linkinator pass without checking anything.** A common snippet for skipping external links on a local folder is `--skip "^(?!http://localhost)"`. linkinator 8.1 serves the folder on `http://127.0.0.1`, so that pattern skips every link, including the start page, and prints "Successfully scanned 0 links" with exit code 0, even on a site with broken links. The config here uses `^(?!http://127\.0\.0\.1)`, which I tested against a folder with a known broken link: it found it. If a link check ever reports 0 links, treat it as a failure.

## Generator notes

### Hugo

Hugo fails the build on a broken `ref` or `relref` shortcode, and `refLinksErrorLevel = "ERROR"` is the default. Ordinary Markdown links such as `[text](/blog/post/)` go through Hugo's embedded link render hook, which [does not log an error or warning](https://gohugo.io/render-hooks/links/) when it can't resolve the destination.

[`render-link.html`](hugo/layouts/_markup/render-link.html) replaces it. For every internal destination it tries a page, a page resource and a global resource, also resolves URL-style relative links (`../other-post/`) against the current page, and calls `errorf` when nothing matches:

```
ERROR Broken internal link "/blog/orphan-page/" in blog/anchor-text-guide.md (no page or file matches it)
ERROR error building site: logged 1 error(s)
```

External links, `mailto:` and `#fragment`-only links are left alone. Swap `errorf` for `warnf` if you'd rather see warnings first, then use `hugo build --panicOnWarning` in CI. The hook looks pages up by content path, so links written as URLs only resolve when your URLs follow your content folders (Hugo's default). With custom `permalinks`, write internal links as content paths (`/blog/post.md`) and let Hugo turn them into URLs.

`hugo/hugo.toml` also switches on Hugo's [related content](https://gohugo.io/content-management/related-content/) index, so each page can list its closest pages by tags and categories at build time.

### Astro and Starlight

Starlight: `npm i starlight-links-validator` and add it to the plugins (see [`astro.config.mjs`](astro-starlight/astro.config.mjs)). A broken link fails `astro build` with a pointer to the file and the link:

```
[ERROR] [starlight-links-validator] Links validation failed.
  ╭─ index.md
5 | /blog/orphan-page/
  ·                 ╰── invalid link
5 | /blog/internal-link-audit/#start-with-crawl
  ·                                       ╰── invalid hash
```

Plain Astro has no built-in check ([roadmap discussion #739](https://github.com/withastro/roadmap/discussions/739)). Run lychee on `dist/` after `astro build`, for example as a script in `package.json`:

```json
"scripts": {
  "build": "astro build",
  "check-links": "lychee --config lychee.toml --root-dir \"$PWD/dist\" 'dist/**/*.html'"
}
```

### Eleventy and Gatsby

No built-in check that I could find in either. Build, then run lychee on `_site/` (Eleventy) or `public/` (Gatsby) with the script or the workflow above.

### Next.js

`typedRoutes: true` makes `next build` fail on a literal `href` that matches no route:

```
app/page.tsx(9,115): error TS2322: Type '"/blgo/orphan-pages"' is not assignable to type 'UrlObject | RouteImpl<"/blgo/orphan-pages">'.
```

It checks route patterns, not content: `/blog/no-such-post` is a valid match for `/blog/[slug]`, so it passes. hrefs that come from data (a CMS, a related-posts list) need `as Route` and aren't checked at all. In my test, a literal with a trailing slash (`"/blog/orphan-pages/"`) failed the type check even with `trailingSlash: true`, so write literal hrefs without it and let Next.js add the slash. Cover the rest by checking the built pages: lychee on `out/` with `output: 'export'`, or linkinator against `next start` for server-rendered apps.

### Docusaurus

`onBrokenLinks` already defaults to `throw`. Set `onBrokenAnchors` and `markdown.hooks.onBrokenMarkdownLinks` to `throw` too (the hook replaced the top-level `onBrokenMarkdownLinks` in Docusaurus 3.9). The broken-link check runs on `docusaurus build`, not in `docusaurus start`.

### MkDocs

`strict: true` turns warnings into a failed build, and the `validation:` block decides which link problems count as warnings. The settings in [`mkdocs.yml`](mkdocs/mkdocs.yml) catch missing pages, missing anchors (MkDocs 1.6+) and absolute links (`relative_to_docs`, 1.6+):

```
WARNING -  Doc file 'index.md' contains a link '/blog/internal-link-audit.md#start-with-crawl', but the doc 'blog/internal-link-audit.md' does not contain an anchor '#start-with-crawl'.
Aborted with 1 warnings in strict mode!
```

## What was tested (5 December 2026, macOS, Node 26, Python 3.9)

| Check | Version | Result |
|---|---|---|
| lychee offline with `lychee.toml` on the Next.js and Astro examples from `build-time-internal-linking/`, a Hugo site, an Eleventy site and a Docusaurus site built from the same sample posts | lychee 0.24.2 (the version lychee-action v2 installs) | 0 errors on all five; the same check failed (exit 2) on a page with a renamed link, a renamed `#heading`, and the fixture |
| Hugo render hook | Hugo 0.171.0 | Clean build passes; broken absolute link, broken relative link and broken `ref` shortcode each fail the build; `#top`, `https:` and `mailto:` links pass through. With the embedded hook, the same broken link built fine. |
| Astro without Starlight | Astro 7.4.14 | Built a page with a broken link without complaint; lychee caught it |
| starlight-links-validator | Astro 7.4.14, Starlight 0.43.2, validator 0.27.1 | Broken link and broken hash both fail `astro build` |
| Eleventy | 3.1.8 | Built a broken link without complaint; lychee caught it |
| Next.js `typedRoutes` | 16.5.0 | Wrong route literal fails `next build`; wrong slug under `/blog/[slug]` passes |
| Next.js server + linkinator | 16.5.0, linkinator 8.1.0 | Crawl of `next start` scanned the site and passed |
| Docusaurus | 3.10.2 | Broken route, broken anchor and broken `.md` link each fail `docusaurus build` with the settings here |
| MkDocs | 1.6.1 | Missing page and missing anchor fail with `strict` + `validation`; with the default config the missing page only warns and the build exits 0 |
| linkinator skip pattern | 8.1.0 | `^(?!http://localhost)` scanned 0 links and passed on a broken site; `^(?!http://127\.0\.0\.1)` found the broken link |

Not tested: **Gatsby** (no build was run; lychee on `public/` is the same check as the other generators) and the **GitHub Actions workflows** themselves (I ran the same lychee version and arguments locally, and the YAML parses, but the workflows have not run on GitHub).

## Limits

- Offline mode checks internal links only. Use the weekly external workflow, or run lychee without `offline` occasionally.
- Only links in the HTML are checked. A link that JavaScript adds after the page loads isn't in the built file, so neither tool sees it (and a crawler that doesn't render JavaScript won't either).
- A link to a URL that your host redirects (a Netlify `_redirects` rule, a Vercel redirect) fails offline, because the old page isn't in the build. That's usually what you want: link to the final URL.

## Licence and credit

MIT, like the rest of this repository. Made by Lazarina Stoy, MLforSEO. lychee, linkinator, starlight-links-validator and each generator belong to their own authors.

The course **AI-powered Internal Linking Audit and Automation** (led by Sam Torres, with a guest module on shipping links in your CMS) covers headless and static sites end to end in Module 5, Lesson 5.7: <https://www.mlforseo.com/courses/ai-powered-internal-linking-audit-and-automation/>
