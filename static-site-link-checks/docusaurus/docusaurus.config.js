// The link-checking parts of a Docusaurus 3.9+ config. Merge into your own docusaurus.config.js.
// Broken-link detection runs on production builds (`docusaurus build`), not in `docusaurus start`.

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'My site',
  url: 'https://www.example.com',
  baseUrl: '/',

  // A link to a route that doesn't exist fails the build. 'throw' is the default: keep it.
  onBrokenLinks: 'throw',

  // A link to #an-anchor that doesn't exist on the target page. The default only warns.
  onBrokenAnchors: 'throw',

  markdown: {
    hooks: {
      // A Markdown file link such as [text](./other-doc.md) that points at no file. The default only warns.
      // (This replaced the top-level onBrokenMarkdownLinks option in Docusaurus 3.9.)
      onBrokenMarkdownLinks: 'throw',
    },
  },

  presets: [['classic', { docs: { routeBasePath: '/' }, blog: false, pages: false }]],
};

module.exports = config;
