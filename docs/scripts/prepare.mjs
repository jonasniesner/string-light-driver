// Copies build-time assets into public/ (all git-ignored): the KiCad files for the KiCanvas viewer,
// the model-viewer bundle and three's Draco decoder (pinned in package-lock) and the Source Serif 4 variable font.
import { cpSync, mkdirSync } from 'node:fs';
const hw = new URL('../../hardware/', import.meta.url);
const pub = new URL('../public/', import.meta.url);
const nm = new URL('../node_modules/', import.meta.url);
mkdirSync(new URL('kicad/', pub), { recursive: true });
mkdirSync(new URL('vendor/', pub), { recursive: true });
mkdirSync(new URL('fonts/', pub), { recursive: true });
cpSync(new URL('fairy-light-driver.kicad_sch', hw), new URL('kicad/fairy-light-driver.kicad_sch', pub));
cpSync(new URL('fairy-light-driver.silk.kicad_pcb', hw), new URL('kicad/fairy-light-driver.kicad_pcb', pub));
cpSync(new URL('@google/model-viewer/dist/model-viewer.min.js', nm), new URL('vendor/model-viewer.min.js', pub));
mkdirSync(new URL('vendor/draco/', pub), { recursive: true });
for (const f of ['draco_decoder.js', 'draco_decoder.wasm', 'draco_wasm_wrapper.js'])
  cpSync(new URL(`three/examples/jsm/libs/draco/${f}`, nm), new URL(`vendor/draco/${f}`, pub));
for (const st of ['normal', 'italic'])
  cpSync(new URL(`@fontsource-variable/source-serif-4/files/source-serif-4-latin-wght-${st}.woff2`, nm), new URL(`fonts/source-serif-${st}.woff2`, pub));
console.log('prepare: copied KiCad files, model-viewer, Source Serif');
