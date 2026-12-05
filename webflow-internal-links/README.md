# Webflow bulk internal linking with the Data API

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/lazarinastoy/mlforseo-code/blob/main/webflow-internal-links/webflow_internal_links.ipynb)

A free notebook by Lazarina Stoy ([MLforSEO](https://www.mlforseo.com/)) that writes approved internal links into a Webflow CMS collection through the official Data API v2: into the rich text body, and optionally into a multi-reference "Related" field. Dry run by default, staged updates you review in Webflow, a separate publish step, backups, a log and a rollback. Companion to [Webflow internal linking without apps](https://www.mlforseo.com/machine-learning-implementation-guides/internal-link-analysis/webflow-internal-linking/).

## What it does

| Step | What happens |
|---|---|
| 1. Schema check | `GET /v2/collections/{id}` confirms your rich text field is `RichText` and your related field is `MultiReference` |
| 2. Read + backup | Lists every staged item (100 per page, following `pagination.total`) and saves the full response to `webflow_backups/<run id>/` |
| 3. Menu | Reads approved rows from a link menu (`source_url`, `target_url`, `anchor`, `status`; the Lab 3.8 columns work as they are), highest `priority_score` first |
| 4. Plan (dry run) | Links the first plain-text mention of each anchor inside a `<p>` or `<li>`, never inside a link, heading, code, figure, button or `<wf-component>`; optionally adds the target to the related field; prints a diff per item |
| 5. Write (`WRITE = True`) | Re-reads the collection and skips anything edited since the dry run, then `PATCH /v2/collections/{id}/items` in batches of up to 100, with `isDraft: true` on published items so they show "Changes in draft" and the live page waits |
| 6. Review | Compares the staged and live versions of every changed item |
| 7. Publish (`PUBLISH = True`) | `POST /v2/collections/{id}/items/publish` with the run's `itemIds`; menu rows become `applied` with an `applied_at` date |
| 8. Rollback | Restores the changed fields from the backup as a staged update, skipping items edited since (unless `FORCE = True`), after saving a pre-rollback copy |

Outputs: `link_plan.csv`, `webflow_links_log.csv` (append-only), the updated link menu (the old one is kept as `.bak`), and the `webflow_backups/` folder.

## Rows it skips, and why

| Reason | Why |
|---|---|
| Source is not a CMS item | This notebook edits CMS items only; static pages are edited in the Designer |
| Target is a draft, queued or archived item | The link would 404 on the live site; publish the target first |
| Item contains a code block | Webflow's [Field Types reference](https://developers.webflow.com/data/reference/field-types-item-values) says code blocks in rich text aren't supported by the API and come back as an empty string. Writing the field back could lose them, so edit those by hand |
| Already links to the target / anchor not found | Nothing to do, or change the anchor in your menu |
| Related field full, already related, or target in another collection | The notebook only adds to a field with room (`RELATED_MAX`) and never removes an editor's picks |

## Requirements

* Python 3.9+ (tested 5 December 2026 on Python 3.9 with pandas 2.3.3 and requests 2.32; Colab works out of the box)
* `pandas`, `requests` (`pip install -r requirements.txt`)
* For a real site: a **site token** with the CMS read and CMS write scopes, created by a site administrator in Site settings › Apps & integrations › API access ([guide](https://developers.webflow.com/data/reference/authentication/site-token)). Store it as the Colab secret `WEBFLOW_TOKEN` or paste it into the hidden prompt. Never paste it into the notebook.
* Rate limits are per token: 60 requests a minute on Starter and Basic site plans, 120 on CMS, eCommerce and Business ([rate limits](https://developers.webflow.com/data/reference/rate-limits)). The client waits on `Retry-After` when it gets a 429.

## Run it without a token

`USE_SAMPLE = True` (the default) runs every step, including write, publish and rollback, against a fake Webflow site held in memory. `sample_data/` holds a Get Collection response and a List Items response shaped like the examples in the official v2 reference (a fictional seven-post blog on `www.example.com`, including a draft item, a code block, an existing link and a component in rich text), plus a 14-row link menu in the Lab 3.8 columns. The fake site refuses the first update with a 429 so you can see the retry.

## Status: live calls are untested

The requests follow the Data API v2 reference as read on 5 December 2026 (List Items, Get Collection, Update Items, Publish Items, List Live Items, Rate Limits, Field Types, Components in Rich Text). The whole notebook has been run end to end against the mocked responses only. **It has not been run against a live Webflow site.** Before your first real run:

1. Duplicate the collection, or pick two or three items, and point `COLLECTIONS` at them.
2. Run the dry run and read every diff.
3. Write, check the drafts in Webflow, then publish.

Two things the reference doesn't state, so the notebook plays safe: whether Publish Items has a per-request cap (it sends 100 IDs at a time), and whether publishing changes `lastUpdated` (the rollback guard compares field contents instead).

## Not covered

* Secondary locales: updates go to the primary locale. The API accepts a `cmsLocaleId` per item; adding it is a small change.
* Static pages, navigation and footers: edit them in the Designer.
* Changing slugs: if you rename a slug, add a 301 redirect in Site settings › Publishing. Links written into rich text point at the old URL until you update them.

## Files

* `webflow_internal_links.ipynb`: the notebook (saved with sample-mode outputs)
* `sample_data/get_collection_response.json`, `sample_data/list_items_response.json`: mocked API responses
* `sample_data/link_menu_sample.csv`: sample link menu
* `requirements.txt`

MIT licence. Built by Lazarina Stoy, MLforSEO. Part of the free resources for the course [AI-powered Internal Linking Audit and Automation](https://www.mlforseo.com/courses/ai-powered-internal-linking-audit-and-automation/).
