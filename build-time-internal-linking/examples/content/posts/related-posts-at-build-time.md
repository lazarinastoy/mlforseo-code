---
title: Related posts at build time
description: Pick related posts when the site is built, from tags, categories and embeddings, and render them as plain links.
date: 2026-10-21
category: tutorials
tags: [internal-linking, embeddings]
aka: [related posts, related content]
---

A related-posts block is the cheapest internal linking you can add to a static or headless site. Every page gets a few links to its closest neighbours, and new posts are linked the moment they are built.

Do it at build time. The generator already has every page in memory, so it can score each pair, pick the best few and render them as normal links in the HTML. Nothing loads in the browser afterwards, so crawlers see the links on the first fetch.

The score can be simple: shared tags, the same category, and, if you have them, [embeddings](/blog/what-are-embeddings/) compared with cosine similarity. Keep it deterministic, so the same content always gives the same links and your builds don't reshuffle.

Leave room for people. An editor should be able to pin a must-read link that the score would never pick. A reviewed list of approved links is a good source for those pins.
