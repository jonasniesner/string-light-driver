# String lights: ESPHome firmware

Wi-Fi firmware for the string-light controller: Seeed XIAO ESP32-C6 + DRV8833 driving ordinary light strings, as
lights in Home Assistant with 24 effects. For the hand-wired build and the v0.3 PCB; the current board (v0.4, XIAO
nRF54LM20A) has no Wi-Fi and uses the Zigbee firmware in `../zigbee-nrf/`. Simple to set up; for battery life prefer the Zigbee firmware in
`../zigbee/` (Wi-Fi keeps the C6 at tens of mA even with the lights off). Version **1.2.1** (`project.version`).

## Boards and ready-made images
| File | Board | Lights |
|---|---|---|
| `string-lights-diy.yaml` | Hand-wired XIAO ESP32-C6 + DRV8833 module (Wiring below) | one string (`single` or `dual`) |
| `string-lights-pcb.yaml` | The v0.3 PCB (`hardware/v0.3/DESIGN.md` "Pin map") | String A + String B, or one 3-wire string |

These two are **ready-made projects** (ESPHome `project` `mrdarrengriffin.string-light-driver`): CI builds them on
every push and each [release](https://github.com/mrdarrengriffin/string-light-driver/releases) carries their
`.factory.bin` / `.ota.bin`. No secrets inside:
- **Install** the `.factory.bin` from the releases page with esptool or https://web.esphome.io (Chrome/Edge, USB). It offers **Wi-Fi setup** right after
  installing (Improv serial) and then "Add to Home Assistant".
- Or set Wi-Fi over **Bluetooth** (Improv BLE, e.g. the HA companion app finds it), or join the
  **"String Lights Setup"** hotspot and use the captive portal.
- Home Assistant discovers it (ESPHome integration). The device name gets a MAC suffix (`string-lights-pcb-1a2b3c`) so
  several units can share a network. Before 1.2.1 the name was `fairy-lights-<board>-<mac>`: a device flashed with
  an older image keeps that name (and its Home Assistant entities) until it is reflashed with a 1.2.1+ image.
- **Take control** in the ESPHome dashboard imports it (`dashboard_import` points at this file on GitHub) as your own
  YAML: then add an API `encryption` key (the dashboard generates one per device) and an OTA password if you like.
  The images have neither, because a published image can't hold a per-device secret.

## String types, hand-wired board (`string_type` substitution, per unit)
| Type | String | Light in HA | Config |
|---|---|---|---|
| `single` (default) | One-direction: current one way lights it, reversed = dark | Dimmable (monochromatic) on OUT1 only (IN1 PWM, IN2 held low) | `string-lights-single.yaml` |
| `dual` | Anti-parallel: one way lights group **A**, reversed lights group **B** | ESPHome `hbridge` (cold/warm white = A/B, time-multiplexed) | `string-lights-dual.yaml` |

**How to tell:** run the string off its battery box, then reverse the two wires (or the battery). Dark when reversed
= **single**. Lights (other LEDs, or the same ones) both ways = **dual**. A single string on `dual` runs at half
brightness and every B phase is dark. Set `string_type: dual` in a unit's file only for a two-way string.

## Files
| File | What |
|---|---|
| `string-lights-diy.yaml` / `string-lights-pcb.yaml` | Ready-made device configs (above); CI builds these. |
| `string-lights/common.yaml` | Shared by both boards: project, API, OTA, Wi-Fi + Improv + captive portal, RF switch, auto-off, Effect speed, Morse message, Wi-Fi signal, Restart. |
| `string-lights/board-diy.yaml` | Hand-wired board: DRV8833 EEP power supply, D0/D1 outputs, status LED (GPIO15), the string package. |
| `string-lights/board-pcb.yaml` + `pcb.h` | PCB: 2 lights, wiring + string-type selects, boost / nSLEEP sequencing, battery, USB, switch, fault, STAT LED. |
| `string-lights/effects.yaml` | The 24 single-string effects, included once per light (`vars: {light: <id>}`). |
| `string-lights-single.yaml` / `-dual.yaml` | The hand-wired light (`id: string_light`) for each string type. Not device files. |
| `string-lights.yaml` + `string-lights-example.yaml` | Your own hand-wired units with your `secrets.yaml` (Your own units below). |
| `secrets.example.yaml` | Copy to `secrets.yaml` (gitignored): Wi-Fi, API key, OTA password. |
| `string-lights/fx.h` | Effect helpers (`fx::level` (single), `fx::ab` (dual), `fx::time`, shapes, the classic modes, Morse). |

Why per-unit files and not `esphome -s name ...`: OTA, logs and HA all key on the file name, and a forgotten `-s`
would flash unit 2 with unit 1's name.

## Wiring
| XIAO ESP32-C6 | DRV8833 | Notes |
|---|---|---|
| D0 (GPIO0) | AIN1 | LEDC PWM, 4 kHz |
| D1 (GPIO1) | AIN2 | LEDC PWM, 4 kHz (single: held at 0) |
| D2 (GPIO2) | EEP / nSLEEP | high only while the light is lit (+2 s), driver sleeps otherwise |
| 5V (now) / BAT+ (later) | VM | string is a 4.5 V design: `max_power: "0.88"` on USB; set `"1.0"` on the LiPo |
| GND | GND | |
| | AOUT1 / AOUT2 | the string's two wires (single: if it stays dark, swap them; dual: swap = A and B swap) |

Onboard, set at boot: GPIO3 LOW = RF switch on, GPIO14 LOW = ceramic antenna (HIGH = external U.FL), per the
Seeed wiki. Note from the wiki: on battery the XIAO's 5V pin is dead, so VM must move to BAT+.

## PCB (v0.3)
- **String A / String B** lights, each with the 24 effects (its own effect, own clock). With a 3-wire string they are
  the string's two LED sets (set 1 on B1 = String A, set 2 on B2 = String B).
- **Wiring** (select): *Two 2-wire strings* (A on A1/A2, B on B1/B2; + on A1 / B1), *One 3-wire string, common +*
  (COM on A1; each set independent over its full range: bridge A holds COM high, BIN2 / BIN1 PWM sets 1 / 2), or
  *One 3-wire string, common -* (COM low; the two sets are time-sliced in each PWM period, so each tops out at 50 %).
  Tell them apart with a 3 V cell: if a set lights with + on the common wire, it's common +.
- **String A type / String B type** (select): *3xAA* (default: 100 % on the 4.71 V boost = stock new-battery
  brightness), *2xAA* (a resistorless 2-cell string: duty capped at 72 %, which puts it near its stock ~100 mA;
  `hardware/v0.3/sim/SIM.md` sections 4-5) or *CR2032* (a resistorless coin-cell micro string: capped at 22 %, ~65 mA
  stock against the 294 mA chopper limit).
- **Battery voltage** (divider on D2, every 60 s) and **Battery** % (LiPo curve, 3.3 V = 0 %), **Low battery**,
  **USB power** (charger PGOOD), **Power switch**, **Driver fault** (DRV8833 nFAULT).
- On battery, below 3.4 V brightness is capped at 50 %; below 3.3 V (two readings) both lights turn off and stay off
  (an On is undone) until the cell is above 3.5 V or USB is plugged in. Switch OFF (on USB) keeps them off too.
- The boost (D7) goes on 5 ms before the DRV8833 wakes (D3); both go off 2 s after the last lit frame. The red STAT
  LED (D6) is ESPHome's `status_led` (blinks without Wi-Fi / on errors).

## Home Assistant entities (hand-wired)
- **Light** "String Lights N": on/off, brightness, 2 s fade on/off, effects. `single`: no colour-temperature slider.
  `dual`: the colour-temperature slider balances A vs B (the `hbridge` light is cold/warm white: cold = A, warm = B).
- **Auto-off (hours)** (number, 0 = never, default 6, restored): runs on the device, so it works with HA offline.
  Restarts when the light turns on or the value changes.
- **Effect speed** (0.25x..4x, restored) scales every effect. **Morse message** (text, default `MERRY XMAS`).
- Wi-Fi signal, Restart.

`dual` only: both groups lit at once = the H-bridge flips direction every 6 ms (`mux_interval`), so each group gets half the time.
`fx::ab()` keeps brightness consistent when one group hits 0; `A only` / `B only` use `fx::solo()` = full power.

## Effects
**single (24):** the classic 8-mode controller as brightness patterns (`fx::classic1`): Steady, Combination (cycles
them, 8 s each), In Waves, Sequential (bright/dim steps), Slo-Glo, Chasing Flash, Slow Fade, Twinkle Flash; Breathe,
Wave (ebb and flow), Heartbeat, Pulse, Sunrise (0 -> full over 30 min at 1x), Sunset (full -> 0, then turns off);
Candle, Fireplace, Sparkle (bright sparkles on a glow), Twinkle (random dips from full), Random Flash, Lightning, Disco
(random hits per 0.25 s beat, with bursts of chase/flash); Strobe, Double Flash, Morse. Effects write OUT1 directly
(`fx::level`), so "None" or any light call puts the plain level back.

**dual (26):** Steady, A only, B only; the classic modes as A/B patterns (`fx::classic`); Breathe, Crossfade, Wave,
Heartbeat, Pulse, Sunrise, Sunset; Candle, Fireplace, Sparkle, Random Flash, Lightning, Disco; Strobe, Police, Morse.
Picking "None" puts both groups back to full.

## Making your own effects
Add a block to `string-lights/effects.yaml` (single strings and both PCB outputs) or `string-lights-dual.yaml` (a
commented template sits at the top of each list). Single (`${light}` is the light the list is included for):
```yaml
      - lambda:
          name: My Effect
          update_interval: 30ms
          lambda: |-
            const float t = fx::time(id(${light}), initial_run, id(fx_speed).state);   // seconds, x Effect speed
            const float v = fx::mix(0.2f, 1, fx::sine(t, 4));            // level 0..1: breathes, never below 20 %
            fx::level(id(${light}), v);
```
Dual:
```yaml
      - lambda:
          name: My Effect
          update_interval: 30ms
          lambda: |-
            const float t = fx::time(initial_run, id(fx_speed).state);   // seconds since start, x Effect speed
            const float a = fx::sine(t, 4);                              // group A level 0..1
            const float b = 1 - a;                                       // group B level 0..1
            fx::ab(id(string_light), a, b);
```
- Building blocks are one level **v** (single) or two levels **A** and **B** (dual), 0..1. Brightness slider and gamma are applied after.
- Shapes (0..1): `fx::sine(t, period, phase)`, `fx::tri`, `fx::square(t, period, duty)`, `fx::phase(t, period)`
  (0..1 saw), `fx::pulse(p, start, len)` (window on a phase), `fx::smooth(x)`, `fx::rnd()` / `fx::rnd(lo, hi)`,
  `fx::approach(cur, target, k)` (smoothing toward a target each frame), `fx::mix(x, y, k)`,
  `fx::classic1(mode, t)` / `fx::classic(mode, t, a, b)` (reuse a classic mode).
- Random/stateful effects: keep `static` variables and reset them when `initial_run` is true (see Candle).
- `update_interval`: 20-30 ms for smooth motion, 10 ms for strobes, seconds for static looks.
- Reusable shapes go in `string-lights/fx.h`. Then `esphome compile string-lights-1.yaml` and OTA.

## Your own units (hand-wired, with your keys)
1. `cp secrets.example.yaml secrets.yaml` and fill it in; `cp string-lights-example.yaml string-lights-1.yaml` and set
   the name and string type.
2. Build: `esphome compile string-lights-1.yaml` (a few minutes the first time).
3. **First flash (USB):** `esphome run string-lights-1.yaml --device /dev/ttyACM0` (or the COM port), or download the
   factory image (`esphome compile` prints its path) and flash it with <https://web.esphome.io> in Chrome/Edge.
   If the port doesn't show: hold BOOT, tap RESET, release BOOT.
4. Home Assistant discovers it (ESPHome integration); enter the `api_key` from your secrets.
5. **After that, OTA:** `esphome upload string-lights-1.yaml --device <ip or name.local>`. More units: same with their
   own file.

## Battery on the hand-wired build
- XIAO ESP32-C6 charges a 1-cell LiPo on the BAT pads (red LED flashes while charging, off when full).
- **No onboard battery divider** (Seeed wiki). The PCB has one (2 x 1 MOhm on D2) and `board-pcb.yaml` reads it; on
  a hand-wired unit, wire it the PCB's way (EEP on D3, divider on D2) and borrow that `adc` sensor.
- Move VM to BAT+ and set `max_power: "1.0"` in that unit's file.
- Rough runtime on Wi-Fi ESPHome: the C6 idles at tens of mA on Wi-Fi, so a 2000 mAh cell lasts only a few days even
  with the lights off; while on, the string itself dominates. Hence the low-power plan below.

## Low-power end goal: Zigbee (assessment, ESPHome 2026.9)
**Built:** ESP-IDF + esp-zigbee-sdk firmware in `../zigbee/` (ZHA dimmable light + Effect / Effect speed /
Auto-off numbers, sleepy end device + light sleep while off). The notes below are the original assessment.
- **ESPHome Zigbee on the C6: exists but not usable for this.** `zigbee:` builds on ESP32-C6 (Espressif Zigbee SDK,
  end device or router, can share the radio with Wi-Fi), but on ESP32 it only exposes **sensors and binary sensors**:
  switch/number endpoints are nRF52-only, there is **no light** endpoint, and the `sleepy` option is nRF52-only.
  So no ESPHome Zigbee light and no sleepy end device on the C6 yet.
- **Realistic route: Arduino-ESP32 Zigbee library (on the ESP Zigbee SDK), or the ESP Zigbee SDK on plain ESP-IDF.**
  The Arduino `Zigbee` library has dimmable / colour-temperature light endpoints (two dimmable endpoints = A and B,
  or one colour-temperature light like today's balance slider), an effect select can be a custom cluster or a
  ZHA quirk / Z2M converter, and the same effect maths (`fx.h` is plain C++) runs on the device. Configure it as an
  end device with rx-off-when-idle (sleepy) plus ESP-IDF power management (light sleep) **while the lights are off**;
  while they're on the CPU must stay awake for PWM/effects, but the string draws far more than the chip anyway.
  Trade-off: a sleepy device only hears commands when it polls its parent, so "turn on" lags by the poll period
  (pick ~1-2 s; poll faster while on). Pair to ZHA/Z2M via an existing Zigbee coordinator.
- **Fallback (stay on ESPHome Wi-Fi):** when the light is off, `deep_sleep` and wake every N minutes to read an HA
  helper (`homeassistant` binary sensor reading an `input_boolean`) and go back to sleep if still off.
  Standby drops to ~tens of uA between wakes, but turning on takes up to N minutes. A button wake needs a pin the C6
  can wake from deep sleep (LP GPIO0-7; D0-D2 are taken, so a free one of GPIO4-7 on the back pads).
