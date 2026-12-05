import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseCsv, slugFromUrl, readLinkMenu, MENU_COLUMNS } from '../lib/index.mjs';

const header = MENU_COLUMNS.join(',');
const row = (status, src, tgt, anchor = 'a', score = '0.5') =>
  `b1,2026-11-20T09:00:00Z,${status},https://www.example.com/blog/${src}/,https://www.example.com/blog/${tgt}/,${anchor},${score},"why, with a comma",0.5,`;

test('parseCsv: quotes, escaped quotes, commas and newlines inside quotes, CRLF, BOM', () => {
  const rows = parseCsv('﻿a,b\r\n"x, y","say ""hi"""\r\n"multi\nline",2\r\n');
  assert.deepEqual(rows, [
    { a: 'x, y', b: 'say "hi"' },
    { a: 'multi\nline', b: '2' },
  ]);
});

test('slugFromUrl: maps URLs under basePath, rejects others', () => {
  assert.equal(slugFromUrl('https://www.example.com/blog/foo/'), 'foo');
  assert.equal(slugFromUrl('/blog/foo'), 'foo');
  assert.equal(slugFromUrl('/blog/foo/?utm=x#top'), 'foo');
  assert.equal(slugFromUrl('https://www.example.com/courses/foo/'), null);
  assert.equal(slugFromUrl('/blog/'), null);
  assert.equal(slugFromUrl('/guides/foo/', { basePath: '/guides' }), 'foo');
});

test('readLinkMenu: only approved rows by default, sorted by priority', () => {
  const csv = [header, row('approved', 'a', 'b', 'low', '0.2'), row('approved', 'a', 'c', 'high', '0.9'),
    row('proposed', 'a', 'd'), row('rejected', 'a', 'e'), row('Approved', 'x', 'y')].join('\n');
  const { pins, counts } = readLinkMenu(csv);
  assert.deepEqual(pins.a.map((p) => p.slug), ['c', 'b']);
  assert.equal(pins.a[0].anchor, 'high');
  assert.deepEqual(pins.x.map((p) => p.slug), ['y']); // status is case-insensitive
  assert.equal(pins.a.some((p) => p.slug === 'd' || p.slug === 'e'), false);
  assert.deepEqual(counts, { approved: 3, proposed: 1, rejected: 1 });
});

test('readLinkMenu: statuses option lets "applied" rows stay pinned', () => {
  const csv = [header, row('applied', 'a', 'b')].join('\n');
  assert.deepEqual(readLinkMenu(csv).pins, {});
  assert.equal(readLinkMenu(csv, { statuses: ['approved', 'applied'] }).pins.a[0].slug, 'b');
});

test('readLinkMenu: skips self-links, outside URLs and duplicate pairs', () => {
  const csv = [header, row('approved', 'a', 'a'), row('approved', 'a', 'b'), row('approved', 'a', 'b'),
    'b1,t,approved,https://www.example.com/blog/a/,https://other.example/x/,z,0.5,,,'].join('\n');
  const { pins, skipped } = readLinkMenu(csv);
  assert.equal(pins.a.length, 1);
  assert.deepEqual(skipped.map((s) => s.reason), ['source and target are the same page', 'target_url outside basePath']);
});

test('readLinkMenu: refuses a file without the Lab 3.8 columns', () => {
  assert.throws(() => readLinkMenu('source_url,target_url\n/a/,/b/\n'), /missing columns: batch_id/);
});

test('readLinkMenu: the sample menu gives 4 usable approved pins', () => {
  const text = readFileSync(new URL('../examples/content/link_menu.csv', import.meta.url), 'utf8');
  const { pins, counts, skipped } = readLinkMenu(text);
  assert.deepEqual(counts, { approved: 6, proposed: 2, rejected: 1 });
  assert.equal(Object.values(pins).flat().length, 5); // one of these points at a page that no longer exists
  assert.equal(skipped.length, 1);
});
