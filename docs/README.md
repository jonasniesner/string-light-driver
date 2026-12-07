# Docs site source (out of date, not published)

> **Out of date and not published.** This folder is the Astro source of the old docs site. GitHub Pages is switched
> off and the Docs workflow (`.github/workflows/docs.yml`) is disabled. The pages still describe the v0.3 board
> (XIAO ESP32-C6, BQ24072 charger, TPS61023 boost, per-output current limit), the ESP32-C6 firmware and the web
> flasher, not the current v0.4 design.
>
> For the current design read the repository instead:
> - [`../README.md`](../README.md): what it is, status, compatible lights
> - [`../hardware/review/README.md`](../hardware/review/README.md): reviewer entry point
> - [`../hardware/SPEC.md`](../hardware/SPEC.md) and [`../hardware/DESIGN.md`](../hardware/DESIGN.md): the v0.4 board
>   (60 x 24 mm, 4 layers, XIAO nRF54LM20A soldered flat, TPS61089 4.7 / 6.3 V boost, one shared ~590 mA limit)
> - [`../firmware/zigbee-nrf/README.md`](../firmware/zigbee-nrf/README.md): the v0.4 firmware

The site may come back once v0.4 has been built and tested. Until then nothing here is maintained.

Run it locally (Node 22+): `npm ci && npm run dev`. Licence: CC BY 4.0 ([`LICENSE`](LICENSE)); third-party files are
listed in [`../LICENSE.md`](../LICENSE.md).
