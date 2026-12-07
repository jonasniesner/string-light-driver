# Changelog

Releases are tagged `vX.Y.Z` (the project / PCB version). Each release carries every firmware for every board; the
firmware version (nRF Zigbee `firmware/zigbee-nrf/VERSION`, ESP32-C6 Zigbee `main/version.h`, ESPHome
`project.version`) is listed per release. The CI release
workflow (`.github/workflows/firmware.yml`) uses the section below that matches the tag as the release notes.

## Unreleased

**Hardware v0.4 (designed, not built; `hardware/`, v0.3 frozen in `hardware/v0.3/`)**
- New carrier for the Seeed **XIAO nRF54LM20A**, reflowed flat (castellated SMD, external antenna on its IPEX
  connector). Its **nPM1300** charges the LiPo, makes 3.3 V and is the fuel gauge: v0.3's BQ24072 charger, RT9080 LDO
  and battery divider are gone.
- **60 x 24 mm strip, 4 layers** (solid GND plane, VM / boost-input islands on L3), **3x M2** holes, black mask; it
  sits on its 60 x 38 mm 1S LiPo. The earlier 58 x 36 mm square layout of the same schematic stays on branch
  `v0.4-square`.
- **TPS61089** boost (replaces the 5.5 V TPS61023) at 4.7 V or 6.3 V for 3xAA / 4xAA lights, set by the recessed
  2-pole **LIGHT VOLTAGE** DIP (pole 2 sensed on D9, so firmware can read but never select 6.3 V), behind a soft-start
  load switch (0 V on VM when off); boost-input current sense (20 mΩ + INA180A3 on D10) for the fuel gauge and a
  1.0 A input budget.
- **DRV8833** with **one shared current-sense node**: a single ~590 mA (588 mA, 466-714) hardware limit for both
  outputs, so 3-wire strings are protected too (v0.3: 294 mA per output). BAV99S steering-diode ESD on the four
  terminals, SMF7.0A TVS on VM, a 4-pole 2.54 mm screw terminal.
- Battery input: reverse-polarity FET with its gate driven from the cell (holds with USB plugged in), XC61C 4.5 V
  detector + FET that cuts off 2S packs, 2 A PTC. POWER button (nPM1300 ship mode), PAIR button, cell NTC.
- Plain-language silkscreen ("LIGHT VOLTAGE", "LIGHTS", "BATTERY: 3.7V LiPo only").
- **Review package**: `hardware/review/README.md` (reviewer entry point), `SPEC.md` / `SPEC.pdf`, `DESIGN.md`,
  `TEST-PLAN.md`, ngspice sims checked in CI, an AI design review (`AI-DESIGN-REVIEW-v0.4.md`, unverified), the
  interactive 3D viewer and PCB explorer, and a "Design review" issue template.
- The docs site is off (GitHub Pages disabled); `docs/` is kept as source only and is out of date.

**Zigbee for the XIAO nRF54LM20A (new, `firmware/zigbee-nrf`, firmware 1.3.0)**
- Port of the Zigbee firmware to the Seeed XIAO nRF54LM20A (nRF Connect SDK v3.4.2 + Zigbee R23 add-on v2.0.0):
  variants `diy` and `pcb-v0.4` (provisional pin map), nPM1300 battery % (nRF Fuel Gauge), charging and USB-C input
  limit, optional dusk mode for USB-C solar panels, Zigbee OTA (manufacturer 0x127F, image types 0x0F11 / 0x0F12).
  Release assets `string-lights-zigbee-nrf-<variant>.hex` / `-dfu.zip` / `.ota`. Untested on hardware.
- `pcb-v0.4` follows the v0.4 pin map (`hardware/DESIGN.md`): PAIR button, POWER button (hold 3 s = ship mode),
  carrier NTC (no charging below 0 °C / above 45 °C), DRV8833 fault back-off, ship mode below 3.0 V, fuel gauge
  corrected for the string current (estimated, or measured by a boost-input current sense when the board has one).
- One **String type** for the board (strings are never mixed), now 1..4 with **4xAA**; caps depend on the type and the
  **LIGHT VOLTAGE** switch (4.7 / 6.3 V, sensed on D9, read-only "Light voltage" + "Light voltage mismatch" in Zigbee).
- Names follow the v0.4 silkscreen: the switch is **LIGHT VOLTAGE** (OFF = 3xAA lights, ON = 4xAA); Zigbee entities
  "Light voltage" / "Light voltage mismatch" (were "String voltage ..."; same endpoint and attribute ids, so existing
  pairings keep working).
- Final v0.4 pin map: boost load switch (BOOST_EN) + TPS61089 enable (BST_ON, D22) driven in the documented sequence,
  boost-input current sense (ISNS, D10) for the fuel gauge and a <= 1.0 A input-current budget.
- ztest unit tests (native_sim) of the effects, auto-off, cap matrix, battery, dusk, protection and Zigbee attribute
  logic, and twister build tests of both variants, in CI.

**String types (PCB, all firmwares)**
- New **CR2032** profile for resistorless coin-cell micro strings: duty capped at 22 % (~65 mA stock / 294 mA chopper
  limit). Zigbee "String cells" = 1; ESPHome "String type" = CR2032.

## v0.3.1

The project is now **String Light Driver** (was Fairy Light Driver): repo `mrdarrengriffin/string-light-driver`.
Firmware **1.2.1**: the rename only, no functional changes.

**Both firmwares**
- Release assets are now `string-lights-<fw>-<board>.*` (were `fairy-lights-*`).

**Zigbee 1.2.1**
- Model ids `StringLights-C6` (hand-wired) and `StringLights-PCB` (were `FairyLights-C6` / `FairyLights-PCB`).
  Manufacturer `mrdarrengriffin`, manufacturer code 0x131B and OTA image types 0x0F01 / 0x0F02 are unchanged, so OTA
  updates still reach existing devices. Devices paired with the old model name show the old model in ZHA until they
  are re-paired or reconfigured.
- The OTA index entries no longer carry `modelId` (they match on manufacturer code, image type and manufacturer
  name), so devices still showing the old model get the update.

**ESPHome 1.2.1**
- Project `mrdarrengriffin.string-light-driver`, device name `string-lights-<board>-<mac>`, "String Lights Setup"
  hotspot; YAML files renamed to `string-lights-*.yaml`. A device on an older image keeps its `fairy-lights-*` name
  until it is reflashed.

**Hardware:** KiCad files renamed to `string-light-driver.*`, silkscreen product name "String Light Driver". The v0.3
prototypes ordered on 2026-12-03 still carry the old "Fairy Light Driver" silkscreen.

## v0.3.0

First firmware release with images, for the hand-wired build (`diy`) and the v0.3 PCB (`pcb`). Firmware **1.2.0**.
Flash with esptool at 0x0 (`.factory.bin`).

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
