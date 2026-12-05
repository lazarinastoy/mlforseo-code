---
title: K-means clustering for SEO
description: What k-means does, how to choose the number of clusters, and where it falls short on keyword and page data.
date: 2026-09-23
category: concepts
tags: [clustering, machine-learning]
aka: [k-means, kmeans]
---

K-means is the clustering algorithm most people meet first. You choose how many groups you want, k, and it places k centre points and moves them until every item sits with its nearest centre.

Choosing k is the hard part. The elbow method and the silhouette score give you a range, and then your own judgement decides. For keyword clustering I usually try a few values and read the groups rather than trusting one number.

K-means assumes groups are round and similar in size, which keyword data rarely is. It also forces every item into a group, so odd one-off queries get pushed into clusters where they don't belong. Density-based methods such as HDBSCAN leave those as noise instead.

It is still a good first pass: fast, easy to explain, and available in every library.
