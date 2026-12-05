// Contentful rich text: turn `entry-hyperlink` nodes into real <a href> links. No dependencies.
//
// How Contentful stores an in-body internal link (Rich Text field, JSON):
//   { "nodeType": "entry-hyperlink",
//     "data": { "target": { "sys": { "id": "4kMeans", "type": "Link", "linkType": "Entry" } } },
//     "content": [ { "nodeType": "text", "value": "K-means", "marks": [], "data": {} } ] }
// The node points at an entry id, not a URL. You turn the id into a URL yourself:
//   REST (Content Delivery API): linked entries arrive in `includes.Entry` (use include=1 or more).
//   GraphQL: ask for `links { entries { hyperlink { sys { id } ... on YourType { slug } } } }`.
//
// Docs: https://www.contentful.com/developers/docs/concepts/rich-text/
//       https://www.contentful.com/developers/docs/references/graphql/schema-generation/

import { anchorTag, escapeHtml, isAbsoluteUrl, pathFor } from "../shared/html.ts";
import type { LinkCollector, Routes } from "../shared/html.ts";

export type CfNode = {
  nodeType: string;
  data?: any;
  content?: CfNode[];
  value?: string;
  marks?: { type: string }[];
};

/** What the resolver needs to know about a linked entry. */
export type LinkedEntry = { id: string; type: string; slug: string | null };

/** Pick a field value from a CDA entry. Handles locale=* responses ({ "en-US": "..." }). */
function fieldValue(value: any, locale?: string): any {
  if (value && typeof value === "object" && !Array.isArray(value) && !("nodeType" in value)) {
    if (locale && locale in value) return value[locale];
    const first = Object.values(value)[0];
    return first;
  }
  return value;
}

/**
 * Build an id -> entry map from a Content Delivery API response (`/entries?include=1`).
 * Every entry in `items` and `includes.Entry` is added, so links between items resolve too.
 */
export function entryMapFromCDA(response: any, opts: { slugField?: string; locale?: string } = {}): Map<string, LinkedEntry> {
  const slugField = opts.slugField ?? "slug";
  const map = new Map<string, LinkedEntry>();
  const all = [...(response.items ?? []), ...(response.includes?.Entry ?? [])];
  for (const entry of all) {
    if (entry?.sys?.type !== "Entry") continue;
    map.set(entry.sys.id, {
      id: entry.sys.id,
      type: entry.sys.contentType?.sys?.id,
      slug: fieldValue(entry.fields?.[slugField], opts.locale) ?? null,
    });
  }
  return map;
}

/**
 * Build an id -> entry map from a GraphQL rich text `links` object.
 * GraphQL type names are the content type id with a capital first letter (GlossaryTerm -> glossaryTerm).
 */
export function entryMapFromGraphQL(links: any, opts: { slugField?: string } = {}): Map<string, LinkedEntry> {
  const slugField = opts.slugField ?? "slug";
  const map = new Map<string, LinkedEntry>();
  const entries = [...(links?.entries?.hyperlink ?? []), ...(links?.entries?.inline ?? [])];
  for (const e of entries) {
    if (!e?.sys?.id) continue;
    const typename: string = e.__typename ?? "";
    map.set(e.sys.id, {
      id: e.sys.id,
      type: typename ? typename.charAt(0).toLowerCase() + typename.slice(1) : "",
      slug: e[slugField] ?? null,
    });
  }
  return map;
}

/** The visible text of a node and its children. */
export function plainText(node: CfNode): string {
  if (node.nodeType === "text") return node.value ?? "";
  return (node.content ?? []).map(plainText).join("");
}

const BLOCK_TAGS: Record<string, string> = {
  "paragraph": "p", "heading-1": "h1", "heading-2": "h2", "heading-3": "h3", "heading-4": "h4",
  "heading-5": "h5", "heading-6": "h6", "unordered-list": "ul", "ordered-list": "ol",
  "list-item": "li", "blockquote": "blockquote", "table": "table", "table-row": "tr",
  "table-cell": "td", "table-header-cell": "th",
};
const MARK_TAGS: Record<string, string> = {
  bold: "strong", italic: "em", underline: "u", code: "code", superscript: "sup", subscript: "sub",
};

export type RenderOptions = {
  entries: Map<string, LinkedEntry>;
  routes: Routes;
  onLink?: LinkCollector;
};

/**
 * Render a Contentful rich text document to HTML.
 * Internal links become <a href="/your/path/">anchor</a>. A link whose entry can't be found
 * (unpublished, deleted, not included) keeps its words as plain text and is reported, so a
 * page never shows a debug string or an empty link.
 */
export function renderDocument(doc: CfNode, opts: RenderOptions): string {
  const render = (node: CfNode): string => {
    const children = () => (node.content ?? []).map(render).join("");
    switch (node.nodeType) {
      case "document":
        return children();
      case "text": {
        let html = escapeHtml(node.value ?? "");
        for (const mark of node.marks ?? []) {
          const tag = MARK_TAGS[mark.type];
          if (tag) html = `<${tag}>${html}</${tag}>`;
        }
        return html;
      }
      case "hr":
        return "<hr/>";
      case "hyperlink": {
        const uri: string = node.data?.uri ?? "";
        const internal = !isAbsoluteUrl(uri);
        opts.onLink?.({ anchor: plainText(node), kind: internal ? "internal" : "external", target: uri,
          href: uri || null, status: internal ? "ok" : "external",
          note: internal ? "hand-typed relative URL: breaks silently if the slug changes" : "" });
        return uri ? anchorTag(uri, children()) : children();
      }
      case "entry-hyperlink": {
        const id: string = node.data?.target?.sys?.id ?? "";
        const anchor = plainText(node);
        const entry = opts.entries.get(id);
        if (!entry) {
          opts.onLink?.({ anchor, kind: "internal", target: id, href: null, status: "unresolved",
            note: "entry not in the response: unpublished, deleted, or include depth too low" });
          return children();
        }
        const href = pathFor(entry.type, entry.slug, opts.routes);
        if (!href) {
          opts.onLink?.({ anchor, kind: "internal", target: id, href: null, status: "no-route",
            note: `no URL pattern for content type "${entry.type}"` });
          return children();
        }
        opts.onLink?.({ anchor, kind: "internal", target: id, href, status: "ok", note: entry.type });
        return anchorTag(href, children());
      }
      case "asset-hyperlink":
      case "resource-hyperlink":
        return children();
      case "embedded-entry-block":
      case "embedded-entry-inline":
      case "embedded-asset-block":
      case "embedded-resource-block":
      case "embedded-resource-inline":
        return ""; // components: render these with your own components, they are not in-text links
      default: {
        const tag = BLOCK_TAGS[node.nodeType];
        return tag ? `<${tag}>${children()}</${tag}>` : children();
      }
    }
  };
  return render(doc);
}

/** List every link in a document without rendering it (for audits). */
export function listLinks(doc: CfNode): { nodeType: string; anchor: string; target: string }[] {
  const out: { nodeType: string; anchor: string; target: string }[] = [];
  const walk = (n: CfNode) => {
    if (n.nodeType === "entry-hyperlink") out.push({ nodeType: n.nodeType, anchor: plainText(n), target: n.data?.target?.sys?.id });
    else if (n.nodeType === "hyperlink") out.push({ nodeType: n.nodeType, anchor: plainText(n), target: n.data?.uri });
    (n.content ?? []).forEach(walk);
  };
  walk(doc);
  return out;
}
