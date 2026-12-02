---
title: Status & roadmap
description: Where the project is, and what is still open.
---

## Where it is
- **Hardware v0.2:** schematic and layout done, **DRC clean** (0 violations, schematic parity), fab files ready.
  **Not yet ordered or built.**
- **Firmware:** Zigbee v1.1.1 and ESPHome both run on the **hand-wired prototype** (XIAO + DRV8833 breakout, one
  string). Zigbee v1.0.0 is paired and working in ZHA; v1.1.x (Identify, OTA, lower sleep current) builds but is
  untested on hardware.
- **Case:** for the hand-wired prototype only.

## Open items
| Item | Detail |
|---|---|
| **3V3 injection bench test** | 3.30 V into the XIAO's 3V3 pin with USB unplugged, 20 USB plug/unplug cycles, then 3.1 V. If it fails, the JP1 fallback (XIAO BAT pads to TP10/TP11) is already on the board. |
| **J3 latch orientation** | On the stand-in 3D model the JST's lock slot faces into the board, not the edge. Confirm on JST's B2B-PH-SM4-TB drawing; if so, turn J3 to 0° (needs new BAT_IN / VBAT_SW routes). |
| **DRV8833 current-limit resistors** | xISEN pins go straight to GND today (no chopping, internal overcurrent only). Add sense resistors so a shorted or oversized string is current-limited. |
| **Antenna-edge layout option** | Today only copper pour is kept out from under the XIAO's antenna; tracks still cross it (the XIAO sits 11 mm above on its sockets). A narrow board with the antenna end flush to the edge was tried and is blocked on routing; next try ~21 x 66-70 mm with a hand-routed DRV8833 fan-out. |
| **Firmware string-type setting** | Zigbee firmware supports one-way strings only; add `dual` (anti-parallel) and 3-wire modes, selectable on the device. |
| **PCB pin map** | The PCB's pin map differs from the hand-wired build (nSLEEP on D3, second string on D4/D5, boost enable on D7, sensing on D2/D9/D10). Both firmwares need a PCB build. |
| Battery sensing | Report voltage and percentage (Zigbee Power Configuration, ESPHome sensor) from `VBAT_SENSE`; derate below 3.4 V. |
| Charge input | USB500 leaves little charge current with both strings at 100 %; ILIM mode (~1 A) is a bodge today. |
| Layout | Hand pass on the BQ24072 VSYS/BAT copper and the boost loop. |
| PCB case | Design a case for the v0.2 board (LiPo under the board, lead over the top edge to J3). |

Issues and build reports are welcome on [GitHub](https://github.com/mrdarrengriffin/fairy-light-driver/issues).
