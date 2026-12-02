---
title: Firmware
description: Zigbee (ZHA / Zigbee2MQTT) or ESPHome firmware for the XIAO ESP32-C6.
---

<div class="callout caution">

<strong>Pin map</strong> Both firmwares currently use the **hand-wired prototype** pin map: XIAO D0 → DRV8833 AIN1, D1 → AIN2,
D2 → EEP/nSLEEP, driver powered from 5V or BAT+. The v0.2 PCB uses a different map (see
[Hardware → Pinout](../hardware/#pinout)) and adds the boost enable, sensing and the second string. PCB support is on
the [roadmap](../status/).

</div>

| | Zigbee | ESPHome |
|---|---|---|
| Joins | ZHA or Zigbee2MQTT via a Zigbee coordinator | Home Assistant over Wi-Fi |
| Standby | sleepy end device + light sleep: well under 1 mA | Wi-Fi: tens of mA (days on a cell) |
| Response while off | up to ~1 s (poll interval) | instant |
| Effects | 24 (single strings) | 24 single, 26 dual |
| Updates | Zigbee OTA from Home Assistant | ESPHome OTA |
| Source | [`firmware/zigbee/`](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/firmware/zigbee) | [`firmware/esphome/`](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/firmware/esphome) |

## Zigbee
ESP-IDF **5.5.1** + **esp-zigbee-sdk 2.1.0**. It appears as a standard Zigbee dimmable light, no quirk needed.

### Build and flash
```bash
cd firmware/zigbee
. ~/esp/esp-idf/export.sh    # ESP-IDF 5.5.x, target esp32c6
./build.sh                   # -> dist/fairy-lights-zigbee.factory.bin, dist/fairy-lights-zigbee-<ver>.ota
esptool.py --chip esp32c6 --port /dev/ttyACM0 erase_flash
esptool.py --chip esp32c6 --port /dev/ttyACM0 write_flash 0x0 dist/fairy-lights-zigbee.factory.bin
```
Or use [ESP Web Tools](https://web.esphome.io) in Chrome/Edge: Connect → Install → pick
`fairy-lights-zigbee.factory.bin`. If the port doesn't appear (the chip sleeps while the light is off), hold **BOOT**
while plugging in USB. Every USB flash wipes the Zigbee network data, so re-pair afterwards.

Options (`idf.py menuconfig` → "Fairy lights (Zigbee)"): sleepy on/off, light sleep, poll intervals, max duty, PWM
frequency, fade time, external antenna.

### Pair
- **ZHA:** Settings → Devices & services → Zigbee → **Add device**. The device searches on its own (the XIAO's yellow
  LED blinks) and the LED goes off once joined. It shows as **DarrenG FairyLights-C6**; rename it.
- **Zigbee2MQTT:** permit join; the light works as a generic Zigbee dimmable light. The extra endpoints (effect,
  speed, auto-off) are standard Analog Output clusters and may need an external converter (untested).
- **Re-pair / factory reset:** hold BOOT for **5 s**. A short press toggles the light.

### Entities
| Entity | Cluster | Notes |
|---|---|---|
| Light | ep 1 On/Off + Level Control | brightness, transitions; plain on/off fades over 2 s; boots **off**, remembers brightness |
| Effect | ep 2 Analog Output 0-24 | 0 = none, list below; persisted |
| Effect speed | ep 3 Analog Output 0.25-4 | scales every effect |
| Auto-off hours | ep 4 Analog Output 0-24, default 6 | on-device timer, restarts on every On; 0 = never |
| Identify | ep 1 Identify | flashes the string at 2 Hz |
| Firmware | ep 1 OTA Upgrade client | updates over Zigbee |
| Battery | ep 1 Power Configuration | placeholder (unknown) until battery sensing lands |

### Effects
| # | Effect | # | Effect | # | Effect |
|---|---|---|---|---|---|
| 0 | None (plain brightness) | 9 | Breathe | 17 | Sparkle |
| 1 | Steady | 10 | Wave | 18 | Twinkle |
| 2 | Combination (cycles 3-8) | 11 | Heartbeat | 19 | Random Flash |
| 3 | In Waves | 12 | Pulse | 20 | Lightning |
| 4 | Sequential | 13 | Sunrise (30 min) | 21 | Disco |
| 5 | Slo-Glo | 14 | Sunset (30 min, then off) | 22 | Strobe |
| 6 | Chasing Flash | 15 | Candle | 23 | Double Flash |
| 7 | Slow Fade | 16 | Fireplace | 24 | Morse (`MERRY XMAS`) |
| 8 | Twinkle Flash | | | | |

Previews above are approximations drawn in your browser. 1-8 are the classic 8-mode controller patterns. For a named dropdown in Home Assistant, map names to numbers with a
template select or a script.

### Identify
ZHA's **Identify** button (and Trigger Effect) flashes the string full on/off at 2 Hz for the identify time (5 s by
default), even while the light is off. Brightness and the running effect come back exactly as they were.

### OTA
The device has a Zigbee **OTA Upgrade client** (manufacturer code 0x131B, image type 0x0F01); ZHA shows a Firmware
update entity. To update:
1. Bump `FW_VERSION_STR` and `FW_OTA_FILE_VERSION` in `main/version.h`, run `./build.sh`.
2. One-time HA setup: add zigpy's local OTA provider to `configuration.yaml` and restart Home Assistant:
   ```yaml
   zha:
     zigpy_config:
       ota:
         extra_providers:
           - type: advanced
             path: /config/zigpy_ota
             warning: "I understand I can *destroy* my devices by enabling OTA updates from files. Some OTA updates can be mistakenly applied to the wrong device, breaking it. I am consciously using this at my own risk."
   ```
   (the warning string must match exactly).
3. Copy `dist/fairy-lights-zigbee-<version>.ota` into `/config/zigpy_ota/`, then **Install** on the Firmware entity.
   The download takes about 10 minutes; pairing and settings survive, and a failed download keeps the old firmware.

## ESPHome
An ESPHome package: a shared `fairy-lights.yaml`, one light file per string type, effect helpers in
`fairy-lights/fx.h`, and a tiny file per unit.

```bash
cd firmware/esphome
cp secrets.example.yaml secrets.yaml                  # Wi-Fi, API key, OTA password
cp fairy-lights-example.yaml fairy-lights-1.yaml      # set name, friendly_name, string_type
esphome run fairy-lights-1.yaml                       # first time over USB, then OTA
```
- **Wi-Fi:** credentials come from `secrets.yaml`; if it can't connect it opens a fallback hotspot
  "&lt;name&gt; Setup", and Improv (serial and BLE) works for first-time setup.
- **Entities:** the light (on/off, brightness, 2 s fade, effects; `dual` adds an A/B balance slider), Auto-off
  (hours), Effect speed, Morse message (text), Wi-Fi signal, Restart.
- **Effects:** `single` 24 (as the Zigbee list above), `dual` 26 (adds A only, B only, Crossfade, Police...). Adding
  your own is a few lines of C++ in a `lambda` effect: see the
  [ESPHome README](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/firmware/esphome#making-your-own-effects).
- **Substitutions:** `string_type` (`single` / `dual`), `max_power` (0.88 on USB, 1.0 on a LiPo), `pwm_frequency`
  (4 kHz), `antenna` (`ALWAYS_ON` for an external U.FL antenna).
