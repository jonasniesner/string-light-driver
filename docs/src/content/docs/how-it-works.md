---
title: How it works
description: The power path, why the XIAO is fed on its 3V3 pin, and where the current limits are.
---

## Power flow
The figure shows which paths carry power in each state. The full schematic is in the [viewer](../viewer/).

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
4. **Lights.** The **TPS61023** boosts VSYS to **4.71 V (VM)** for the DRV8833: what a fresh 3xAA pack gives under load,
   so 100 % is stock new-battery brightness. It runs whenever a string is lit, on USB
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
| Strings | about 294 mA per output (235-353 mA): current chopping, a safety net that never touches a normal string | R17/R18 0.68 Ω on the DRV8833 xISEN pins |
| Strings, fault | DRV8833 internal overcurrent (2 A) and thermal shutdown | U1 |
| Brightness | PWM, per-output string profile: "3xAA" 100 % (stock brightness), "2xAA" (no resistor) capped duty, "5 V USB" 100 % | firmware |

With both strings at 100 % on USB, the lights take most of the 475 mA and only about 120-150 mA is left for charging.

### The string current limit
Typical 3xAA strings draw 20-150 mA, so the 294 mA limit only acts on faults and on 2xAA-type strings with no series
resistor. Those cross the trip inside the DRV8833's 3.75 µs blanking time, so the limit works by duty (on for 3.75 µs of
each 20 µs): about 143 mA average instead of over 1 A. That makes such a string safe, not well dimmed, which is why the
firmware's "2xAA" profile caps the duty as well.

![Simulated string current with and without the 0.68 Ω sense resistors: the 3xAA string is untouched, the resistorless 2xAA-type string is chopped](../../../../hardware/renders/sim-hbridge-ilimit.png)

### Brightness against the stock battery box
The same 3xAA string at 100 %: 106 mA from the board (100-113 mA over the boost's tolerance), against 116 mA on a
brand-new pack and 99 mA on a settled one. Unlike the AAs, the board holds that level until the LiPo is flat.

![Simulated string current: stock 3xAA box at 4.8, 4.65 and 4.5 V against the board at its 4.59, 4.71 and 4.83 V corners](../../../../hardware/renders/sim-stock-vs-board.png)

## Signals to the XIAO
`VBAT_SENSE` (cell voltage / 2, 0 µA when off), `USB_SENSE` (charger PGOOD, low = USB), `SW_SENSE` (switch position),
`nFAULT` (driver fault), `BOOST_CTL` (boost enable), a status LED. The pin map is on the [Hardware](../hardware/#pinout) page.

## Simulations
The power path, boost, H-bridge and battery divider were simulated in ngspice with behavioural models fitted to
datasheets (`hardware/sim/`). Highlights: no blink on plug/unplug, 1 mV back into a dead USB host, about 4.5-5 h to
charge 2000 mAh, about 5.5 h of runtime with two strings at 100 % (about 10 h at 50 %).
