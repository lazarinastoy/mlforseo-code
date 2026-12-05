# Module 5: from link menu to live links

Code for two lessons of **AI-powered Internal Linking Audit and Automation** (MLforSEO Academy):

* **Lesson 5.4, From Link Menu to Linking Rules**: `menu_to_rules.py`
* **Lesson 5.5, Writing Approved Links with the WordPress REST API**: the `apply` and `rollback` commands of [`../../internal-link-audit-topic-clustering/automate_internal_linking.py`](../../internal-link-audit-topic-clustering/automate_internal_linking.py)

Both start from the link menu you built in Lab 3.8 (or your `link_menu_master.csv`), with these columns:

```
batch_id, generated_at, status, source_url, target_url, anchor, priority_score, rationale, similarity, qa_flags
```

Only rows you set to `approved` are ever used. Nothing here needs an API key.

## 1. `menu_to_rules.py`: which approved links should become rules?

A menu row is one link: this page, this anchor, that target. A linking rule (in our Auto Links plugin, or any auto-linking plugin) fires on **every** page that mentions the anchor. So the script only promotes an anchor to a rule when you've already approved it for the same target on at least two different pages. Everything else stays a single link.

```bash
python menu_to_rules.py --menu link_menu_master.csv
python menu_to_rules.py --menu link_menu_master.csv --min-sources 3 --min-score 0.8 --max 1 --out-dir rules/
```

You get three files:

| File | What it is | Where it goes next |
|---|---|---|
| `link_rules.json` | One rule per target page: `id, keywords[], url, type, case_sensitive, max, enabled, note` | `wp auto-links import link_rules.json` (Auto Links plugin), or preview it first with `apply_link_rules.py` |
| `link_rules.csv` | `keyword, url, max_per_page`, enabled rules only | Other auto-linking plugins that import a flat CSV |
| `pair_links.csv` | The approved rows that stay single links, same columns as your menu | `apply` in lesson 5.5 |

How the rules are built:

* Anchors are compared without case. Each rule keeps the casing you used most, longest keyword first.
* An anchor that points to two different targets is a conflict. The rule is still written, but **switched off**, and its note names the other target. Decide which page owns the term, fix the menu, run it again.
* `--min-score` switches a rule off if any row behind it scored lower. It's off by default.
* `case_sensitive` is false and `max` is 1, written out explicitly, because the plugin treats a missing value as "case sensitive" and "link every mention".
* The `id` is the target's path as a slug, so importing again updates the same rule instead of adding a copy.

Preview what the rules would do before you import them. This uses the plugin's engine rewritten in Python, from the Entity Audit course:

```bash
python ../../the-ai-powered-entity-audit/module-5/apply_link_rules.py --rules link_rules.json --html pages/ --pages pages.csv
```

A disabled rule holds approved links too. The printed summary lists every one: they're waiting on a decision from you.

## 2. `apply`: write the pair links into WordPress

```bash
export WP_USER=you WP_APP_PASSWORD="xxxx xxxx xxxx xxxx"     # an application password, not your login password
python automate_internal_linking.py apply --site https://www.example.com --suggestions pair_links.csv            # dry run
python automate_internal_linking.py apply --site https://www.example.com --suggestions pair_links.csv --write    # saves
python automate_internal_linking.py apply --site https://www.example.com --suggestions pair_links.csv \
       --types ai_glossary,ml_resource --write                                                                  # custom post types too
```

For each approved row it finds the source by slug (posts, then pages, then any `--types` you list), links the first plain-text mention of the anchor inside a paragraph or list item, and prints the diff. It never links inside an existing link, heading, code or button, and skips a page that already links to the target.

It still reads the older `link_suggestions.csv` with an `approve` column (yes / y / 1 / true / x), so nothing you built in earlier modules breaks.

## 3. `rollback`: put it back

```bash
python automate_internal_linking.py rollback --site https://www.example.com                            # dry run: shows what would change
python automate_internal_linking.py rollback --site https://www.example.com --posts 3166,3203 --write
python automate_internal_linking.py rollback --site https://www.example.com --run 2026-11-27T10 --write   # one run only
```

It restores the newest backup for each post, unless you narrow it with `--posts` or `--run`.

## The safeguards, in one place

* **Dry run is the default** for `apply` and `rollback`. You see the diff first; `--write` saves.
* **A backup before every write.** `apply --write` saves each post's original raw content to `apply_backups/` (one JSON per post: id, type, URL, modified date, content, run time) before it touches anything.
* **A log that keeps growing.** `apply_log.csv` is appended to on every run, dry runs included, with the post id, post type, the revision WordPress made (when the post type keeps revisions) and the backup file. A later dry run never wipes the record of a real one.
* **Your menu records what went live.** With `--write`, rows that were actually inserted get `status=applied` and an `applied_at` date. That date is what Module 7 measures against. Rows that were skipped stay as they were, and the previous menu is kept as `link_menu.csv.bak`. A dry run never changes the menu.
* **Rollback won't undo someone else's work.** If a post was edited after the links went in, rollback skips it and tells you, unless you add `--force`. It also saves the current content to `apply_backups/before-rollback/` first, and only restores backups made for the `--site` you give it.
* Rollback doesn't change your menu. If you want those links applied again later, set their status back to `approved` yourself.
* **Rules and pair links don't overlap.** A row that became part of a rule is not in `pair_links.csv`: the plugin adds that link when the page renders. If you write a disabled rule's rows as pair links instead, leave that rule switched off, or those pages can end up with two links to the same target.

## Sample data

`sample_data/link_menu_sample.csv` is 40 real link suggestions for mlforseo.com (from `example_outputs/link_suggestions_sample.csv`) in the link menu format, split across two batches: 22 approved, 11 proposed, 7 rejected. `priority_score` there is the average of the passage similarity and the anchor score, so you have something to filter on. Try it:

```bash
cd sample_data
python ../menu_to_rules.py --menu link_menu_sample.csv
python ../../../the-ai-powered-entity-audit/module-5/apply_link_rules.py --rules link_rules.json --html pages/ --pages pages.csv
```

You should see one enabled rule ("AI search", approved on two pages across both batches), one disabled rule ("Entity SEO and Knowledge", which also points to a second page), a note that "semantic keyword research" points to two pages (fine as single links, never as a rule), and 18 pair links. The preview links "AI search" once on the query-context page, and leaves the heading, the nav, the page's own URL and the already-linked mention alone.

## Tests

```bash
python -m unittest test_module5_tools.py -v
```

WordPress is faked with `unittest.mock`, so the tests never touch a real site.
