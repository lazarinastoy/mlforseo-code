import { test } from 'node:test';
import assert from 'node:assert/strict';
import { jaccard, cosine, scorePair, relatedFor, buildRelatedIndex } from '../lib/index.mjs';

const page = (slug, extra = {}) => ({ slug, url: `/blog/${slug}/`, title: slug.toUpperCase(), tags: [], ...extra });

test('jaccard: shared over distinct, case-insensitive, 0 for empty', () => {
  assert.equal(jaccard(['a', 'b'], ['B', 'c']), 1 / 3);
  assert.equal(jaccard(['a'], ['a']), 1);
  assert.equal(jaccard([], ['a']), 0);
});

test('cosine: 1 for same direction, null for missing or mismatched vectors', () => {
  assert.equal(cosine([1, 0], [2, 0]), 1);
  assert.equal(cosine([1, 0], [0, 1]), 0);
  assert.equal(cosine([1, 0], undefined), null);
  assert.equal(cosine([1, 0], [1, 0, 0]), null);
  assert.equal(cosine([0, 0], [1, 0]), null);
});

test('scorePair: drops the embedding weight when a vector is missing, so scores stay 0..1', () => {
  const a = page('a', { tags: ['x'], category: 'c' });
  const b = page('b', { tags: ['x'], category: 'c' });
  const noEmb = scorePair(a, b);
  assert.equal(noEmb.score, 1);
  assert.equal(noEmb.similarity, null);
  const withEmb = scorePair(a, b, { embeddings: { a: [1, 0], b: [0, 1] } });
  assert.equal(withEmb.score, 0.7); // (0.5*1 + 0.2*1 + 0.3*0) / 1
  assert.deepEqual(withEmb.sharedTags, ['x']);
  assert.equal(withEmb.sameCategory, true);
});

test('scorePair: negative cosine never lowers the score below the other parts', () => {
  const a = page('a', { tags: ['x'] });
  const b = page('b', { tags: ['x'] });
  const s = scorePair(a, b, { embeddings: { a: [1, 0], b: [-1, 0] } });
  assert.equal(s.score, 0.5);
});

test('relatedFor: never links to itself, respects n, minScore and exclude', () => {
  const pages = [
    page('a', { tags: ['x', 'y'] }),
    page('b', { tags: ['x', 'y'] }),
    page('c', { tags: ['x'] }),
    page('d', { tags: ['z'] }),
    page('e', { tags: ['x', 'y'] }),
  ];
  const r = relatedFor(pages, 'a', { n: 5, exclude: ['e'] });
  assert.deepEqual(r.map((x) => x.slug), ['b', 'c']); // d scores 0, e excluded
  assert.ok(r.every((x) => x.slug !== 'a'));
  assert.equal(relatedFor(pages, 'a', { n: 1 }).length, 1);
});

test('relatedFor: ties break by newer date, then slug, so builds are stable', () => {
  const pages = [
    page('src', { tags: ['x'] }),
    page('old', { tags: ['x'], date: '2026-01-01' }),
    page('new', { tags: ['x'], date: '2026-06-01' }),
    page('alpha', { tags: ['x'], date: '2026-06-01' }),
  ];
  assert.deepEqual(relatedFor(pages, 'src', { n: 3 }).map((x) => x.slug), ['alpha', 'new', 'old']);
});

test('relatedFor: pinned links come first, are not repeated, and keep their anchor', () => {
  const pages = [page('a', { tags: ['x'] }), page('b', { tags: ['x'] }), page('c', { tags: ['q'] })];
  const r = relatedFor(pages, 'a', { n: 3, pinned: [{ slug: 'c', anchor: 'see C' }, { slug: 'c' }] });
  assert.deepEqual(r.map((x) => [x.slug, x.pinned]), [['c', true], ['b', false]]);
  assert.equal(r[0].anchor, 'see C');
});

test('relatedFor: pinned rows pointing at unknown pages or the page itself are ignored', () => {
  const pages = [page('a', { tags: ['x'] }), page('b', { tags: ['x'] })];
  const r = relatedFor(pages, 'a', { pinned: [{ slug: 'gone' }, { slug: 'a' }] });
  assert.deepEqual(r.map((x) => x.slug), ['b']);
});

test('relatedFor: unknown slug throws', () => {
  assert.throws(() => relatedFor([page('a')], 'zzz'), /no page with slug/);
});

test('buildRelatedIndex: one entry per page plus warnings for menu rows outside the build', () => {
  const pages = [page('a', { tags: ['x'] }), page('b', { tags: ['x'] })];
  const { related, warnings } = buildRelatedIndex(pages, { pins: { a: [{ slug: 'missing' }], ghost: [{ slug: 'b' }] } });
  assert.deepEqual(Object.keys(related), ['a', 'b']);
  assert.equal(related.a[0].slug, 'b');
  assert.equal(warnings.length, 2);
  assert.match(warnings.join('\n'), /"a" -> "missing"/);
  assert.match(warnings.join('\n'), /source "ghost"/);
});
