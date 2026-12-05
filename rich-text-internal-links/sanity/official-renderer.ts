// The same internalLink fix, using @portabletext/to-html (Sanity's official HTML serializer).
// npm install @portabletext/to-html
//
// Without a component for your annotation, to-html logs a warning and wraps the words in
// <span class="unknown__pt__mark__internalLink">, so the link disappears from the HTML
// (checked with @portabletext/to-html 6.0.0). @portabletext/react takes the same `components.marks`.

import { toHTML } from "@portabletext/to-html";
import { anchorTag, pathFor } from "../shared/html.ts";
import type { Routes } from "../shared/html.ts";

// Expects the GROQ projection in queries.groq, which adds `target: { _type, slug }` to each internalLink.
export function renderWithOfficialRenderer(blocks: any[], routes: Routes): string {
  return toHTML(blocks, {
    components: {
      marks: {
        internalLink: ({ children, value }: { children: string; value?: any }) => {
          const href = value?.target ? pathFor(value.target._type, value.target.slug, routes) : null;
          return href ? anchorTag(href, children) : children; // unresolved: keep the words
        },
      },
    },
  });
}
