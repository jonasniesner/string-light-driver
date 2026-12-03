# String Light Driver

[![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-555?style=flat-square)](hardware/LICENSE)
[![Firmware: MIT](https://img.shields.io/badge/firmware-MIT-555?style=flat-square)](firmware/LICENSE)

Battery string lights (fairy lights) aren't smart. You forget to turn them off, and changing the mode means finding the
box and pressing its button. I first fixed that with a XIAO ESP32-C6 and a DRV8833 breakout on ESPHome, but on Wi-Fi
the battery lasts days.

This is a small board built around the Seeed **XIAO nRF54LM20A**. It runs as a sleepy **Zigbee** end device, charges a
single-cell LiPo over USB-C with the XIAO's own nPM1300 PMIC (with a real fuel gauge), and drives two 2-wire strings
(or one 3-wire string) with a DRV8833 at the brightness of a fresh 3xAA pack.

<img src="hardware/renders/board-top.png" alt="Top of the v0.4 board: black solder mask, white labels, the XIAO nRF54LM20A soldered flat at the left, string terminals at the right" width="720">

*v0.4, KiCad render. Not made yet.*

## What's on it
- **Seeed XIAO nRF54LM20A**, reflowed flat at the board edge (antenna clear of copper). Its **nPM1300** does LiPo
  charging, 3.3 V and battery state of charge.
- **TI TPS61023** boost to 4.71 V for the strings (a fresh 3xAA pack), switched off when the lights are off.
- **TI DRV8833** for the strings, with a hardware current limit (~300 mA per output) and ESD protection on the terminals.
  Works with 2-wire one-way, 2-wire two-way ("8-function") and 3-wire strings.
- **Battery protection**: reverse-polarity FET, PTC fuse, and a cut-off that rejects 2S (7.4 V) packs. 1S 3.7 V LiPo only.
- Power button (nPM1300 ship mode: near-zero drain when off, still charges on USB), pairing button, status LED.

| Top | Bottom |
|---|---|
| <img src="hardware/renders/board-top.png" width="360" alt="Top"> | <img src="hardware/renders/board-bottom.png" width="360" alt="Bottom"> |

## Firmware
- **Zigbee for the nRF54LM20A** (`firmware/zigbee-nrf/`, nRF Connect SDK): dimmable light, 24 effects, auto-off,
  identify, battery %, Zigbee OTA. Works with ZHA and Zigbee2MQTT. Optional dusk mode with a USB-C solar panel.
- The earlier **ESP32-C6** builds (`firmware/zigbee/`, `firmware/esphome/`) are kept for the hand-wired prototype and the
  v0.3 board.

Images are attached to each [release](https://github.com/mrdarrengriffin/string-light-driver/releases).

## Status
- **v0.4 (nRF54LM20A):** in design. Full spec for review: [hardware/SPEC.md](hardware/SPEC.md)
  ([PDF](hardware/SPEC.pdf)).
- **v0.3 (XIAO ESP32-C6 carrier):** prototypes ordered from JLCPCB, not yet tested. Files in `hardware/v0.3/`.
- The hand-wired XIAO ESP32-C6 prototype works on both ESPHome and Zigbee.

## Layout
```
hardware/          KiCad 9 project for v0.4, fab files, sims, SPEC.md; v0.3 in hardware/v0.3/
firmware/          zigbee-nrf/ (nRF54LM20A), zigbee/ + esphome/ (ESP32-C6)
case/              3D-printed cases (OpenSCAD)
```

## Licence
Hardware CERN-OHL-P-2.0, firmware MIT, docs and images CC BY 4.0; details and third-party files in
[LICENSE.md](LICENSE.md). The silkscreen wordmark font is [Greybeard](https://github.com/flowchartsman/greybeard) (MIT).
Darren Griffin, 2026.
