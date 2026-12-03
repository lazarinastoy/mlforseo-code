# Link blocks: rule-based internal links for your templates

Code for the Module 5 lesson **Shipping template blocks** in *AI-powered Internal Linking Audit and Automation* (MLforSEO Academy, guest module by Lazarina Stoy).

A link block is a small piece of your template that writes links for you, by rule, on every page of a type. You write the rule once ("three newest posts from the same category, never this one"), and every post gets the links, including the posts you publish next year. These are the same four blocks that run on mlforseo.com, rewritten so they work on any WordPress site.

## What's in this folder

| File | What it is |
|---|---|
| `link-blocks.php` | One must-use plugin with four shortcodes: related posts, topic card, siblings, mentions. Delete the file to undo. |
| `build_mentions.py` | Builds the "Where this term shows up" index offline and saves it to post meta over the REST API. Dry run by default. |
| `crawl_link_zones.py` | Crawls your sitemap and labels every internal link by where it sits (nav, footer, content, `block: related`...). Run it before and after. |
| `SKILL.md` | A Claude skill (`link-blocks`), so Claude can adapt these blocks to your site with you. |
| `tests/` | Unit tests for the matching rules and the zone labels: `python -m unittest discover tests` |

## 1. Install the plugin

You need FTP/SFTP or your host's File Manager. Do this on a staging site first.

1. Open `link-blocks.php` and fill in your topic cards in `lb_default_card_items()` (more below). You can skip this step if you only want related posts and siblings.
2. Upload the file to `wp-content/mu-plugins/`. If the `mu-plugins` folder isn't there, create it.
3. That's it. Must-use plugins load on their own, so there's no Activate button. You'll see it under **Plugins > Must-Use**.

**Prefer a snippets plugin?** If you already use Code Snippets or WPCode, you can paste the whole file in as a PHP snippet set to "Run everywhere" (leave out the opening `<?php` line). The rest of this guide is the same. One thing to know: if the snippet ever fails, the snippets plugin switches it off, while a broken mu-plugin file shows an error, so test on staging either way.

## 2. Place the blocks

The plugin doesn't add anything on its own. You decide where each block goes.

**Block theme** (Twenty Twenty-Four, Twenty Twenty-Five, Spectra One, Ollie and so on): go to **Appearance > Editor > Templates > Single Posts**, click where you want the block (usually after the Post Content block), add a **Shortcode** block and type `[lb_related]`. Save. Every post now uses it.

**Classic theme**: in your *child theme's* `single.php`, after `the_content()`, add:

```php
<?php echo do_shortcode( '[lb_related]' ); ?>
```

**Only one post or page**: add a Shortcode block inside that post.

**Automatic, no template edit**: add this one line to a snippet or your child theme's `functions.php`, and `[lb_related]` is added to the end of every single post:

```php
add_filter( 'lb_auto_append', '__return_true' );
```

If the shortcode is also in your template, you won't get it twice. In block themes this needs WordPress 6.4 or newer.

## 3. Shortcode reference

Every shortcode also takes `id="123"` to render for a different post (handy on a hub page).

| Shortcode | What it shows | Attributes (default) |
|---|---|---|
| `[lb_related]` | Posts from the same category, newest first: the primary category first, then the post's other categories, then shared tags to fill up. Never the current post, never "Uncategorized". | `count` (3, max 12), `post_type` (`post`, comma list allowed), `taxonomy` (`category`), `top_up` (`post_tag`, empty to switch off), `heading` (`Related reading`, empty for none) |
| `[lb_topic_card]` | One recommended page, chosen by rules: the post's `_lb_card` override, else a keyword in the title, else a keyword in its category/tag names, else `default`. First match wins. | `eyebrow` (`Recommended next`), `item` (force one item key) |
| `[lb_siblings]` | Other items in the same term, A to Z, with a "See all N" link when there are more than `limit`. Works for any post type and taxonomy, e.g. a glossary and its categories. | `taxonomy` (`category`), `limit` (9), `heading` (`More in {term}`), `all_text` (`See all {count} in {term}`), `all_url` (term archive; or your own hub, e.g. `/glossary/?cat={slug}`), `post_type` (current post's type) |
| `[lb_mentions]` | The index from `build_mentions.py`: groups such as Articles, Pages, Resources, each a list of links. Shows nothing if the post has no index yet. | `meta_key` (`_lb_mentions`), `heading` (`Where {title} shows up`), `max` (6 per group) |

Examples:

```
[lb_related count="4" heading="Keep reading"]
[lb_siblings taxonomy="glossary_category" limit="12" all_url="/glossary/?cat={slug}"]
[lb_topic_card eyebrow="Learn this properly"]
```

### Editing the topic cards

The cards live in one PHP array near the top of `link-blocks.php`:

```php
'internal-linking' => array(
    'title'    => 'The internal linking playbook',
    'url'      => home_url( '/internal-linking-guide/' ),
    'blurb'    => 'How to find the pages that need links, choose anchors and keep it tidy.',
    'keywords' => array( 'internal link', 'internal links', 'anchor text', 'orphan pages' ),
),
```

* **Order matters.** The first item with a matching keyword wins, so put your most specific items first.
* Keywords match **whole words**, ignoring case: `link` doesn't match "LinkedIn". Add plural forms yourself.
* An item with an empty `url` is skipped, so nothing shows until you point it at your own pages.
* `default` shows when nothing else matches. Delete it if you'd rather show no card.
* To pick a card by hand for one post, set the custom field `_lb_card` to the item key (or `none` to hide the card). You can do it with WP-CLI: `wp post meta update 123 _lb_card internal-linking`.

Rather not edit the plugin file? Filter it from a snippet instead:

```php
add_filter( 'lb_card_items', function ( $items ) {
    $items['internal-linking']['url'] = home_url( '/internal-linking-guide/' );
    return $items;
} );
```

### Styling

The plugin prints a tiny stylesheet (a border, some spacing) only on pages that use a block. Every rule has zero specificity, so anything in your theme wins. The classes are `.lb-block`, `.lb-related`, `.lb-card`, `.lb-siblings`, `.lb-mentions`, `.lb-heading`, `.lb-list`, `.lb-more`. To drop the default CSS completely: `add_filter( 'lb_css', '__return_empty_string' );`

## 4. Build the mentions index

`[lb_mentions]` doesn't search anything when a page loads. You build the index on your computer and save it into each term's post meta. That keeps the page fast, and you can check the matches before anything goes live.

```bash
pip install requests

# Dry run: reads your site, prints a table, writes mentions_preview.csv. Writes nothing to the site.
python build_mentions.py --site https://www.example.com --terms-type glossary

# Your "terms" are ordinary posts in one category
python build_mentions.py --site https://www.example.com --terms-type posts --terms-category glossary

# Search a custom post type too, and name its group: REST base=group name
python build_mentions.py --site https://www.example.com --terms-type glossary --sources posts,pages,resource=resources
```

`--terms-type` and `--sources` take the **REST base**, which isn't always the post type name. Open `https://your-site/wp-json/wp/v2/types` and look for `rest_base`.

How a match works:

* A term is found by its title, the title without the part in brackets, an acronym in the brackets ("Named Entity Recognition (NER)" also finds "NER"), and any aliases you add in `aliases.csv` (columns `term,alias`).
* Whole words only, so "NER" never matches "partner".
* Short acronyms and mixed-case names (NER, BERT, kNN) must match exactly; everything else ignores case.
* A mention in a page's title counts three times. A page needs `--min-score` (default 2) to be listed; `--top` (default 6) is the most per group.

Open `mentions_preview.csv`, read the matches, add aliases or raise `--min-score` where it's noisy. When you're happy, save it:

```bash
export WP_USER=your-username
export WP_APP_PASSWORD="xxxx xxxx xxxx xxxx xxxx xxxx"   # Users > Profile > Application Passwords
python build_mentions.py --site https://www.example.com --terms-type glossary --apply
```

The script only writes posts whose list changed. Each write counts as an edit, so those posts get a new "last modified" date. Run it again whenever you publish a batch of content.

If your terms are a custom post type, add it to `lb_meta_post_types()` in the plugin first, otherwise the REST API won't accept the field (the script stops and tells you).

## 5. Check your work with the crawler

Crawl before you ship and again after, then compare.

```bash
pip install requests beautifulsoup4
python crawl_link_zones.py --sitemap https://www.example.com/post-sitemap.xml --limit 5        # try 5 pages first
python crawl_link_zones.py --sitemap https://www.example.com/sitemap_index.xml --delay 1 --out after.csv
```

You get `links.csv` (source, target, zone, anchor), a count of links per zone, and the pages that get no links from anything except menus, footers, breadcrumbs and sidebars. After you ship, the `block: ...` zones should appear and that last list should get shorter.

The default zones fit most block and classic WordPress themes. If links land in `other`, write a `zones.json` with your theme's selectors (the format is at the top of the script) and pass `--zones zones.json`.

## 6. Undo

1. Remove the shortcodes from your templates (or switch off `lb_auto_append`). If you skip this, a forgotten shortcode shows as plain text, like `[lb_related]`.
2. Delete `wp-content/mu-plugins/link-blocks.php` (or the snippet).
3. Purge your page cache.

The plugin adds no tables and no settings. Its cached lists are transients that expire on their own within six hours. The mentions index and card overrides stay in post meta, unused. To remove them too:

```bash
wp eval "delete_post_meta_by_key('_lb_mentions'); delete_post_meta_by_key('_lb_card');"
```

## Good to know

* **Primary category.** If a post sits in several categories, the blocks use the primary category from Rank Math or Yoast. Without one, they use the first category alphabetically, which may not be the one you mean.
* **Caching.** Each list is cached for six hours, and refreshes straight away when you edit that post. Your page cache (LiteSpeed, WP Rocket, Cloudflare) sits on top, so purge it after you place a block.
* **Only real pages.** The blocks only link to published, public, non-password-protected items. A custom post type without its own public pages won't show up.
* **The mentions index is public.** Fields shown in the REST API can be read at `/wp-json/wp/v2/...`. It only holds titles and links that are public anyway, but don't reuse these fields for anything private.
* **Descriptive anchors.** Every link uses the target page's title as its anchor, never "Read more". Keep it that way when you restyle.

## Run the tests

```bash
python -m unittest discover tests -v
```
