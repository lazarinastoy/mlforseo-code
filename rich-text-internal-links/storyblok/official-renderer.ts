// The same story-link fix, using @storyblok/richtext (v5, `renderRichText`).
// npm install @storyblok/richtext
//
// By default the renderer uses the saved slug from attrs.href as it is ("glossary-term/k-means-clustering",
// no leading slash), which is a relative link. This override resolves the story by uuid instead.
// Checked with @storyblok/richtext 5.5.2. Older versions (v3/v4) use richTextResolver with
// `resolvers: { [MarkTypes.LINK]: ... }` or Tiptap extensions instead: same idea, different hook.

import { renderRichText } from "@storyblok/richtext";
import { anchorTag } from "../shared/html.ts";
import { normalisePath } from "./resolve.ts";
import type { StoryPath } from "./resolve.ts";

export function renderWithOfficialRenderer(doc: any, links: Map<string, StoryPath>): string {
  return renderRichText(doc, {
    renderers: {
      link: ({ attrs, children }: { attrs?: any; children?: string }) => {
        const inner = children ?? "";
        if (String(attrs?.linktype).toLowerCase() !== "story") {
          return anchorTag(attrs?.href ?? "", inner, attrs?.target === "_blank" ? { target: "_blank", rel: "noopener" } : {});
        }
        const anchor = attrs?.anchor ? `#${attrs.anchor}` : "";
        const hit = links.get(attrs?.uuid);
        if (hit?.published) return anchorTag(hit.path + anchor, inner);
        if (!hit && attrs?.href) return anchorTag(normalisePath(attrs.href, true) + anchor, inner);
        return inner; // unpublished or missing target: keep the words
      },
    },
  } as any);
}
