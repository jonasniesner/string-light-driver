# String Light Driver PCB v0.4 (XIAO nRF54LM20A, soldered flat)

**72.0 x 21.3 mm**, 2 layers, 1.6 mm, black mask, 4x M2. A Seeed **XIAO nRF54LM20A is reflowed flat** onto the carrier
as a castellated SMD module (edge pads + underside pads), its **USB-C on the bottom edge** and its **RF/IPEX end on the
top edge** under a copper keep-out. The XIAO's own **nPM1300** PMIC charges the cell, makes 3.3 V and is the fuel
gauge, so v0.3's charger, LDO and battery divider are gone. The full review package (requirements, calculations,
budgets, risks, what to check) is [`SPEC.md`](SPEC.md) / [`SPEC.pdf`](SPEC.pdf). v0.3 (the prototypes ordered from
JLCPCB) is unchanged in [`v0.3/`](v0.3/).

```
 LiPo JST-PH ─► Q1 AO3401A ─BAT_RP─► Q2 AO3401A ─► F1 1.5 A PTC ─BAT_P─┬─► XIAO pad BAT+ (nPM1300 VBAT: charge, 3V3, gauge)
 (1S only)      reverse pol.   │      2S/OVP cut-off                   │
                               └ U6 XC61CC4502 (4.5 V) ─R1/C6─► Q2 gate └─► U2 TPS61023 4.71 V (EN = D1) ─VM─► U1 DRV8833
                                                                              D4 SMF5.0A               xISEN 0R68 (294 mA)
 XIAO USB-C ─ nPM1300 VBUS (on the module)                                                 A1 A2 B1 B2 (U5 SRV05-4 ESD)
 SW1 POWER ─ SHPHLD pad (ship mode wake; D1 -> D7 lets firmware see presses)   SW2 PAIR ─ P0.00   TH1 NTC ─ D4/A7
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
- **Layout choice: v0.4 lives in `hardware/` (same file names as v0.3)**, so the docs site and links keep working;
  v0.3 is frozen in `v0.3/` (its scripts run there unchanged).
- **XIAO soldered flat, our own footprint** (`xiao_fp.py`): Seeed's pad geometry, re-drawn; pad 46 trimmed 0.4 mm so it
  keeps 0.28 mm from the BAT+ and SAMD11 pads (Seeed's is 0.09-0.12 mm). The module's RF end sits 0.33 mm inside the top
  edge (pads 42-45 need the 0.3 mm copper-to-edge rule); its USB-C end is on the bottom edge and the receptacle
  overhangs it (~1.5 mm), as on v0.3. Keep-out, both layers, no tracks/vias/pour: x 11.6-21.5, y 0-4.2 (around the IPEX
  connector, pads 42/43 outside it).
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
- **Reverse polarity: Q1** as v0.3 (gate to GND, ideal-diode style, conducts charge current back too).
- **PTC after the OVP** (1.5 A hold / 3 A trip, 1206L150): it carries XIAO + charging + boost (≤ ~0.9 A at 2x 294 mA)
  and never sees 2S.
- **Boost from BAT_P (the protected cell node), not from VSYS** (the module doesn't expose VSYS). On USB the nPM1300
  charges the cell and the strings draw from the same node, so the lights need a cell present. The string current
  bypasses the nPM1300 battery current sense: the fuel gauge only sees the XIAO (open question 3). Firmware cuts the
  lights at 3.3 V (nPM1300 VBAT ADC); cells **must have a protection PCM** (the TPS61023 runs down to 0.5 V).
- **Cell NTC on the carrier** (TH1 10 k + R2 10 k from P0.03, read on D4/A7): the module does not expose the
  nPM1300 NTC pin. Firmware powers the divider for a reading and disables charging outside 0-45 °C.
- **Strings unchanged** from v0.3: TPS61023 4.71 V (470k/68k), DRV8833 with 0R68 ISEN (294 mA), SMF5.0A on VM,
  SRV05-4 on the outputs, 4-way 3.5 mm strip A1 A2 B1 B2.
- Buttons: TS-1187A (JLC basic C318884). The XIAO's own reset/user buttons and RGB LED are on its top face and stay
  usable; SW2 PAIR + the red status LED are for a case.

## Pin map (firmware must match)
| XIAO | nRF54LM20A | Net | Use |
|---|---|---|---|
| D0 | P1.00 | STATUS_LED | red LED (R7 1k), active high |
| D1 | P1.31 | BOOST_EN | TPS61023 EN, R10 100k pull-down |
| D2 | P1.30 | AIN1 | DRV8833 bridge A PWM |
| D3 | P1.29 | AIN2 | DRV8833 bridge A PWM |
| D4 | P1.03 (A7) | NTC_SENSE | cell NTC divider (ADC) |
| D5 | P1.07 | BIN2 | DRV8833 bridge B PWM |
| D6 | P1.08 | BIN1 | DRV8833 bridge B PWM |
| D7 | P1.09 | PWR_BTN | POWER button sense via D1 (pull-up, low = pressed) |
| D19 (pad 23) | P0.00 | PAIR_BTN | PAIR button (pull-up, low = pressed) |
| D20 (pad 24) | P0.01 | nFAULT | DRV8833 fault, open drain (pull-up) |
| D21 (pad 25) | P0.02 | nSLEEP | DRV8833 enable, R3 100k pull-down |
| D22 (pad 26) | P0.03 | NTC_EN | NTC divider supply (high only while reading) |
| SHPHLD (43) | nPM1300 | SHPHLD | POWER button (ship-mode wake) |
| BAT+ (40) / GND | nPM1300 VBAT | BAT_P | protected cell |
| SWDIO/SWCLK/nRESET (32-34) | | | bottom test pads (SWD) |
D8-D10, D11-D18, D23-D27 (P0.04/P0.05 = GRTC), NFC: unused.

## Build
```
python3 xiao_fp.py && python3 xiao_standin.py      # XIAO footprint + generic 3D stand-in
python3 prices.py                                  # (network) JLC prices -> prices.json
python3 gen_sch.py && kicad-cli sch erc --severity-all string-light-driver.kicad_sch
python3 build_pcb.py      # place + explicit-waypoint pre-routes (PREROUTE) + Freerouting for the rest (kept only
                          # if complete; the session is saved in route/) -> string-light-driver.kicad_pcb
python3 finish_pcb.py     # drop router leftovers, re-add the trimmed VCP stub, GND stitching, pours (idempotent)
python3 silk_pcb.py       # -> string-light-driver.silk.kicad_pcb = BOARD OF RECORD (silk, black mask, wordmark polygons)
./export.sh               # DRC + parity, fab/ (Gerbers, drill, JLC BOM/CPL), renders/, GLB, schematic.pdf
python3 sim/run_sims.py && python3 sim/check_sims.py
```
CI: `.github/workflows/hardware.yml` (ERC, DRC with parity, sims + assertions, fab artifact).

## Results
- ERC 0, **DRC 0 / 0 unconnected / 0 footprint errors with schematic parity** on the board of record.
- 35 parts (34 placed by JLC + the XIAO) on 28 BOM lines; v0.3 had 47 JLC parts + a socketed XIAO.
- **BOM (parts only)**: @5 boards US$3.11 + XIAO US$9.90 = **US$13.01**; @100 US$2.26 + XIAO = **US$12.16**.
  11 lines are JLC extended parts (one-off feeder fee each per order). PCB + assembly fees extra.
- **Removed vs v0.3:** BQ24072 + ISET/ILIM/caps, RT9080 + caps, JP1, USB PTC, battery divider (R1/R2/C6), Q4/R8 +
  slide switch, PGOOD pull-up, charge LED + R, the two XIAO sockets, ALT+/- pads.
  **Added:** XC61CC detector + OVP FET + R/C, 1.5 A battery PTC, POWER + PAIR buttons, D1, switched NTC divider.
- **Idle, board only (XIAO excluded), estimate:** ~0.9 µA in every state with the lights off (U6 0.7 µA, TPS61023
  shutdown ~0.1 µA, FET/diode/MLCC leakage ~0.1 µA; VM = 0 V so the DRV8833, TVS and ESD draw nothing; NTC divider
  unpowered). OFF (ship mode) total ≈ 1.2 µA with the XIAO's 0.33 µA.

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
| 10 | Freerouting finished most signal routes (pre-routes cover power, DRV escapes, module fan-out) | Low | DRC/parity clean; reviewers please look at the B.Cu signal runs |
| 11 | P0.x pins for nSLEEP/nFAULT/PAIR/NTC_EN (low-power port) | Low | Fine for GPIO; check the nRF54LM20A pin restrictions in the PS |
| 12 | Terminal labels: A2 has no top label (no room beside the DRV8833); full map on the bottom | Low | Case label / bottom silk |
