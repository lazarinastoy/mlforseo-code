// The link-checking parts of a Next.js 16 config. Merge into your own next.config.ts.
import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  // `next build` type-checks every literal <Link href="..."> against your app's real routes and
  // fails on a typo such as "/blgo/post". It can't know which slugs exist under /blog/[slug],
  // so pair it with a check of the built HTML (lychee on out/, or linkinator against `next start`).
  typedRoutes: true,

  // Optional: a static export writes every page to out/ as HTML, which lychee can check offline.
  // Without it, start the production server and crawl it instead (see the README).
  output: 'export',

  // With trailingSlash, pages are written as out/blog/post/index.html and linked as /blog/post/.
  // Note: typedRoutes expects literal hrefs WITHOUT the trailing slash ("/about", not "/about/").
  trailingSlash: true,
};

export default nextConfig;
