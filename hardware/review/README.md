# Reviewing the String Light Driver hardware: start here

Thank you for taking a look. This page is the way in for electrical engineers reviewing the v0.4 board.

## What it is
A 60 x 24 mm, 4-layer carrier that turns battery fairy/string lights into a Zigbee light. A Seeed **XIAO nRF54LM20A**
is reflowed flat on it; its nPM1300 PMIC charges a 1S LiPo from USB-C, makes 3.3 V and gauges the cell. A TPS61089
boost (4.7 V or 6.3 V, set by a DIP switch) feeds a DRV8833 that drives two 2-wire strings or one 3-wire string, with a
shared hardware current limit. Battery input has reverse-polarity, 2S/over-voltage cut-off and a PTC.

<img src="../renders/board-top.png" alt="v0.4 top render" width="640">

## Status
- **v0.4 (this design): not built.** ERC 0, DRC 0 with schematic parity, sims pass in CI. Nothing has been measured.
- **v0.3** (XIAO ESP32-C6 in sockets, different power path): prototypes ordered from JLCPCB, not yet tested
  ([`../v0.3/`](../v0.3/)).
- **Hand-wired prototypes** (XIAO ESP32-C6 + DRV8833 breakout) work on ESPHome and Zigbee.

## Please read this first: how the design was made
I'm not an electrical engineer. Much of the design work here (the schematic generator, placement and routing, the
simulations, the firmware and most of the documents) was done with **AI assistance**, and **none of it has been
reviewed by a qualified human yet**. That is exactly why I'd value outside eyes.

[`AI-DESIGN-REVIEW-v0.4.md`](../AI-DESIGN-REVIEW-v0.4.md) is an **AI design review (unverified)**: an AI model acting
as a reviewer, not a qualified engineer, and not checked by a human. Treat its findings as leads, not conclusions.
Tags like "(AI review P1)" in `SPEC.md` and `DESIGN.md` point into it. It was written against an earlier state of v0.4;
`SPEC.md` describes the current board.

## What we'd most like reviewed
1. **SW3 LIGHT VOLTAGE DIP (KingTek DSHP02TSGER):** which side is ON. The silk puts OFF left / ON right; that is not
   confirmed against the KingTek drawing. Also KiCad's DSHP02TS land pattern against that drawing (LCSC gives no land
   dimensions). Getting ON wrong puts 6.3 V on a 3xAA string.
2. **U6 XC61CC4502MR (2S cut-off detector):** the SOT-23 "MR" pin-out (assumed 1 VOUT, 2 VSS, 3 VIN) and the absolute
   maximum VIN at 8.4 V (2S full). Only LCSC's 0.7-10 V operating range was confirmed; no official Torex PDF was read.
3. **The six inner-layer runs on L3 (In2.Cu, 0.5 oz):** especially the BAT_P feed (0.6 mm, necking to 0.4 mm for
   2.6 mm) and BOUT2 (0.6 mm x 3.8 mm); the rest carry µA. Are the widths OK for the currents in SPEC section 8?
4. **XIAO nRF54LM20A footprint** (`lib/string-light-driver.pretty/XIAO_nRF54LM20A_SMD.kicad_mod`, made by
   [`xiao_fp.py`](../xiao_fp.py)): re-drawn from Seeed's `XIAO-nRF54LM20A-SMD` footprint and V1.0 board, not a Seeed
   drawing. Pad positions/sizes, the 0.4 mm-trimmed pad 46, paste on the underside pads, the tented GND vias under it.
5. **Fuel gauge and current sense accuracy:** the boost hangs off the cell node, so the nPM1300 gauge doesn't see the
   string current; R20 (20 mΩ) + U8 INA180A3 on D10 is meant to fill the gap. Error budget in SPEC section 3.7.
6. **Antenna keep-out:** the module has only an IPEX/MHF4 connector (external antenna); is the all-layer keep-out at
   its RF end sensible, and anything near it that shouldn't be?
7. **Anything still open from the AI design review**, for example: the boost current limit (R14, 3.1 A) and f_SW (1 MHz)
   were kept rather than its suggested ~2.4 A / ~650 kHz (SPEC risk 13 argues L1's margin); the TPS61089 compensation is calculated, not
   measured; Q3 turn-on inrush and a 3-wire short into a low-resistance load are not simulated; no VBUS path to the
   boost (lights need a cell); SHPHLD's internal pull-up is assumed. The full list is SPEC
   [section 10](../SPEC.md#10-risks-open-questions-what-we-would-like-reviewers-to-check) and the
   [DESIGN risk table](../DESIGN.md#risks-review-list).

Anything else you spot is welcome, including "this whole approach is wrong".

## Files
| What | Where |
|---|---|
| Full review package (requirements, every block with calculations, layout, BOM, sims, budgets, open questions) | [`SPEC.md`](../SPEC.md) / [`SPEC.pdf`](../SPEC.pdf) |
| Schematic (PDF) | [`schematic.pdf`](../schematic.pdf) |
| KiCad 9 project | [`string-light-driver.kicad_pro`](../string-light-driver.kicad_pro) (schematic), board of record [`string-light-driver.silk.kicad_pcb`](../string-light-driver.silk.kicad_pcb) |
| Design notes, sources, decisions, pin map, risks | [`DESIGN.md`](../DESIGN.md) |
| AI design review (unverified) | [`AI-DESIGN-REVIEW-v0.4.md`](../AI-DESIGN-REVIEW-v0.4.md) |
| Bring-up and test plan | [`TEST-PLAN.md`](../TEST-PLAN.md) |
| BOM with LCSC numbers, JLC type, prices | [`bom.csv`](../bom.csv); JLC upload format [`fab/string-light-driver-bom.csv`](../fab/string-light-driver-bom.csv) |
| Gerbers + drill (4 layers), pick-and-place | [`fab/string-light-driver-gerbers.zip`](../fab/string-light-driver-gerbers.zip), [`fab/gerbers/`](../fab/gerbers/), [`fab/string-light-driver-cpl.csv`](../fab/string-light-driver-cpl.csv) |
| ERC / DRC reports | [`erc.rpt`](../erc.rpt), [`drc.rpt`](../drc.rpt) |
| Simulations (ngspice netlists, models, plots, notes) | [`sim/SIM.md`](../sim/SIM.md), [`sim/plots/`](../sim/plots/) |
| Renders and 3D (GLB) | [`renders/`](../renders/) |
| Interactive 3D board viewer | [`board-3d-viewer.html`](board-3d-viewer.html) |
| Interactive PCB explorer (click a part or net: value, LCSC, why it's there, pins to nets; per-layer copper incl. inner layers) | [`pcb-explorer.html`](pcb-explorer.html) |
| Firmware pin map | [`DESIGN.md` "Pin map"](../DESIGN.md#pin-map-firmware-must-match), SPEC [section 4](../SPEC.md#4-pin-map) |
| Firmware devicetree overlay for this board | [`firmware/zigbee-nrf/variants/pcb-v0.4.overlay`](../../firmware/zigbee-nrf/variants/pcb-v0.4.overlay) |
| Generator scripts (the schematic and board are generated) | [`gen_sch.py`](../gen_sch.py), [`xiao_fp.py`](../xiao_fp.py), [`build_pcb.py`](../build_pcb.py), [`finish_pcb.py`](../finish_pcb.py), [`silk_pcb.py`](../silk_pcb.py), [`export.sh`](../export.sh) |

### The two HTML pages
GitHub shows them as source, not as pages: **download the file** (the "Download raw file" button) and open it in a
browser. Each is self-contained (~9 MB, data inlined) but loads three.js r128 from cdn.jsdelivr.net, so it needs
internet. The explorer takes deep links such as `pcb-explorer.html#part=U2` or `#net=VM`. They are generated from the
board of record by [`../tools/viewer/`](../tools/viewer/).

### Opening the KiCad project
- **KiCad 9.0** (made with 9.0.2). Open `hardware/string-light-driver.kicad_pro` for the schematic. The board of record
  is `string-light-driver.silk.kicad_pcb` (open `string-light-driver.silk.kicad_pro`, or the `.kicad_pcb` file
  directly in the PCB editor); the plain `string-light-driver.kicad_pcb` is its routing source, without the final
  silkscreen.
- **Libraries are project-local** (`fp-lib-table`, `sym-lib-table` point at `${KIPRJMOD}/lib/`), and the schematic
  embeds every symbol, so nothing needs installing. "Library not in the configuration" warnings for KiCad's own
  footprints are harmless.
- **Fonts:** none needed. Labels use the stroke font; the product name is already silkscreen polygons.
- **3D models:** KiCad's standard 3D library (`${KICAD9_3DMODEL_DIR}`) for the passives and ICs, plus a generic XIAO
  stand-in in `lib/3d/`. Seeed's own XIAO model is not included.
- Headless check: `kicad-cli sch erc --severity-all string-light-driver.kicad_sch`; DRC with schematic parity is
  what [`export.sh`](../export.sh) and CI (`.github/workflows/hardware.yml`) run.

### Running the simulations
```sh
sudo apt install ngspice python3-matplotlib python3-numpy
cd hardware && python3 sim/run_sims.py && python3 sim/check_sims.py
```
Models are behavioural, fitted to datasheet points (no vendor models); see `sim/SIM.md`.

## How to give feedback
Open an issue with the **[Design review](https://github.com/mrdarrengriffin/string-light-driver/issues/new?template=design-review.yml)** template (area,
severity, finding, suggested fix, reference). One finding per issue is easiest to track, but a single issue with a
list is fine too. Pull requests are welcome; note that the schematic and board are generated by the scripts above, so
a change belongs in the script.
