// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

export default defineConfig({
  site: 'https://mrdarrengriffin.github.io',
  base: '/fairy-light-driver',
  integrations: [
    starlight({
      title: 'Fairy-light driver',
      description: 'An open-source battery board that turns battery-box fairy lights into Zigbee or ESPHome smart lights.',
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/mrdarrengriffin/fairy-light-driver' }],
      editLink: { baseUrl: 'https://github.com/mrdarrengriffin/fairy-light-driver/edit/main/docs/' },
      customCss: ['./src/styles/custom.css'],
      sidebar: [
        { label: 'Overview', link: '/' },
        { label: 'How it works', slug: 'how-it-works' },
        { label: 'Hardware', slug: 'hardware' },
        { label: 'PCB explorer', slug: 'explorer' },
        { label: 'Supported fairy lights', slug: 'fairy-lights' },
        { label: 'Firmware', slug: 'firmware' },
        { label: 'Battery & safety', slug: 'battery' },
        { label: 'Case', slug: 'case' },
        { label: 'Status & roadmap', slug: 'status' },
      ],
    }),
  ],
});
