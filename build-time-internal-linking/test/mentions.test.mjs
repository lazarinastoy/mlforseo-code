import { test } from 'node:test';
import assert from 'node:assert/strict';
import { namesFor, plainText, countMentions, linkedSlugs, buildMentionsIndex, slugFromUrl } from '../lib/index.mjs';

test('namesFor: title and aliases, deduped, longest first', () => {
  assert.deepEqual(namesFor({ title: 'Orphan pages', aliases: ['orphan page', 'Orphan pages', 'x'] }), ['Orphan pages', 'orphan page']);
});

test('plainText: drops code, URLs and images, keeps link text', () => {
  const t = plainText('See [k-means](/blog/k-means/) and `k-means` ```\nk-means\n``` https://x.com/k-means ![k-means](/i.png) <a href="/blog/k-means/">it</a>');
  assert.equal((t.match(/k-means/g) || []).length, 1);
  assert.match(t, /it/);
});

test('countMentions: whole words, case-insensitive, longest name wins', () => {
  const names = namesFor({ title: 'Keyword clustering', aliases: ['clustering'] });
  assert.equal(countMentions('Keyword clustering beats clustering. Clustering!', names), 3);
  assert.equal(countMentions('Keyword clustering only', names), 1); // not counted twice
  assert.equal(countMentions('declustering and clustering-based', names), 0);
});

test('countMentions: short all-caps names match exactly', () => {
  assert.equal(countMentions('NER helps a partner. ner is not it.', ['NER']), 1);
});

test('linkedSlugs: Markdown and HTML links, mapped through toSlug', () => {
  const toSlug = (h) => slugFromUrl(h);
  const s = linkedSlugs('[a](/blog/one/) [b](<https://www.example.com/blog/two/> "t") <a href=\'/blog/three/\'>c</a> [d](/about/)', toSlug);
  assert.deepEqual([...s].sort(), ['one', 'three', 'two']);
});

test('buildMentionsIndex: lists mentioning pages, flags unlinked ones, skips self', () => {
  const pages = [
    { slug: 'emb', url: '/blog/emb/', title: 'What are embeddings?', aliases: ['embeddings'], body: 'Embeddings are vectors.' },
    { slug: 'cos', url: '/blog/cos/', title: 'Cosine', body: 'Compare [embeddings](/blog/emb/) with cosine. More embeddings.' },
    { slug: 'rel', url: '/blog/rel/', title: 'Related posts', body: 'Use embeddings for related posts.' },
    { slug: 'none', url: '/blog/none/', title: 'Anchor text', body: 'Nothing here.' },
  ];
  const idx = buildMentionsIndex(pages, { toSlug: (h) => slugFromUrl(h) });
  assert.deepEqual(idx.emb, [
    { slug: 'cos', url: '/blog/cos/', title: 'Cosine', count: 2, linked: true },
    { slug: 'rel', url: '/blog/rel/', title: 'Related posts', count: 1, linked: false },
  ]);
  assert.deepEqual(idx.none, []);
  assert.equal(buildMentionsIndex(pages, { minCount: 2 }).emb.length, 1);
});
