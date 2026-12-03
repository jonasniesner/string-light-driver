// Copies build-time assets into public/ (all git-ignored): the KiCad files for the KiCanvas viewer,
// the model-viewer bundle, ESP Web Tools and three's Draco decoder (pinned in package-lock) and the Geist and Geist Mono variable fonts.
import { cpSync, mkdirSync } from 'node:fs';
const hw = new URL('../../hardware/', import.meta.url);
const pub = new URL('../public/', import.meta.url);
const nm = new URL('../node_modules/', import.meta.url);
mkdirSync(new URL('kicad/', pub), { recursive: true });
mkdirSync(new URL('vendor/', pub), { recursive: true });
mkdirSync(new URL('fonts/', pub), { recursive: true });
cpSync(new URL('string-light-driver.kicad_sch', hw), new URL('kicad/string-light-driver.kicad_sch', pub));
cpSync(new URL('string-light-driver.silk.kicad_pcb', hw), new URL('kicad/string-light-driver.kicad_pcb', pub));
cpSync(new URL('@google/model-viewer/dist/model-viewer.min.js', nm), new URL('vendor/model-viewer.min.js', pub));
mkdirSync(new URL('vendor/draco/', pub), { recursive: true });
for (const f of ['draco_decoder.js', 'draco_decoder.wasm', 'draco_wasm_wrapper.js'])
  cpSync(new URL(`three/examples/jsm/libs/draco/${f}`, nm), new URL(`vendor/draco/${f}`, pub));
cpSync(new URL('@fontsource-variable/geist/files/geist-latin-wght-normal.woff2', nm), new URL('fonts/geist.woff2', pub));
cpSync(new URL('@fontsource-variable/geist-mono/files/geist-mono-latin-wght-normal.woff2', nm), new URL('fonts/geist-mono.woff2', pub));
// ESP Web Tools (pinned in package.json) for the web flasher page.
cpSync(new URL('esp-web-tools/dist/web/', nm), new URL('vendor/esp-web-tools/', pub), { recursive: true });
console.log('prepare: copied KiCad files, model-viewer, ESP Web Tools, Geist');
