<p align="center">
  <img src="hardware/renders/board-iso.png" alt="The fairy-light driver board: matte black, white pixel-font labels, a XIAO ESP32-C6 on sockets and a green 4-way terminal strip" width="640">
</p>

<h1 align="center">Fairy-light driver</h1>

<p align="center"><b>Smart fairy lights, on a battery.</b><br>
A tiny rechargeable board that replaces the battery box on ordinary fairy lights and turns them into a dimmable Zigbee light with 24 effects.</p>

<p align="center">
  <a href="https://mrdarrengriffin.github.io/fairy-light-driver/"><img alt="Docs" src="https://img.shields.io/badge/docs-site-f2b04c?style=flat-square"></a>
  <a href="https://github.com/mrdarrengriffin/fairy-light-driver/actions/workflows/docs.yml"><img alt="Pages build" src="https://img.shields.io/github/actions/workflow/status/mrdarrengriffin/fairy-light-driver/docs.yml?branch=main&label=pages&style=flat-square"></a>
  <img alt="Status: prototype v0.2" src="https://img.shields.io/badge/status-v0.2%20prototype%2C%20not%20built-orange?style=flat-square">
  <br>
  <img alt="KiCad 9" src="https://img.shields.io/badge/KiCad-9-314cb0?style=flat-square">
  <img alt="ESP32-C6" src="https://img.shields.io/badge/MCU-XIAO%20ESP32--C6-555?style=flat-square">
  <img alt="Zigbee" src="https://img.shields.io/badge/Zigbee-ZHA%20%7C%20Z2M-eb0443?style=flat-square">
  <img alt="ESPHome" src="https://img.shields.io/badge/ESPHome-supported-18bcf2?style=flat-square">
  <br>
  <a href="hardware/LICENSE"><img alt="Hardware: CERN-OHL-P-2.0" src="https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-2f7d32?style=flat-square"></a>
  <a href="firmware/LICENSE"><img alt="Firmware: MIT" src="https://img.shields.io/badge/firmware-MIT-2f7d32?style=flat-square"></a>
  <a href="docs/LICENSE"><img alt="Docs: CC BY 4.0" src="https://img.shields.io/badge/docs-CC%20BY%204.0-2f7d32?style=flat-square"></a>
</p>

<p align="center">
  <a href="https://mrdarrengriffin.github.io/fairy-light-driver/"><b>Docs</b></a> ·
  <a href="https://mrdarrengriffin.github.io/fairy-light-driver/viewer/"><b>Schematic, board &amp; 3D viewer</b></a> ·
  <a href="https://mrdarrengriffin.github.io/fairy-light-driver/explorer/"><b>PCB explorer</b></a> ·
  <a href="https://mrdarrengriffin.github.io/fairy-light-driver/hardware/#ordering-from-jlcpcb"><b>Order from JLCPCB</b></a> ·
  <a href="https://mrdarrengriffin.github.io/fairy-light-driver/firmware/"><b>Firmware</b></a>
</p>

---

## Features
- 📡 **Zigbee sleepy end device**: joins ZHA or Zigbee2MQTT as a plain dimmable light, months of standby on one cell. ESPHome (Wi-Fi) firmware too.
- 🔋 **USB-C LiPo charging**: BQ24072 power-path charger (about 0.5 A); USB runs the lights first, NTC charge cut-out.
- ⚡ **Steady 5 V for the lights**: TPS61023 boost, same brightness on USB and on battery.
- 🎄 **Two 2-wire strings or one 3-wire string**: DRV8833 H-bridge, including two-way (anti-parallel) strings.
- ✨ **24 effects**: Candle, Twinkle, Breathe, Sunset, Lightning, Morse and the classic eight, with speed control and auto-off.
- 🛡️ **Careful with the cell**: reverse-polarity FET, true-off switch (≤ 1 µA), PTC fuse, TVS and ESD on every output.
- 🔓 **Open hardware**: KiCad 9 sources, generator scripts, JLCPCB-ready fab files, firmware and docs.

## Renders
| Top | Bottom | 3D |
|:---:|:---:|:---:|
| <img src="hardware/renders/board-top.png" alt="Top side" width="300"> | <img src="hardware/renders/board-bottom.png" alt="Bottom side with the printed block diagram, pin map and test points" width="300"> | <img src="hardware/renders/board-iso.png" alt="3D view" width="260"> |
| XIAO on sockets, charger, boost, H-bridge | its own manual and nine test points | 55 × 30 mm, 2 layers |

## Status
**v0.2 prototype: designed, DRC clean, fab files ready, not yet ordered or built.** The firmware runs today on a
hand-wired prototype (XIAO + DRV8833 breakout), whose pin map differs from the PCB. Next: a bench test of the 3V3 feed,
then ordering v0.2, then firmware for the PCB pin map. Open items are on the
[roadmap](https://mrdarrengriffin.github.io/fairy-light-driver/status/). Build reports are very welcome.

## Repository layout
```
fairy-light-driver/
├── hardware/            KiCad 9 project (board of record: fairy-light-driver.silk.kicad_pcb)
│   ├── fab/             Gerbers, BOM and CPL for JLCPCB
│   ├── sim/             ngspice simulations + plots
│   ├── fonts/           Greybeard 11px (MIT), needed for the silkscreen
│   ├── lib/             local symbols, footprints (XIAO 3D model not included)
│   ├── renders/         board renders
│   └── DESIGN.md        design notes, pin map, layout; REVIEW.md: power review
├── firmware/
│   ├── zigbee/          ESP-IDF 5.5 + esp-zigbee-sdk 2.1 (ZHA light, effects, OTA)
│   └── esphome/         ESPHome package + secrets.example.yaml
├── case/                OpenSCAD case for the hand-wired prototype (PCB case to come)
└── docs/                the docs site (Astro), deployed to GitHub Pages
```

## Licence
| What | Licence |
|---|---|
| `hardware/` | [CERN-OHL-P-2.0](hardware/LICENSE) |
| `firmware/` | [MIT](firmware/LICENSE) |
| Docs, images, `case/` | [CC BY 4.0](docs/LICENSE) |

Details and third-party files: [LICENSE.md](LICENSE.md). Copyright © 2026 Darren Griffin.

## Credits
- Power architecture after Seeed's XIAO Expansion Board pattern (charger on the carrier, 3.3 V into the XIAO's 3V3 pin).
- [Greybeard](https://github.com/flowchartsman/greybeard) pixel font by Andy Walker (MIT), from UW ttyp0 by Uwe Waldmann.
- Docs site viewers: [KiCanvas](https://github.com/theacodes/kicanvas) (MIT) and Google's [model-viewer](https://github.com/google/model-viewer) (Apache-2.0).
- Body font [Inter](https://rsms.me/inter/) (OFL).

Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
