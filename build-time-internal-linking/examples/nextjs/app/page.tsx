import Link from 'next/link';
import type { Route } from 'next';
import { getSite } from '../lib/content';

export default function Home() {
  const { posts } = getSite();
  return (
    <>
      <h1>Example blog</h1>
      <ul>
        {posts.map((p) => (
          <li key={p.slug}>
            <Link href={p.url as Route}>{p.title}</Link>
          </li>
        ))}
      </ul>
    </>
  );
}
