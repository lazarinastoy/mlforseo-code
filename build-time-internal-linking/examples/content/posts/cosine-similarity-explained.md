---
title: Cosine similarity, explained
description: How cosine similarity compares two embeddings, what the score means, and the thresholds that are worth testing.
date: 2026-09-09
category: concepts
tags: [embeddings, similarity]
aka: [cosine similarity, cosine]
---

Cosine similarity measures the angle between two vectors. If two [embeddings](/blog/what-are-embeddings/) point in exactly the same direction the score is 1; if they have nothing in common it is close to 0.

It ignores length, which is what you want with text: a long guide and a short definition about the same idea should still score as similar.

There is no universal threshold. With small sentence-transformer models, pages on the same narrow topic often land somewhere around 0.6 to 0.8, but this depends on the model and on how much boilerplate you embedded. Pick a few pairs you know are related and a few you know are not, look at their scores, and set your cut-off between them.

Cosine similarity is the engine behind related-post widgets, duplicate detection and keyword clustering with embeddings. It is cheap to compute: a site with a thousand pages needs about half a million comparisons, which takes seconds.
