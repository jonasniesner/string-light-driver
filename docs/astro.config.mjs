// @ts-check
import { defineConfig } from 'astro/config';
import mdx from '@astrojs/mdx';
import rehypeDocs from './src/lib/rehype-docs.mjs';

const base = '/string-light-driver';

export default defineConfig({
  site: 'https://mrdarrengriffin.github.io',
  base,
  trailingSlash: 'always',
  // Old URLs from the first version of the site.
  redirects: {
    '/how-it-works': `${base}/hardware/#how-it-works`,
    '/viewer': `${base}/hardware/schematic-pcb/`,
    '/explorer': `${base}/hardware/pcb-explorer/`,
    '/fairy-lights': `${base}/guides/string-lights/`,
    '/battery': `${base}/guides/battery/`,
    '/case': `${base}/hardware/case/`,
    '/status': `${base}/reference/roadmap/`,
    '/flasher': `${base}/firmware/flash/`,
    '/docs': `${base}/getting-started/`,
  },
  integrations: [mdx()],
  markdown: {
    shikiConfig: { themes: { light: 'github-light', dark: 'github-dark-dimmed' }, defaultColor: false },
    rehypePlugins: [rehypeDocs],
  },
});
