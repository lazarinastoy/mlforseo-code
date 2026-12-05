// Sanity Portable Text: turn `internalLink` annotations into real <a href> links. No dependencies.
//
// How Sanity stores an in-body internal link (Portable Text, JSON):
//   the anchor words are their own span, and the span's `marks` holds a key;
//   the block's `markDefs` holds an annotation with that key and a reference to the document:
//   { "_type": "block", "markDefs": [ { "_key": "a1", "_type": "internalLink",
//       "reference": { "_type": "reference", "_ref": "glossary-k-means" } } ],
//     "children": [ { "_type": "span", "text": "K-means", "marks": ["a1"] }, ... ] }
// `internalLink` is a name you choose in your schema (the official guide uses it). Sanity has no
// built-in internal link type, so check the annotation name in your own schema.
//
// Two ways to turn the reference into a URL:
//   1. In GROQ, dereference it: markDefs[]{ ..., _type == "internalLink" => { "target": reference->{_type, "slug": slug.current} } }
//      (see queries.groq). The annotation then carries `target: { _type, slug }`, or `target: null`
//      when the document isn't published.
//   2. Client side, from a map of documents you already fetched (documentMapFrom below).
//
// Docs: https://www.sanity.io/guides/portable-text-internal-and-external-links
//       https://www.sanity.io/docs/developer-guides/presenting-block-text

import { anchorTag, escapeHtml, isAbsoluteUrl, pathFor } from "../shared/html.ts";
import type { LinkCollector, Routes } from "../shared/html.ts";

export type PtSpan = { _type: "span"; _key?: string; text: string; marks?: string[] };
export type PtBlock = {
  _type: string; _key?: string; style?: string; listItem?: "bullet" | "number"; level?: number;
  markDefs?: any[]; children?: PtSpan[];
};
export type LinkedDoc = { id: string; type: string; slug: string | null };

/**
 * id -> document map from documents you already have (an export, or a GROQ query that returns
 * the documents your links point at). Drafts (`drafts.` ids) are skipped by default, so a link to
 * a document that only exists as a draft is reported as unresolved, as it would be on the live site.
 */
export function documentMapFrom(docs: any[], opts: { includeDrafts?: boolean } = {}): Map<string, LinkedDoc> {
  const map = new Map<string, LinkedDoc>();
  for (const d of docs) {
    if (!d?._id) continue;
    const isDraft = d._id.startsWith("drafts.");
    if (isDraft && !opts.includeDrafts) continue;
    const id = isDraft ? d._id.slice("drafts.".length) : d._id;
    if (isDraft && map.has(id)) continue; // the published version wins
    map.set(id, { id, type: d._type, slug: d.slug?.current ?? null });
  }
  return map;
}

const DECORATORS: Record<string, string> = {
  strong: "strong", em: "em", code: "code", underline: "u", "strike-through": "s",
};
const STYLES: Record<string, string> = {
  normal: "p", h1: "h1", h2: "h2", h3: "h3", h4: "h4", h5: "h5", h6: "h6", blockquote: "blockquote",
};

export type RenderOptions = {
  routes: Routes;
  documents?: Map<string, LinkedDoc>; // only needed when the GROQ query didn't dereference
  internalLinkTypes?: string[];       // your annotation names, default ["internalLink"]
  onLink?: LinkCollector;
};

function resolveInternal(def: any, opts: RenderOptions): { href: string | null; target: string; status: "ok" | "unresolved" | "no-route"; note: string } {
  const ref: string = def.reference?._ref ?? "";
  // Option 1: the GROQ projection already dereferenced it.
  if ("target" in def) {
    if (!def.target) return { href: null, target: ref, status: "unresolved", note: "reference did not resolve: unpublished or deleted" };
    const href = pathFor(def.target._type, def.target.slug, opts.routes);
    return href
      ? { href, target: ref || def.target.slug, status: "ok", note: def.target._type }
      : { href: null, target: ref, status: "no-route", note: `no URL pattern for type "${def.target._type}"` };
  }
  // Option 2: look the reference up in documents you fetched.
  const doc = opts.documents?.get(ref.replace(/^drafts\./, ""));
  if (!doc) return { href: null, target: ref, status: "unresolved", note: "document not found or only a draft" };
  const href = pathFor(doc.type, doc.slug, opts.routes);
  return href
    ? { href, target: ref, status: "ok", note: doc.type }
    : { href: null, target: ref, status: "no-route", note: `no URL pattern for type "${doc.type}"` };
}

function renderChildren(block: PtBlock, opts: RenderOptions): string {
  const linkTypes = opts.internalLinkTypes ?? ["internalLink"];
  const defs = new Map<string, any>((block.markDefs ?? []).map((d) => [d._key, d]));
  const spans = block.children ?? [];
  let html = "";
  let i = 0;
  while (i < spans.length) {
    const span = spans[i];
    const annotationKey = (span.marks ?? []).find((m) => defs.has(m));
    // Group neighbouring spans that share the same annotation into one link
    // (e.g. "cosine" + bold "similarity" stay one <a>).
    let j = i + 1;
    while (annotationKey && j < spans.length && (spans[j].marks ?? []).includes(annotationKey)) j++;
    const group = annotationKey ? spans.slice(i, j) : [span];
    const inner = group.map((s) => {
      let t = escapeHtml(s.text ?? "");
      for (const m of s.marks ?? []) if (DECORATORS[m]) t = `<${DECORATORS[m]}>${t}</${DECORATORS[m]}>`;
      return t;
    }).join("");
    const anchor = group.map((s) => s.text).join("");

    if (!annotationKey) {
      html += inner;
    } else {
      const def = defs.get(annotationKey);
      if (linkTypes.includes(def._type)) {
        const r = resolveInternal(def, opts);
        opts.onLink?.({ anchor, kind: "internal", target: r.target, href: r.href, status: r.status, note: r.note });
        html += r.href ? anchorTag(r.href, inner) : inner;
      } else if (def._type === "link" && def.href) {
        const internal = !isAbsoluteUrl(def.href);
        opts.onLink?.({ anchor, kind: internal ? "internal" : "external", target: def.href, href: def.href,
          status: internal ? "ok" : "external", note: internal ? "typed URL in a link annotation: breaks silently if the slug changes" : "" });
        html += anchorTag(def.href, inner);
      } else {
        html += inner; // other annotations (footnotes, highlights): no link
      }
    }
    i = annotationKey ? j : i + 1;
  }
  return html;
}

/** Render Portable Text blocks to HTML. Lists are grouped; custom block types are skipped. */
export function renderBlocks(blocks: PtBlock[], opts: RenderOptions): string {
  let html = "";
  let openList: string | null = null;
  for (const block of blocks) {
    if (block._type !== "block") continue; // images, code blocks, CTAs: your own components
    const listTag = block.listItem === "number" ? "ol" : block.listItem === "bullet" ? "ul" : null;
    if (openList && openList !== listTag) { html += `</${openList}>`; openList = null; }
    if (listTag && !openList) { html += `<${listTag}>`; openList = listTag; }
    const inner = renderChildren(block, opts);
    if (listTag) html += `<li>${inner}</li>`;
    else { const tag = STYLES[block.style ?? "normal"] ?? "p"; html += `<${tag}>${inner}</${tag}>`; }
  }
  if (openList) html += `</${openList}>`;
  return html;
}
