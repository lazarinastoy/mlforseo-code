---
title: Keyword clustering with embeddings
description: Group keywords by meaning with embeddings and a clustering algorithm, then map each group to one page.
date: 2026-09-16
category: tutorials
tags: [keyword-research, embeddings, clustering]
aka: [keyword clustering, keyword clusters]
---

Keyword clustering puts search queries that share an intent into the same group, so one page can target the whole group instead of one keyword at a time.

The embedding approach is simple. Turn every keyword into an embedding, compare them with cosine similarity, and let an algorithm such as [k-means](/blog/k-means-for-seo/) or HDBSCAN form the groups. Then read the groups, name them, and decide which page owns each one.

Embeddings are fast and cheap, but they only see the words. Two queries can look alike and still get different results in Google. If you have SERP data, compare the overlap of ranking URLs as a second check before you merge two groups.

The clusters are also a ready-made plan for internal links: pages in the same cluster should link to each other, and every cluster should link up to its hub page. That is the idea behind topic clusters.
