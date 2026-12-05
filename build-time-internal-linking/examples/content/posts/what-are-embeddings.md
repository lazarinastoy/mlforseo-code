---
title: What are embeddings?
description: Embeddings turn text into lists of numbers that capture meaning, so a script can tell which pages are about the same thing.
date: 2026-09-02
category: concepts
tags: [embeddings, semantic-search]
aka: [embeddings, embedding, text embeddings]
---

An embedding is a list of numbers that stands for a piece of text. Texts with similar meaning get similar numbers, even when they share no words. "Running shoes for flat feet" and "trainers for overpronation" end up close together.

For SEO work this is useful because it lets a script compare pages by what they are about, not by the exact words they use. Once every page on a site has an embedding, you can find the pages closest to any other page, group pages into topics, or spot two pages competing for the same intent.

To compare two embeddings, most tools use [cosine similarity](/blog/cosine-similarity-explained/): a score close to 1 means the texts point in the same direction.

You don't need to train anything. Small open models such as all-MiniLM-L6-v2 run on a laptop and are good enough for a few thousand pages. Larger hosted models cost money per call but handle long pages and many languages better.

Two practical tips. Embed the main content only, without navigation and footers, or every page will look alike. And store the vectors in a file, so your build can reuse them instead of calling a model on every deploy.
