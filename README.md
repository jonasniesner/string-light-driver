# String Light Driver

[![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-555?style=flat-square)](hardware/LICENSE)
[![Firmware: MIT](https://img.shields.io/badge/firmware-MIT-555?style=flat-square)](firmware/LICENSE)

A small battery board that makes ordinary battery string lights (fairy lights) smart, for Home Assistant.

This is a small board built around the Seeed **XIAO nRF54LM20A**. It runs as a sleepy **Zigbee** end device, charges a
single-cell LiPo over USB-C with the XIAO's own nPM1300 PMIC (with a real fuel gauge), and drives two 2-wire strings
(or one 3-wire string) with a DRV8833 at the brightness of a fresh 3xAA pack.

> **Reviewing the hardware? Start here: [hardware/review/README.md](hardware/review/README.md).** It lists what I'd
> like checked, every file, and how to send feedback (there's a "Design review" issue template).
>
> I'm not an electrical engineer, and much of the design (schematic, layout, sims, firmware) was done with AI
> assistance. None of it has had a qualified human review yet, which is why I'm asking for one. The
> [AI design review](hardware/AI-DESIGN-REVIEW-v0.4.md) in the repo is an AI model's review, unverified by a human.

<img src="hardware/renders/board-top.png" alt="Top of the v0.4 board: black solder mask, white labels, the XIAO nRF54LM20A soldered flat at the left, string terminals at the right" width="720">

*v0.4, KiCad render. Not made yet.*

## Motivation
I want to make battery-powered string lights (fairy lights) smart, so we can finally get rid of the headache of going
round the house turning them all off, especially at Christmas.

Every December the house fills up with them: on shelves, round mirrors, in jars, on the tree. They're cheap and they go
anywhere because they run on batteries, but they're completely dumb. You forget to switch one off and the batteries are
flat by the next evening. The battery box is tucked away behind something, so changing the mode means fishing it out
and pressing a tiny button until you land on the one you want. Some have a timer, but it runs from whenever you happened
to switch them on. Smart lights do exist, but they're mains or USB powered, or app-only gadgets that don't talk to the
rest of the house.

What I want is for the lights people already own to behave like any other light in Home Assistant:

- on and off with the rest of the room, on a schedule, or when everyone goes to bed;
- a proper auto-off, so a forgotten string never drains its batteries again;
- the original effects (and more), brightness, and the battery level on a dashboard;
- rechargeable over USB-C, at the same brightness as a fresh set of AAs;
- local and private: Zigbee straight into Home Assistant, no cloud and no app.

It's also a small step towards reusing what we already have rather than throwing out working lights to buy "smart" ones.

I work for the [Open Home Foundation](https://www.openhomefoundation.org/), so I work in open source for a living. I
already have a working prototype: a XIAO and a motor-driver breakout, hand-wired into a string light and running in
Home Assistant. The first version ran ESPHome over Wi-Fi and the battery lasted days, which is what pushed it to a
sleepy Zigbee device and, on a friend's advice, to Nordic's nRF54 with its own power-management chip. Now I want to take
that prototype and make my first PCB: a proper, open-source board that people can build themselves or buy to make
their own string lights smart.

I'm not an electrical engineer. I'm learning as I go, and I use AI to help me with the design, the simulations and the
firmware. That's exactly why I'm asking people who know this field to review and validate the work, so that what ships
actually works and is safe. If that's you, [start here](hardware/review/README.md); every bit of feedback helps.

## Status
- **v0.4 (nRF54LM20A):** designed, ERC/DRC clean, **not built**. Spec for review: [hardware/SPEC.md](hardware/SPEC.md)
  ([PDF](hardware/SPEC.pdf)).
- **v0.3 (XIAO ESP32-C6 carrier):** prototypes ordered from JLCPCB, not yet tested. Files in [`hardware/v0.3/`](hardware/v0.3/).
- **Hand-wired prototypes** (XIAO ESP32-C6 + DRV8833 breakout) work on both ESPHome and Zigbee.

## What's on it (v0.4)
- **60 x 24 mm strip, 4 layers, 3x M2 holes**: sits on the 60 x 38 mm 1S LiPo it runs from. (A 58 x 36 mm square
  layout of the same circuit is on branch `v0.4-square`.)
- **XIAO nRF54LM20A** reflowed flat, USB-C at the left edge, external antenna on its IPEX connector; its **nPM1300**
  charges the LiPo, makes 3.3 V and reports state of charge.
- **TI TPS61089** boost to 4.7 V (3xAA strings) or 6.3 V (4xAA strings), set by a recessed LIGHT VOLTAGE switch, behind
  a soft-start load switch so it draws nothing when the lights are off.
- **TI DRV8833** for the strings: polarity flipping for two-way "8-function" strings, one hardware current limit shared
  by both outputs (~590 mA), steering-diode ESD on the terminals.
- **Battery protection**: reverse-polarity FET driven from the cell (holds with USB plugged in), a cut-off that rejects
  2S (7.4 V) packs, 2 A PTC. 1S 3.7 V LiPo only.
- POWER button (nPM1300 ship mode: near-zero drain when off, still charges on USB), PAIR button, status LED.

| Top | Bottom |
|---|---|
| <img src="hardware/renders/board-top.png" width="360" alt="Top"> | <img src="hardware/renders/board-bottom.png" width="360" alt="Bottom"> |

<details>
<summary><b>Compatible lights</b></summary>

Most battery string lights are a thin 2- or 3-wire copper string on 2xAA, 3xAA or 3xAAA. Both outputs must drive the
same string type (one boost feeds both). You cut off the original
battery box and wire the string into the A1/A2 (and B1/B2) terminals. Set the string type in Home Assistant.

| Type | Original power | Wiring | Supported | Notes |
|---|---|---|---|---|
| Copper/silver micro LEDs (20-100 LEDs) | 2xAA, 3xAA, 3xAAA | 2-wire, one direction | Yes | The most common type. |
| "8-function" strings | 3xAA or USB | 2-wire, two directions (anti-parallel) | Yes | The board flips polarity, so both halves and all effects work. |
| Two-channel strings | 3xAA or USB | 3-wire (common + 2 sets) | Yes | COM = A1, sets = B1 + B2. |
| Two strings at once | any of the above | 2x 2-wire | Yes | A1+A2 and B1+B2, each dimmable on its own. |
| 2xAA strings (3 V) | 2xAA | 2- or 3-wire | Yes | Use the "2xAA" string type (caps the drive). |
| Coin-cell micro strings | CR2032 | 2-wire, usually no resistor | Yes, with care | Use the "coin cell" string type (low cap). |
| Solar string lights | small panel + NiMH cell | 2-wire | Yes (the string) | The LEDs are normal; for solar charging use a USB-C solar panel on the board's USB-C. |
| 4xAA strips/strings (6 V), e.g. 3 m 90-LED strips | 4xAA | 2-wire (incl. anti-parallel 8-function) | Yes, set LIGHT VOLTAGE to ON (4xAA) | v0.4 board: the LIGHT VOLTAGE switch sets 6.3 V for both outputs. |
| Long sets over ~300 mA (200+ LEDs) | 4xAA or USB | 2-wire | Partly | Firmware caps the drive (1 A input budget, ~590 mA hardware limit for both outputs), so they run dimmer. |
| Addressable "RGB IC" / "dream colour" | USB 5 V | 2-3 wire data | No | Needs a data signal, not a driver. |
| 4-wire RGB strings | USB / adaptor | 4-wire | No | |
| Mains connectable outdoor sets | 24-31 V transformer | 2-wire | No | Need a higher voltage than the board makes. |

Not sure what you have? Swap the two wires on the original battery box: if the string still lights (other LEDs), it's
two-way; if it goes dark, it's one-way.

</details>

## Firmware
- **Zigbee for the nRF54LM20A** ([`firmware/zigbee-nrf/`](firmware/zigbee-nrf/), nRF Connect SDK): dimmable light,
  24 effects, auto-off, identify, battery %, Zigbee OTA. Works with ZHA and Zigbee2MQTT. Not yet run on v0.4 hardware.
- The earlier **ESP32-C6** builds ([`firmware/zigbee/`](firmware/zigbee/), [`firmware/esphome/`](firmware/esphome/))
  are kept for the hand-wired prototype and the v0.3 board.

Images are attached to each [release](https://github.com/mrdarrengriffin/string-light-driver/releases).

## Layout
```
hardware/            v0.4: KiCad 9 project (generated by the Python scripts), SPEC, DESIGN, test plan
  review/            start here for design review; interactive 3D viewer + PCB explorer
  fab/               JLCPCB Gerbers, drill, BOM, CPL
  sim/               ngspice simulations (run in CI)
  renders/           KiCad renders + GLB
  lib/               project-local symbols, footprints, 3D stand-in
  tools/viewer/      generators for the review pages
  v0.3/              previous board (XIAO ESP32-C6), frozen
firmware/            zigbee-nrf/ (nRF54LM20A), zigbee/ + esphome/ (ESP32-C6)
case/                3D-printed cases (OpenSCAD): v0.3-pcb/ and prototype/ only; v0.4 case to follow
docs/                source of the old docs site (not published)
```

## Licence
Hardware CERN-OHL-P-2.0, firmware MIT, docs and images CC BY 4.0; details and third-party files in
[LICENSE.md](LICENSE.md). The silkscreen wordmark font is [Greybeard](https://github.com/flowchartsman/greybeard) (MIT).
Darren Griffin, 2026.
