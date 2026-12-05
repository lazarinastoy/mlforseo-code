// Add one approved internal link to rich text, the safe way: walk the document as a tree and
// split a text node, never find-and-replace on the serialised JSON. No dependencies.
//
// The same rules for all three CMSs (they match the WordPress writer in the course):
//   - only plain text inside paragraphs and list items (never headings, code, or text that is already a link)
//   - the first match only, whole words, any capitalisation (the original capitalisation is kept)
//   - skip the page if it already links to the target
// Each function returns a new document (the input is never changed) and a one-line before/after for the dry run.

export type InsertResult<T> = {
  status: "inserted" | "already-links-to-target" | "anchor-not-found" | "anchor-only-in-excluded-text";
  doc: T;
  before?: string;
  after?: string;
};

const clone = <T>(x: T): T => structuredClone(x);
const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** Whole-word, case-insensitive match. Returns [start, end] or null. */
export function findAnchor(text: string, anchor: string): [number, number] | null {
  const m = new RegExp(`(?<![\\p{L}\\p{N}])${escapeRe(anchor)}(?![\\p{L}\\p{N}])`, "iu").exec(text);
  return m ? [m.index, m.index + m[0].length] : null;
}
const show = (text: string, start: number, end: number) => `${text.slice(0, start)}[${text.slice(start, end)}]${text.slice(end)}`;

// ---------------------------------------------------------------- Contentful
type CfNode = { nodeType: string; data?: any; content?: CfNode[]; value?: string; marks?: { type: string }[] };
const cfText = (n: CfNode): string => (n.nodeType === "text" ? n.value ?? "" : (n.content ?? []).map(cfText).join(""));

export function insertContentfulLink(doc: CfNode, anchor: string, targetEntryId: string): InsertResult<CfNode> {
  const out = clone(doc);
  let alreadyLinked = false, seenElsewhere = false;
  const paragraphs: CfNode[] = [];
  const walk = (n: CfNode) => {
    if (n.nodeType === "entry-hyperlink" && n.data?.target?.sys?.id === targetEntryId) alreadyLinked = true;
    if (n.nodeType === "paragraph") paragraphs.push(n);
    else if (n.nodeType.startsWith("heading") && findAnchor(cfText(n), anchor)) seenElsewhere = true;
    (n.content ?? []).forEach(walk);
  };
  walk(out);
  if (alreadyLinked) return { status: "already-links-to-target", doc };
  for (const p of paragraphs) {
    const kids = p.content ?? [];
    for (let i = 0; i < kids.length; i++) {
      const t = kids[i];
      if (t.nodeType !== "text" || (t.marks ?? []).some((m) => m.type === "code")) continue; // text inside links isn't a direct child
      const hit = findAnchor(t.value ?? "", anchor);
      if (!hit) continue;
      const before = cfText(p);
      const offset = kids.slice(0, i).map(cfText).join("").length + hit[0];
      const v = t.value ?? "", marks = t.marks ?? [];
      const piece = (value: string): CfNode => ({ nodeType: "text", value, marks: clone(marks), data: {} });
      const link: CfNode = { nodeType: "entry-hyperlink", data: { target: { sys: { id: targetEntryId, type: "Link", linkType: "Entry" } } }, content: [piece(v.slice(hit[0], hit[1]))] };
      const replacement = [...(hit[0] > 0 ? [piece(v.slice(0, hit[0]))] : []), link, ...(hit[1] < v.length ? [piece(v.slice(hit[1]))] : [])];
      kids.splice(i, 1, ...replacement);
      return { status: "inserted", doc: out, before, after: show(before, offset, offset + (hit[1] - hit[0])) };
    }
    if (findAnchor(cfText(p), anchor)) seenElsewhere = true; // only inside a link or code
  }
  return { status: seenElsewhere ? "anchor-only-in-excluded-text" : "anchor-not-found", doc };
}

// ---------------------------------------------------------------- Sanity
type PtSpan = { _type: string; _key?: string; text: string; marks?: string[] };
type PtBlock = { _type: string; _key?: string; style?: string; listItem?: string; markDefs?: any[]; children?: PtSpan[] };
const DECORATORS = new Set(["strong", "em", "underline", "strike-through"]);
const ptText = (b: PtBlock) => (b.children ?? []).map((s) => s.text).join("");

export function insertSanityLink(blocks: PtBlock[], anchor: string, targetId: string, opts: { annotationType?: string; key?: string } = {}): InsertResult<PtBlock[]> {
  const type = opts.annotationType ?? "internalLink";
  const out = clone(blocks);
  const already = out.some((b) => (b.markDefs ?? []).some((d) => d._type === type && d.reference?._ref === targetId));
  if (already) return { status: "already-links-to-target", doc: blocks };
  let seenElsewhere = false;
  for (const b of out) {
    if (b._type !== "block") continue;
    if (b.style && b.style !== "normal" && !b.listItem) { if (findAnchor(ptText(b), anchor)) seenElsewhere = true; continue; } // headings, quotes
    const kids = b.children ?? [];
    let offset = 0;
    for (let i = 0; i < kids.length; i++) {
      const s = kids[i];
      const plain = (s.marks ?? []).every((m) => DECORATORS.has(m)); // no annotation (link) and no code
      const hit = plain ? findAnchor(s.text, anchor) : null;
      if (!hit) { offset += s.text.length; continue; }
      const before = ptText(b);
      const key = opts.key ?? `il${Math.random().toString(36).slice(2, 10)}`;
      b.markDefs = [...(b.markDefs ?? []), { _key: key, _type: type, reference: { _type: "reference", _ref: targetId } }];
      const piece = (text: string, extra: string[] = []): PtSpan => ({ _type: "span", _key: `${s._key ?? "s"}-${Math.random().toString(36).slice(2, 7)}`, text, marks: [...(s.marks ?? []), ...extra] });
      const replacement = [...(hit[0] > 0 ? [piece(s.text.slice(0, hit[0]))] : []), piece(s.text.slice(hit[0], hit[1]), [key]), ...(hit[1] < s.text.length ? [piece(s.text.slice(hit[1]))] : [])];
      kids.splice(i, 1, ...replacement);
      return { status: "inserted", doc: out, before, after: show(before, offset + hit[0], offset + hit[1]) };
    }
    if (findAnchor(ptText(b), anchor)) seenElsewhere = true;
  }
  return { status: seenElsewhere ? "anchor-only-in-excluded-text" : "anchor-not-found", doc: blocks };
}

// ---------------------------------------------------------------- Storyblok
type SbNode = { type: string; text?: string; attrs?: any; marks?: { type: string; attrs?: any }[]; content?: SbNode[] };
const sbText = (n: SbNode): string => (n.type === "text" ? n.text ?? "" : (n.content ?? []).map(sbText).join(""));

export function insertStoryblokLink(doc: SbNode, anchor: string, targetUuid: string, targetSlug: string): InsertResult<SbNode> {
  const out = clone(doc);
  let alreadyLinked = false, seenElsewhere = false;
  const paragraphs: SbNode[] = [];
  const walk = (n: SbNode) => {
    if ((n.marks ?? []).some((m) => m.type === "link" && m.attrs?.uuid === targetUuid)) alreadyLinked = true;
    if (n.type === "paragraph") paragraphs.push(n);
    else if (n.type === "heading" && findAnchor(sbText(n), anchor)) seenElsewhere = true;
    (n.content ?? []).forEach(walk);
  };
  walk(out);
  if (alreadyLinked) return { status: "already-links-to-target", doc };
  for (const p of paragraphs) {
    const kids = p.content ?? [];
    let offset = 0;
    for (let i = 0; i < kids.length; i++) {
      const t = kids[i];
      const plain = t.type === "text" && !(t.marks ?? []).some((m) => m.type === "link" || m.type === "code");
      const hit = plain ? findAnchor(t.text ?? "", anchor) : null;
      if (!hit) { offset += sbText(t).length; continue; }
      const before = sbText(p);
      const v = t.text ?? "";
      const piece = (text: string, link = false): SbNode => {
        const marks = [...clone(t.marks ?? []), ...(link ? [{ type: "link", attrs: { href: targetSlug.replace(/^\/+/, ""), uuid: targetUuid, anchor: null, target: "_self", linktype: "story" } }] : [])];
        return marks.length ? { type: "text", text, marks } : { type: "text", text };
      };
      const replacement = [...(hit[0] > 0 ? [piece(v.slice(0, hit[0]))] : []), piece(v.slice(hit[0], hit[1]), true), ...(hit[1] < v.length ? [piece(v.slice(hit[1]))] : [])];
      kids.splice(i, 1, ...replacement);
      return { status: "inserted", doc: out, before, after: show(before, offset + hit[0], offset + hit[1]) };
    }
    if (findAnchor(sbText(p), anchor)) seenElsewhere = true;
  }
  return { status: seenElsewhere ? "anchor-only-in-excluded-text" : "anchor-not-found", doc };
}
