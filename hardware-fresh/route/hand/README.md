# Hand routing edits (after Freerouting + autofix)

These were applied, in order, to string-light-driver-fresh.kicad_pcb after `build_pcb.py`, Freerouting,
and `autofix.py`. Every item they add is locked. They clear the congestion around Q2/U3 (the mux control
cluster) and route PWR_EN, PR1 and SRC_BAT through the In2 channel that opened when the VIN_BB island was narrowed.

    python3 01_q2_cleanup_del.py; python3 01_q2_cleanup_add.py
    python3 ed.py 04_spec.py del; python3 ed.py 04_spec.py add      # PWR_EN vias off DN1/R3, SRC_BAT In2 around GND via
    python3 ../../autofix.py --rip VM_SENSE,nFAULT                  # then re-route those two
    python3 ed.py 05_spec.py add                                    # PWR_EN XIAO -> U3 (In2 + B lane y 18.25)
    python3 ed.py 06_spec.py del; python3 ed.py 06_spec.py add      # shift PWR_EN / AIN2 vias near the XIAO
    python3 ../../autofix.py --only BIN2,VM_SENSE                    # 3-D maze route (F/In2/B)
    python3 ed.py 08_spec.py del; python3 ed.py 08_spec.py add      # C12 GND via, drop unused Q2A-D via; then:
    python3 ../../autofix.py --rip BIN2 --only NONE; python3 ../../autofix.py --only BIN2
    python3 ../../finish_pcb.py

(07_spec.py was a BIN2 escape via that step 08 removes again.) Deleting and adding in one process segfaults in
KiCad 10's Python API, so each step runs `del` and `add` separately and refills in a fresh process.

## Steps 09-34 (via clean-up and Fable layout review)

Specs from 09 on are `ed.py` files (DEL / ADD, some with MOVE for `move_parts.py`) or small scripts; run each part in
its own process, `del` before `add`. Between steps the router was re-run for the nets named (`autofix.py --3d --rip X --only X`).

| step | what |
|---|---|
| 09, 10, 12, 19 | `dogbone.py` (`--far`, `--maze`): vias moved off SMD pads (10_dogbone_maze superseded 10_dogbone / 10_dogbone_far) |
| 11 | nFAULT B track reconnected to its moved via |
| 13, 17, 20 | `nudge_via.py`: vias shifted to the nearest clean spot |
| 14, 15 | BIN1 / VM_SENSE pad escapes, then `autofix.py --3d --only VM_SENSE,TRIM,nFAULT` (that order) |
| 16 | `merge_vias.py`: same-net vias closer than 0.8 mm |
| 18, 21, 22 | C10 / C2 GND: C10 gets a clean via, C2.2 a solid pour connection (no clean spot) |
| 23 | VM decoupling (Fable #7): C9 across U2 pins 12/13, C14 / C15 moved, two VM vias into the In2 VM plane: `ed.py del`, `move_parts.py`, `ed.py add`, then `autofix.py --3d --rip BIN2,AIN2 --only BIN2,AIN2` |
| 24, 25 | Q1 source GND vias: 3V3_OUT's In2 jog moved left of Q1, BAT_P's B link to TP10 removed (`autofix.py` keeps In2/B under Q1 free), two GND vias added |
| 26 | TP10 moved onto the C2 BAT_P feed with its own via (the router's detour for the old spot was deleted) |
| 27 | U3 second VIN_BB via (package centre, tented) |
| 28, 29, 30 | DS1/DS2 0.4 mm up from the edge, R16/R20 up and R20 left (`move_drag.py`), PWR_EN via re-placed |
| 31 | BAT_RAW under F1: kept (documented in the spec) |
| — | Fable round 2: |
| 32 | ISEN_A via off R16's pad (final spot (42.74, 18.45): drill clear of the pad, no cleaner spot) |
| 33 | BAT_RAW sense branch 0.2 mm, ≥ 0.45 mm from F1.1 and Q3.3 |
| — | `move_drag.py L1:0:-0.3` (body gap to U1; SW_ZONES follow via finish_pcb) and `C14:0:-0.15` (VCP–VM gap 0.33 mm); then `autofix.py --3d --rip AIN2 --only AIN2` |
| — | `widen.py 3V3_OUT 0.5 0.4 0.3 0.25` |
| 34 | BAT_P bent away from XIAO pad 44 (unused pads keep Seeed's paste); then `autofix.py --3d --rip VSEL --only VSEL` with the new keep-outs around pads 36-39 / 44 / 45 |
| 35 | SWCLK / SWDIO vias off the XIAO USB-C shell tabs, VBUS via off the shell peg (final Fable review) |
| 36 | Opus review: C4a / C18 GND vias on U1's side (short hot loops), U1 GND tracks 0.35 mm, one SRC_BAT via in the VIN_BB island instead of two (In2 neck 0.35 -> 1.1 mm) |
| 37 | ISEN_A on In2 widened (1.0 mm by U2, 0.8 mm along y 18.1) |
| — | C15.2 back to thermal relief (finish_pcb.py SOLID list; tombstoning) |

Then `python3 ../../silk_fid.py --clear; python3 ../../silk_fid.py` (labels, fiducials) and `python3 ../../finish_pcb.py`.
