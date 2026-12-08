# hardware-fresh: KiCad 10 schematic of the fresh design

Hierarchical schematic: root + sheets A (battery input), B1 (input switch), B2 (buck-boost), C (string driver) and D (XIAO).
Reasoning, BOM and review drawings: `reference/fresh-design-schematics/index.html`.

## Generated, not hand-drawn
`gen_sch.py` holds the spec (every part with its pin→net map, MPN and note) and the drawing for each sheet.
**Edit the script, not the .kicad_sch files.** Regenerating overwrites them.

```
python3 gen_sch.py          # writes the root + 5 sheets
python3 check_netlist.py    # KiCad netlist vs. the spec: must say "0 problems"
kicad-cli sch erc --severity-all -o erc.rpt string-light-driver-fresh.kicad_sch
kicad-cli sch export pdf -o string-light-driver-fresh.pdf string-light-driver-fresh.kicad_sch
```

State 2026-12-07: 47 nets match the spec; 70 parts (incl. 3 mounting holes), all footprints present, all pins on pads. ERC: 0 errors, 1 warning (`lib_symbol_mismatch` on AO3400A, harmless: the embedded copy flattens the library's `extends`).

## Fields
- `MPN`: the Seeed SKU for Seeed OPL parts and the XIAO, otherwise the manufacturer part number (Seeed Fusion rule).
- `Note`: sourcing and role. Test points are excluded from the BOM.

## Footprints
`gen_fp.py` draws the parts KiCad does not have (`lib/fresh.pretty`). Sources are in its header.
- **U1 TPS63070, TI RNM0015A:** TI land pattern and stencil (4222000/B). Pads 7–13 are solder-mask defined: copper-only pads plus drawn mask/paste shapes, including the U-shaped VIN (12/13) and VOUT (7/8) lands. Paste on pads 9–11 is split for 85 % coverage. The gaps between pads 9/10/11 copper are 0.15 mm (TI's pattern): check this against Seeed's PCB capability.
- **SW2, XKB TS-1185EC-B-D-B (4×3×2 mm):** XKB drawing. Top pads = pin 1 and bottom pads = pin 2, which is the pairing in LCSC's symbol. **Bench check:** before first power-up, measure that SW2 is open when not pressed.
- **J4, DORABO DB125-3.5-4P:** drill 1.2 mm, pitch 3.5 mm, body 7.4 deep. The wire-entry face is assumed to be +y (3.9 mm from the pins, like the Phoenix PT). Check with a sample.
- **XIAO:** Darren's footprint, checked against Seeed's own V1.0 board file (Seeed wiki download `V1.0_SCH&PCB_260508`, CC BY-SA 4.0, not in the repo; notes in `reference/seeed-xiao-nrf54lm20a/NOTES.md`). Every used pad matches by position and net. Pad 46 (GND under the SoC) was trimmed to the module's three bottom mask openings. Before, it reached to 0.28 mm from the BAT+ pad under the module.

```
python3 gen_fp.py           # rewrites the three footprints
python3 check_footprints.py # every part has an existing footprint, every connected pin has a pad
```

## Before layout
- Seeed V2.0 XIAO modules exist with different back pads (see `reference/seeed-xiao-nrf54lm20a/NOTES.md`). Confirm with Seeed which revision they will place.

## Layout (`string-light-driver-fresh.kicad_pcb`)
60 × 24 mm, 4 layers: F parts + signals, In1 solid GND, In2 signals with the VIN_BB and VM copper islands + GND fill,
B signals + GND pour. Vias 0.6/0.3 mm (U2 thermal vias 0.2 mm drill), all tented. Rules: 0.15 mm clearance, 0.5 mm hole to hole.

Flow (each step in its own process: KiCad 10's Python crashes on Remove() followed by adding items or a zone fill):
```
python3 build_pcb.py        # outline, placement (PLACE table), locked hand pre-routes for the power paths
# Freerouting for the signals, then autofix.py (A* on a 0.1 mm grid, --3d = F/In2/B with vias, keep-outs in KEEPOUTS)
# route/hand/*: hand edits in order (route/hand/README.md)
python3 silk_fid.py --clear; python3 silk_fid.py   # labels and fiducials
python3 finish_pcb.py       # pad tweaks, dangling / zero-length clean-up, GND stitching, pour refill
kicad-cli pcb drc --severity-all -o drc.rpt string-light-driver-fresh.kicad_pcb
```
Helpers: `dogbone.py` (vias off SMD pads), `nudge_via.py`, `via_spot.py`, `merge_vias.py`, `move_drag.py`
(move parts and drag their track ends), `widen.py` (widest clean track width per segment). Renders: `render/`.

State 2026-12-08: 0 unconnected, DRC only 4 courtyard overlaps, all intended: L1 against U1 / C4a / C18
(tight buck-boost loop) and C9 against C15 (0402s at the DRV8833 VM pin).
The XIAO footprint keeps Seeed's pads as they are (all pasted, like Seeed's own carrier boards). Instead, F copper keeps
>= 0.33 mm from the unused pads under the module (36-39, 44, 45; keep-outs in autofix.py), where a bridge could not be seen.
Unused edge castellations sit 0.16-0.3 mm from tracks, like any fine-pitch pad: visible and reworkable.

Hand-routed: the TPS63070 power stage (input / output caps, L1 loop, VIN_BB and VM islands), the DRV8833 outputs to J4,
ISEN with the shunts R16/R20 and clamps DS1/DS2, the battery path. Reviewed twice by Fable (second verdict: ready after
small fixes, no must-fix); its fixes are route/hand steps 23–35; the Opus review (2026-12-08) added steps 36–37.

Accepted trade-offs:
- BAT_RAW (U4 / R1 sense, µA) runs on F between F1's pads: no other way without re-placing C20/R23/R1.
- No GND test point at U1/U2 besides TP9; measure on the J4 side or C19's GND pad.
- 3V3_OUT (XIAO → U3, the low-power supply) is 0.5 mm on about half its length but 0.2–0.25 mm along the 25 mm B run
  beside VSEL (no room on B or In2): about 0.11 Ω, ~50 mV at 0.45 A with 1 oz copper.
- C9 GND pad to C15 VINT pad: 0.18 mm (moving C15 blocks AIN2's escape); ask Seeed for a mask dam there.

### Fabrication files
`fab/` holds the Gerber zip, BOM, centroid and assembly drawing for Seeed Fusion, plus the quote settings
(`fab/README.md`). Regenerate them after any board change: `python3 gen_fab.py`.

### Questions for Seeed
- 0.2 mm drills (U2 thermal vias) and 0.15 mm copper gaps in U1's TI land pattern: within capability?
- 4 vias left in pads (R6.2, R18.2 GND; R7.1 VM; R15.1 VIN_BB; 0402/0603 pads, no clean spot nearby):
  tented / resin-filled and plated over, or accept as is?
- Stackup: 1 oz outer, 0.5 oz inner copper (Seeed's default; 1 oz inner doubles the bare-PCB price at 5–30 pieces).
- Annular ring is 0.15 mm on every via (0.6/0.3, 0.5/0.2): at the limit?
- Vias fully tented, including the two under U1 at (39.35, 6.85) and (40.65, 6.85).
- Solder-mask dam on 0.18 mm pad gaps (C9 GND to C15 VINT; board mask expansion is 0).
- **Gate before assembly:** written confirmation that they place XIAO V1.0 (or the V2.0 pad drawing, with MOD1 held).
  BAT+ or SHPHLD in another place on V2.0 would leave the board without a cell or wake.
- ENIG finish and a 0.10 mm stencil; J4 wire entry toward the board edge (in `fab/README.md` and the BOM note).

### Cell requirement
1S Li-ion / LiPo **with its own protection circuit (PCM: over-discharge, over-current, short)**, >= 1000 mAh
(the 500 mA charge current assumes it). In high-power mode up to 1.5 A flows from the cell through U3 and bypasses the
nPM1300's protection; J3, Q1 and Q3 sit before F1, and F1 (PTC) is slow.

### Firmware safety rules added after the Opus review (2026-12-08; full list on reference/fresh-design-schematics/index.html)
- **Charging temperature:** the XIAO's NTC input has a fixed 10k, so the nPM1300 always sees 25 °C. Gate charging in
  firmware on the nPM1300 die temperature and the nRF54 TEMP sensor: no charging below about +5 °C or above about 45 °C.
- **Watchdog** (wdt31 + task watchdog; the trim / current loop feeds it). None exists in firmware/ yet.
- **Open load:** if IMON reads about 0 with the lights on, fall back to the 2.8 V floor and re-probe slowly; never run
  the current loop up to the ceiling. VSEL high only for string types that need it (hot-plugging a 3 V string at
  6.9 V dumps the 141 µF output capacitance into it).
- **Trim PWM (D7) must keep running whenever D2 is high** (no PM suspend of its PWM instance); loop rate >= 50 Hz.
- Disable the board files' uart21, i2c22 and spi23: they sit on BIN1, TRIM, SRC_BAT and IMON pins.
- New Zigbee FOTA image type / HW version, so a v0.4 image (status LED on D1 = VSEL here) is never offered to this board.
- Brown-out: check the reset reason and back off instead of restarting the lights in a loop.
- nPM1300 discharge limit at the 1 A setting.

### Bring-up and bench tests (final Fable review, 2026-12-08)
- Before first power: the XIAO sits flat; SWCLK and SWDIO to GND are high-impedance; SW2 open when not pressed.
- J3 polarity (pin 2 = +, silk "+") against the actual cell plug.
- Low-power start with 3V3_OUT at its minimum: cell at 3.4–3.5 V, cold. U1 EN turns on at 2.94–3.22 V (R5/R6),
  so the margin is thin; if it fails, R6 = 40.2k gives 2.88–3.10 V.
- 0.45–0.5 A sustained from 3V3_OUT: module temperature and rail droop.
- IMON against a series meter at 50–60 °C board temperature (DS1/DS2 leakage makes IMON read low; derate in firmware).
- VSEL low with D7 above 22 % (asks VM below 2.5 V): clean dropout and nFAULT, no oscillation.
- Reset / watchdog during a high-power run at 7 V: nothing glitches on while VIN_BB and VM decay.
- Reversed cell with USB present: the charger times out.
- 1.5 A from the cell for 10 minutes: Q3 and F1 temperature (Q3 is ~3 mm from the PTC; it must not trip early).
- U1 switch nodes and VM with a short ground spring (ringing).
- 2S pack hot-plug: scope BAT_RAW / U4 VIN (abs max 12 V; ringing estimated towards 15 V, no clamp fitted).
- Short at J4 through a long lead: xISEN must not go below -0.3 V (no negative clamp fitted).
- nSLEEP at a low cell: VIH is 2.5 V minimum, check with VDD at about 2.9 V.

Accepted after the final review: U1's input capacitance (C4a + C4b, about 10 µF effective) and the R5/R6 margin above.
**Do not fit 22 µF for C4b:** in low-power mode VIN_BB is in parallel with the XIAO's 3V3_OUT, whose TPS628438 allows
4-25 µF effective output capacitance; with 22 µF the total reaches about 25 µF or more (Opus power review).
If the low-power start hiccups on the bench (U1 soft start draws about 1 A, the XIAO buck gives about 0.8 A worst case),
start through the cell (cold high-power sequence D8 then D2) and hand over to 3V3_OUT once VM is up. The programming vias were moved >= 0.6 mm from the XIAO's USB-C shell
tabs and the VBUS via from its peg (step 35).
