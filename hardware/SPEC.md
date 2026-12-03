# String Light Driver v0.4: design review package

Open-source battery driver for low-voltage LED fairy/string lights (the kind sold with a 3xAA box), controlled over
Zigbee (or Thread/BLE) by a Seeed XIAO nRF54LM20A. This document is self-contained for peer review: requirements,
architecture, every block with its calculations, layout, BOM, simulations, budgets, firmware behaviour, and the list of
things we would like checked. Everything is generated from scripts in `hardware/` (KiCad 9). Status: **designed, DRC
clean, not yet built**. v0.3 (XIAO ESP32-C6 in sockets, BQ24072 charger) prototypes are on order; v0.4 is the redesign
around the nRF54LM20A's on-module PMIC.

Author: Darren Griffin, <https://github.com/mrdarrengriffin/string-light-driver>. Licence: CERN-OHL-P-2.0.
Values marked **(est.)** are estimates, not measurements.

![Top render](renders/board-top.png)

## 1. Purpose and requirements

| Requirement | Target | How v0.4 meets it |
|---|---|---|
| Power source | One 1S LiPo (3.0-4.2 V, 4.35 V HV ok) on a JST-PH 2.0 | J3 vertical top-entry JST-PH; 2S and reversed packs are rejected in hardware |
| Loads | Two 2-wire strings (A and B) or one 3-wire string (two LED sets, common wire) | DRV8833 dual H-bridge; 4-pole 2.54 mm screw terminal B2 B1 A2 A1 (takes 26-18 AWG) |
| Brightness | Same as the stock 3xAA box | 4.71 V boost (fresh 3xAA under load); sim: 106 mA vs 99-116 mA stock |
| String safety | Survive shorted / resistor-less strings | DRV8833 current chopping at 294 mA per bridge (0.68 Ω sense) + internal OCP/TSD |
| Radio | Zigbee sleepy end device (Thread/BLE possible) | XIAO nRF54LM20A, external 2.4 GHz antenna on its IPEX4 connector |
| Charging | USB-C on the module | nPM1300 on the XIAO (programmable current, JEITA, power path) |
| Off state | True near-zero drain, still charges on USB | nPM1300 ship mode (POWER button on SHPHLD); board ≈ 0.9 µA (est.) |
| Idle (lights off, joined) | Months to years on one charge | Board ≈ 0.9 µA (est.); module as SED ≈ 10-20 µA (est., to measure) |
| Cell safety | No charging below 0 °C (outdoor Christmas lights), PTC, polarity | Carrier NTC read by firmware, 1.5 A PTC, reverse-polarity FET, 2S cut-off |
| Manufacturing | JLCPCB PCBA, mostly basic parts, LCSC numbers on everything | 33 JLC parts (14 of 27 lines basic/preferred); XIAO consigned or hand-placed |
| Mechanical | Small (~50 x 21 mm), M2 holes, USB-C at an end | 54.0 x 21.2 mm, 2x M2 at the right end, USB-C flush with the left end |

## 2. Architecture

```
 LiPo JST-PH (J3) ──► Q1 AO3401A ──BAT_RP──► Q2 AO3401A ──► F1 PTC 1.5 A ──BAT_P──┬──► XIAO BAT+ pad ─► nPM1300 (on module)
 1S only               reverse-pol.  │        OVP switch                           │      charge / VSYS / 3V3 / fuel gauge
                                     └─ U6 XC61CC4502 ─R1 1M─► Q2 gate (C6 100n)   │      ▲ USB-C 5 V (on module)
                                        4.5 V detector, active low                 │
                                                                                   └──► U2 TPS61023 boost ─VM 4.71 V─► U1 DRV8833
                                                                                        EN = D2 (R10 pull-down)     │  A1 A2 B1 B2
                                                                                        D4 SMF5.0A on VM            │  U5 SRV05-4 ESD
                                                                                                                    └ xISEN 0R68 x2
 SW1 POWER ── SHPHLD (ship-mode wake) ── D1 ──► D7 (firmware sees presses)      SW2 PAIR ── D0         LED ── D1
 TH1 NTC 10k + R2 10k (P3.09 enable, D8/A6 sense)                                SWD pads (bottom) ── module pads 32-34
```

| Rail | Voltage | Source | Max current (design) | Notes |
|---|---|---|---|---|
| USB VBUS | 5 V | module USB-C → TPS22916 → nPM1300 VBUS | 100 mA default, up to 1.5 A (TWI) | Test pad TP1 |
| BAT_IN | cell | J3 | | before reverse-polarity FET |
| BAT_P | 3.0-4.35 V | cell after Q1, Q2, F1 | ~1 A (XIAO + charge + boost) | XIAO BAT+ pad, boost input, TP2 |
| 3V3 | 3.3 V | module TPS628438 buck (VSYS) | 600 mA (Seeed), we use < 5 mA | LED, pull-ups; TP3 |
| VM | 4.71 V (4.59-4.83) | TPS61023 | 2 x 294 mA chop limit | 0 V when lights are off (true disconnect) |
| Strings | PWM of VM | DRV8833 | 294 mA per bridge (235-353) | typical 3xAA string ~106 mA |

The XIAO is **reflowed flat** on the carrier: 14 castellated edge pads, 9 half-pitch castellations and 23 underside
pads (battery, SHPHLD, SWD, extra GPIO, exposed GND). Its USB-C sits on the board's left end (the receptacle
overhangs by ~1.5 mm); its RF end with the IPEX4 antenna connector faces the rest of the board under a copper keep-out.

## 3. Schematic walkthrough

![Schematic](renders/schematic.png)

### 3.1 Battery input (J3, Q1, U6, R1, C6, Q2, F1, C9)
- **J3**: JST B2B-PH-SM4-TB (vertical top entry, C160352); pin 1 = −, pin 2 = + (silk). Same part as v0.3.
- **Q1 AO3401A, reverse polarity**: gate to GND, drain to the connector, source to BAT_RP. A correct cell enhances
  it (Vgs = −Vcell, ~60 mΩ), and it conducts the charge current backwards too. A reversed cell leaves the channel
  off and the body diode reverse-biased. Sim: 0 µA and 0 V on BAT_P with −3.7 V and −8.4 V.
- **2S / overvoltage cut-off, U6 + Q2**: U6 is a Torex XC61CC4502 voltage detector (CMOS push-pull output, active low,
  VDF 4.5 V ±2 %, ~5 % hysteresis, 0.7-10 V supply, 0.7 µA). Its output is low below 4.5 V (Q2 on) and equal to VIN
  above the release voltage (~4.73 V): Q2's gate goes to its source, Q2 is off.
  - Thresholds: detect 4.41-4.59 V, release ≈ 4.63-4.96 V. Highest 1S voltage: 4.35 V (HV cell at end of charge,
    nPM1300 VTERM ≤ 4.45 V but we set 4.2 V); lowest 2S voltage worth considering: 6.0 V. Margins 60 mV / >1 V.
  - Hot plug of a 2S pack: the detector needs ~30 µs. **C6 (100 nF, gate to source)** holds Q2's Vgs at 0 while the
    source jumps, so Q2 never turns on; then U6 holds the gate at VIN. Sim: BAT_P max 0.000 V for 6.0/7.4/8.4 V.
  - 1S: the gate discharges through **R1 1 MΩ** towards the detector's 0 V output: soft start τ = 100 ms, Q2 enhances
    after ~45 ms; inrush into 32 µF ≤ 73 mA (sim).
  - Quiescent: U6 0.7 µA typ. In the blocked state the pack sees only U6 (sim 0.57-0.78 µA).
  - Limits: U6 is rated to 10 V; a 3S pack (12.6 V) is out of scope and may destroy U6. Q1/Q2 Vgs max ±12 V.
- **F1 1206L150 PTC** (1.5 A hold, 3 A trip, ~0.1 Ω) after the OVP, so it never sees 2S. Worst-case current:
  XIAO (~0.1 A) + boost input at both bridges' chop limit (2.77 W / 0.93 / 3.3 V ≈ 0.9 A) ≈ 1 A. Charge current flows
  through it too (≤ 0.5 A recommended).
- **C9 10 µF** at the XIAO BAT+ pad. The module has its own capacitance on VBAT.
- The cell must have a **protection PCM** (over-discharge, short): the boost runs down to 0.5 V and the strings are fed
  from the cell node directly, so the nPM1300's discharge protection does not cover them (3.5).

### 3.2 XIAO nRF54LM20A (MOD1) and its PMIC
From Seeed's V1.0 design files (parsed netlist): USB-C → TPS22916 load switch → VBUS (pin 14) → nPM1300 VBUS;
nPM1300 VSYS → TPS628438 buck → 3V3 pin (600 mA, output only); nPM1300 BUCK → nRF54LM20A; BAT+ = underside pad
(TP9 on Seeed's board), SHPHLD and NFC at the RF end, nRF54 SWD at the USB end.
- **nPM1300** (Nordic PS): VBUS 4.0-5.5 V, tolerates 22 V transients, OVP; input limit 100 mA default (up to 1.5 A over
  TWI); JEITA linear charger with dynamic power path; VTERM up to 4.45 V; ship and hibernate modes; fuel gauge.
  Charge current is set by firmware over TWI (we recommend ≤ 0.5 C).
- **SHPHLD**: a push button to GND wakes the PMIC from ship/hibernate; SHPHLDCONFIG must be written before entering
  ship mode (Nordic). We assume the nPM1300's internal pull-up (no carrier pull-up; Seeed's board has none either).
- Not exposed on the module: VSYS and the nPM1300 NTC pin, hence the carrier NTC (3.6) and the boost on the cell node.
- Antenna: IPEX4 (MHF4) only on this module; use a 2.4 GHz FPC antenna on the case wall.

### 3.3 Power switch: ship mode
**SW1 POWER** (C&K PTS810, 4.2 x 3.2 mm, JLC C221895) pulls SHPHLD to GND. Off → press: the nPM1300 leaves ship mode and the
XIAO boots. On → hold 3 s: firmware sees the press on D7 through **D1** (1N4148WS: anode on D7 with its internal pull-up,
cathode on SHPHLD; SHPHLD idles at VBAT > 3.3 V so D1 is reverse-biased; pressed, D7 reads ~0.55 V < VIL 0.99 V) and
enters ship mode over TWI. USB wakes it too and charges in any state. Why not v0.3's switch: a slide switch cannot wake
the PMIC, and the v0.3 MOSFET switch could not be off and charging at the same time without leakage paths. A very long
press is the nPM1300's hardware reset (recovers a hung firmware).

### 3.4 Boost (U2 TPS61023, L1, R11/R12, R10, C1, C7, C2, C3, D4)
- From BAT_P; on only while lit (EN = D1, R10 100 kΩ pull-down holds it off through reset and ship mode).
- VOUT = VREF · (1 + R11/R12) = 0.595 V · (1 + 470k/68k) = **4.71 V** (VREF 0.580-0.610 V → 4.59-4.83 V). 4.71 V = a
  fresh 3xAA pack under load, the brightness reference. Divider current 8.7 µA only while running.
- True output disconnect when EN is low: VM = 0 V, so D4, U5 and the DRV8833 draw nothing at idle (~0.1 µA shutdown).
- L1 1 µH 2.5 A (FNR3015S), C7 + C2 10 µF + C3 100 nF on VM, C1 10 µF at VIN. Power loop pre-routed: SW node
  1.9 mm, VOUT → C7 1.9 mm, GND via at the IC.
- Loss at the 2 x 294 mA chop limit (2.77 W out, ~93 %): ~0.2 W in a SOT-563 (est. +20-30 °C). Typical (two 3xAA
  strings, 1 W out, 95 %): ~50 mW.

### 3.5 String driver (U1 DRV8833, R17/R18, C4, C5, R3, U5, J4)
- VM 4.71 V; VCP 10 nF to VM (C4), VINT 2.2 µF (C5), nSLEEP pulled down (R3, off through boot), nFAULT open drain.
- **Current chopping**: xISEN through 0.68 Ω (R17/R18, 1 %, 0805, 250 mW): I_trip = 200 mV (160-240) / 0.68 Ω =
  **294 mA (235-353 mA)** per bridge, 50 kHz fixed off-time. Resistor loss at the limit 59 mW each.
- DRV8833 conduction: HS + LS ≈ 360 mΩ: 2 x 0.294² x 0.36 = 62 mW at both limits (est. +3 °C on 2x3 thermal vias).
- **U5 SRV05-4** clamps A1 A2 B1 B2 to VM/GND (ESD from the string wires); **D4 SMF5.0A** on VM absorbs it.
- **J4**: one 4-pole 2.54 mm rising-clamp screw terminal (Dinkle DB125-2.54-4P, C918122, Phoenix MPT 0,5 footprint),
  pins top to bottom B2 B1 A2 A1, wires enter at the right edge. Chosen over push-in springs because fairy-light leads
  are thin stranded or enamelled 26-28 AWG: push-in clamps need solid or ferruled wire, a screw clamp holds thin stranded
  wire without a ferrule; JST-PH would need a crimped plug on every string. 2-wire string: A1+A2 or B1+B2.
  3-wire string: COM = A1, SETS = B1 + B2 (the two LED sets are anti-parallel/common wire; firmware drives A as the
  common and B1/B2 as the two sets).

### 3.6 NTC, buttons, LED (TH1, R2, SW2, R7, D2)
- **TH1** 10 kΩ B3380 next to J3 (by the cell lead), **R2** 10 kΩ from NTC_EN (P3.09): firmware drives NTC_EN high,
  reads NTC_SENSE on D8/A6, then drives it low (0 µA idle, 165 µA for the few ms of a reading). Charging is disabled
  outside 0-45 °C.
- **SW2 PAIR** (PTS810) on D0 (internal pull-up). **D2** red status LED on D1 via 1 kΩ (~1.3 mA).

## 4. Pin map

| XIAO | nRF54LM20A | Net | Direction | Use |
|---|---|---|---|---|
| D0 | P1.00 | PAIR_BTN | in, pull-up | PAIR button |
| D1 | P1.31 | STATUS_LED | out | red LED, active high |
| D2 | P1.30 | BOOST_EN | out | TPS61023 EN (R10 pull-down) |
| D3 | P1.29 | AIN1 | PWM | bridge A |
| D4 | P1.03 | AIN2 | PWM | bridge A |
| D5 | P1.07 | BIN2 | PWM | bridge B |
| D6 | P1.08 | BIN1 | PWM | bridge B |
| D7 | P1.09 | PWR_BTN | in, pull-up | POWER press (via D1) |
| D8 | P1.04 / A6 | NTC_SENSE | analog | cell NTC |
| D20 pad 24 | P0.01 | nFAULT | in, pull-up | DRV8833 fault |
| D21 pad 25 | P0.02 | nSLEEP | out | DRV8833 enable (R3 pull-down) |
| D25 pad 29 | P3.09 | NTC_EN | out | NTC divider supply |
| pad 43 | nPM1300 | SHPHLD | | POWER button |
| pad 40 / 41 | nPM1300 VBAT | BAT_P / GND | | cell |
| pads 32 / 33 / 34 | nRF54 | SWDIO / SWCLK / nRESET | | bottom test pads (DIO, CLK, RST) |
| pin 12 / 14 | | 3V3 / VBUS | | bottom test pads (3V3, 5V) |

Unused: D9, D10, D11-D18 (underside), D19, D22-D24, D26/D27 (P0.04/P0.05 = GRTC avoided), NFC, SAMD11 pads. Unused underside pads are
soldered to isolated carrier pads.

## 5. Layout

| Top | Bottom |
|---|---|
| ![top](renders/board-top.png) | ![bottom](renders/board-bottom.png) |

![Iso](renders/board-iso.png)

- **Stack-up**: 2 layers, 1.6 mm FR4, 1 oz, ENIG, black mask, white silk. Rules: 0.15 mm track/space, 0.3/0.6 mm vias,
  0.3 mm copper to edge (JLC standard).
- **Floor plan** (x from the left, mm): XIAO 0-21 with its USB-C flush with the left end and its RF end at x 21;
  NTC divider + LiPo JST-PH (J3 at 27.6, latch to the top edge) and the battery chain (Q1, U6, Q2, F1, C9) along the top
  edge; boost in the middle band (L1/U2/C7/C1, x 23-34); POWER + PAIR at the bottom edge (x 26, 32.2); DRV8833 at x 41
  with pins 1-8 facing the terminal; 4-pole terminal on the right edge (wires enter from the right); 2x M2 in the right
  corners; ESD (U5) and status LED along the bottom.
- **RF keep-out**: no copper, tracks, vias or pour on either layer at x 17-23, y 7.6-14.0 (around the IPEX4
  connector at x 19.4, y 11.2, and 2 mm past the module edge for the cable). The module carries the RF matching; the
  carrier keeps the area clean.
- **Under the module**: the carrier has the module's 23 underside pads; F.Cu GND pour fills between them (0.25 mm
  clearance); B.Cu carries the signal runs from the module's edge pads to the right half, the BAT_P main and pour.
- **Current paths**: BAT_P 0.6 mm (module BAT+ pad → via → B.Cu below the RF keep-out → L1; L1 → C1/U2 on F.Cu; C1 →
  B.Cu → F1/C9); VM 0.5 mm F.Cu (C7 → D4 and C2/C3, B.Cu link to C4 and U1 pin 12); string outputs 0.3 mm (≤ 0.35 A);
  boost loop pre-routed and short.
- **Ground**: GND pour on both layers, 58 stitching vias on a 1.6 mm grid where they fit (tented, some under the XIAO), extra vias
  so no pour island hangs on one pad, 6 vias in the DRV8833 exposed pad.
- **Test points** (bottom, 1 mm pads): GND, 3V3, SWDIO, SWCLK, RST in a column at the left edge (pogo-pin jig);
  VBUS, BAT, VM, NTC near their parts. Silk names each by function.
- **Mechanical**: 54.0 x 21.2 mm, 1 mm corner radius; 2x M2 holes at (51.6, 2.2) and (51.6, 19.1) (the XIAO fills the
  full height at the left end, so a case holds that end by the module edge / USB-C cut-out). J3 top entry at the top
  edge (latch to the edge); terminal on the right edge; buttons top-actuated (PTS810, 2.5 mm). The v0.3 case does not
  fit (new outline, USB-C moved): a new case is needed.
- Routing: the boost loop, BAT_P and VM mains, DRV8833 escapes (outputs, sense, inputs) and SWD/BAT pad escapes are
  explicit waypoints (`build_pcb.py` PREROUTE, locked); Freerouting 2.1 routed the remaining signal nets, two nets it
  left open were finished by hand (`finish_pcb.py` FIXES: AOUT2 to the ESD array, R11 to VM). Result: DRC 0
  violations, 0 unconnected, schematic parity.

## 6. BOM

Prices: JLC/LCSC API, 2026-12-03, unit price at the break for 5 and 100 boards. The XIAO is listed at Seeed's US$9.90.

| Ref | Value | Package | LCSC | JLC | Qty | @5 | @100 |
|---|---|---|---|---|---|---|---|
| C1, C2, C7, C9 | 10uF 25V | 0805 | C15850 | basic | 4 | $0.0302 | $0.0225 |
| C3, C6 | 100nF | 0402 | C1525 | basic | 2 | $0.0021 | $0.0021 |
| C4 | 10nF 50V | 0402 | C15195 | basic | 1 | $0.0043 | $0.0043 |
| C5 | 2.2uF | 0402 | C12530 | basic | 1 | $0.0050 | $0.0050 |
| D1 | 1N4148WS | SOD-323 | C2128 | basic | 1 | $0.0097 | $0.0097 |
| D2 | RED | 0603 | C2286 | basic | 1 | $0.0077 | $0.0077 |
| D4 | SMF5.0A | SOD-123F | C19077497 | preferred | 1 | $0.0284 | $0.0284 |
| F1 | 1.5A PTC | 1206 | C118413 | extended | 1 | $0.0626 | $0.0530 |
| J3 | BAT JST-PH | JST-PH vert. SMD | C160352 | extended | 1 | $0.2155 | $0.1721 |
| J4 | STRINGS B2 B1 A2 A1 | 2.54 mm 4P | C918122 | extended | 1 | $0.4589 | $0.2803 |
| L1 | 1uH 2.5A | 3x3 mm | C167743 | extended | 1 | $0.0469 | $0.0379 |
| MOD1 | Seeed XIAO nRF54LM20A | castellated SMD | (consigned) | - | 1 | $9.9000 | $9.9000 |
| Q1, Q2 | AO3401A | SOT-23 | C15127 | basic | 2 | $0.0822 | $0.0559 |
| R1 | 1M | 0402 | C26083 | basic | 1 | $0.0010 | $0.0010 |
| R2 | 10k | 0402 | C25744 | basic | 1 | $0.0010 | $0.0010 |
| R3, R10 | 100k | 0402 | C25741 | basic | 2 | $0.0013 | $0.0013 |
| R7 | 1k | 0402 | C11702 | basic | 1 | $0.0010 | $0.0010 |
| R11 | 470k | 0402 | C25790 | preferred | 1 | $0.0012 | $0.0012 |
| R12 | 68k | 0402 | C36871 | preferred | 1 | $0.0012 | $0.0012 |
| R17, R18 | 0R68 1% 0805 250mW | 0805 | C912570 | extended | 2 | $0.0100 | $0.0100 |
| SW1 | POWER (SHPHLD) | 4.2x3.2 mm | C221895 | extended | 1 | $0.3747 | $0.2681 |
| SW2 | PAIR | 4.2x3.2 mm | C221895 | extended | 1 | $0.3747 | $0.2681 |
| TH1 | 10k B3380 | 0402 | C77131 | extended | 1 | $0.0158 | $0.0158 |
| U1 | DRV8833PWPR | HTSSOP-16 | C50506 | extended | 1 | $1.5814 | $1.0783 |
| U2 | TPS61023DRLR | SOT-563 | C919459 | extended | 1 | $0.2772 | $0.2173 |
| U5 | SRV05-4 | SOT-23-6 | C2972082 | extended | 1 | $0.0364 | $0.0364 |
| U6 | XC61CC4502MR (4.5 V) | SOT-23 | C5448480 | extended | 1 | $0.2237 | $0.1783 |

| Per board, parts only | @5 boards | @100 boards |
|---|---|---|
| Carrier parts (33, JLC-assembled) | US$4.04 | US$2.89 |
| + XIAO nRF54LM20A | US$9.90 | US$9.90 |
| **Total** | **US$13.94** | **US$12.79** |

Not included: PCB, assembly and extended-part feeder fees (12 extended lines), shipping. The XIAO is not stocked on
tape-and-reel at JLC (placeholder C9900313316, 0 stock); Seeed Fusion OPL availability is an open question.

## 7. Simulations (ngspice, `sim/`, run in CI)

**Battery input** (hot plug at 1 ms):

| Cell | BAT_P final | BAT_P max | Cell current | Inrush |
|---|---|---|---|---|
| 1S 3.0 / 3.7 / 4.2 / 4.35 V | = cell | = cell | load only | 41-73 mA |
| 2S 6.0 / 7.4 / 8.4 V | 0 V | 0.000 V | 0.57-0.78 µA | 7-14 mA (C6) |
| 1S / 2S reversed | 0 V | 0 V | 0 µA | 0 |

![OVP sim](renders/sim-ovp.png)

**Boost**: VOUT 4.685-4.710 V over 3.0-4.2 V in and 10-500 mA out; efficiency 93-96 %.

![Boost sim](renders/sim-boost.png)

**String current and limit**: a typical 3xAA string (30 LEDs, 12 Ω + 4 Ω) draws 106 mA at VM 4.71 V (stock box:
99-116 mA). A resistor-less string is chopped to 143 mA average (1087 mA without the sense resistors).

![Current limit](renders/sim-hbridge-ilimit.png)
![Stock vs board](renders/sim-stock-vs-board.png)

Models are fitted behavioural models (no vendor models); the string model is an assumption calibrated to ~100 mA at
4.5 V. CI asserts: 1S passes, 2S blocked (< 0.5 V, < 2 µA), reversed blocked, boost 4.6-4.8 V, trip 294 mA.

## 8. Power budget (all estimates)

| State | Board | XIAO | Total | 2000 mAh cell lasts |
|---|---|---|---|---|
| OFF (ship mode) | 0.9 µA (U6 0.7 + leakage) | 0.33 µA (Seeed) | ~1.2 µA | self-discharge dominates |
| Lights off, Zigbee SED (poll ~7.5 s) | 0.9 µA | 10-20 µA (est., to measure) | ~11-21 µA | ~10-20 years (self-discharge dominates) |
| 1 string, 100 % | | ~5 mA avg | ~150 mA (0.5 W at VM, 95 %) | ~13 h |
| 2 strings, 100 % | | ~5 mA | ~290 mA | ~7 h |
| 1 string, 50 % PWM | | ~5 mA | ~80 mA | ~25 h |

Typical evening use (6 h, one string at 50 %): ~0.5 Ah/day, so a 2000 mAh cell lasts ~4 days. Recharging 2000 mAh
at 500 mA takes ~4-5 h.

## 9. Firmware behaviour that matters to the hardware
- **Lights on**: BOOST_EN high → wait 2 ms (VM settles, soft start) → nSLEEP high → wait 1 ms → PWM (4 kHz, both
  bridges; v0.3 firmware value). **Off**: inputs low (coast) → nSLEEP low → BOOST_EN low. Never PWM with nSLEEP low.
- **Faults**: nFAULT low (OCP, TSD, UVLO) → lights off, retry with back-off, report.
- **Battery**: VBAT from the nPM1300 ADC. Lights off below 3.3 V (under load), ship mode below 3.0 V. Fuel gauge
  corrected for the string current (it bypasses the PMIC's current sense).
- **Charging** (nPM1300 over TWI): VTERM 4.2 V, ICHG ≤ 0.5 C (default 300 mA), VBUS limit 500 mA (1.5 A if the
  charger advertises USB-C current); NTC on the carrier: no charging below 0 °C or above 45 °C (reading every minute
  while USB is present). Lights + USB: reduce the charge target or accept CV hold.
- **POWER**: wake from ship mode is hardware; firmware: hold 3 s → write SHPHLDCONFIG, enter ship mode (flash LED).
- **PAIR**: hold 5 s → leave + rejoin (Zigbee steering); short press = toggle lights.
- **Status LED**: blink while not joined / on errors; off otherwise (1.3 mA when lit).
- **Sleep**: Zigbee SED; all carrier loads are off by default (pull-downs on EN/nSLEEP, NTC divider unpowered).
- **Future work, solar**: USB-C solar panels into the XIAO USB-C work today (firmware handles input limit + dusk);
  optional dedicated solar input considered for a later revision.

## 10. Risks, open questions, what we would like reviewers to check

**Known risks**
1. Hand/consigned placement of a 46-pad castellated module with underside pads (no tape-and-reel found).
2. The module footprint is re-drawn from Seeed's KiCad footprint and board (pad 46 trimmed 0.4 mm for clearance).
3. Fuel gauge does not see the string current; charge termination while lit.
4. SHPHLD internal pull-up assumed; D1 low level 0.55 V vs VIL 0.99 V.
5. XC61C SOT-23 pinout (1 VOUT, 2 VSS, 3 VIN) taken from datasheet copies.
6. No hardware cut-off for over-discharge by the strings (cell PCM + firmware).
7. External antenna only; the keep-out is small.
8. Lights need a cell (no VBUS path to the boost).

**Open questions**
1. Can Seeed Fusion/JLC place the XIAO nRF54LM20A from reel, or is hand placement the plan?
2. Is a 4.5 V detector the right threshold, or should it be closer to 4.4 V for more margin against 2S?
3. Should the boost input move behind the PMIC (VSYS) in a later module revision, so the gauge sees everything?
4. Are P0.01/P0.02/P3.09 fine for nFAULT/nSLEEP/NTC_EN on the nRF54LM20A?
5. Should VBUS also feed the boost (lights without a cell), at the cost of a leakage path?

**Please check**
- The XIAO footprint (`lib/string-light-driver.pretty/XIAO_nRF54LM20A_SMD.kicad_mod`, `xiao_fp.py`) against your
  module and Seeed's `XIAO-nRF54LM20A-SMD`: pad positions, sizes, the trimmed pad 46, paste on the underside pads.
- The OVP circuit (U6/Q2/R1/C6): thresholds, the hot-plug argument, anything that could turn Q2 on with 2S.
- The ship-mode button arrangement (SW1, D1) and whether SHPHLD needs an external pull-up or filtering.
- Thermal of the DRV8833 and TPS61023 at the 294 mA limit on both bridges; the 0805 sense resistors.
- B.Cu signal runs under the module and the GND return paths; the RF keep-out size.
- Silkscreen clarity: polarity at J3, POWER/PAIR, terminal labels.
- The string terminal choice (2.54 mm screw clamp vs push-in vs JST) for thin fairy-light wire.

## 11. Files

| What | Link |
|---|---|
| Schematic (KiCad 9) | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/string-light-driver.kicad_sch> |
| Board of record | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/string-light-driver.silk.kicad_pcb> |
| Schematic PDF | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/schematic.pdf> |
| Gerbers + drill (JLC) | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/fab/string-light-driver-gerbers.zip> |
| JLC BOM / CPL | <https://github.com/mrdarrengriffin/string-light-driver/tree/main/hardware/fab> |
| Renders + GLB | <https://github.com/mrdarrengriffin/string-light-driver/tree/main/hardware/renders> |
| Design notes + sources | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/DESIGN.md> |
| Simulations | <https://github.com/mrdarrengriffin/string-light-driver/tree/main/hardware/sim> |
| Generator scripts | `gen_sch.py`, `xiao_fp.py`, `build_pcb.py`, `finish_pcb.py`, `silk_pcb.py`, `export.sh` |
| v0.3 (previous) | <https://github.com/mrdarrengriffin/string-light-driver/tree/main/hardware/v0.3> |
