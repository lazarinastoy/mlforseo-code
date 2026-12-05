---
title: How to run an internal link audit
description: Crawl the site, count inlinks per page, find orphan pages and weak hubs, and decide what to fix first.
date: 2026-10-07
category: tutorials
tags: [internal-linking, audits, crawling]
aka: [internal link audit, link audit]
---

An internal link audit answers three questions: which pages get links, which don't, and whether the links point where you want people and crawlers to go.

Start with a crawl of the built site, not the CMS. Count the inlinks for every page, and split them by where they sit: navigation, body copy, related-content blocks, footer. A page with forty inlinks that all come from the footer is in a weaker position than the number suggests.

Next, list the pages with no inlinks at all. Those are [orphan pages](/blog/orphan-pages/), and they are the first fix.

Then compare the links you have with the links you'd expect. Pages in the same topic cluster should link to each other; the hub page should link to every page in its cluster. Embeddings help here: the pages most similar to each other but not linked are good candidates.

Finally, check the anchor text. Generic anchors like "click here" waste the chance to tell readers and search engines what the next page is about.
