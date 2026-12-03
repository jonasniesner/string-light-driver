# String Light Driver

[![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-555?style=flat-square)](hardware/LICENSE)
[![Firmware: MIT](https://img.shields.io/badge/firmware-MIT-555?style=flat-square)](firmware/LICENSE)
[![Docs](https://img.shields.io/badge/docs-mrdarrengriffin.github.io-555?style=flat-square)](https://mrdarrengriffin.github.io/string-light-driver/)

Battery string lights (fairy lights) aren't smart. You forget to turn them off, and changing the mode means finding the box and
pressing its button. Putting an ESP32 on them fixes that, and I did that first (a XIAO ESP32-C6 and a DRV8833 breakout
on ESPHome), but on Wi-Fi the battery lasts days.

This is a carrier board for the Seeed XIAO ESP32-C6 that runs it as a sleepy Zigbee end device, charges a single-cell
LiPo over the XIAO's USB-C, and drives two 2-wire strings (or one 3-wire string) with a DRV8833. Write-up and docs:
**https://mrdarrengriffin.github.io/string-light-driver/**

<img src="hardware/renders/board-top.png" alt="Top of the v0.3 board: black solder mask, white labels, XIAO sockets on the left, a 4-way terminal block on the right" width="720">

*v0.3, 55 × 30 mm, two layers, four M2 holes. KiCad render: the board hasn't been made yet.*

## What's on it
- TI BQ24072 power-path charger from the XIAO's 5V pin (about 0.5 A), with an NTC cut-out.
- TI TPS61023 boost to 4.71 V for the strings (a fresh 3xAA pack), same brightness on USB and battery.
- Richtek RT9080 LDO into the XIAO's 3V3 pin, as on Seeed's XIAO Expansion Board.
- TI DRV8833 for the strings with a ~300 mA safety current limit per output, ESD on the terminals, reverse-polarity FET, a switch that disconnects the cell.

| Top | Bottom |
|---|---|
| <img src="hardware/renders/board-top.png" width="360" alt="Top"> | <img src="hardware/renders/board-bottom.png" width="360" alt="Bottom, with the block diagram, pin map and test points in the silkscreen"> |

## Status
v0.3 is designed and passes DRC, and the JLCPCB files are in `hardware/fab/`, but I haven't ordered it yet. The
hand-wired prototype works with both the ESPHome and the Zigbee firmware. Both firmwares now build for both boards
(`diy` and `pcb`, firmware 1.2.1; ready-made images on the
[releases](https://github.com/mrdarrengriffin/string-light-driver/releases) and in the web flasher); the PCB builds are
untested until a board is assembled. Open items are on the
[status page](https://mrdarrengriffin.github.io/string-light-driver/status/).

## Layout
```
hardware/    KiCad 9 project (board of record: string-light-driver.silk.kicad_pcb), fab files, sims, notes
firmware/    zigbee/ (ESP-IDF + esp-zigbee-sdk) and esphome/ (ESPHome package)
case/pcb/    3D-printed case for the PCB (OpenSCAD, dimensions read from the KiCad file)
case/prototype/  OpenSCAD case for the hand-wired prototype
docs/        the project site (Astro)
```

## Licence
Hardware CERN-OHL-P-2.0, firmware MIT, docs and images CC BY 4.0; details and third-party files in
[LICENSE.md](LICENSE.md). The silkscreen font is [Greybeard](https://github.com/flowchartsman/greybeard) (MIT).
Darren Griffin, 2026.
