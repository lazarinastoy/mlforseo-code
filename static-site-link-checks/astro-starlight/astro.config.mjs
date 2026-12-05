// Starlight: validate internal links on every production build with starlight-links-validator.
//   npm i starlight-links-validator
// `astro build` then fails if a Markdown/MDX link points at a page or #heading that doesn't exist.
import starlight from '@astrojs/starlight';
import { defineConfig } from 'astro/config';
import starlightLinksValidator from 'starlight-links-validator';

export default defineConfig({
  integrations: [
    starlight({
      title: 'My docs',
      plugins: [starlightLinksValidator()],
    }),
  ],
});
