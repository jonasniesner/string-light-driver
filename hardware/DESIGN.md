# String Light Driver PCB v0.4 (XIAO nRF54LM20A, soldered flat)

**58.0 x 36.0 mm** (the footprint of the 60 x 38 x 8 mm 1S LiPo it stacks on), **4 layers** (JLC04161H-7628, 1.6 mm:
L1 parts + signals, L2 solid GND, L3 VM / boost-input islands + GND, L4 signals + GND), black mask, **4x M2** (one per
corner). A Seeed **XIAO nRF54LM20A is reflowed flat** in the top-left corner as a castellated SMD module (edge pads +
underside pads), its **USB-C flush with the left edge** and its **RF/IPEX end facing the rest of the board** under an
all-layer copper keep-out; the string terminal is on the right edge. Layout details and the layer stack:
[`SPEC.md`](SPEC.md) section 5. The XIAO's own **nPM1300** PMIC charges the cell, makes 3.3 V and is the fuel
gauge, so v0.3's charger, LDO and battery divider are gone. The full review package (requirements, calculations,
budgets, risks, what to check) is [`SPEC.md`](SPEC.md) / [`SPEC.pdf`](SPEC.pdf). v0.3 (the prototypes ordered from
JLCPCB) is unchanged in [`v0.3/`](v0.3/).

```
 LiPo JST-PH ─► Q1 AO3401A ─BAT_RP─► Q2 AO3401A ─► F1 2 A PTC   ─BAT_P─┬─► XIAO pad BAT+ (nPM1300 VBAT: charge, 3V3, gauge)
 (1S only)      reverse pol.   │      2S/OVP cut-off                   │
                               └ U6 XC61CC4502 (4.5 V) ─R1/C6─► Q2 gate └─► Q3 ─ R20 ─► U2 TPS61089 4.69/6.27 V (SW3) ─VM─► U1 DRV8833
                                                                              D4 SMF7.0A               xISEN 0R68 (294 mA)
 XIAO USB-C ─ nPM1300 VBUS (on the module)                                                 A1 A2 B1 B2 (D7/D8 BAV99S)
 SW1 POWER ─ SHPHLD pad (ship mode wake; D1 -> D7 lets firmware see presses)   SW2 PAIR ─ D0   TH1 NTC ─ D8/A6
```

## Research (sources)
- Seeed wiki, [XIAO nRF54LM20A getting started](https://wiki.seeedstudio.com/xiao_nrf54lm20a_getting_started/): pin map,
  nPM1300, ~4.76 µA System OFF, 0.33 µA ship mode, RGB LED P1.22-24, user button P0.09, **IPEX4 connector for an
  external antenna**, 21 x 17.8 mm.
- Seeed's design files (downloaded, parsed, not redistributed): [V1.0 KiCad SCH+PCB](https://files.seeedstudio.com/wiki/XIAO_nRF54LM20A/getting_start/RES/XIAO_nRF54LM20A_V1.0_SCH&PCB_260508.zip),
  [schematic PDF](https://files.seeedstudio.com/wiki/XIAO_nRF54LM20A/getting_start/RES/XIAO_nRF54LM20A_Schematic.pdf),
  [XIAO SMD footprints](https://files.seeedstudio.com/wiki/XIAO-KiCad-Library/New_XIAO_Series_Footprints.zip) (`XIAO-nRF54LM20A-SMD`).
  From the board netlist: every pad's net (table in `xiao_fp.py`); USB-C → TPS22916 load switch → **VBUS pin 14** →
  nPM1300 VBUS; nPM1300 VSYS → TPS628438 buck (600 mA) → **3V3 pin 12** (output only); nPM1300 BUCK → the SoC;
  battery **TP9 = BAT+ (pad 40), TP10 = GND (41)**; **SHPHLD (43)** + GND (42) and NFC1/2 (44/45) at the RF end;
  nRF54 SWDIO/SWCLK/nRESET = pads 32/33/34 (+ GND 35) at the USB end; SAMD11 debugger pads 36-38; 3V3 pad 39; D11-D18
  (P3.00-P3.07) = pads 15-22; half-pitch castellations D19-D27 (P0.00-P0.05, P3.09-P3.11) = pads 23-31; three
  mask openings under the SoC = exposed GND (pad 46). The only antenna is ANT2, an IPEX4 (MHF4) connector at the
  -X (RF) end; there is no chip/PCB antenna on this board, so the keep-out protects the RF path and leaves room for the
  cable. 6-layer, 1.6 mm module.
- Nordic [nPM1300 product specification](https://docs.nordicsemi.com/bundle/ps_npm1300/page/product_overview.html-system-desc):
  VBUS 4.0-5.5 V, tolerates 22 V transients, VBUS OVP; VBUS input limit 100 mA default (up to 1500 mA, set over TWI);
  JEITA linear charger with power-path (VTERM up to 4.45 V; charge current set over TWI, 800 mA max per Nordic's product brief, not re-checked here); ship + hibernate modes
  left by pulling SHPHLD low (push button to GND) or by VBUS; SHPHLD timing must be configured before entering ship mode
  ([Nordic: ship/hibernate](https://docs.nordicsemi.com/r/rB10PbOjrqd7xv9UvDPlFQ/7hZoiNpyDsUxWMXUhGjJsA),
  [DevZone: SHPHLD exit issue](https://devzone.nordicsemi.com/f/nordic-q-a/123944/npm1300-does-not-exit-ship-hold-mode-when-shphld-button-pressed-or-vbus-connected/553745)).
- Price/variants: [CNX Software](https://www.cnx-software.com/2026/06/30/xiao-nrf54lm20a-sense-board-enables-ultra-low-power-bluetooth-6-0-matter-thread-zigbee-or-2-4-ghz-proprietary-applications/):
  US$9.90 (base), US$15.90 (Sense). Seeed also sells a [Pre-Soldered](https://www.seeedstudio.com/Seeed-Studio-XIAO-nRF54LM20A-Pre-Soldered-p-6843.html)
  version (headers: not for this board). **Tape-and-reel / Seeed Fusion OPL: not found** at the time of writing; JLC
  lists only a placeholder `XIAO-nRF54LM20A` (C9900313316, no stock), so v0.4 assumes the XIAO is consigned or
  hand-soldered after JLC assembly (open question 1).
- [Torex XC61C datasheet](https://www.farnell.com/datasheets/578767.pdf): CMOS-output detector, VDF 4.5 V ±2 %, ~5 %
  hysteresis, 0.7-10 V, ~0.7 µA, SOT-23 = 1 VOUT / 2 VSS / 3 VIN. TI TPS61023 and DRV8833 datasheets as v0.3.

## Decisions
- **Layout choice: v0.4 lives in `hardware/` (same file names as v0.3)**, so existing links to the files keep working;
  v0.3 is frozen in `v0.3/` (its scripts run there unchanged).
- **Size: 58 x 36 mm, 4 layers.** The 2-layer strips (72 x 21.3, 54 x 21.2, 64 x 21.2/24.2) were too dense to route
  cleanly once the 6.3 V boost, its load switch and current sense arrived. The board now matches the cell it stacks on
  (60 x 38 mm, board ≤ 60 x 38), which leaves room for a textbook boost layout and 4 corner holes. 4 layers rather than
  2: an unbroken GND plane right under the boost loop and the 1.4 A paths on L3 islands, for ≈ +US$1.1 per board at
  5 boards and ≈ +US$0.30 at 100 (estimate, SPEC.md 5.1). The DRV8833 stays in HTSSOP-16.
- **Antenna: keep-out, not a notch.** This XIAO has no chip/PCB antenna, only the IPEX4 connector for an external one,
  so nothing overhangs; a notch would only cut the board. Keep-out on all four layers (planes too) at x 17-23,
  y 10.25-16.65 around the IPEX connector.
- **Battery lead edge: left.** The cell's lead end lies under the left (USB) edge; its leads come up beside the left
  edge below the XIAO into the vertical JST-PH J3 (bottom-left).
- **XIAO soldered flat, our own footprint** (`xiao_fp.py`): Seeed's pad geometry, re-drawn; pad 46 trimmed 0.4 mm so it
  keeps 0.28 mm from the BAT+ and SAMD11 pads (Seeed's is 0.09-0.12 mm). The USB-C end is flush with the left edge (the
  receptacle overhangs it by ~1.5 mm); an M2 hole sits above and below it (compact 3.8 mm courtyard, M2 heads ≤ 3.8 mm).
- **Power switch = nPM1300 ship mode.** SW1 pulls SHPHLD to GND: it wakes the PMIC from ship mode (and is the
  nPM1300's hard-reset button on a long press). Firmware enters ship mode (TWI task) after a 3 s hold, seen through
  D1 (1N4148WS, SHPHLD → D7 with the internal pull-up; SHPHLD sits at VBAT so D1 is reverse-biased when released).
  OFF = XIAO 0.33 µA (Seeed) + this board ~0.9 µA; USB still wakes it and charges. The v0.3 slide switch + Q2/Q4/R8
  went: a slide switch can't wake the PMIC, and the MOSFET switch could not be OFF while charging.
  Risk: a crashed firmware can't enter ship mode; the nPM1300 long-press reset recovers it.
- **2S / overvoltage: XC61CC4502 + AO3401A** (U6, Q2). Detect 4.41-4.59 V, release ~4.73 V: every 1S cell including
  4.35 V HV passes, every 2S pack (≥ 6.0 V) is blocked. C6 (gate-source) keeps Q2 off through the detector's 30 µs
  response on a 2S hot plug; R1·C6 = 100 ms soft start for 1S. Quiescent 0.7 µA (detector), 0 in the FETs. The
  detector is rated to 10 V: 3S (12.6 V) is out of scope. Simulated (sim/SIM.md, CI-checked).
- **Reverse polarity: Q1, gate driven from the cell** (EE review P1): Q5 AO3400A pulls Q1's gate low only when BAT_IN is
  positive (R23 1M / R24 10M), R22 10M holds it off otherwise, so a reversed cell stays cut off even while USB powers
  the board side (v0.4's gate-to-GND Q1 turned on into it). Cost ~0.7 µA. Sim case "reversed + USB" in CI.
- **PTC after the OVP: 2 A hold** (1206L200/6NR, 6 V, C19078715; was 1.5 A, EE review P4): it carries XIAO + charging +
  boost and never sees 2S. Firmware input budget ≤ 1.0 A (ISNS).
- **Boost from BAT_P (the protected cell node), not from VSYS** (the module doesn't expose VSYS). On USB the nPM1300
  charges the cell and the strings draw from the same node, so the lights need a cell present. The string current
  bypasses the nPM1300 battery current sense: the fuel gauge only sees the XIAO (open question 3). Firmware cuts the
  lights at 3.3 V (nPM1300 VBAT ADC); cells **must have a protection PCM** (the TPS61023 runs down to 0.5 V).
- **Cell NTC on the carrier** (TH1 10 k + R2 10 k from P3.09, read on D8/A6): the module does not expose the
  nPM1300 NTC pin. Firmware powers the divider for a reading and disables charging outside 0-45 °C.
- **String voltage: TPS61089 boost, 4.69 V or 6.27 V by SW3** (recessed **2-position** DIP KingTek DSHP02TSGER; OFF =
  3xAA strings, default; ON = 4xAA strings; one boost, so **both outputs must be the same string type**). Pole 1 grounds
  R16 (sets 6.3 V); pole 2 is a separate contact read on D9 (EE review V1), so no GPIO state or OTA can put 6.3 V on a
  3xAA string and the FB node carries no GPIO trace. TPS61023 dropped (5.5 V max). SMF7.0A on VM (SMF5.0A would conduct
  at 6.3 V); **2x BAV99S steering-diode ESD on A1 A2 B1 B2** (to VM / GND; SRV05-4 has a 5 V clamp).
- **One shared current-sense node** (EE review D2): AISEN = BISEN → 2x 0.68 Ω 1206 0.5 W in parallel = 588 mA combined
  trip (466-714 mA). Both bridges chop together, so 3-wire strings are protected too; the per-string limit is firmware.
- **Boost load switch** Q3/Q4: the TPS61089 has no true disconnect; Q3 cuts its input when off, so VM = 0 V and the
  board idles at ~1.6 µA. **Soft turn-on** (EE review B1): R25 100k + C17 100 nF ramp Q3's gate over ~10 ms; the
  TPS61089 EN has **its own GPIO** (BST_ON on D22/P0.03, R26 pull-down), so firmware sequences load switch → 10 ms →
  EN → 8 ms → nSLEEP.
- **Fuel gauge fix: boost input current sense** (20 mΩ + INA180A3 → D10/A4, 2 V/A, ±3-4 % ± 7.5 mA). The module
  exposes no VSYS pin (Seeed netlist), and the 6.3 V worst case (~1.4 A) is at the nPM1300's typical battery-current
  limit anyway; the firmware adds the measured string charge to the gauge. Details: SPEC.md 3.7.
- **String connector: one 4-pole 2.54 mm rising-clamp screw terminal** (Dinkle DB125-2.54-4P, JLC C918122, 44 k in
  stock, Phoenix MPT 0,5 footprint), pins top to bottom B2 B1 A2 A1, wires entering at the right edge. Why not push-in:
  spring push-in terminals (WAGO 2060/250, KF141R/KF250 clones) need solid or ferruled wire; fairy-light leads are thin
  stranded or enamelled 26-28 AWG that buckles instead of opening the spring, and the cheap 2.54 mm push-in parts on JLC
  have no published drawings. A rising-clamp screw takes 26-18 AWG stranded without a ferrule and holds it. Why not
  JST-PH pigtails: every string would need a crimped plug. The 3.5 mm KF350 strip of the 72 mm board was 14 x 8.7 mm;
  this one is 11.7 x 7.3 mm.
- Buttons: C&K PTS810 (4.2 x 3.2 mm, JLC C221895, KiCad footprint SW_SPST_PTS810). The XIAO's own reset/user buttons and RGB LED are on its top face and stay
  usable; SW2 PAIR + the red status LED are for a case.

## Pin map (firmware must match)
| XIAO | nRF54LM20A | Net | Use |
|---|---|---|---|
| D0 | P1.00 | PAIR_BTN | PAIR button (pull-up, low = pressed) |
| D1 | P1.31 | STATUS_LED | red LED (R7 1k), active high |
| D2 | P1.30 | BOOST_EN | boost-input load switch Q3 (via Q4), R10 100k pull-down |
| D3 | P1.29 | AIN1 | DRV8833 bridge A PWM |
| D4 | P1.03 | AIN2 | DRV8833 bridge A PWM |
| D5 | P1.07 | BIN2 | DRV8833 bridge B PWM |
| D6 | P1.08 | BIN1 | DRV8833 bridge B PWM |
| D7 | P1.09 | PWR_BTN | POWER button sense via D1 (pull-up, low = pressed) |
| D8 | P1.04 (A6) | NTC_SENSE | cell NTC divider (ADC) |
| D9 | P1.05 | VSEL | STRING V switch, pole 2 (separate sense contact): pull-up, low = 6.3 V, read any time |
| D10 | P1.06 (A4) | ISNS | boost input current, 2 V/A |
| D20 (pad 24) | P0.01 | nFAULT | DRV8833 fault, open drain (pull-up) |
| D21 (pad 25) | P0.02 | nSLEEP | DRV8833 enable, R3 100k pull-down |
| D22 (pad 26) | P0.03 | BST_ON | TPS61089 EN, R26 100k pull-down (new: own GPIO) |
| D25 (pad 29) | P3.09 | NTC_EN | NTC divider supply (high only while reading) |
| SHPHLD (43) | nPM1300 | SHPHLD | POWER button (ship-mode wake) |
| BAT+ (40) / GND | nPM1300 VBAT | BAT_P | protected cell |
| SWDIO/SWCLK/nRESET (32-34) | | | bottom test pads (SWD) |

D11-D18, D19, D23/D24, D26/D27, NFC: unused (P0.04/P0.05 = GRTC avoided).

## Build
```
python3 xiao_fp.py && python3 xiao_standin.py      # XIAO footprint + generic 3D stand-in
python3 prices.py                                  # (network) JLC prices -> prices.json
python3 gen_sch.py && kicad-cli sch erc --severity-all string-light-driver.kicad_sch
python3 build_pcb.py      # 4-layer board: place, pre-routes (boost loop, FB/COMP, kelvin), plane fan-out vias,
                          # Freerouting on the signal nets (plane nets + pours stripped from the DSN), planes + pours
python3 build_pcb.py --second-pass   # (x2) Freerouting again on the routed board: finishes what a session dropped
python3 finish_pcb.py     # hand waypoints for the last open nets (FIXES), via move, GND stitching (edge + boost), pours
python3 silk_pcb.py       # -> string-light-driver.silk.kicad_pcb = BOARD OF RECORD (silk, black mask, wordmark polygons)
./export.sh               # DRC + parity, fab/ (Gerbers, drill, JLC BOM/CPL), renders/, GLB, schematic.pdf
python3 sim/run_sims.py && python3 sim/check_sims.py
```
CI: `.github/workflows/hardware.yml` (ERC, DRC with parity, sims + assertions, fab artifact).

## Results
- ERC 0, **DRC 0 / 0 unconnected / 0 footprint errors with schematic parity** on the board of record.
- 60 parts (59 placed by JLC + the XIAO) on 38 BOM lines; v0.3 had 47 JLC parts + a socketed XIAO.
- **BOM (parts only)**: @5 boards US$5.79 + XIAO US$9.90 = **US$15.69**; @100 US$4.11 + XIAO = **US$14.01**.
  18 lines are JLC extended parts (one-off feeder fee each per order). PCB + assembly fees extra.
- **Removed vs v0.3:** BQ24072 + ISET/ILIM/caps, RT9080 + caps, JP1, USB PTC, battery divider (R1/R2/C6), Q4/R8 +
  slide switch, PGOOD pull-up, charge LED + R, the two XIAO sockets, ALT+/- pads, the 3.5 mm KF350 strip (now a 2.54 mm
  4-pole screw terminal).
  **Added:** TPS61089 boost (4.7/6.3 V) + STRING V switch, boost load switch, current sense (INA180A3), BAV99S ESD, XC61CC detector + OVP FET + R/C, Q1 cell-polarity gate driver (Q5 + 3 R), Q3 soft start (R25/C17), 2 A battery PTC, POWER + PAIR buttons, D1, switched NTC divider.
- **Idle, board only (XIAO excluded), estimate:** ~1.6 µA in every state with the lights off (U6 0.7 µA, Q1 gate bias ~0.7 µA, TPS61023
  shutdown ~0.1 µA, FET/diode/MLCC leakage ~0.1 µA; VM = 0 V so the DRV8833, TVS and ESD draw nothing; NTC divider
  unpowered). OFF (ship mode) total ≈ 1.9 µA with the XIAO's 0.33 µA.

## Risks (review list)
| # | Risk | Severity | Mitigation / check |
|---|---|---|---|
| 1 | XIAO not available on tape-and-reel / JLC: hand placement of a 46-pad module with underside pads | High | Hot-air/hotplate with stencil; X-ray or continuity on SWD/BAT pads; ask Seeed Fusion (OPL) |
| 2 | Underside pad geometry is re-drawn from Seeed's footprint (not a Seeed drawing); pad 46 trimmed | High | Print 1:1, check with a module before ordering; compare to Seeed's `XIAO-nRF54LM20A-SMD` |
| 3 | Fuel gauge blind to string current (boost on the cell node) | Medium | Firmware: add the known string current to the gauge model or use voltage-only SoC while lit |
| 4 | Charging while lit: the load on the cell node can stop charge termination | Medium | Firmware: lights-on + USB → reduce/stop charging or accept CV hold; safety timer |
| 5 | SHPHLD pull-up assumed internal (no carrier pull-up); D1 forward drop 0.55 V on press | Medium | Measure the D7 low level and the ship-mode wake on the first board |
| 6 | XC61C SOT-23 pinout (1 VOUT, 2 VSS, 3 VIN) from datasheet copies | Medium | Check against Torex's current datasheet before ordering |
| 7 | No hardware low-voltage cut-off for the strings | Medium | Firmware cut at 3.3 V; PCM-protected cells only (silk + docs) |
| 8 | RF: external antenna only; keep-out is small; GND pour under the rest of the module | Low | Range test with the FPC antenna on the case wall |
| 9 | Lights need a cell (no VBUS path to the boost) | Low | Documented; a VBUS-OR path is a possible v0.5 |
| 10 | Freerouting finished most signal routes (pre-routes cover the boost loop, BAT_P/VM mains, DRV escapes, SWD); two hand fixes | Low | DRC/parity clean; reviewers please look at the B.Cu runs under the XIAO |
| 11 | P0/P3 pins for nSLEEP/nFAULT/NTC_EN | Low | Fine for GPIO; check the nRF54LM20A pin restrictions in the PS |
| 15 | TPS61089 compensation calculated, not measured | Medium | Load-step test on the first board |
| 16 | 6.3 V, both outputs at the trip, 3.0 V cell: ~1.4 A + XIAO | Low | 2 A PTC; firmware input budget ≤ 1.0 A (ISNS) |
| 17 | SW3 DSHP02TSGER on KiCad's KingTek DSHP02TS footprint; LCSC gives no land dimensions | Low | Compare with the drawing / a part before ordering |
| 18 | XC61C abs max VIN and "MR" pin-out not read from an official Torex PDF (LCSC: 0.7-10 V operating, so 8.4 V is inside) | Medium | Verify before ordering |
| 19 | L1 Isat 5.8 A / 3.2 A rated (LCSC) vs ~1.8 A peak at 6.3 V / 600 mA from 3.0 V and 3.1 A ILIM | Low | OK on paper; measure at bring-up |
| 13 | Compact M2 holes above/below the XIAO (3.8 mm courtyard) | Low | M2 screws with heads ≤ 3.8 mm (DIN 912 M2: 3.8 mm) |
| 14 | GND fan-out vias under the XIAO (tented) | Low | Keep tenting on both sides; they sit ≥ 0.2 mm from every carrier pad |
