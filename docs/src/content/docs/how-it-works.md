---
title: How it works
description: Block diagram, power path, the 3V3 feed into the XIAO, and the current limits.
---

## Block diagram
```
 XIAO USB-C ─VBUS─ XIAO pin 14 "5V" ─F1 PTC 0.75 A─ VBUS_F ─────────────────┐ (also Q4 gate: USB forces Q2 on)
                                                        ▼ IN  (USB500: ~475 mA input limit)
 JST-PH ─► Q1 AO3401A ─► Q2 AO3401A ─VBAT_SW─► BAT ┌────────────┐ OUT = VSYS (VBAT + 225 mV, 3.6 V min)
 (1S LiPo) (reverse     (soft switch:              │ U3 BQ24072 │──────┬──────────────┬─────────────────┐
           polarity)    SW1 ON or USB)             │ ISET 1.8k  │      ▼              ▼                 ▼
 TH1 NTC 10k (by J3) ── TS ────────────────────────│ TMR open   │  U2 TPS61023    U4 RT9080-33     TP10 ALT+
          PGOOD ─► D10 USB_SENSE (low = USB)       │ CHG ─► LED │  boost → VM     → 3V3_LDO ─JP1─► XIAO pin 12 "3V3"
                                                   └────────────┘  4.95 V, EN=D7   (JP1 closed by default)
                                                                     │
                                                    D4 SMF5.0A ── VM ─► U1 DRV8833 ─► A1 A2 B1 B2 (U5 SRV05-4 ESD)
```

Every connection to the XIAO goes through its 14 header pins. Nothing touches its underside, so it pushes into
sockets and can be swapped.

## Power path
1. **Battery in.** The cell plugs into J3 (JST-PH, pin 1 −, pin 2 +). **Q1** is a P-FET wired as an ideal diode: with
   the cell the right way round it is fully on (about 50 mΩ), reversed it stays off and nothing is harmed.
2. **Soft switch.** **Q2** connects the cell to the charger when the slide switch **SW1** is ON, or whenever USB is
   present (Q4). Switch OFF on battery disconnects the cell completely (≤ 1 µA). Switch OFF on USB still charges, and
   the firmware keeps the lights off (`SW_SENSE`).
3. **Charger.** The **BQ24072** takes USB 5 V from the XIAO's 5V pin. Its output, **VSYS**, powers everything; the cell
   charges with whatever is left (DPPM). On battery, VSYS follows the cell through the charger's internal ideal diode.
4. **Lights.** The **TPS61023** boosts VSYS to **4.95 V (VM)** for the DRV8833. It runs whenever a string is lit, on USB
   and on battery, so brightness doesn't change when you plug in or unplug. When it's off the output is truly
   disconnected (VM = 0 V), so the driver, TVS and ESD parts draw nothing.
5. **The XIAO.** The **RT9080** LDO (2 µA quiescent) makes 3.3 V from VSYS and feeds it into the XIAO's **3V3 pin**.

## Why feed the XIAO's 3V3 pin?
On battery the XIAO's 5V pin is dead, and its own battery input is a pair of pads on the underside. Using those means
pogo pins or soldering, and the XIAO's charger is only about 120 mA (about 17 h for a 2000 mAh cell). Seeed's own
**XIAO Expansion Board** solves this the same way: XIAO 5V pin → a power-path charger on the carrier → a 3.3 V
regulator → the XIAO's 3V3 pin. The XIAO's internal buck back-feeds harmlessly through its body diode, and its own
diode keeps VBUS on the USB-C connector dead (checked against Seeed's schematic; see `hardware/REVIEW.md`).

This still needs a bench check (3.30 V into pin 12 with USB unplugged, USB plug/unplug cycles, 3.1 V). If it
misbehaves there is a fallback built in: cut solder jumper **JP1** and run two short wires from the XIAO's BAT+/BAT−
pads to **TP10/TP11** (ALT+/ALT−); the XIAO then runs from VSYS through its own regulator.

## Current limits
| Where | Limit | Set by |
|---|---|---|
| USB input | about 475 mA (USB500 mode) | BQ24072 EN1/EN2 |
| USB input, fault | 0.75 A hold | F1 PTC |
| Charge current | about 494 mA (1.8 kΩ ISET); in practice 430-465 mA with the radio on | R13 (use 3.6 kΩ for cells under 1000 mAh) |
| Charge temperature | no charging below about 0 °C or above about 50 °C | TH1 10 k NTC by the cell |
| Strings | DRV8833 internal overcurrent and thermal shutdown; no current-sense chopping (xISEN to GND) | U1 |
| Brightness | PWM `max_power`: about 0.79 for 4.5 V (3xAA) strings, 1.0 for 5 V strings | firmware |

With both strings at 100 % on USB, the lights take most of the 475 mA and only 50-95 mA is left for charging. The
DRV8833 has no external current limit yet: adding sense resistors is an [open item](../status/).

## Signals to the XIAO
`VBAT_SENSE` (cell voltage / 2, 0 µA when off), `USB_SENSE` (charger PGOOD, low = USB), `SW_SENSE` (switch position),
`nFAULT` (driver fault), `BOOST_CTL` (boost enable), a status LED. The pin map is on the [Hardware](../hardware/#pinout) page.

## Simulations
The power path, boost, H-bridge and battery divider were simulated in ngspice with behavioural models fitted to
datasheets (`hardware/sim/`). Highlights: no blink on plug/unplug, 1 mV back into a dead USB host, about 4.5-5 h to
charge 2000 mAh, about 5.5 h of runtime with two strings at 100 % (about 10 h at 50 %).
