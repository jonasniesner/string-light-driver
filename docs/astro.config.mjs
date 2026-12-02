// @ts-check
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://mrdarrengriffin.github.io',
  base: '/fairy-light-driver',
  trailingSlash: 'always',
  markdown: {
    shikiConfig: { themes: { light: 'github-light', dark: 'github-dark-dimmed' }, defaultColor: false },
  },
});
