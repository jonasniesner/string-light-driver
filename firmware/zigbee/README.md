# String lights: Zigbee firmware

Zigbee firmware for the String Light Driver (Seeed XIAO ESP32-C6 + DRV8833): the hand-wired build and the v0.3 PCB.
The current board (v0.4, Seeed XIAO nRF54LM20A) uses `../zigbee-nrf/`. No Wi-Fi: it joins Home Assistant
through **ZHA** (or Zigbee2MQTT) as a standard dimmable light, no quirk needed. It is the low-power alternative to the
ESPHome firmware in `../esphome/`.

**Status:** v1.2.0 (version in `main/version.h`). v1.0.0 paired in ZHA; v1.1.x adds Identify, the Zigbee OTA client
and releases GPIO3 in light sleep (-330 uA, see Power); v1.1.2: 3-flash Identify + join flash, manufacturer name
`mrdarrengriffin`; **v1.2.0: board variants (`diy`, `pcb`)**, two outputs, string types, battery and USB sensing on
the PCB; v1.2.1: renamed to String Light Driver (model ids `StringLights-C6` / `StringLights-PCB`, were
`FairyLights-*`; manufacturer, manufacturer code and OTA image types unchanged). v1.1.x and later build in CI but are untested on hardware; the PCB build has never run on a board.

## Boards
One source, two builds (Kconfig "Board", picked by `build.sh <board>` through `sdkconfig.board.<board>`):

| Board | Hardware | Outputs | Model id / OTA image type |
|---|---|---|---|
| `diy` | Hand-wired XIAO ESP32-C6 + DRV8833 module (Pins below) | 1 string on A | `StringLights-C6` / 0x0F01 (as v1.x) |
| `pcb` | The v0.3 carrier board (`hardware/v0.3/DESIGN.md` "Pin map") | String A + B, or one 3-wire string | `StringLights-PCB` / 0x0F02 |

Devices paired with firmware before 1.2.1 show the old model (`FairyLights-C6` / `FairyLights-PCB`) in ZHA until
they are re-paired or reconfigured; OTA updates still reach them (same manufacturer code and image types).

The image types differ so an OTA update never crosses boards. Ready-made images of both are on every
[GitHub Release](https://github.com/mrdarrengriffin/string-light-driver/releases).

## Toolchain
ESP-IDF **v5.5.1** (`~/esp/esp-idf`, `install.sh esp32c6`, plus `tools/idf_tools.py install cmake ninja`) and
**esp-zigbee-sdk 2.1.0** (`espressif/esp-zigbee-lib ~2.1.0` from the component registry, see `main/idf_component.yml`;
the new `ezb_*` 2.x API). Arduino was skipped: light sleep needs sdkconfig options the Arduino core doesn't ship.

## Build
```bash
./build.sh pcb        # or diy (default), or all: idf.py build (build-<board>/) + images -> dist/<board>/
```
- `dist/<board>/string-lights-zigbee-<board>.factory.bin` = bootloader + partition table + app, flashed at 0x0.
- `dist/<board>/string-lights-zigbee-<board>-<version>.ota` = the **Zigbee OTA file** (header: manufacturer code
  0x131B, the board's image type, file version from `main/version.h`; one Upgrade Image element = the app).
- `dist/<board>/string-lights-zigbee-<board>.ota.bin` = the app image alone (esptool at 0x20000). It is **not** a
  Zigbee OTA file. `info.json` = version + OTA header fields (for the release workflow).

CI (`.github/workflows/firmware.yml`) runs the same `build.sh` in Espressif's ESP-IDF v5.5.1 image for both boards.

Options: `idf.py menuconfig` -> "String lights (Zigbee)" (`main/Kconfig.projbuild`): sleepy on/off, light sleep, poll
intervals, max duty, PWM Hz, on/off fade, external antenna.

Partitions (`partitions.csv`): nvs 64 KB (Zigbee network data + our settings; SDK 2.x has no `zb_storage` partition),
otadata, phy_init, ota_0 + ota_1 (1.875 MB each), `zb_fct`. The factory image overwrites nvs, so **every USB flash
forgets the network and settings**: re-pair afterwards. Zigbee OTA keeps them.

## Flash (USB)
Either tool works; both write the whole flash, so tick/choose **erase** when coming from other firmware.
- **Browser:** https://espressif.github.io/esptool-js/ with the `.factory.bin` from the latest release (erase first).
- **esptool:** `esptool.py --chip esp32c6 --port <port> erase_flash`, then
  `esptool.py --chip esp32c6 --port <port> write_flash 0x0 string-lights-zigbee-<board>.factory.bin`.
- Or <https://web.esphome.io> -> Connect -> Install and pick the factory .bin.
- If the port doesn't show up (the chip is asleep with the light off): hold **BOOT** while plugging USB in.
- **Back to ESPHome:** flash the ESPHome factory image the same way with erase, adopt it in HA, and remove the old
  Zigbee device from ZHA.

## Pairing in ZHA
- Not joined = it searches by itself (network steering on all channels; every 2 s for ~20 s, then every 30 s) and the
  yellow user LED (GPIO15) **blinks** (on the PCB the red STAT LED blinks with it). HA: Settings > Devices & services > Zigbee > **Add device** (permit join).
  LED goes off once joined.
- Shows as **mrdarrengriffin StringLights-C6** (hand-wired) or **mrdarrengriffin StringLights-PCB** (manufacturer
  `mrdarrengriffin` since v1.1.2, was `DarrenG`); rename it in HA. OTA matching uses the manufacturer *code* 0x131B, not the name.
- On a successful join the **string flashes 3 times** (250 ms on / 250 ms off), then goes back to its state (off).
- **Re-pair / factory reset:** hold BOOT (GPIO9) **5 s** -> LED flickers, it leaves the network, wipes its Zigbee
  data, restarts and starts pairing again. Removing it in ZHA does the same. **Short press** (< 1.5 s) toggles the light.

## Identify
ZHA's **Identify** button (Identify command) and Trigger Effect (0x40: blink / breathe / okay / channel change) flash
the string **exactly 3 times** (250 ms on / 250 ms off, full duty), whatever IdentifyTime says (v1.1.2); a repeat
while flashing is ignored, Trigger Effect "stop" ends it. Works while the light is off: the chip stays awake for it
(the command itself arrives on the next poll, up to ~1 s). Brightness, on/off and the running effect are untouched
(the effect clock pauses) and carry on afterwards. Handled three ways in `main.c` (raw-frame sniff, IdentifyTime
0 -> >0, Trigger Effect callback) because SDK 2.x has no identify-notify hook; joining a network uses the same flash.

## OTA (updates over Zigbee)
The light endpoint has an **OTA Upgrade client** (manufacturer code 0x131B, image type 0x0F01 `diy` / 0x0F02 `pcb`;
the node descriptor uses the same code). ZHA then shows a **Firmware** update entity for the device. The device asks
the coordinator for a newer image 1 min after joining/booting and every 12 h, and ZHA also announces images. During a
download it stays awake and polls every 100 ms (64-byte blocks, ~10 min for ~580 KB), writes the other OTA slot,
checks it, then restarts into it; pairing and settings survive. A failed/aborted download keeps the running firmware.

**Getting updates today (manual, local file).** Every [release](https://github.com/mrdarrengriffin/string-light-driver/releases)
has `string-lights-zigbee-<board>-<version>.ota`. Download the one for your board and give it to your Zigbee stack:
- **ZHA:** one-time, add zigpy's local-file provider to `configuration.yaml` and restart Home Assistant:
  ```yaml
  zha:
    zigpy_config:
      ota:
        extra_providers:
          - type: advanced
            path: /config/zigpy_ota
            warning: "I understand I can *destroy* my devices by enabling OTA updates from files. Some OTA updates can be mistakenly applied to the wrong device, breaking it. I am consciously using this at my own risk."
  ```
  (the warning string must match exactly). Copy the `.ota` into `/config/zigpy_ota/`; zigpy picks it up on its next
  check (or press "check for updates" on the Firmware entity), then **Install**. Validated: zigpy's `parse_ota_image`
  reads the file (manufacturer 4891 = 0x131B, one UPGRADE_IMAGE element).
- **Zigbee2MQTT:** put the `.ota` in Z2M's data folder and point `ota: zigbee_ota_override_index_location` at a local
  index file with one entry from the release's `zigbee-ota-index.json` (use `"url": "<file name>"` for a local file).
  Then "Check for updates" on the device's OTA page.

**Planned: automatic updates.** The release workflow already writes `zigbee-ota-index.json` (also served at
the release assets, and a copy for the current release in `ota/index.json` here): entries
in the [Koenkk/zigbee-OTA](https://github.com/Koenkk/zigbee-OTA) format (fileVersion, fileSize, manufacturerCode,
imageType, sha512, manufacturerName, url to the release asset). Next step: a PR adding those entries to Koenkk/zigbee-OTA.
That index feeds Zigbee2MQTT's default OTA source and ZHA's `z2m` provider, so updates then show up with no local
files. 0x131B is Espressif's shared code, so the entries carry `manufacturerName` (`mrdarrengriffin`) to stay on
these devices. They carry no `modelId`, so devices paired under the old model name still match.

To cut a release: bump `FW_VERSION_STR` **and** `FW_OTA_FILE_VERSION` in `main/version.h` (OTA only offers a higher
file version) and `project_version` in `../esphome/string-lights/common.yaml` (CI checks they agree), add a
`CHANGELOG.md` section, push a `v*` tag.

## What ZHA shows
| Entity | Endpoint / cluster | Notes |
|---|---|---|
| Light | ep 1: On/Off + Level Control (Dimmable Light 0x0101) | brightness, transitions (Level Control "with on/off"); plain on/off fades 2 s |
| Effect (number) | ep 2: Analog Output, 0..24 step 1 | 0 = none, list below. Persisted. Changing it restarts the effect |
| Effect speed (number) | ep 3: Analog Output, 0.25..4 step 0.25 | scales every effect. Persisted |
| Auto-off hours (number) | ep 4: Analog Output, 0..24 step 0.5, default 6 | on-device timer, restarts on every On or change; 0 = never. Persisted |
| Firmware (update) | ep 1: OTA Upgrade client | installs `.ota` files from the HA OTA folder (above) |
| Identify (button) | ep 1: Identify | 3 flashes, see Identify |
| Battery | ep 1: Power Configuration | PCB: BatteryVoltage (100 mV) + BatteryPercentageRemaining (LiPo curve, 3.3 V = 0 %), every 60 s. `diy`: unknown (0xFF) |

**PCB only:**

| Entity | Endpoint / cluster | Notes |
|---|---|---|
| Light (2nd) | ep 5: On/Off + Level Control | String B, or set 2 of a 3-wire string. Same fades / transitions |
| Effect B (number) | ep 6: Analog Output, 0..24 | effect on output B (ep 2 = output A). Effect speed and auto-off are shared |
| String A cells / String B cells (number) | ep 7 / ep 8: Analog Output, 1..3 step 1 | string type: **3** = 3xAA (100 %, default), **2** = 2xAA with no resistor (duty capped at 72 %: the 4.71 V boost would overdrive it; `hardware/v0.3/sim/SIM.md` sections 4-5), **1** = resistorless CR2032 micro string (capped at 22 %: ~65 mA stock / 294 mA chopper limit) |
| Wiring (number) | ep 9: Analog Output, 0..2 | **0** = two 2-wire strings (A1/A2, B1/B2), **1** = one 3-wire string, common + (COM = A1, set 1 = B1, set 2 = B2; independent, full range), **2** = the same, common - (time-sliced, each set max 50 %) |
| USB power (binary sensor) | ep 10: Binary Input | charger PGOOD: on = USB present |
| Driver fault (binary sensor) | ep 11: Binary Input | DRV8833 nFAULT while the driver is awake (overcurrent / overtemperature) |

All settings persist in NVS. Low battery (on battery only): below 3.4 V brightness is capped at 50 %, below 3.3 V (two
readings in a row) both outputs turn off and an On is refused (3 blinks of the STAT LED at cut-off) until the cell is
above 3.5 V or USB is plugged in. The power switch OFF (SW_SENSE low, i.e. on USB with the switch off) keeps the
lights off the same way.

Last brightness is remembered over a reboot; the light always boots **off** (like `RESTORE_DEFAULT_OFF`). The effect
stays selected while the light is off, so turning on resumes it. Morse spells a fixed `MERRY XMAS` (Zigbee has no text
entity; change `MORSE_MSG` in `main/effects.c`). An effect name -> number dropdown in HA = a template select or script.

## Effects (Effect number)
Port of `../esphome/string-lights/fx.h` + the single-string list in `string-lights-single.yaml` (same order, maths,
frame rates). Code: `main/effects.c`.

| # | Effect | # | Effect | # | Effect |
|---|---|---|---|---|---|
| 0 | None (plain brightness) | 9 | Breathe | 17 | Sparkle |
| 1 | Steady | 10 | Wave | 18 | Twinkle |
| 2 | Combination (cycles 3-8, 8 s each) | 11 | Heartbeat | 19 | Random Flash |
| 3 | In Waves | 12 | Pulse | 20 | Lightning |
| 4 | Sequential | 13 | Sunrise (0 -> full, 30 min at 1x) | 21 | Disco |
| 5 | Slo-Glo | 14 | Sunset (full -> 0 over 30 min, then off) | 22 | Strobe |
| 6 | Chasing Flash | 15 | Candle | 23 | Double Flash |
| 7 | Slow Fade | 16 | Fireplace | 24 | Morse (`MERRY XMAS`) |
| 8 | Twinkle Flash | | | | |

## Power
- **Sleepy End Device** (`CONFIG_SLD_SLEEPY`, default on): joins with rx-off-when-idle, polls its parent every
  **1 s while off** and **250 ms while on** (`ezb_nwk_set_keepalive_interval`, the 2.x "long poll"). So a command
  takes up to ~1 s while off. rx-on-when-idle itself can't change after joining (SDK rule), so the on/off difference
  is the poll rate; changing the flag needs a re-pair.
- **Light sleep** (`CONFIG_SLD_LIGHT_SLEEP`, default on): esp_pm automatic light sleep (tickless idle, 802.15.4 sleep)
  whenever every task is blocked, i.e. while the light is off. A `ESP_PM_NO_LIGHT_SLEEP` lock is held from On until the
  fade-out ends, so PWM/effects run normally. While off: DRV8833 EEP low (driver asleep), AIN1/AIN2/EEP held low with
  `gpio_hold_en`, antenna/LED pins keep their levels (`gpio_sleep_sel_dis`), BOOT button wakes it.
  **RF-switch power (v1.1.1):** GPIO3 is an input in light sleep (sleep select), so the XIAO's R21 10k pulls the Q3
  P-FET gate high: RF switch off and no 330 uA through R21 (Seeed v1.0 schematic: GPIO3 -> Q3 LP0404 gate -> FM8625H
  VDD, R21 to 3V3 fitted, R22 to GND DNP). The hardware restores GPIO3 LOW on wake, before the radio runs.
  Light sleep stops the USB serial console (logs drop out while off; that's expected).
- `diy`: max duty 88 % (`CONFIG_SLD_MAX_POWER_PCT`; the string is a 4.5 V design on 5 V USB). **On the LiPo**
  (VM = BAT+) set it to 100 and rebuild. `pcb`: 100 % (VM is the fixed 4.71 V boost); the string type caps per output.
- `pcb`: BOOST_CTL (D7) goes high 5 ms before nSLEEP (D3) on wake; nSLEEP drops before the boost on sleep, and both
  are latched low with the driver inputs in light sleep. Console on USB-Serial-JTAG (D6/D7 are UART0's pins).
- If light sleep misbehaves on hardware: `idf.py menuconfig`, turn off "Automatic light sleep" (keeps SED polling),
  rebuild and reflash.

## Battery on the `diy` build
The hand-wired build has no divider, so Power Configuration reports unknown. The XIAO ESP32-C6 has no onboard battery
divider: the PCB adds 2 x 1 MOhm on D2. On a hand-wired unit, use the PCB build's pin map if you rewire it that way.

## Pins, `diy` (hand-wired prototype, same wiring as `../esphome/`)
| XIAO | GPIO | Use |
|---|---|---|
| D0 | 0 | DRV8833 AIN1, LEDC PWM 4 kHz, 13-bit, XTAL clock |
| D1 | 1 | DRV8833 AIN2, held LOW |
| D2 | 2 | DRV8833 EEP/nSLEEP, high while lit (2 ms wake delay) |
| - | 3 | RF switch power, LOW = on |
| - | 14 | antenna select, LOW = onboard (`CONFIG_SLD_ANTENNA_EXTERNAL` = HIGH) |
| - | 15 | user LED, active LOW (pairing blink) |
| BOOT | 9 | button: short = toggle, 5 s = factory reset |

## Pins, `pcb` (v0.3, `hardware/v0.3/DESIGN.md` "Pin map")
| XIAO | GPIO | Use |
|---|---|---|
| D0 / D1 | 0 / 1 | AIN1 / AIN2 (string A, or COM of a 3-wire string), LEDC 4 kHz |
| D2 | 2 | VBAT_SENSE = cell / 2, ADC1 ch2, 12 dB, curve-fitting calibration, 16 samples every 60 s |
| D3 | 21 | nSLEEP |
| D4 / D5 | 22 / 23 | BIN1 / BIN2 (string B, or sets 2 / 1 of a 3-wire string) |
| D6 | 16 | STAT LED (red), active HIGH: pairing blink, 3 blinks at battery cut-off |
| D7 | 17 | BOOST_CTL, HIGH = 4.71 V boost on |
| D8 | 19 | nFAULT (internal pull-up) |
| D9 | 20 | SW_SENSE (internal pull-up), LOW = switch OFF |
| D10 | 18 | USB_SENSE = charger PGOOD, LOW = USB |
| - | 3 / 14 / 15, BOOT 9 | as `diy` |

## Files
`main/main.c` (Zigbee device, light engine, identify, OTA, button, power, sensing), `main/board.c/.h` (pins, DRV8833 +
boost, wiring routing, ADC; per board), `main/effects.c/.h` (effects, one state per output),
`main/version.h` (firmware + OTA version), `main/ota_file_parser.c/.h` (OTA file parser from the esp-zigbee-sdk
`ota_client` example, public domain/CC0), `main/Kconfig.projbuild`
(options), `sdkconfig.defaults` + `sdkconfig.board.<board>`, `partitions.csv`, `build.sh`, `ota/index.json` (Zigbee
OTA index for the current release). `build-<board>/`, `managed_components/`, `dist/` are generated (gitignored).
