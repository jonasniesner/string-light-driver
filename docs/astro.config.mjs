// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

const repo = 'https://github.com/mrdarrengriffin/fairy-light-driver';
const base = '/fairy-light-driver';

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
  },
  integrations: [
    starlight({
      title: 'Fairy-light driver',
      description: 'An open-source battery board that turns battery-box fairy lights into Zigbee or ESPHome smart lights.',
      favicon: '/favicon.svg',
      social: [{ icon: 'github', label: 'GitHub', href: repo }],
      editLink: { baseUrl: `${repo}/edit/main/docs/` },
      lastUpdated: true,
      customCss: ['./src/styles/theme.css'],
      head: [
        { tag: 'meta', attrs: { property: 'og:image', content: `https://mrdarrengriffin.github.io${base}/social-preview.png` } },
        { tag: 'meta', attrs: { name: 'twitter:card', content: 'summary_large_image' } },
        { tag: 'link', attrs: { rel: 'preload', href: `${base}/fonts/geist.woff2`, as: 'font', type: 'font/woff2', crossorigin: '' } },
      ],
      sidebar: [
        { label: 'Start here', items: [{ slug: 'getting-started' }] },
        {
          label: 'Hardware',
          items: [
            { slug: 'hardware', label: 'Overview & how it works' },
            'hardware/bom',
            'hardware/ordering',
            'hardware/schematic-pcb',
            'hardware/pcb-explorer',
            'hardware/pinout',
            'hardware/case',
          ],
        },
        { label: 'Build guide', items: ['build/pcb', 'build/diy'] },
        {
          label: 'Firmware',
          items: [
            { slug: 'firmware', label: 'Zigbee or ESPHome?' },
            'firmware/flash',
            'firmware/pairing',
            'firmware/effects',
            'firmware/from-source',
          ],
        },
        { label: 'Using it', items: ['guides/string-lights', 'guides/battery', 'reference/troubleshooting'] },
        { label: 'Project', items: ['reference/changelog', 'reference/roadmap', 'reference/licence'] },
      ],
    }),
  ],
});
