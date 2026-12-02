export const base = import.meta.env.BASE_URL.replace(/\/$/, '');
export const url = (p = '') => `${base}/${p}`.replace(/\/+$/, '/') ;

export const docsNav: { slug: string; label: string }[] = [
  { slug: 'how-it-works', label: 'How it works' },
  { slug: 'hardware', label: 'Hardware' },
  { slug: 'viewer', label: 'Schematic, board & 3D' },
  { slug: 'explorer', label: 'PCB explorer (guided)' },
  { slug: 'fairy-lights', label: 'Supported fairy lights' },
  { slug: 'firmware', label: 'Firmware' },
  { slug: 'battery', label: 'Battery & safety' },
  { slug: 'case', label: 'Case' },
  { slug: 'status', label: 'Status & roadmap' },
];

export const repo = 'https://github.com/mrdarrengriffin/fairy-light-driver';
