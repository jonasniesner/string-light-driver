# String Light Driver: ngspice simulations (v0.3: VM 4.71 V, 0R68 current limit)

Run `python3 run_sims.py`. It needs ngspice 44 and matplotlib. Netlists, data and PNG plots go to `out/`, which is
git-ignored; a copy of the plots from the run below is in `plots/`. The plots are `power_path.png`, `boost.png`, `divider.png`, `hbridge.png`, `hbridge_ilimit.png` and `stock_vs_board.png`. The tables below come from the
run on 2026-12-02.

## Models: no vendor models were used
Every model is fitted to datasheet points and lives in `models.lib`:
- **P-FETs** (AO3401A on the carrier, and the XIAO's LP0404N3T5G): level-1 MOSFET.
  - Fitted to Vth −0.9 V and Rds(on) of about 60 mΩ at −4.5 V.
  - Explicit body diode.
- **N-FET** (2N7002): level-1 MOSFET, Vth 1.6 V, about 1-2 Ω.
- **Schottky** (the XIAO's LMBR4010): diode model fitted to Vf/IR.
- **TPS61023 boost**: TI's model was not used. This is a behavioural block:
  - Regulates to VSET (4.71 V, v0.3) while EN > 1.2 V and VIN > 1.8 V; true output disconnect when off.
  - Input current = (P_out + losses) / V_in.
  - Losses are fitted to datasheet Fig. 6-1 (VOUT 5 V): 0.14 mW + c(Vin)·P_out + 0.043 Ω·I_in². This reproduces about 92.5 % at 3.0 V, 95 % at 3.6 V and 95.5 % at 4.2 V for 0.1-0.5 A.
  - The model ignores switching ripple, the light-load PFM behaviour and soft-start detail.
- **DRV8833**: TI has no public SPICE model. Behavioural model: 4 switches at 0.18 Ω each, plus body diodes.
- **XIAO ESP32-C6**: its power path from Seeed's v1.0 schematic (sheet 03 Power):
  - VBUS = 5V pin, then the LMBR4010, then the buck input.
  - LP0404 P-FET from VBAT, gate to VBUS via 100 Ω; R9 100 kΩ; the 100 nF + 1 µF + 10 µF + 1 µF caps.
  - The buck and ESP32-C6 are a constant 0.35 W load.
  - The SGM40567 is a behavioural 120 mA CC / 4.2 V CV source.
- **Light string**: 30 warm-white micro LEDs in parallel, plus 4 Ω of wire and 12 Ω built in. Calibrated to about 100 mA at 4.5 V, i.e. a typical 3xAA string.
  - **This is an assumption.** Measure your string and update `STRING` in `run_sims.py` and `models.lib`.
- **BQ24072 charger** (v0.2): behavioural block, not TI's model.
  - Input on above 4.35 V; the input FET only sources (no reverse current into VBUS).
  - OUT (VSYS) regulated to max(VBAT + 225 mV, 3.6 V) with a 475 mA input limit (USB500), so DPPM falls out naturally.
  - Charge 494 mA CC (ISET 1.8 k), 10 % precharge below 3.0 V, 10 mA below 1.8 V (short detect), CV 4.2 V; scaled back as VSYS sags.
  - Ideal-diode supplement BAT → OUT (50 mΩ); 4.3 µA from BAT with no input.
- **RT9080-33**: 3.3 V, 600 mA limit, about 0.6 Ω dropout, 2 µA Iq, no reverse current.
- **XIAO SGM6029 buck**: 3.3 V, 90 % efficient, 100 % duty, plus the high-side body diode 3V3 → +5V (the back-feed path).
- **ESP32-C6**: 100 mA constant load on 3V3 (Zigbee radio on).

## 1. Power path (`power_path.cir.in`, plot `power_path.png`)
Architecture C: XIAO 5V pin → F1 → BQ24072 → VSYS → TPS61023 (VM) and RT9080 → JP1 → XIAO 3V3. Two strings at 100 %
throughout, cell Rint 0.15 Ω. ON: USB 0-100 ms, battery 100-400 ms (1 kΩ dead host on the USB connector), USB again.
OFF: battery 0-400 ms, then USB.

| Switch ON, lights 100 % | 3.0 V cell | 3.7 V | 4.2 V |
|---|---|---|---|
| On USB: VM / VSYS / cell current | 4.70 V / 3.16 V / **121 mA charging** | 4.70 V / 3.87 V / **148 mA charging** | 4.70 V / 4.42 V / 0 (full) |
| On USB: current from the USB host | 555 mA | 520 mA | 336 mA |
| On battery: VM / VSYS / XIAO 3V3 / cell current | 4.70 / 2.78 / **2.71 V** / 510 mA | 4.70 / 3.54 / 3.29 V / 412 mA | 4.70 / 4.07 / 3.30 V / 370 mA |
| Plug/unplug: VM min / 3V3 min-max | 4.70 V / 2.71-3.31 V | **4.70 V / 3.29-3.30 V** | 4.70 V / 3.30 V |
| Into a 1 kΩ dead host on USB (VBUS) | 1.0 µA (1 mV) | 1.0 µA | 1.0 µA |
| USB host ever sinks current? | no | no | no |

| Switch OFF | 3.0 V | 3.7 V | 4.2 V |
|---|---|---|---|
| Battery only: cell current, VSYS, 3V3 | 0 (nA), 0 V, 0 V | 0 | 0 |
| Then USB plugged: VM / cell current | 4.70 V (lights allowed by firmware only if SW_SENSE says ON) / 121 mA charging | 148 mA charging | 0 (full) |

- **One VM in every mode.** VM stays at 4.70 V on USB, on battery and through plug/unplug: no blink, one `max_power`.
- **No unplug dip.** At 3.7 V, 3V3 holds 3.29-3.30 V through both edges (VSYS just steps from VBAT+225 mV to VBAT).
- **USB-correct.** The charger only sources; the XIAO's D1 blocks the 3V3 back-feed, so a dead host sees 1 mV.
- **DPPM on USB.** USB500 caps the input at about 475 mA. With both strings at 100 %, the system takes priority and the
  cell still charges at 50-95 mA. With the lights off it charges at about 430-465 mA (section 1b).
- **Low cell.** At 3.0 V with both strings at 100 % on battery, the 3V3 rail is in RT9080 dropout (2.68 V): the C6 may
  brown out. Firmware must derate brightness below about 3.4 V (as in v0.1).

### 1a. Reversed cell (dotted in the plot)
| Reversed 3.7 V cell | Switch ON | Switch OFF |
|---|---|---|
| Battery only | 0 µA, all rails 0 V | 0 µA |
| USB plugged | VBAT_SW clamps at 0.99 V: the charger's short-circuit current (10 mA) flows through Q1 into the reversed cell. Q1 dissipates **47 mW**. VSYS collapses to 1.7 V (input-limited), 3V3 from the XIAO's own buck. | same |

- No damage path: Q1 blocks the reversed cell with the board on battery, and with USB only the charger's 10 mA
  short-detect current flows. Firmware sees VBAT_SENSE ≈ 0.5 V and should keep the lights off.

### 1b. Charge rate (USB, lights off, ESP32-C6 on Zigbee, `charge()`)
| Cell | 3.0 V | 3.7 V | 4.1 V (CV taper) |
|---|---|---|---|
| Charge current | 465 mA | **432 mA** | 309 mA |
| From USB | 547 mA | 520 mA | 397 mA |

About 4.5-5 h for a 2000 mAh cell (v0.1: 120 mA, about 17 h). The USB total includes the XIAO's own buck (about 80 mA),
which is fed from VBUS directly, outside the charger's limit.

### 1c. Idle current (`idle.cir.in`)
Battery 3.8 V, lights off (VM = 0), ESP32-C6 load excluded (firmware-dependent):

| | Model | Made of |
|---|---|---|
| Switch ON | **15.6 µA** | BQ24072 4.3 + R8 gate pull-up through SW1 3.8 + XIAO buck back-fed 2.3 + RT9080 2 + divider 1.9 + XIAO charger leak 1 (est.) |
| Switch OFF | **≈ 0** (model nA) | Q2 off; AO3401A IDSS ≤ 1 µA max (datasheet), nA typical |

R8 (1 MΩ) costs 3.8 µA only while the switch is ON; a larger value would make Q2 sensitive to Q4/Q2 leakage when OFF.

## 2. Boost (`boost.cir.in`, plot `boost.png`)
Output is 4.71 V (R11/R12 = 470 kΩ/68 kΩ; TI VREF 580-610 mV gives 4.59-4.83 V). VSYS never exceeds 4.47 V, so the boost always boosts. Battery current for one string (130 mA) and two strings (260 mA):

| Cell | 130 mA out | 260 mA out | Efficiency |
|---|---|---|---|
| 3.0 V | 219 mA | 438 mA | 93 % |
| 3.7 V | 173 mA | 346 mA | 95.5 % |
| 4.2 V | 152 mA | 303 mA | 96 % |

- Runtime on a 2000 mAh cell, two strings at 100 %: about 5.8 h, or about 5.3 h including the ESP on Wi-Fi. At 50 % PWM, about 10 h.
- Inductor peak at 3.0 V / 260 mA is about 1.1 A, against FNR3015S Isat 2.5 A. TPS61023 valley limit is 3.7 A.

## 3. Battery divider (`divider.cir`), unchanged
- Range: 1.37-2.12 V at the ADC.
- Worst-case leakage error: −54 mV on the battery.
- Settles in 120 ms after power-on, so wait at least 250 ms before the first read.
- The divider now sits after Q2, so it draws nothing when the board is OFF.

## 4. H-bridge + string (`hbridge.cir.in`)
| VM | I per string at 100 % (no sense resistor) | vs 3xAA (4.5 V) design |
|---|---|---|
| 4.95 V (v0.2 boost) | 126 mA | 1.26x |
| **4.71 V (v0.3 boost)** | 112 mA | 1.12x |
| 4.5 V (3xAA reference) | 100 mA | 1.0x |

- **v0.3: VM = 4.71 V, a fresh 3xAA pack under load**, in every mode. Firmware defaults the "3xAA" string profile to
  100 % (`max_power` 1.0): full duty is stock new-battery brightness (section 6). DRV8833 loss is below 5 mW per bridge.

## 5. Current limit (v0.3, `hbridge_ilimit.cir.in`)
DRV8833 chopping modelled behaviourally: 50 kHz cycle, 3.75 µs blanking, trip at V(xISEN) > 200 mV (160/240 mV
corners), slow decay to the next cycle; **R_ISEN = 0.68 Ω** (I_trip 294 mA, 235-353 mA); VM 4.71 V; firmware PWM
4 kHz. Plot: `plots/hbridge_ilimit.png`.

| String | xISEN to GND | R_ISEN 0.68 Ω (v0.3) |
|---|---|---|
| 3xAA, 12 Ω built in, 100 % | 112 mA | 106-108 mA (never limited; the 0.68 Ω drop costs ~5 %) |
| 2xAA-type, no resistor, 100 % | **1088 mA** (5.1 W from VM) | **143 mA** (0.68 W): ~1.3 A for 3.75 µs of each 20 µs |
| 2xAA-type, no resistor, 50 % | 544 mA | 74 mA |

- The limit is a **safety net**: at 294 mA it never touches a normal 3xAA string (20-150 mA).
- With a resistorless string the current passes the trip inside the blanking time, so the average is set by the
  blanking (3.75/20), not by V_TRIP: the 160/200/240 mV corners give the same result. Peaks (~1.3 A) stay under OCP
  (2 A min). So the limit makes a resistorless string safe, not well-dimmed: the firmware "2xAA" profile caps the duty.

## 6. Brightness vs stock (`stock_vs_board()`, plot `plots/stock_vs_board.png`)
The typical 3xAA string (section 4 model) on its own battery box, against the board at 100 % duty. Stock box: alkaline
3xAA at 4.5-4.8 V open circuit with 0.6 Ω in series (3x 0.15 Ω cells + contacts and switch). Board: VM through the
DRV8833 (0.36 Ω) and R_ISEN 0.68 Ω, VM at the TI VREF corners.

| Source | String current | vs a brand-new pack |
|---|---|---|
| Stock, fresh 3xAA (4.8 V) | 116 mA | 100 % |
| Stock, 3xAA at 4.65 V | 108 mA | 93 % |
| Stock, settled 3xAA (4.5 V) | 99 mA | 85 % |
| Board, VM 4.59 V (VREF min) | 100 mA | 86 % |
| **Board, VM 4.71 V (typ)** | **106 mA** | **91 %** |
| Board, VM 4.83 V (VREF max) | 113 mA | 97 % |

- At 100 % the board sits between a brand-new pack and one a few hours in, and it **stays there** as the LiPo drains
  (stock dims as the AAs sag). A 9 % current difference is about 4 % in perceived brightness.
- The resistorless 2xAA-type string at the same VM is the case section 5 covers: the firmware "2xAA" profile caps its duty.

## What can't be simulated here
- **Firmware**: effects, PWM, sleep, and the BOOST_CTL/nSLEEP sequencing.
- **RF/antenna** detuning by the carrier and case, EMC/UKCA.
- **Thermal**, beyond the loss estimates above.
- **Real IC dynamics**: boost loop stability, ripple and soft-start; charger and buck internals; C6 brown-out.
- **Physical effects**: USB cable inductance, hot-plug inrush, switch bounce, PCB parasitics.
- **The 3V3 injection into the real XIAO** (SGM6029 behaviour when back-fed, PSM/100 % mode): modelled as a body diode only. Bench-verify (REVIEW.md).
- **A real string's** I-V curve.
