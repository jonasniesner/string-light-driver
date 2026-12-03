# Fairy lights: Zigbee firmware

Zigbee firmware for the fairy-light driver (Seeed XIAO ESP32-C6 + DRV8833, one-direction 2-wire string). No Wi-Fi:
it joins Home Assistant through **ZHA** (or Zigbee2MQTT) as a standard dimmable light, no quirk needed. It is the
low-power alternative to the ESPHome firmware in `../esphome/`.

**Status:** v1.1.2 (version in `main/version.h`). v1.0.0 paired in ZHA; v1.1.x adds Identify, the Zigbee OTA client
and releases GPIO3 in light sleep (-330 uA, see Power); v1.1.2: 3-flash Identify + join flash, manufacturer name
`mrdarrengriffin`. v1.1.x builds but is untested on hardware.

> **Pin map:** this firmware uses the **hand-wired prototype** pin map (see Pins below). The v0.2 PCB in `hardware/`
> uses a different map (`hardware/DESIGN.md`, "Pin map"): firmware support for the PCB is on the roadmap.

## Toolchain
ESP-IDF **v5.5.1** (`~/esp/esp-idf`, `install.sh esp32c6`, plus `tools/idf_tools.py install cmake ninja`) and
**esp-zigbee-sdk 2.1.0** (`espressif/esp-zigbee-lib ~2.1.0` from the component registry, see `main/idf_component.yml`;
the new `ezb_*` 2.x API). Arduino was skipped: light sleep needs sdkconfig options the Arduino core doesn't ship.

## Build
```bash
./build.sh            # idf.py build + images -> dist/
```
- `dist/fairy-lights-zigbee.factory.bin` = bootloader + partition table + app, flashed at 0x0.
- `dist/fairy-lights-zigbee-<version>.ota` = the **Zigbee OTA file** (header: manufacturer code 0x131B, image type
  0x0F01, file version from `main/version.h`; one Upgrade Image element = the app).
- `dist/fairy-lights-zigbee.ota.bin` = the app image alone (esptool at 0x20000). It is **not** a Zigbee OTA file.

Options: `idf.py menuconfig` -> "Fairy lights (Zigbee)" (`main/Kconfig.projbuild`): sleepy on/off, light sleep, poll
intervals, max duty, PWM Hz, on/off fade, external antenna.

Partitions (`partitions.csv`): nvs 64 KB (Zigbee network data + our settings; SDK 2.x has no `zb_storage` partition),
otadata, phy_init, ota_0 + ota_1 (1.875 MB each), `zb_fct`. The factory image overwrites nvs, so **every USB flash
forgets the network and settings**: re-pair afterwards. Zigbee OTA keeps them.

## Flash (USB)
Either tool works; both write the whole flash, so tick/choose **erase** when coming from other firmware.
- **esptool:** `esptool.py --chip esp32c6 --port <port> erase_flash`, then
  `esptool.py --chip esp32c6 --port <port> write_flash 0x0 dist/fairy-lights-zigbee.factory.bin`.
- **ESP Web Tools** (Chrome/Edge): host `fairy-lights-zigbee.factory.bin` with an ESP Web Tools manifest
  (`chipFamily: "ESP32-C6"`, one part at offset 0), or use <https://web.esphome.io> -> Connect -> Install and pick the
  factory .bin.
- If the port doesn't show up (the chip is asleep with the light off): hold **BOOT** while plugging USB in.
- **Back to ESPHome:** flash the ESPHome factory image the same way with erase, adopt it in HA, and remove the old
  Zigbee device from ZHA.

## Pairing in ZHA
- Not joined = it searches by itself (network steering on all channels; every 2 s for ~20 s, then every 30 s) and the
  yellow user LED (GPIO15) **blinks**. HA: Settings > Devices & services > Zigbee > **Add device** (permit join).
  LED goes off once joined.
- Shows as **mrdarrengriffin FairyLights-C6** (manufacturer `mrdarrengriffin` since v1.1.2, was `DarrenG`; model
  `FairyLights-C6`); rename it in HA. OTA matching uses the manufacturer *code* 0x131B, not the name.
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

## OTA (updates over Zigbee from ZHA)
The light endpoint has an **OTA Upgrade client** (manufacturer code 0x131B, image type 0x0F01; node descriptor uses the
same code). ZHA then shows a **Firmware** update entity for the device. The device asks the coordinator for a newer image
1 min after joining/booting and every 12 h, and ZHA also announces images. During a download it stays awake and polls
every 100 ms (64-byte blocks, ~10 min for ~580 KB), writes the other OTA slot, checks it, then restarts into it;
pairing and settings survive. A failed/aborted download keeps the running firmware.

To release an update: bump `FW_VERSION_STR` **and** `FW_OTA_FILE_VERSION` in `main/version.h` (ZHA only offers a
higher file version), `./build.sh`, put the `.ota` in HA's OTA folder, then Install on the Firmware entity.

**HA side (one-time; needs a `configuration.yaml` change and a Home Assistant restart):**
```yaml
zha:
  zigpy_config:
    ota:
      extra_providers:
        - type: advanced
          path: /config/zigpy_ota
          warning: "I understand I can *destroy* my devices by enabling OTA updates from files. Some OTA updates can be mistakenly applied to the wrong device, breaking it. I am consciously using this at my own risk."
```
(zigpy's `advanced` local-file provider; the warning string must match exactly.) Then create `/config/zigpy_ota/` and
copy `fairy-lights-zigbee-<version>.ota` into it (any file name ending `.ota`); zigpy rescans the folder when it checks
for updates (update entity "check"/refresh, or its periodic check). Validated: zigpy's `parse_ota_image` reads the file
(manufacturer 4891 = 0x131B, image type 0x0F01, one UPGRADE_IMAGE element).

## What ZHA shows
| Entity | Endpoint / cluster | Notes |
|---|---|---|
| Light | ep 1: On/Off + Level Control (Dimmable Light 0x0101) | brightness, transitions (Level Control "with on/off"); plain on/off fades 2 s |
| Effect (number) | ep 2: Analog Output, 0..24 step 1 | 0 = none, list below. Persisted. Changing it restarts the effect |
| Effect speed (number) | ep 3: Analog Output, 0.25..4 step 0.25 | scales every effect. Persisted |
| Auto-off hours (number) | ep 4: Analog Output, 0..24 step 0.5, default 6 | on-device timer, restarts on every On or change; 0 = never. Persisted |
| Firmware (update) | ep 1: OTA Upgrade client | installs `.ota` files from the HA OTA folder (above) |
| Identify (button) | ep 1: Identify | 3 flashes, see Identify |
| Battery | ep 1: Power Configuration | placeholder: percentage 0xFF = unknown, voltage 0 (no divider yet, see TODO) |

Last brightness is remembered over a reboot; the light always boots **off** (like `RESTORE_DEFAULT_OFF`). The effect
stays selected while the light is off, so turning on resumes it. Morse spells a fixed `MERRY XMAS` (Zigbee has no text
entity; change `MORSE_MSG` in `main/effects.c`). An effect name -> number dropdown in HA = a template select or script.

## Effects (Effect number)
Port of `../esphome/fairy-lights/fx.h` + the single-string list in `fairy-lights-single.yaml` (same order, maths,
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
- **Sleepy End Device** (`CONFIG_FAIRY_SLEEPY`, default on): joins with rx-off-when-idle, polls its parent every
  **1 s while off** and **250 ms while on** (`ezb_nwk_set_keepalive_interval`, the 2.x "long poll"). So a command
  takes up to ~1 s while off. rx-on-when-idle itself can't change after joining (SDK rule), so the on/off difference
  is the poll rate; changing the flag needs a re-pair.
- **Light sleep** (`CONFIG_FAIRY_LIGHT_SLEEP`, default on): esp_pm automatic light sleep (tickless idle, 802.15.4 sleep)
  whenever every task is blocked, i.e. while the light is off. A `ESP_PM_NO_LIGHT_SLEEP` lock is held from On until the
  fade-out ends, so PWM/effects run normally. While off: DRV8833 EEP low (driver asleep), AIN1/AIN2/EEP held low with
  `gpio_hold_en`, antenna/LED pins keep their levels (`gpio_sleep_sel_dis`), BOOT button wakes it.
  **RF-switch power (v1.1.1):** GPIO3 is an input in light sleep (sleep select), so the XIAO's R21 10k pulls the Q3
  P-FET gate high: RF switch off and no 330 uA through R21 (Seeed v1.0 schematic: GPIO3 -> Q3 LP0404 gate -> FM8625H
  VDD, R21 to 3V3 fitted, R22 to GND DNP). The hardware restores GPIO3 LOW on wake, before the radio runs.
  Light sleep stops the USB serial console (logs drop out while off; that's expected).
- Max duty 88 % (`CONFIG_FAIRY_MAX_POWER_PCT`; the string is a 4.5 V design on 5 V USB). **On the LiPo** (VM = BAT+)
  set it to 100 and rebuild.
- If light sleep misbehaves on hardware: `idf.py menuconfig`, turn off "Automatic light sleep" (keeps SED polling),
  rebuild and reflash.

## Battery TODO
No divider fitted yet, so Power Configuration reports unknown. The XIAO ESP32-C6 has no onboard battery divider: add
2 x 200k (BAT+ -> ADC -> GND). D0-D2 (GPIO0-2) are the driver, so use the back pad **MTCK = GPIO6** (ADC1 ch6), or move
EEP to D3 (GPIO21) and use A2/GPIO2. Then in `main.c` (`create_device`, marked `TODO(battery)`): read it with
`adc_oneshot` (12 dB atten, x2) every few minutes while awake, set BatteryVoltage (0x0020, 100 mV units) and
BatteryPercentageRemaining (0x0021, 2 x %, 3.3-4.15 V -> 0-100 %).

## Pins (hand-wired prototype, same wiring as `../esphome/`)
| XIAO | GPIO | Use |
|---|---|---|
| D0 | 0 | DRV8833 AIN1, LEDC PWM 4 kHz, 13-bit, XTAL clock |
| D1 | 1 | DRV8833 AIN2, held LOW |
| D2 | 2 | DRV8833 EEP/nSLEEP, high while lit (2 ms wake delay) |
| - | 3 | RF switch power, LOW = on |
| - | 14 | antenna select, LOW = onboard (`CONFIG_FAIRY_ANTENNA_EXTERNAL` = HIGH) |
| - | 15 | user LED, active LOW (pairing blink) |
| BOOT | 9 | button: short = toggle, 5 s = factory reset |

## Files
`main/main.c` (Zigbee device, light engine, identify, OTA, button, power), `main/effects.c/.h` (effects),
`main/version.h` (firmware + OTA version), `main/ota_file_parser.c/.h` (OTA file parser from the esp-zigbee-sdk
`ota_client` example, public domain/CC0), `main/Kconfig.projbuild`
(options), `sdkconfig.defaults`, `partitions.csv`, `build.sh`. `build/`, `managed_components/`, `dist/`, `sdkconfig`
are generated (gitignored).
