// The approved link menu: pinned related links you (or your team) already signed off.
//
// The CSV has the columns of the link menu from the AI-powered Internal Linking Audit and
// Automation course (Lab 3.8):
//   batch_id, generated_at, status, source_url, target_url, anchor, priority_score, rationale, similarity, qa_flags
// Only rows whose status is "approved" are used, unless you pass other statuses on purpose.

export const MENU_COLUMNS = Object.freeze([
  'batch_id',
  'generated_at',
  'status',
  'source_url',
  'target_url',
  'anchor',
  'priority_score',
  'rationale',
  'similarity',
  'qa_flags',
]);

/** Parse CSV text (RFC 4180: quoted fields, "" escapes, commas and newlines inside quotes). */
export function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = '';
  let quoted = false;
  const s = String(text).replace(/^﻿/, '');
  for (let i = 0; i < s.length; i += 1) {
    const ch = s[i];
    if (quoted) {
      if (ch === '"') {
        if (s[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          quoted = false;
        }
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      quoted = true;
    } else if (ch === ',') {
      row.push(field);
      field = '';
    } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && s[i + 1] === '\n') i += 1;
      row.push(field);
      field = '';
      if (row.some((v) => v !== '')) rows.push(row);
      row = [];
    } else {
      field += ch;
    }
  }
  row.push(field);
  if (row.some((v) => v !== '')) rows.push(row);
  if (rows.length === 0) return [];
  const header = rows[0].map((h) => h.trim());
  return rows.slice(1).map((r) => Object.fromEntries(header.map((h, i) => [h, (r[i] ?? '').trim()])));
}

/**
 * Turn a URL from the menu into a page slug.
 * https://www.example.com/blog/what-are-embeddings/ with basePath "/blog/" -> "what-are-embeddings".
 * Returns null for URLs outside basePath.
 */
export function slugFromUrl(url, { basePath = '/blog/' } = {}) {
  if (!url) return null;
  let path;
  try {
    path = new URL(url, 'https://placeholder.invalid').pathname;
  } catch {
    return null;
  }
  const base = basePath.endsWith('/') ? basePath : `${basePath}/`;
  if (!path.startsWith(base)) return null;
  const rest = path.slice(base.length).replace(/\/+$/, '');
  return rest || null;
}

/**
 * Read the link menu.
 *
 * options:
 *   basePath  where your pages live, used to turn URLs into slugs (default "/blog/")
 *   toSlug    your own (url) => slug function, if slugFromUrl doesn't fit your URLs
 *   statuses  which statuses to use (default ["approved"]). If you write "applied" back into
 *             the menu once links are live, pass ["approved", "applied"] so they stay pinned.
 *
 * Returns { pins, counts, skipped }:
 *   pins     { [sourceSlug]: [{ slug, anchor, priority, batch_id }] }, highest priority first
 *   counts   rows per status, so you can see what was left out
 *   skipped  approved rows whose URLs did not map to a slug, with the reason
 */
export function readLinkMenu(csvText, { basePath = '/blog/', toSlug, statuses = ['approved'] } = {}) {
  const rows = parseCsv(csvText);
  if (rows.length) {
    const missing = MENU_COLUMNS.filter((c) => !(c in rows[0]));
    if (missing.length) throw new Error(`link menu is missing columns: ${missing.join(', ')}`);
  }
  const wanted = new Set(statuses.map((s) => s.toLowerCase()));
  const map = toSlug || ((u) => slugFromUrl(u, { basePath }));
  const pins = {};
  const counts = {};
  const skipped = [];

  for (const r of rows) {
    const status = (r.status || '').toLowerCase();
    counts[status || '(blank)'] = (counts[status || '(blank)'] || 0) + 1;
    if (!wanted.has(status)) continue;
    const source = map(r.source_url);
    const target = map(r.target_url);
    if (!source || !target) {
      skipped.push({ row: r, reason: !source ? 'source_url outside basePath' : 'target_url outside basePath' });
      continue;
    }
    if (source === target) {
      skipped.push({ row: r, reason: 'source and target are the same page' });
      continue;
    }
    const list = (pins[source] ||= []);
    if (list.some((p) => p.slug === target)) continue; // same pair approved twice
    const priority = Number.parseFloat(r.priority_score);
    list.push({ slug: target, anchor: r.anchor, priority: Number.isFinite(priority) ? priority : 0, batch_id: r.batch_id });
  }
  for (const list of Object.values(pins)) list.sort((a, b) => b.priority - a.priority);
  return { pins, counts, skipped };
}
