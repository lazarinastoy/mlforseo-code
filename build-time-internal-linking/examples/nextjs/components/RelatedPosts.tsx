import Link from 'next/link';
import type { Route } from 'next';
import type { RelatedLink } from '../../../lib/index.mjs';

// Server component: rendered at build time into the HTML as plain <a href> links.
export function RelatedPosts({ links }: { links: RelatedLink[] }) {
  if (!links.length) return null;
  return (
    <nav aria-labelledby="related-heading" className="related">
      <h2 id="related-heading">Related reading</h2>
      <ul>
        {links.map((l) => (
          <li key={l.slug} data-pinned={l.pinned || undefined}>
            {/* href comes from data, so it is cast; typedRoutes still checks every literal href */}
            <Link href={l.url as Route}>{l.title}</Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
