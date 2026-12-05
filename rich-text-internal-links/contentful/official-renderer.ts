// The same entry-hyperlink fix, using Contentful's own HTML renderer.
// npm install @contentful/rich-text-html-renderer @contentful/rich-text-types
//
// Without the renderNode override below, the renderer prints a debug string in place of the link
// and drops the anchor text: <span>type: entry-hyperlink id: 4kMeans</span>
// (checked with @contentful/rich-text-html-renderer 17.2.3).
// In React, @contentful/rich-text-react-renderer takes the same renderNode option: return your
// framework's link component there (next/link renders a real <a href>).

import { documentToHtmlString } from "@contentful/rich-text-html-renderer";
import { INLINES } from "@contentful/rich-text-types";
import type { Document } from "@contentful/rich-text-types";
import { anchorTag, pathFor } from "../shared/html.ts";
import type { Routes } from "../shared/html.ts";
import type { LinkedEntry } from "./resolve.ts";

export function renderWithOfficialRenderer(doc: Document, entries: Map<string, LinkedEntry>, routes: Routes): string {
  return documentToHtmlString(doc, {
    renderNode: {
      [INLINES.ENTRY_HYPERLINK]: (node: any, next: any) => {
        const entry = entries.get(node.data.target.sys.id);
        const href = entry ? pathFor(entry.type, entry.slug, routes) : null;
        return href ? anchorTag(href, next(node.content)) : next(node.content); // unresolved: keep the words
      },
    },
  });
}
