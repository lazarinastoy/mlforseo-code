import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseFrontmatter } from '../lib/index.mjs';

test('parseFrontmatter: scalars, quoted strings, inline and dash lists', () => {
  const { data, content } = parseFrontmatter(`---
title: "What: a title"
date: 2026-10-21
draft: false
weight: 3
tags: [a, "b c"]
aliases:
  - one
  - 'two'
---
Body text.
`);
  assert.deepEqual(data, { title: 'What: a title', date: '2026-10-21', draft: false, weight: 3, tags: ['a', 'b c'], aliases: ['one', 'two'] });
  assert.equal(content.trim(), 'Body text.');
});

test('parseFrontmatter: no front matter returns the whole text', () => {
  assert.deepEqual(parseFrontmatter('Just text'), { data: {}, content: 'Just text' });
});
