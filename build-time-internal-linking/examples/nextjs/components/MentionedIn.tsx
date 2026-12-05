import Link from 'next/link';
import type { Route } from 'next';
import type { Mention } from '../../../lib/index.mjs';

// "Where this is mentioned": the other pages that name this one. Built from the content, never by hand.
export function MentionedIn({ title, mentions }: { title: string; mentions: Mention[] }) {
  if (!mentions.length) return null;
  return (
    <section aria-labelledby="mentions-heading" className="mentions">
      <h2 id="mentions-heading">Where “{title}” is mentioned</h2>
      <ul>
        {mentions.map((m) => (
          <li key={m.slug}>
            <Link href={m.url as Route}>{m.title}</Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
