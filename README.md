# Fairy-light driver

[![Docs](https://github.com/mrdarrengriffin/fairy-light-driver/actions/workflows/docs.yml/badge.svg)](https://github.com/mrdarrengriffin/fairy-light-driver/actions/workflows/docs.yml)
![Status: prototype v0.2, not yet built](https://img.shields.io/badge/status-prototype%20v0.2%20(not%20built)-orange)

A small battery board that turns ordinary battery-box fairy lights into smart lights. A **Seeed XIAO ESP32-C6**
plugs into a 55 x 30 mm carrier with a LiPo charger, a 5 V boost and a DRV8833 H-bridge, and drives two 2-wire
strings or one 3-wire string with dimming and 24 effects. Firmware for **Zigbee** (ZHA / Zigbee2MQTT, low power) or
**ESPHome** (Wi-Fi).

**Docs: <https://mrdarrengriffin.github.io/fairy-light-driver/>**

![The v0.2 board, top](hardware/renders/silk-top.png)

## What's here
| Folder | What |
|---|---|
| [`hardware/`](hardware/) | KiCad 9 project (board of record `fairy-light-driver.silk.kicad_pcb`), generator scripts, JLCPCB fab files, ngspice sims, design notes |
| [`firmware/zigbee/`](firmware/zigbee/) | ESP-IDF + esp-zigbee-sdk firmware: dimmable light, effects, sleepy end device, Zigbee OTA |
| [`firmware/esphome/`](firmware/esphome/) | ESPHome package (Wi-Fi alternative) |
| [`case/`](case/) | OpenSCAD case for the hand-wired prototype (PCB case to come) |
| [`docs/`](docs/) | The docs site (Astro + Starlight) |

## Status
Prototype **v0.2: designed, DRC clean, not yet ordered or built.** The firmware runs on the hand-wired prototype
(XIAO + DRV8833 breakout); its pin map differs from the PCB. See the [roadmap](https://mrdarrengriffin.github.io/fairy-light-driver/status/).

## Licence
Hardware: [CERN-OHL-P-2.0](hardware/LICENSE). Firmware: [MIT](firmware/LICENSE). Docs and images:
[CC BY 4.0](docs/LICENSE). Details and third-party files: [LICENSE.md](LICENSE.md). Copyright Darren Griffin.
