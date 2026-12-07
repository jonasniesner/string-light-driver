# String Light Driver v0.4: design review package

Open-source battery driver for low-voltage LED fairy/string lights (the kind sold with a 3xAA box), controlled over
Zigbee (or Thread/BLE) by a Seeed XIAO nRF54LM20A. This document is self-contained for peer review: requirements,
architecture, every block with its calculations, layout, BOM, simulations, budgets, firmware behaviour, and the list of
things we would like checked. Everything is generated from scripts in `hardware/` (KiCad 9). Status: **designed, DRC
clean, not yet built**. v0.3 (XIAO ESP32-C6 in sockets, BQ24072 charger) prototypes are on order; v0.4 is the redesign
around the nRF54LM20A's on-module PMIC.

Author: Darren Griffin, <https://github.com/mrdarrengriffin/string-light-driver>. Licence: CERN-OHL-P-2.0.
Values marked **(est.)** are estimates, not measurements.

**How this was made:** much of the design work (schematic generator, layout, simulations, firmware and this document)
was done with AI assistance and has not yet been reviewed by a qualified human engineer; that is why outside review is
wanted. Tags like "(AI review P1)" refer to the [AI design review (unverified)](AI-DESIGN-REVIEW-v0.4.md): an AI
model acting as a reviewer, not checked by a human. Treat its findings as leads, not conclusions. Where to start and
how to send feedback: [`review/README.md`](review/README.md).

![Top render](renders/board-top.png)

## 1. Purpose and requirements

| Requirement | Target | How v0.4 meets it |
|---|---|---|
| Power source | One 1S LiPo (3.0-4.2 V, 4.35 V HV ok) on a JST-PH 2.0 | J3 vertical top-entry JST-PH; 2S and reversed packs are rejected in hardware |
| Loads | Two 2-wire strings (A and B) or one 3-wire string (two LED sets, common wire) | DRV8833 dual H-bridge; 4-pole 2.54 mm screw terminal B2 B1 A2 A1 (takes 26-18 AWG) |
| Brightness | Same as the stock 3xAA box (3xAA strings) or 4xAA box (6 V strips/strings) | TPS61089 boost, LIGHT VOLTAGE switch: 4.69 V (fresh 3xAA under load; sim 110 mA vs 99-116 mA stock) or 6.27 V (4xAA) |
| String safety | Survive shorted / resistor-less strings, 2-wire and 3-wire | DRV8833 current chopping on ONE shared sense node: 588 mA combined (2x 0.68 Ω 1206 in parallel) + internal OCP/TSD + firmware ISNS budget |
| Radio | Zigbee sleepy end device (Thread/BLE possible) | XIAO nRF54LM20A, external 2.4 GHz antenna on its IPEX4 connector |
| Charging | USB-C on the module | nPM1300 on the XIAO (programmable current, JEITA, power path) |
| Off state | True near-zero drain, still charges on USB | nPM1300 ship mode (POWER button on SHPHLD); board ≈ 1.6 µA (est.) |
| Idle (lights off, joined) | Months to years on one charge | Board ≈ 1.6 µA (est.; the boost is cut off by a load switch); module as SED ≈ 10-20 µA (est., to measure) |
| Battery gauge | State of charge includes the string current | Boost input current sensed (20 mΩ + INA180A3) and added by the firmware fuel gauge |
| Cell safety | No charging below 0 °C (outdoor Christmas lights), PTC, polarity | Carrier NTC read by firmware, 2 A PTC, reverse-polarity FET driven from the cell (holds with USB plugged in), 2S cut-off |
| Manufacturing | JLCPCB PCBA, mostly basic parts, LCSC numbers on everything | 59 JLC parts on 37 lines (19 basic/preferred, 18 extended) + the XIAO, consigned or hand-placed |
| Mechanical | Stacks on its 60 x 38 x 8 mm 1S LiPo, M2 holes, USB-C at an edge | 60.0 x 24.0 mm strip (inside the cell's footprint), 4 layers, 3x M2 (right corners + bottom left), USB-C flush with the left edge |
| Strings | Both outputs, one string type | One boost feeds both outputs: both strings must be the same type (silk + docs) |

## 2. Architecture

```
 LiPo JST-PH (J3) ──► Q1 AO3401A ──BAT_RP──► Q2 AO3401A ──► F1 PTC 2 A   ──BAT_P──┬──► XIAO BAT+ pad ─► nPM1300 (on module)
 1S only               reverse-pol.  │        OVP switch                           │      charge / VSYS / 3V3 / fuel gauge
                                     └─ U6 XC61CC4502 ─R1 1M─► Q2 gate (C6 100n)   │      ▲ USB-C 5 V (on module)
                                        4.5 V detector, active low                 │
                                                                                   └─► Q3 switch ─ R20 20mΩ ─► U2 TPS61089 ─VM 4.69/6.27 V─► U1 DRV8833
                                                                                        EN = D2 (R10 pull-down)     │  A1 A2 B1 B2
                                                                                        D4 SMF7.0A, SW3 LIGHT VOLT.  │  D7/D8 BAV99S ESD
                                                                                                                    └ ISEN 2x 0R68 ∥
 SW1 POWER ── SHPHLD (ship-mode wake) ── D1 ──► D7 (firmware sees presses)      SW2 PAIR ── D0         LED ── D1
 TH1 NTC 10k + R2 10k (P3.09 enable, D8/A6 sense)                                SWD pads (bottom) ── module pads 32-34
```

| Rail | Voltage | Source | Max current (design) | Notes |
|---|---|---|---|---|
| USB VBUS | 5 V | module USB-C → TPS22916 → nPM1300 VBUS | 100 mA default, up to 1.5 A (TWI) | Test pad TP1 |
| BAT_IN | cell | J3 | | before reverse-polarity FET |
| BAT_P | 3.0-4.35 V | cell after Q1, Q2, F1 | ~1 A (XIAO + charge + boost) | XIAO BAT+ pad, boost input, TP2 |
| 3V3 | 3.3 V | module TPS628438 buck (VSYS) | 600 mA (Seeed), we use < 5 mA | LED, pull-ups; TP3 |
| VM | 4.69 V (4.60-4.78) or 6.27 V (6.15-6.39) | TPS61089 (SW3) | 588 mA combined chop limit | 0 V when lights are off (Q3 load switch) |
| ISNS | 2 V/A of boost input | INA180A3 on the switched rail | | D10/A4; 0 µA when off |
| Strings | PWM of VM | DRV8833 | 588 mA combined (466-714), shared sense | typical 3xAA string ~106 mA |

The XIAO is **reflowed flat** on the carrier: 14 castellated edge pads, 9 half-pitch castellations and 23 underside
pads (battery, SHPHLD, SWD, extra GPIO, exposed GND). Its USB-C sits on the board's left end (the receptacle
overhangs by ~1.5 mm); its RF end with the IPEX4 antenna connector faces the rest of the board under a copper keep-out.

## 3. Schematic walkthrough

![Schematic](renders/schematic.png)

### 3.1 Battery input (J3, Q1, U6, R1, C6, Q2, F1, C9)
- **J3**: JST B2B-PH-SM4-TB (vertical top entry, C160352); pin 1 = −, pin 2 = + (silk). Same part as v0.3.
- **Q1 AO3401A, reverse polarity, gate driven from the cell** (AI review P1): drain to the connector, source to
  BAT_RP. Its gate is pulled low by **Q5 AO3400A** only while the cell itself is the right way round (Q5's gate from
  BAT_IN through R23 1 MΩ, R24 10 MΩ to GND); otherwise **R22 10 MΩ** holds Q1's gate at its source. A correct cell
  enhances Q1 (Vgs ≈ −Vcell, ~60 mΩ, conducts the charge current backwards too). A reversed or missing cell leaves Q1
  off **even with USB powering the board side** (v0.4 had Q1's gate on GND, so a charger-held BAT_P turned it on into a
  reversed cell). With no cell, J3 is no longer live. Cost ~0.7 µA standby (the 10M/1M/10M bias). Sim: reversed
  −3.7/−8.4 V and "reversed + USB at 4.2 V": < 1 µA in the cell, 0 V on BAT_P without USB.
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
- **F1 1206L200/6NR PTC** (2 A hold, 3.5 A trip, 6 V, C19078715; was 1.5 A, AI review P4) after the OVP, so it never
  sees more than a 1S cell. Worst case: 6.3 V, both outputs at the trip, 3.0 V cell ≈ 1.4 A + XIAO; the firmware
  input budget is **≤ 1.0 A** (ISNS, section 9), so the PTC has ~2x margin at 25 °C and still > 1.3x when derated warm.
  Charge current flows through it too (≤ 0.5 A recommended).
- **C9 10 µF** at the XIAO BAT+ pad. The module has its own capacitance on VBAT.
- The cell must have a **protection PCM** (over-discharge, short): the TPS61089 runs down to its 2.7 V minimum input and the strings are fed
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

### 3.4 Light-voltage boost (Q3, Q4, R19, R20, U8, U2 TPS61089, L1, SW3, ...)
- **Why a new boost:** the TPS61023 stops at 5.5 V. 4xAA strings (e.g. a 3 m 90-LED anti-parallel strip with an
  8-function remote) need ~6 V. **TPS61089RNRR** (TI, C165129, 14 k in stock, US$0.62 @100): synchronous, 2.7-12 V in,
  4.5-12.6 V out, VQFN-HR 2 x 2.5 mm, PFM at light load, 1 µA shutdown, 100 µA Iq while running, adjustable peak current
  limit and frequency. Rejected: TPS61022/TPS61023/SY7088/SGM66099 (5.5 V max), TPS61088 (3.6 x 4.6 mm, 10 A, overkill),
  TPS61085/MT3608 (non-synchronous: an extra Schottky, ~5 % less efficient, 70-100 µA), JLC has no basic/preferred part
  in this class (all extended).
- **Load switch Q3/Q4 (AO3401A + 2N7002, R19 1 MΩ):** a synchronous boost without true disconnect passes the cell to VM
  through its high-side body diode when off; VM would then feed the divider (~12 µA), the DRV8833 sleep current and the
  ESD/TVS. Q3 cuts BAT_P from the boost whenever BOOST_EN is low, so VM = 0 V and the boost costs ~0 µA when the lights
  are off. On: 60 mΩ.
- **Current sense R20 + U8 (20 mΩ 1 %, INA180A3, 100 V/V → 2 V/A, ISNS on D10/A4 via 1k/100 nF):** see 3.7.
- **Settings:** f_SW ≈ 1 MHz (R13 143k, FSW to SW), peak current limit 1 030 000 / R14 = 3.1 A (L1 FNR4030S 2.2 µH,
  3.2 A rated / 5.8 A sat; worst inductor peak ≈ 1.8 A at 3.0 V in, 6.3 V / 0.6 A out), VCC 4.7 µF, BOOT 100 nF,
  C1 10 µF in, C7/C2/C8 3 x 10 µF 25 V out (≈ 18 µF at 6.3 V) + C3 100 nF.
- **Loop compensation** (TI eq. 17-19, fc ≈ 15 kHz < RHPZ/5 = 28 kHz at 3.0 V in, 6.3 V / 0.6 A out): R15 8.2k,
  C12 10 nF, C13 22 pF. Not simulated (behavioural model): **check on the first board** (load step 0 → 300 mA).
- **Output voltage:** VOUT = 1.212 V x (1 + R11 / R_bottom), R11 430k.
  SW3 OFF: R_bottom = R12 150k → **4.69 V** (VREF 1.188-1.236 V: 4.59-4.78 V). SW3 ON: R12 ∥ R16 (330k) = 103k →
  **6.27 V** (6.15-6.39 V). Divider current ~12 µA while lit only.
- **TVS D4 SMF7.0A** (7.0 V standoff, 7.78 V min breakdown, 12 V clamp at full surge) replaces the SMF5.0A, which would
  conduct at 6.3 V. DRV8833 VM max 10.8 V (abs 11.8 V). Output caps are 25 V parts.
- Loss (estimate): ~0.1 W at 2 x 110 mA / 4.7 V; ~0.25 W in the worst case (6.3 V, both bridges at the trip,
  3.0 V cell: 1.4 A in).

### 3.4a Light voltage selection: why a hardware switch
**SW3** is a **2-position** recessed slide DIP (KingTek DSHP02TSGER, C3293142, 20 k in stock; KiCad's own
`SW_DIP_SPSTx02_Slide_KingTek_DSHP02TS_W7.62mm_P1.27mm` footprint), both poles switched together by the user, labelled "LIGHT VOLTAGE", "3xAA" / "4xAA", "OFF" / "ON" on top and "LIGHT VOLTAGE (set both levers) OFF = 3xAA lights ON = 4xAA" on the back (DESIGN.md "Silkscreen and naming").
- It sets the voltage for **both outputs** (one boost), so both strings must be the same type.
- Hardware, not firmware: a 3xAA string at 6.3 V draws ~3x its normal current (12 Ω built in, LEDs at 2.7-3.1 V).
  A setting in HA or a bad OTA must never be able to do that. The DIP defaults to OFF (4.7 V, safe for every 3xAA/2xAA
  string) and needs a pen to change.
- **Pole 1** (pins 1-4) grounds R16 = 6.3 V. **Pole 2** (pins 2-3) is a separate contact from D9 to GND (AI review
  V1): the sense is galvanically separate from FB, so no GPIO state can select 6.3 V, there is no GPIO trace on the
  high-impedance FB node, and the firmware can read it at any time (pull-up on D9, low = ON), also while lit.
- Both poles are flipped together by the slider pair; if a user sets only one, the firmware sees the mismatch only
  indirectly (ISNS / string current), so the silk says "both".

### 3.5 String driver (U1 DRV8833, R17/R18, C4, C5, R3, D7/D8, J4)
- VM 4.69 V or 6.27 V (SW3); VCP 10 nF to VM (C4), VINT 2.2 µF (C5), nSLEEP pulled down (R3, off through boot), nFAULT open drain.
- **Current chopping on one shared sense node** (AI review D1-D3): AISEN and BISEN are one net (ISEN) to R17 ∥ R18
  (2x 0.68 Ω 1 % **1206 0.5 W**, RL12FTNR680, C188074) = 0.34 Ω: I_trip = 200 mV (160-240) / 0.34 Ω = **588 mA combined
  (466-714 mA)**, 50 kHz cycle. Both bridges see the same voltage and chop together, so the sourcing high side always
  switches off: 2x 2-wire, parallel and **3-wire** strings are all protected (with separate sense resistors a 3-wire
  string ran unlimited). The chopper is fault protection (fold-back with LED loads), the per-string limit is firmware
  (duty caps + ISNS budget). Fold-back loss in the 0.5 W parts stays < 0.2 W each.
- DRV8833 conduction: HS + LS ≈ 360 mΩ: 0.59² x 0.36 ≈ 125 mW at the combined trip (est. +5 °C on 2x3 thermal vias).
- **D7/D8 BAV99S** (dual series steering diodes, 6.3 V operation is fine: 70 V reverse) steer A1 A2 B1 B2 to VM/GND
  (ESD from the string wires); **D4 SMF7.0A** on VM absorbs it. The SRV05-4
  of the earlier layout has a 5 V internal clamp that would conduct at 6.3 V.
- At VM 6.27 V the current limit still holds: a resistorless string is chopped to 320 mA average (2085 mA without).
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

### 3.7 Fuel gauge: why a current sense, and its error budget
The nPM1300 fuel gauge only counts current through its own battery path. The XIAO nRF54LM20A exposes **no VSYS or
other PMIC rail** (checked against Seeed's board netlist: only BAT+, VBUS, 3V3, GND, SHPHLD), so the boost can only take
its input from the cell side. Even if VSYS were available, the worst case (6.3 V, both outputs at the trip,
3.0 V cell) needs ~1.4 A at the boost input, at the nPM1300's typical battery-current limit (1.46 A, not a guaranteed
minimum), plus the XIAO itself. So the boost stays on the cell node and its current is measured instead:
- R20 20 mΩ (1 %) in the boost input after the load switch, U8 INA180A3 (gain 100) powered from the switched rail
  (0 µA when off), output 2 V/A into D10/A4 through 1 kΩ / 100 nF (averages the 4 kHz PWM ripple).
- The firmware samples ISNS (e.g. 10 Hz while lit), integrates the charge and subtracts it from the gauge
  (nPM1300 fuel-gauge library: feed it as an extra load, or correct the state of charge directly).
- **Error budget** (per reading, typ/max): INA180A3 gain ±1 %, offset ±150 µV max = ±7.5 mA, shunt ±1 %, SAADC
  ±1-2 % → **±(3-4 % + 7.5 mA)** of the string input current. Example: 6 h at 150 mA = 0.90 Ah, error ±0.04-0.08 Ah
  (2-4 % of a 2000 mAh cell). Without the sense the gauge would miss the whole 0.90 Ah and correct only from the
  voltage curve.
- Alternative considered: estimate the current from PWM duty, VM and a per-string calibration (±20 % or worse, and
  wrong for 8-function effects). Rejected.

## 4. Pin map

| XIAO | nRF54LM20A | Net | Direction | Use |
|---|---|---|---|---|
| D0 | P1.00 | PAIR_BTN | in, pull-up | PAIR button |
| D1 | P1.31 | STATUS_LED | out | red LED, active high |
| D2 | P1.30 | BOOST_EN | out | Q3 boost-input load switch via Q4 (R10 pull-down; 10 ms soft turn-on R25/C17) |
| D3 | P1.29 | AIN1 | PWM | bridge A |
| D4 | P1.03 | AIN2 | PWM | bridge A |
| D5 | P1.07 | BIN2 | PWM | bridge B |
| D6 | P1.08 | BIN1 | PWM | bridge B |
| D7 | P1.09 | PWR_BTN | in, pull-up | POWER press (via D1) |
| D8 | P1.04 / A6 | NTC_SENSE | analog | cell NTC |
| D9 | P1.05 | VSEL | in, pull-up | LIGHT VOLTAGE switch pole 2, separate sense contact (low = ON = 6.3 V), read any time |
| D10 | P1.06 / A4 | ISNS | analog | boost input current, 2 V/A |
| D20 pad 24 | P0.01 | nFAULT | in, pull-up | DRV8833 fault |
| D21 pad 25 | P0.02 | nSLEEP | out | DRV8833 enable (R3 pull-down) |
| D22 pad 26 | P0.03 | BST_ON | out | TPS61089 EN, own GPIO (R26 pull-down) |
| D25 pad 29 | P3.09 | NTC_EN | out | NTC divider supply |
| pad 43 | nPM1300 | SHPHLD | | POWER button |
| pad 40 / 41 | nPM1300 VBAT | BAT_P / GND | | cell |
| pads 32 / 33 / 34 | nRF54 | SWDIO / SWCLK / nRESET | | bottom test pads (DIO, CLK, RST) |
| pin 12 / 14 | | 3V3 / VBUS | | bottom test pads (3V3, 5V) |

Unused: D11-D18 (underside), D19, D23/D24, D26/D27 (P0.04/P0.05 = GRTC avoided), NFC, SAMD11 pads. Unused underside pads are
soldered to isolated carrier pads.

## 5. Layout

| Top | Bottom |
|---|---|
| ![top](renders/board-top.png) | ![bottom](renders/board-bottom.png) |

![Iso](renders/board-iso.png)

### 5.1 Layer stack (JLC standard 4-layer, JLC04161H-7628, 1.6 mm)

| Layer | Use | Thickness |
|---|---|---|
| L1 F.Cu | parts + signals, GND fill | 35 µm (1 oz) |
| prepreg 7628 | εr 4.4 | 0.2104 mm |
| L2 In1.Cu | **solid GND** (only the RF keep-out cut out) | 15.2 µm (0.5 oz) |
| core | FR4 | 1.065 mm |
| L3 In2.Cu | power: **BOOST_IN** island (R20 → L1/C1/VIN) and **VM** island (boost out → DRV8833, ESD), GND fill elsewhere | 15.2 µm |
| prepreg 7628 | εr 4.4 | 0.2104 mm |
| L4 B.Cu | signals, GND fill | 35 µm |

ENIG, black mask, white silk. Rules: 0.15 mm track/space, 0.3/0.6 mm vias (all through), 0.3 mm copper to edge.
Every GND pad has its own via into L2 (58 fan-out vias; two GND pads in the crowded battery chain reach L2 through
the L1 GND pour), the DRV8833 pad has 2x3 thermal vias, the TPS61089 GND pin and output caps have three vias, and 11
GND stitching vias sit along the edge and around the boost where the strip leaves room. L3 also carries six short runs
Freerouting needed on the 24 mm strip (DESIGN.md "Decisions"): nFAULT, SHPHLD, PWR_BTN, BST_G, BOUT2 (0.6 mm) and the
BAT_P feed to the XIAO (0.6 / 0.4 mm); the VM and BOOST_IN islands were blocked to it.

**2 or 4 layers?** 4. Even the 58 x 36 mm square (branch `v0.4-square`) would only route on 2 layers but only with the bottom as a broken GND
pour under the boost and DRV8833. The 4-layer stack gives the boost loop an unbroken GND plane right under L1
(0.21 mm away), puts the 1.4 A paths (BOOST_IN, VM) on L3 islands instead of long top-side tracks, and routed
cleanly; the 60 x 24 mm strip needs the 4 layers anyway. **Cost delta** (JLC price list, estimate made for the 58 x 36 mm
square, not a quote; the strip is 31 % smaller, 1.6 mm, ENIG adds the same to both):
5 boards ≈ US$2 (2-layer) vs ≈ US$7-8 (4-layer), **+≈ US$5-6 per order (≈ +US$1.1 per board)**; 100 boards ≈ US$15
vs ≈ US$45, **+≈ US$0.30 per board**. Check JLC's live quote before ordering.

### 5.2 Floor plan (60.0 x 24.0 mm strip, within the 60 x 38 mm cell it stacks on)
- **Left end**: XIAO flat (x 0-21, y 0.8-18.6), USB-C flush with the left edge. Below it, in a 5 mm band: the bottom-left
  M2 hole, PAIR (SW2), POWER (SW1) and the button-sense diode D1, with their labels between them.
- **Antenna end**: all-layer copper keep-out (tracks, vias, pours, both planes) at x 17-23, y 6.7-13.1 around the
  IPEX4 connector. **Keep-out, not a notch**: this XIAO has no chip or PCB antenna (its only antenna path is the
  IPEX4 connector to an external antenna), so there is nothing to overhang. The copper-free strip carries the
  BATTERY labels.
- **Battery column (x 22-32)**: vertical JST-PH J3 on the top edge; **the cell's lead comes up past the top long edge**
  into it. Below it the battery chain (Q1/Q5 polarity, U6/Q2 OVP, F1 PTC, C9) and the status LED.
- **Boost column (x 32-44)**: TPS61089 + L1 + caps at the top, the FB divider and COMP network under U2; boost load
  switch + sense (Q3, Q4, R20, U8) below it.
- **Driver column (x 44-53)**: sense resistors R17/R18, VM TVS D4 + bulk C8 and ESD D8 above the DRV8833, the LIGHT
  VOLTAGE DIP (recessed, top side) below it; ESD D7 under the terminal.
- **Right end**: the 4-pole terminal on the right edge (B2 B1 A2 A1 top to bottom), M2 holes in both right corners.
- The four DRV8833 inputs leave the XIAO's bottom row through vias just inside the module edge and run as four B.Cu
  lanes under the module and the battery chain (pre-routed), in the order of U1's pins.

### 5.3 Boost layout (TPS61089 datasheet rules)
- SW node: L1 pad → U2 SW pin, 1.0 mm wide, 2 mm long, top layer; boot cap C11 directly on BOOT/SW.
- Output loop: C7 and C2 (10 µF 0805) stand on U2's VOUT (pin 6) and GND (pin 5) pins, ~1.5 mm loop on L1 over unbroken
  L2 GND, three GND vias at the caps; VM leaves through two vias into the L3 VM island.
- Input: C1 on L1's input pad; VIN pin to the L3 BOOST_IN island through its own via.
- FB divider R12/R11/R16 in a row right under U2's FB pin with all FB pads on top (0.2 mm, 3 mm); COMP network (R15,
  C12, C13) next to it; both away from SW and L1. The FB node has no GPIO trace (SW3 pole 2 senses separately).
- Kelvin sense: U8 IN+/IN- sit directly above R20's pads; the sense tracks leave the pads separately from the power path.

### 5.4 Routing
Pre-routes (`build_pcb.py` PREROUTE: boost loop, FB/COMP, kelvin), per-pad plane fan-out vias, then Freerouting 2.1
on the signal nets only (plane nets removed from the DSN, pours removed during routing) with a second pass on the
routed board (two passes). The import is checked (every multi-pin signal net of the DSN has wiring in the SES);
two gaps the sessions left (an AIN1 lane joint, D7's second VM pin) are closed with explicit waypoints
(`finish_pcb.py` FIXES). Result: DRC 0 violations, 0 unconnected, schematic parity, ERC 0. Pin map unchanged.

- **Test points** (bottom, 1 mm pads): GND, 3V3, SWDIO, SWCLK, RST, 5V under the XIAO's USB end (pogo-pin jig);
  BAT, VM, NTC near their parts. Silk names each by function.
- **Mechanical**: 60.0 x 24.0 mm, 1 mm corner radius; 3x M2 at (57.6, 1.9), (57.6, 22.1), (2.4, 22.1) (mm from the
  top-left corner, top view); J3 top entry on the top edge (x 22-32); terminal on the right edge; buttons and DIP
  top-actuated. The v0.3 case does not fit (new outline).

## 6. BOM

Prices: JLC/LCSC API, 2026-12-07, unit price at the break for 5 and 100 boards. The XIAO is listed at Seeed's US$9.90.

| Ref | Value | Package | LCSC | JLC | Qty | @5 | @100 |
|---|---|---|---|---|---|---|---|
| C1, C2, C7, C8, C9 | 10uF 25V | 0805 | C15850 | basic | 5 | $0.0222 | $0.0168 |
| C3, C6, C11, C15, C16, C17 | 100nF | 0402 | C1525 | basic | 6 | $0.0021 | $0.0021 |
| C4, C12 | 10nF 50V | 0402 | C15195 | basic | 2 | $0.0038 | $0.0038 |
| C5 | 2.2uF | 0402 | C12530 | basic | 1 | $0.0050 | $0.0050 |
| C10 | 4.7uF 16V | 0603 | C19666 | basic | 1 | $0.0138 | $0.0104 |
| C13 | 22pF | 0402 | C1555 | basic | 1 | $0.0017 | $0.0017 |
| D1 | 1N4148WS | SOD-323 | C2128 | basic | 1 | $0.0097 | $0.0097 |
| D2 | RED | 0603 | C2286 | basic | 1 | $0.0077 | $0.0077 |
| D4 | SMF7.0A | SOD-123F | C707468 | extended | 1 | $0.0323 | $0.0323 |
| D7, D8 | BAV99S | SOT-363 | C68987 | extended | 2 | $0.0433 | $0.0345 |
| F1 | 2A PTC 6V | 1206 | C19078715 | extended | 1 | $0.0430 | $0.0359 |
| J3 | BAT JST-PH | JST-PH vert. SMD | C160352 | extended | 1 | $0.2061 | $0.1647 |
| J4 | STRINGS B2 B1 A2 A1 | 2.54 mm 4P | C918122 | extended | 1 | $0.4587 | $0.2802 |
| L1 | 2.2uH 3.2A | 4x4 mm | C167869 | extended | 1 | $0.0543 | $0.0435 |
| MOD1 | Seeed XIAO nRF54LM20A | castellated SMD | (consigned) | - | 1 | $9.9000 | $9.9000 |
| Q1, Q2, Q3 | AO3401A | SOT-23 | C15127 | basic | 3 | $0.0793 | $0.0539 |
| Q4 | 2N7002 | SOT-23 | C8545 | basic | 1 | $0.0151 | $0.0151 |
| Q5 | AO3400A | SOT-23 | C20917 | basic | 1 | $0.0785 | $0.0621 |
| R1, R19, R23 | 1M | 0402 | C26083 | basic | 3 | $0.0010 | $0.0010 |
| R2 | 10k | 0402 | C25744 | basic | 1 | $0.0010 | $0.0010 |
| R3, R10, R25, R26 | 100k | 0402 | C25741 | basic | 4 | $0.0010 | $0.0010 |
| R7, R21 | 1k | 0402 | C11702 | basic | 2 | $0.0010 | $0.0010 |
| R11 | 430k | 0402 | C25786 | extended | 1 | $0.0016 | $0.0016 |
| R12 | 150k | 0402 | C25755 | preferred | 1 | $0.0011 | $0.0011 |
| R13 | 143k | 0402 | C82292 | extended | 1 | $0.0014 | $0.0011 |
| R14, R16 | 330k | 0402 | C25778 | preferred | 2 | $0.0013 | $0.0013 |
| R15 | 8.2k | 0402 | C25924 | preferred | 1 | $0.0012 | $0.0012 |
| R17, R18 | 0R68 1% 1206 500mW | 1206 | C188074 | extended | 2 | $0.0150 | $0.0150 |
| R20 | 20m 1% 0805 | 0805 | C22450687 | extended | 1 | $0.0553 | $0.0451 |
| R22, R24 | 10M | 0402 | C26082 | preferred | 2 | $0.0012 | $0.0012 |
| SW1 | POWER (SHPHLD) | 4.2x3.2 mm | C221895 | extended | 1 | $0.3745 | $0.2681 |
| SW2 | PAIR | 4.2x3.2 mm | C221895 | extended | 1 | $0.3745 | $0.2681 |
| SW3 | LIGHT VOLTAGE 4.7 / 6.3 | 2-pos DIP | C3293142 | extended | 1 | $0.5128 | $0.3981 |
| TH1 | 10k B3380 | 0402 | C77131 | extended | 1 | $0.0158 | $0.0158 |
| U1 | DRV8833PWPR | HTSSOP-16 | C50506 | extended | 1 | $1.5809 | $1.0780 |
| U2 | TPS61089RNRR | VQFN-HR 2x2.5 | C165129 | extended | 1 | $0.9764 | $0.6242 |
| U6 | XC61CC4502MR (4.5 V) | SOT-23 | C5448480 | extended | 1 | $0.2237 | $0.1782 |
| U8 | INA180A3IDBVR | SOT-23-5 | C122882 | extended | 1 | $0.2399 | $0.1847 |

| Per board, parts only | @5 boards | @100 boards |
|---|---|---|
| Carrier parts (59, JLC-assembled) | US$5.79 | US$4.11 |
| + XIAO nRF54LM20A | US$9.90 | US$9.90 |
| **Total** | **US$15.69** | **US$14.01** |

Not included: PCB, assembly and extended-part feeder fees (18 extended lines), shipping. The XIAO is not stocked on
tape-and-reel at JLC (placeholder C9900313316, 0 stock); Seeed Fusion OPL availability is an open question.

## 7. Simulations (ngspice, `sim/`, run in CI)

**Battery input** (hot plug at 1 ms):

| Cell | BAT_P final | BAT_P max | Cell current | Inrush |
|---|---|---|---|---|
| 1S 3.0 / 3.7 / 4.2 / 4.35 V | = cell | = cell | load only | 41-73 mA |
| 2S 6.0 / 7.4 / 8.4 V | 0 V | 0.000 V | 1.8-2.3 µA (U6 + Q1 gate bias) | 10-15 mA (C6) |
| 1S / 2S reversed | 0 V | 0 V | 0.4 / 0.8 µA (bias resistors only) | 0 |
| 1S reversed + USB (charger holds BAT_P at 4.2 V) | 4.2 V (USB) | 4.2 V | 0.37 µA (no reverse charge) | 0 |

![OVP sim](renders/sim-ovp.png)

**Boost (TPS61089, losses estimated)**: SW3 OFF 4.656-4.684 V, SW3 ON 6.236-6.263 V over 3.0-4.2 V in and 50-600 mA
out. Efficiency at 3.7 V in: 94.7 % / 93.9 % (OFF, 100 / 300 mA), 94.2 % / 93.2 % (ON); worst 88 % (3.0 V in,
6.3 V / 600 mA). Resistorless string at VM 6.27 V: 320 mA average with the shared 2x 0R68 limit, 2085 mA without.

![Boost sim](renders/sim-boost.png)


**String current and limit**: a typical 3xAA string (30 LEDs, 12 Ω + 4 Ω) draws 110 mA at VM 4.71 V (stock box:
99-116 mA). A resistor-less string is chopped to 168 mA average (1087 mA without the sense resistors; shared 0.34 Ω node, 588 mA trip).

![Current limit](renders/sim-hbridge-ilimit.png)
![Stock vs board](renders/sim-stock-vs-board.png)

Models are fitted behavioural models (no vendor models); the string model is an assumption calibrated to ~100 mA at
4.5 V. CI asserts: 1S passes, 2S blocked (< 0.5 V, < 3 µA), reversed blocked (also with USB present), boost 4.6-4.8 V (OFF) and 6.1-6.5 V (ON),
efficiency > 85 % at 100 / 300 mA, trip 588 mA combined, resistorless string limited at 4.7 and 6.3 V.

## 8. Power budget (all estimates)

| State | Board | XIAO | Total | 2000 mAh cell lasts |
|---|---|---|---|---|
| OFF (ship mode) | 1.6 µA (U6 0.7 + Q1 gate bias 0.7 + leakage) | 0.33 µA (Seeed) | ~1.9 µA | self-discharge dominates |
| Lights off, Zigbee SED (poll ~7.5 s; the firmware default is 1 s, `CONFIG_SLD_POLL_OFF_MS`, which costs more) | 1.6 µA | 10-20 µA (est., to measure) | ~12-22 µA | ~10-20 years (self-discharge dominates) |
| 1 string, 100 % | | ~5 mA avg | ~150 mA (0.5 W at VM, 95 %) | ~13 h |
| 2 strings, 100 % | | ~5 mA | ~290 mA | ~7 h |
| 1 string, 50 % PWM | | ~5 mA | ~80 mA | ~25 h |

Typical evening use (6 h, one string at 50 %): ~0.5 Ah/day, so a 2000 mAh cell lasts ~4 days. Recharging 2000 mAh
at 500 mA takes ~4-5 h.

## 9. Firmware behaviour that matters to the hardware
- **Lights on** (AI review B1/B2): BOOST_EN (D2, load switch) high → wait 10 ms (Q3 ramps through R25/C17) →
  BST_ON (D22/P0.03, TPS61089 EN) high → wait ≥ 8 ms (soft start) → nSLEEP high → wait 1 ms → PWM. **Off**: inputs
  low (coast) → nSLEEP low → BST_ON low → BOOST_EN low. Never PWM with nSLEEP low.
- **Input current budget ≤ 1.0 A** (AI review P4): sample ISNS (D10, 2 V/A) every ≤ 100 ms while lit and scale the
  drive down above 1.0 A (the shared 588 mA chop limit is fault protection, not the operating limit).
- **LIGHT VOLTAGE**: D9 is SW3's separate sense pole: input with pull-up, low = 6.3 V, readable any time (poll ~1 Hz, also
  while lit). Firmware can no longer select the voltage. Shown in HA as "Light voltage" (+ "Light voltage mismatch"); the duty caps follow it.
- **Fuel gauge**: sample ISNS (D10, 2 V/A) while lit and add the integrated charge to the nPM1300 gauge (3.7).
- **Faults**: nFAULT low (OCP, TSD, UVLO) → lights off, retry with back-off, report.
- **Battery**: VBAT from the nPM1300 ADC. Lights off below 3.3 V (under load), ship mode below 3.0 V. Fuel gauge
  corrected for the string current (it bypasses the PMIC's current sense).
- **Charging** (nPM1300 over TWI): VTERM 4.2 V, ICHG ≤ 0.5 C (firmware default 500 mA = 0.25 C of 2000 mAh), VBUS limit 500 mA (1.5 A if the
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
5. XC61C SOT-23 pinout (1 VOUT, 2 VSS, 3 VIN) taken from datasheet copies. Checked 2026-12-07: LCSC lists the
   XC61CC4502MR-G at 0.7-10 V operating, so 8.4 V (2S full) is inside the operating range; the absolute maximum and
   the "MR" pin-out could not be read from an official Torex PDF here: still verify both before ordering.
13. L1 FNR4030S2R2MT: 3.2 A rated, 5.8 A Isat, 39 mΩ (LCSC listing). Boost peak at 6.3 V / 600 mA out from a 3.0 V
    cell: I_in ≈ 6.3 x 0.6 / (3.0 x 0.88) = 1.43 A, ripple ΔI = 3.0 x 0.52 / (2.2 µH x 1 MHz) ≈ 0.71 A → peak ≈ 1.8 A:
    56 % of the rated current, 31 % of Isat; the 3.1 A ILIM (±30 %) stays below Isat.
6. No hardware cut-off for over-discharge by the strings (cell PCM + firmware).
7. External antenna only; the keep-out is small.
8. Lights need a cell (no VBUS path to the boost).

9. TPS61089 loop compensation is calculated, not measured (load-step test on the first board).
10. 6.3 V with both outputs at the trip and a 3.0 V cell can take ~1.4 A + the XIAO: the 2 A PTC holds it, and the
    firmware budget is 1.0 A (ISNS).
11. SW3 is KingTek DSHP02TSGER on KiCad's own KingTek DSHP02TS footprint; LCSC's page gives only the 1.27 mm pitch (no
    land-pattern dimensions readable), so compare the footprint with the drawing in hand before ordering.
12. Mixed string types on A and B are not supported (one VM); silk + docs say so.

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
- Thermal of the DRV8833 and TPS61089 at the 588 mA combined limit at 6.3 V; the 1206 sense resistors.
- The TPS61089 compensation (R15/C12/C13) and the load switch + current-sense arrangement.
- B.Cu signal runs under the module and the GND return paths; the RF keep-out size.
- Silkscreen clarity: polarity at J3, POWER/PAIR, terminal labels.
- The string terminal choice (2.54 mm screw clamp vs push-in vs JST) for thin fairy-light wire.
- SW3 (KingTek DSHP02TSGER): which side is ON against the KingTek drawing (the silk puts ON on the right; swap the
  labels in `silk_pcb.py` if ON is on the pin-1 side), and KiCad's DSHP02TS land pattern against the drawing.
- The six inner-layer (In2.Cu / L3, 0.5 oz) runs, in particular the BAT_P feed (0.6 mm, 0.4 mm for 2.6 mm) and BOUT2
  (0.6 mm x 3.8 mm).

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
| Reviewer entry point | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/review/README.md> |
| AI design review (unverified) | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/AI-DESIGN-REVIEW-v0.4.md> |
| Test plan | <https://github.com/mrdarrengriffin/string-light-driver/blob/main/hardware/TEST-PLAN.md> |
| Generator scripts | `gen_sch.py`, `xiao_fp.py`, `build_pcb.py`, `finish_pcb.py`, `silk_pcb.py`, `export.sh` |
| v0.3 (previous) | <https://github.com/mrdarrengriffin/string-light-driver/tree/main/hardware/v0.3> |
