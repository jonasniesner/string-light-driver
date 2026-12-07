# Licences

Copyright (c) 2026 Darren Griffin. This repository uses three licences, by folder:

| What | Licence | File |
|---|---|---|
| Hardware: `hardware/` (KiCad project, generator scripts, fab outputs, simulations) | CERN Open Hardware Licence v2, Permissive (CERN-OHL-P-2.0) | [`hardware/LICENSE`](hardware/LICENSE) |
| Firmware: `firmware/` (Zigbee nRF Connect SDK and ESP-IDF source, ESPHome configs) | MIT | [`firmware/LICENSE`](firmware/LICENSE) |
| Documentation and images: `docs/`, the README files, renders and photos (`*.png`, `*.jpg`), and `case/` | Creative Commons Attribution 4.0 (CC BY 4.0) | [`docs/LICENSE`](docs/LICENSE) |

Third-party files keep their own licences:
- `hardware/fonts/Greybeard-11px*.ttf`: MIT, Andy Walker / Uwe Waldmann ([`hardware/fonts/LICENSE`](hardware/fonts/LICENSE)).
- `firmware/zigbee/main/ota_file_parser.c/.h`: from Espressif's esp-zigbee-sdk examples (public domain / CC0).
- `firmware/zigbee-nrf/boards/seeed/xiao_nrf54lm20a/`: Seeed's Zephyr board definition, Apache-2.0, unmodified
  ([Seeed-Studio/platform-seeedboards](https://github.com/Seeed-Studio/platform-seeedboards)).
- `docs/public/fonts/Greybeard-11px*.ttf`: the same Greybeard font, MIT.
- `docs/public/vendor/kicanvas/kicanvas.js`: KiCanvas, MIT (Alethea Katherine Flowers), see its `LICENSE.md`.
- `hardware/review/*.html` load three.js r128 (MIT) from cdn.jsdelivr.net when opened; it is not committed.
- Fetched when the (unpublished) docs site is built, from npm, not committed: Geist and Geist Mono (OFL-1.1), Google model-viewer (Apache-2.0), three.js Draco decoder (Apache-2.0 / MIT), ESP Web Tools (Apache-2.0). The site is built with Astro (MIT) and searched with Pagefind (MIT).

Source location (CERN-OHL-P): <https://github.com/mrdarrengriffin/string-light-driver>
