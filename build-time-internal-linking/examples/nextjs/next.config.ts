import path from 'node:path';
import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  // Static export: `next build` writes plain HTML to out/, so every link is in the HTML file.
  // Leave this out if you deploy a server; the related links are still rendered on the server.
  output: 'export',
  trailingSlash: true,
  // Type-checks every literal <Link href> against your real routes during `next build`.
  typedRoutes: true,
  // The example imports the shared code from ../../lib. In your own project, copy lib/ in and drop this.
  turbopack: { root: path.join(import.meta.dirname, '..', '..') },
};

export default nextConfig;
