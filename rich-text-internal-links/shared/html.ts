// Small helpers shared by the three resolvers. No dependencies.

/** Escape text that goes between tags. */
export function escapeHtml(text: string): string {
  return String(text).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c] as string);
}

/** Escape a value that goes inside a double-quoted attribute. */
export function escapeAttr(value: string): string {
  return String(value).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] as string);
}

/**
 * Your URL patterns, one per content type: { glossaryTerm: "/glossary-term/{slug}/" }.
 * The resolvers never guess a URL: a content type with no pattern is reported as "no-route".
 */
export type Routes = Record<string, string>;

export function pathFor(type: string, slug: string | undefined | null, routes: Routes): string | null {
  const pattern = routes[type];
  if (!pattern || !slug) return null;
  return pattern.replace("{slug}", slug.replace(/^\/+/, ""));
}

/** One row per link found, for the audit CSV and for tests. */
export type LinkRecord = {
  cms: "contentful" | "sanity" | "storyblok";
  source: string;          // the page the link sits on
  anchor: string;          // the visible link text
  kind: "internal" | "external";
  target: string;          // entry id, document id, story uuid, or the external URL
  href: string | null;     // what ends up in <a href>, or null when nothing is rendered as a link
  status: "ok" | "unresolved" | "no-route" | "fallback" | "external";
  note: string;
};

export type LinkCollector = (record: Omit<LinkRecord, "cms" | "source">) => void;

/** Render an <a>. Internal links get no target, rel or JavaScript: a plain crawlable link. */
export function anchorTag(href: string, inner: string, extraAttrs: Record<string, string> = {}): string {
  const attrs = Object.entries(extraAttrs).map(([k, v]) => ` ${k}="${escapeAttr(v)}"`).join("");
  return `<a href="${escapeAttr(href)}"${attrs}>${inner}</a>`;
}

export function isAbsoluteUrl(href: string): boolean {
  return /^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith("//");
}

/** Records to CSV (RFC 4180 quoting). */
export function toCsv(rows: LinkRecord[]): string {
  const cols: (keyof LinkRecord)[] = ["cms", "source", "anchor", "kind", "target", "href", "status", "note"];
  const q = (v: unknown) => {
    const s = v == null ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return [cols.join(","), ...rows.map((r) => cols.map((c) => q(r[c])).join(","))].join("\n") + "\n";
}
