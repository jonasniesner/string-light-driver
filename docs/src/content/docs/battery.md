---
title: Battery & safety
description: Choosing and storing a LiPo, charging time, standby current and the protection on the board.
---

<div class="callout danger">

Lithium-polymer cells store a lot of energy. A damaged, punctured, swollen or reverse-charged cell can catch fire.
This is an unbuilt prototype: test it on the bench, supervised, before leaving it running or charging unattended.

</div>

## Choosing a cell
- **1S LiPo / Li-ion, 3.7 V nominal (4.2 V full)**, with a **JST-PH 2.0 mm** plug.
- Use a cell with its **own protection circuit (PCM)**; most small LiPos have one under the tape at the lead end.
- **Check the polarity before plugging in.** This board expects **pin 1 −, pin 2 +** (printed beside J3). Lead colours
  and pin order vary between sellers. A reversed cell won't damage the board (Q1 blocks it), it just won't work.
- 1000-2500 mAh suits most uses. For cells **under 1000 mAh**, change R13 to 3.6 kΩ to halve the charge current.

## Charging
- Plug USB-C into the XIAO. The green **CHG** LED is on while charging and goes off when full.
- About **0.5 A** charge current: roughly **4.5-5 hours** for a 2000 mAh cell from empty. With the lights on while
  charging, USB powers the lights first and the cell gets what's left (with two strings at 100 %, only 50-95 mA).
- The charger stops below about **0 °C** and above about **50 °C** (NTC next to the cell), and has safety timers. Don't
  charge outdoors in frost; bring it in.

## Runtime and standby
- **Lights on:** about 5.5 h with two typical strings at 100 % from 2000 mAh; about 10 h at 50 %.
- **Lights off, Zigbee:** the carrier itself draws about 12 µA; the total is set by the radio's polling, roughly
  0.1-0.8 mA depending on firmware settings, i.e. **months** of standby. ESPHome on Wi-Fi: days.
- **Switch OFF:** ≤ 1 µA, the cell is disconnected. Use it for storage.

## Storage
- Store at **40-60 % charge** (about 3.7-3.85 V), switch OFF, somewhere cool and dry. Top up every few months.
- Don't leave it in direct sun, a hot car or a loft in summer. Don't store a cell fully empty: below about 3.0 V it can
  be damaged permanently.
- **Retire a cell** that is swollen, dented, hot to the touch or smells sweet. Take it to a battery recycling point;
  never put it in household waste.

## Protection on the board
| Feature | What it does |
|---|---|
| Q1 reverse-polarity FET | a backwards cell is blocked, nothing is damaged |
| Q2 soft switch | OFF disconnects the cell (≤ 1 µA) |
| BQ24072 charger | 4.2 V charge, precharge for deep-discharged cells, safety timers, 6.6 V input OVP, power path (USB powers the load first) |
| TH1 NTC | no charging below ~0 °C or above ~50 °C |
| F1 0.75 A PTC | USB input fault protection |
| Charger input FET | the cell never drives the USB-C VBUS (no back-feed into a computer) |
| D4 SMF5.0A TVS | clamps spikes on the 5 V string rail |
| U5 SRV05-4 | ESD clamp on all four string terminals |
| DRV8833 | internal overcurrent and thermal shutdown |
| Firmware | lights off with the switch OFF; auto-off timer; brightness derated below a 3.4 V cell (planned) |

The cell's own PCM provides the over-discharge and short-circuit cut-off; the board has no separate low-voltage
cut-off beyond the firmware.
