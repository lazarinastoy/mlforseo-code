// Storyblok rich text and link fields: turn story links into real <a href> links. No dependencies.
//
// How Storyblok stores an in-body internal link (Richtext field, Tiptap-style JSON):
//   { "type": "text", "text": "K-means",
//     "marks": [ { "type": "link", "attrs": { "href": "glossary-term/k-means-clustering",
//       "uuid": "1f0c...", "anchor": null, "target": "_self", "linktype": "story" } } ] }
// Two things to know:
//   - `href` on a story link is the story's slug, with no leading slash, so rendered as-is it is a
//     relative link that resolves against the current folder (storyblok/monoblok issue #146).
//   - `uuid` is the stable part. Resolve it against the Links API (GET /v2/cdn/links), which gives
//     each story's current path, and fall back to `href` (with a leading slash) only if you must.
// Link (multilink) fields store { id, url, linktype, fieldtype: "multilink", cached_url }: same idea,
// `id` is the story uuid and `cached_url` is the slug at the last save.
//
// Docs: https://www.storyblok.com/docs/concepts/fields
//       https://www.storyblok.com/docs/api/content-delivery/v2/links/retrieve-multiple-links
//       https://github.com/storyblok/monoblok/issues/146

import { anchorTag, escapeHtml, isAbsoluteUrl } from "../shared/html.ts";
import type { LinkCollector } from "../shared/html.ts";

export type SbNode = { type: string; text?: string; attrs?: any; marks?: { type: string; attrs?: any }[]; content?: SbNode[] };
export type StoryPath = { uuid: string; path: string; published: boolean };

/** Normalise a path: one leading slash, optional trailing slash, no doubled slashes. */
export function normalisePath(p: string, trailingSlash: boolean): string {
  let out = "/" + String(p).replace(/^\/+/, "");
  out = out.replace(/\/{2,}/g, "/");
  if (trailingSlash && !out.endsWith("/")) out += "/";
  if (!trailingSlash && out.length > 1) out = out.replace(/\/+$/, "");
  return out;
}

/**
 * uuid -> current path, from a Links API response ({ links: { key: { uuid, slug, real_path, published, is_folder } } }).
 * Keyed by each link's own `uuid` field (the response's object keys aren't always uuids).
 * Unpublished stories are kept but flagged, so the renderer can decide.
 */
export function linkMapFromLinksApi(response: any, opts: { trailingSlash?: boolean } = {}): Map<string, StoryPath> {
  const map = new Map<string, StoryPath>();
  for (const link of Object.values<any>(response?.links ?? {})) {
    if (!link?.uuid || link.is_folder) continue;
    const raw = link.real_path || link.slug || "";
    map.set(link.uuid, { uuid: link.uuid, path: normalisePath(raw, opts.trailingSlash ?? true), published: link.published !== false });
  }
  return map;
}

export type RenderOptions = {
  links: Map<string, StoryPath>;
  trailingSlash?: boolean;   // match your site's canonical URLs (default true)
  allowCachedFallback?: boolean; // use attrs.href when the uuid isn't in the map (default true)
  onLink?: LinkCollector;
};

type Resolved = { href: string | null; kind: "internal" | "external"; target: string; status: "ok" | "unresolved" | "fallback" | "external"; note: string; attrs: Record<string, string> };

function resolveLink(attrs: any, opts: RenderOptions): Resolved {
  const linktype = String(attrs?.linktype ?? "url").toLowerCase();
  if (linktype === "story") {
    const anchor = attrs?.anchor ? `#${attrs.anchor}` : "";
    const hit = attrs?.uuid ? opts.links.get(attrs.uuid) : undefined;
    if (hit && hit.published) return { href: hit.path + anchor, kind: "internal", target: attrs.uuid, status: "ok", note: "resolved by uuid", attrs: {} };
    if (hit && !hit.published) return { href: null, kind: "internal", target: attrs.uuid, status: "unresolved", note: "target story is not published", attrs: {} };
    if ((opts.allowCachedFallback ?? true) && attrs?.href) {
      return { href: normalisePath(attrs.href, opts.trailingSlash ?? true) + anchor, kind: "internal", target: attrs.uuid ?? attrs.href,
        status: "fallback", note: "uuid not in the Links API map: used the saved slug, check it", attrs: {} };
    }
    return { href: null, kind: "internal", target: attrs?.uuid ?? "", status: "unresolved", note: "story link with no resolvable target", attrs: {} };
  }
  if (linktype === "email") {
    const email = String(attrs?.href ?? "").replace(/^mailto:/, "");
    return { href: `mailto:${email}`, kind: "external", target: email, status: "external", note: "", attrs: {} };
  }
  // url and asset links
  const href = String(attrs?.href ?? "");
  const external = isAbsoluteUrl(href);
  const extra: Record<string, string> = {};
  if (attrs?.target === "_blank") { extra.target = "_blank"; extra.rel = "noopener"; }
  return { href: href || null, kind: external ? "external" : "internal", target: href, status: external ? "external" : "ok",
    note: external ? "" : "typed URL link: breaks silently if the slug changes", attrs: extra };
}

/** Resolve a multilink field (e.g. a "related article" field) to an href. */
export function hrefForMultilink(link: any, opts: RenderOptions): string | null {
  if (!link) return null;
  if (link.linktype === "story") return resolveLink({ linktype: "story", uuid: link.id, href: link.cached_url, anchor: link.anchor }, opts).href;
  return resolveLink({ linktype: link.linktype, href: link.url || link.email }, opts).href;
}

const NODE_TAGS: Record<string, string> = {
  paragraph: "p", bullet_list: "ul", ordered_list: "ol", list_item: "li", blockquote: "blockquote",
  bulletList: "ul", orderedList: "ol", listItem: "li",
};
const MARK_TAGS: Record<string, string> = {
  bold: "strong", italic: "em", underline: "u", strike: "s", code: "code", superscript: "sup", subscript: "sub",
};

function sameLink(a?: { attrs?: any }, b?: { attrs?: any }): boolean {
  if (!a || !b) return false;
  return (a.attrs?.uuid ?? null) === (b.attrs?.uuid ?? null) && a.attrs?.href === b.attrs?.href && (a.attrs?.anchor ?? null) === (b.attrs?.anchor ?? null);
}

/** Render a Storyblok richtext document to HTML. Bloks (embedded components) are skipped. */
export function renderRichtext(doc: SbNode, opts: RenderOptions): string {
  const renderInline = (nodes: SbNode[]): string => {
    let html = "";
    let i = 0;
    while (i < nodes.length) {
      const n = nodes[i];
      if (n.type === "hard_break" || n.type === "hardBreak") { html += "<br/>"; i++; continue; }
      if (n.type !== "text") { html += renderNode(n); i++; continue; }
      const link = n.marks?.find((m) => m.type === "link");
      let j = i + 1;
      while (link && j < nodes.length && nodes[j].type === "text" && sameLink(link, nodes[j].marks?.find((m) => m.type === "link"))) j++;
      const group = link ? nodes.slice(i, j) : [n];
      const inner = group.map((t) => {
        let s = escapeHtml(t.text ?? "");
        for (const m of t.marks ?? []) if (MARK_TAGS[m.type]) s = `<${MARK_TAGS[m.type]}>${s}</${MARK_TAGS[m.type]}>`;
        return s;
      }).join("");
      if (link) {
        const r = resolveLink(link.attrs, opts);
        opts.onLink?.({ anchor: group.map((t) => t.text).join(""), kind: r.kind, target: r.target, href: r.href, status: r.status, note: r.note });
        html += r.href ? anchorTag(r.href, inner, r.attrs) : inner;
      } else {
        html += inner;
      }
      i = link ? j : i + 1;
    }
    return html;
  };
  const renderNode = (n: SbNode): string => {
    if (n.type === "doc") return (n.content ?? []).map(renderNode).join("");
    if (n.type === "heading") { const l = Math.min(Math.max(Number(n.attrs?.level ?? 2), 1), 6); return `<h${l}>${renderInline(n.content ?? [])}</h${l}>`; }
    if (n.type === "horizontal_rule" || n.type === "horizontalRule") return "<hr/>";
    if (n.type === "blok") return ""; // embedded components: render them with your own components
    if (n.type === "paragraph") return `<p>${renderInline(n.content ?? [])}</p>`;
    const tag = NODE_TAGS[n.type];
    const inner = (n.content ?? []).map((c) => (c.type === "text" ? renderInline([c]) : renderNode(c))).join("");
    return tag ? `<${tag}>${inner}</${tag}>` : inner;
  };
  return renderNode(doc);
}
