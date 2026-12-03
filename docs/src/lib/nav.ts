// Docs sidebar: groups in reading order. Prev/next links follow this order.
export type NavItem = { slug: string; label: string };
export type NavGroup = { label: string; items: NavItem[] };

export const sidebar: NavGroup[] = [
  { label: 'Start here', items: [{ slug: 'getting-started', label: 'Getting started' }] },
  {
    label: 'Hardware',
    items: [
      { slug: 'hardware', label: 'Overview & how it works' },
      { slug: 'hardware/bom', label: 'Bill of materials' },
      { slug: 'hardware/ordering', label: 'Ordering from JLCPCB' },
      { slug: 'hardware/schematic-pcb', label: 'Schematic & PCB' },
      { slug: 'hardware/pcb-explorer', label: 'PCB explorer' },
      { slug: 'hardware/pinout', label: 'Pinout' },
      { slug: 'hardware/case', label: 'Case' },
    ],
  },
  { label: 'Build guide', items: [{ slug: 'build/pcb', label: 'Build the PCB' }, { slug: 'build/diy', label: 'Hand-wired build' }] },
  {
    label: 'Firmware',
    items: [
      { slug: 'firmware', label: 'Zigbee or ESPHome?' },
      { slug: 'firmware/flash', label: 'Web flasher' },
      { slug: 'firmware/pairing', label: 'Pairing & Home Assistant' },
      { slug: 'firmware/effects', label: 'Effects' },
      { slug: 'firmware/from-source', label: 'Building from source' },
    ],
  },
  {
    label: 'Using it',
    items: [
      { slug: 'guides/string-lights', label: 'Supported string lights' },
      { slug: 'guides/battery', label: 'Battery & safety' },
      { slug: 'reference/troubleshooting', label: 'Troubleshooting & FAQ' },
    ],
  },
  {
    label: 'Project',
    items: [
      { slug: 'reference/changelog', label: 'Changelog' },
      { slug: 'reference/roadmap', label: 'Roadmap' },
      { slug: 'reference/licence', label: 'Licence' },
    ],
  },
];

export const flat: NavItem[] = sidebar.flatMap((g) => g.items);
