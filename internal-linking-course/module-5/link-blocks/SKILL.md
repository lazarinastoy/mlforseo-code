---
name: link-blocks
description: Build, adapt and test rule-based internal link blocks ("template blocks") for a user's own website, such as related posts by category, a topical recommendation card, sibling items in the same category with a "See all N" link, and a "where this term shows up" mentions list built offline. Use when someone wants automatic internal links in their templates, a related-posts block without a heavy plugin, a glossary or hub that links to its siblings, or to adapt link-blocks.php, build_mentions.py or crawl_link_zones.py from the MLforSEO internal linking course to their site. Not for editing links inside individual post bodies one by one.
---

# Link blocks

A link block is part of a template that writes internal links by rule on every page of a type. This skill helps you build or adapt four of them for the user's own site, using the reference files in this folder:

- `link-blocks.php`: WordPress must-use plugin, shortcodes `[lb_related]`, `[lb_topic_card]`, `[lb_siblings]`, `[lb_mentions]`
- `build_mentions.py`: offline index for `[lb_mentions]`, written to post meta over the REST API
- `crawl_link_zones.py`: crawler that labels every link by the zone it sits in, to measure before and after
- `README.md`: the user-facing guide (install, shortcode reference, undo)

Read the relevant file before changing it. Adapt the existing code; don't start from scratch unless the user's CMS isn't WordPress.

## 1. Ask first

Before you write or change anything, find out:

1. **CMS and hosting.** WordPress? If not, translate the same rules to their system (a Liquid include on Shopify, a component in Next.js or Astro, a template partial in Hugo) and skip the PHP.
2. **Theme type** (WordPress). Block theme (Site Editor, templates are blocks) or classic theme (`single.php`)? Is there a child theme? This decides where the shortcode goes.
3. **Content model.** Which post types and taxonomies matter? Get the REST base of each from `/wp-json/wp/v2/types` and `/wp-json/wp/v2/taxonomies`. Is there a glossary or a hub with categories?
4. **Which block, and what for.** Related reading, a topical card (what are the items and their keywords?), siblings in a category, or a mentions index. Start with one block.
5. **Primary category.** Do they use Rank Math or Yoast primary categories? If not, multi-category posts fall back to the alphabetically first category.
6. **Access and safety.** Is there a staging site? Can they upload to `wp-content/mu-plugins/` (SFTP, File Manager), or do they use a snippets plugin? Which page cache runs (LiteSpeed, WP Rocket, Cloudflare)?

## 2. Rules for each block

**Related (`[lb_related]`)**: same category newest first: the primary category first, then the post's other categories, then shared tags to fill up to `count`. Exclude the current post, the default "Uncategorized" category, drafts, private and password-protected posts. Cache the list of IDs (not the HTML) in a transient keyed by post ID + modified time + arguments.

**Topic card (`[lb_topic_card]`)**: first match wins, in this order: per-post override meta `_lb_card` (an item key, or `none` to hide) → keyword in the title → keyword in category/tag names → `default`. All items and keywords live in ONE array (`lb_default_card_items()`, filterable with `lb_card_items`). Keywords match whole words, case-insensitive. Items with no URL are skipped. Never recommend a page to itself. The anchor is the item title, never "Read more".

**Siblings (`[lb_siblings]`)**: other published items of the same post type sharing the post's primary term in one taxonomy, alphabetical, up to `limit`, current excluded. If the term holds more than `limit` others, add "See all N" to the term archive, or to `all_url` with `{slug}` / `{term_id}` placeholders when the hub is a filtered page. If the taxonomy has no public archive and no `all_url`, leave the link out.

**Mentions (`[lb_mentions]`)**: render JSON from post meta, `{"group": [{"id", "title", "url"}]}`. Prefer the live title and permalink of `id`; skip IDs that are no longer published and the current post. Render nothing when empty. Only read meta keys on an allow-list (`lb_mentions_meta_keys`). Build the index offline with `build_mentions.py`: title, title without brackets, acronym in brackets, aliases; whole words; short ALL-CAPS and mixed-case acronyms case-sensitive; title hits ×3; `--min-score` and `--top`; dry run by default.

**Meta over REST**: `register_post_meta` with `show_in_rest`, a `sanitize_callback` and an `auth_callback` (`current_user_can( 'edit_post', $post_id )`). Underscore keys are protected: without an `auth_callback` every REST write fails with 403. The REST API only shows meta on post types that support `custom-fields`, so add that support for custom post types the user lists.

## 3. Safeguards (always)

- **Never link a page to itself**, and only link to published, viewable, non-password-protected items.
- **Escape all output**: `esc_url()` for URLs, `esc_html()` for text, `esc_attr()` for attributes. Use `WP_Query`/`get_posts` with `tax_query`, never hand-written SQL. No external calls on page load.
- **Cache** anything that queries on page load (transients keyed by post ID + modified time). Tell the user that their page cache sits on top and needs purging.
- **One line of HTML per block**, so `wpautop()` doesn't add stray `<p>` and `<br>` tags.
- **Undo = remove the file.** Keep everything in one mu-plugin with no tables and no options. Tell the user to remove the shortcodes from templates first, or they'll show as plain text.
- **Automatic placement stays opt-in** (`lb_auto_append`), guarded by `is_singular() && in_the_loop() && is_main_query()`, and skipped when the shortcode already rendered.
- **Writes are opt-in.** `build_mentions.py` is a dry run unless the user adds `--apply` with an application password. Each REST write counts as an edit and changes the post's modified date (and may trigger IndexNow, cache purges or other `save_post` hooks), so the script only writes posts whose list changed.
- Never install anything on a production site yourself. Give the user the file and the steps, or work on their staging site with their permission.

## 4. Test checklist

1. `php -l link-blocks.php` (the PHP version the site runs). If there's no local PHP, ask the user to run it, or run it on their server.
2. On **staging**: upload the mu-plugin, place one shortcode, open three posts: one with several categories, one with only "Uncategorized", one with no tags. Check the current post never appears.
3. View source: one `<section class="lb-block ...">` per block, headings in order, no `[lb_` text left on the page, the inline CSS printed once.
4. Topic card: a post whose title has a keyword, one that matches only by tag, one with `_lb_card` set, one with `_lb_card` = `none`.
5. Siblings: a term with more than `limit` items shows "See all N", a small term doesn't.
6. Mentions: `python build_mentions.py ...` dry run, read `mentions_preview.csv` with the user, then `--apply` on staging; reload a term page.
7. Purge the page cache (and CDN).
8. Crawl before and after: `python crawl_link_zones.py --sitemap <url> --limit 20 --out before.csv`, then again with `--out after.csv`. Compare the `block: ...` zone counts and the list of pages with no non-navigation links in. Links in `other` mean the zones need the theme's selectors (`--zones zones.json`).
9. Run `python -m unittest discover tests` after changing the Python matching or zone rules.
10. Only then repeat on production, and write down the undo steps for the user.
