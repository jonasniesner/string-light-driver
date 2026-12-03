# Changelog

Releases are tagged `vX.Y.Z` (the project / PCB version). Each release carries both firmwares for both boards; the
firmware version (Zigbee `main/version.h`, ESPHome `project.version`) is listed per release. The CI release
workflow (`.github/workflows/firmware.yml`) uses the section below that matches the tag as the release notes.

## v0.3.0

First firmware release with images, for the hand-wired build (`diy`) and the v0.3 PCB (`pcb`). Firmware **1.2.0**.
Flash from the web flasher on the docs site, or with esptool at 0x0 (`.factory.bin`).

**Both firmwares**
- Board variants: `diy` (XIAO ESP32-C6 + DRV8833 module, one string: D0/D1, EEP on D2) and `pcb` (the v0.3 carrier).
- PCB: two outputs (String A, String B), each with all 24 effects. Wiring setting: two 2-wire strings, or one 3-wire
  string (COM = A1, set 1 = B1, set 2 = B2) as common + (each set independently dimmable, full range) or common -
  (time-sliced, each set up to 50 %). String type per output: 3xAA (100 %, default) or 2xAA (no resistor, duty capped
  at 72 % of the 4.71 V boost, from the PCB sims).
- PCB: boost on 5 ms before the DRV8833 wakes, both off 2 s after the last lit frame; battery voltage from the
  divider + LiPo percentage; below 3.4 V brightness is capped at 50 %, below 3.3 V (two readings) the lights turn off
  until the cell recovers above 3.5 V or USB is plugged in; USB power (charger PGOOD), power switch (lights forced off
  when OFF), DRV8833 nFAULT, red status LED.

**Zigbee 1.2.0**
- PCB endpoints: Light B (ep 5), Effect B (6), String A / B cells (7, 8), Wiring (9), USB power (10, Binary Input),
  Driver fault (11, Binary Input); Power Configuration now reports battery voltage + percentage. Model
  `FairyLights-PCB`, OTA image type 0x0F02 (the hand-wired build keeps `FairyLights-C6` / 0x0F01).
- PCB console on USB-Serial-JTAG (UART0 pins are the status LED and boost enable).
- `build.sh diy|pcb|all` writes `dist/<board>/`; release assets include the Zigbee `.ota` files and a
  Koenkk/zigbee-OTA style index (`zigbee-ota-index.json`).

**ESPHome 1.2.0**
- Ready-made project images (`fairy-lights-diy.yaml`, `fairy-lights-pcb.yaml`): no secrets, Wi-Fi over Improv serial
  (web flasher), Improv BLE or the "Fairy Lights Setup" hotspot; `dashboard_import` for "Take control".
- `fairy-lights.yaml` + `secrets.yaml` still work for your own hand-wired units.
- Per-light effect clocks (`fx::time(id(light), ...)`), Sunset turns off its own light.

**Not yet tested on hardware:** everything PCB-specific (no assembled v0.3 board yet), and the reworked effect
plumbing on the hand-wired build.
