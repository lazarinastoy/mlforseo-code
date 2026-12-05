// A small front matter reader for the preview script and tests.
// It understands the subset most content files use: `key: value`, quoted strings,
// inline lists `[a, b]` and dash lists. Inside Next.js use gray-matter; Astro parses
// front matter for you. Use this only where you want zero dependencies.

function scalar(raw) {
  const v = raw.trim();
  if (v === '') return '';
  if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) return v.slice(1, -1);
  if (v === 'true') return true;
  if (v === 'false') return false;
  if (/^-?\d+(\.\d+)?$/.test(v)) return Number(v);
  return v;
}

function inlineList(raw) {
  const inner = raw.trim().slice(1, -1).trim();
  if (!inner) return [];
  return inner.split(',').map((s) => scalar(s));
}

/** Split "---\n...\n---\nbody" into { data, content }. Files without front matter return data {}. */
export function parseFrontmatter(text) {
  const s = String(text).replace(/^﻿/, '');
  const m = s.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/);
  if (!m) return { data: {}, content: s };
  const data = {};
  let listKey = null;
  for (const line of m[1].split(/\r?\n/)) {
    if (!line.trim() || line.trim().startsWith('#')) continue;
    const item = line.match(/^\s+-\s+(.*)$/);
    if (item && listKey) {
      data[listKey].push(scalar(item[1]));
      continue;
    }
    const kv = line.match(/^([A-Za-z0-9_-]+):\s*(.*)$/);
    if (!kv) continue;
    const [, key, value] = kv;
    if (value.trim() === '') {
      data[key] = [];
      listKey = key;
    } else if (value.trim().startsWith('[')) {
      data[key] = inlineList(value);
      listKey = null;
    } else {
      data[key] = scalar(value);
      listKey = null;
    }
  }
  return { data, content: m[2] };
}
