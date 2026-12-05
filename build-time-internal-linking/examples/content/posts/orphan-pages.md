---
title: Finding orphan pages
description: How to find pages no other page links to, why they happen on static and headless sites, and how to fix them for good.
date: 2026-10-14
category: tutorials
tags: [internal-linking, audits, crawling]
aka: [orphan pages, orphan page, orphans]
---

An orphan page is a page that exists, maybe even in your sitemap, but no other page links to it. Crawlers can still find it through the sitemap, but it gets no internal link signals and readers never stumble on it.

On static and headless sites orphans are common, because nothing adds links automatically. Publish a post, forget to add it to a hub, and it stays alone.

To find them, compare two lists: every URL you publish (from the sitemap or the build output) and every URL that receives at least one internal link (from a crawl). The difference is your orphan list. A good internal link audit does this as its first step.

The lasting fix is structural. A related-posts block that every page renders means no page can be published without at least a few links in and out. Related posts at build time do exactly that.
