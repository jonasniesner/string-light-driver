# Files for Seeed Fusion (generated 2026-12-08 from string-light-driver-fresh.kicad_pcb)

| File | Upload as |
|---|---|
| `string-light-driver-fresh-gerber.zip` | Gerber files: F/In1/In2/B copper, masks, paste, silk, outline, PTH + NPTH Excellon drills, job file, assembly drawing |
| `string-light-driver-fresh-bom.csv` | PCBA BOM: 34 lines, 56 placements (Seeed SKU in the MPN column for Seeed OPL parts and the XIAO) |
| `string-light-driver-fresh-centroid.csv` | Pick and place: mm, origin = bottom-left board corner, Y up, all parts on Top |
| `string-light-driver-fresh-assembly-top.pdf` | **Required** assembly drawing (references, polarity, XIAO orientation, J4 wire entry): the silkscreen carries no reference designators. Also inside the Gerber zip |

Not in the BOM / centroid on purpose: test pads TP1-TP11 (bare copper), mounting holes H1-H3, fiducials FID1-FID3.

## PCB settings in the quote form
FR-4 TG130, 4 layers, 60 × 24 mm, 1.6 mm, any colour, **ENIG** (not HASL: U1's 0.25 mm pads, U3's SOT-583 and the XIAO's
46 flat underside pads need a flat finish),
1 oz outer / 0.5 oz inner copper, 6/6 mil, min. drill 0.2 mm, tented vias, no castellations, IPC class 2.
Layer order: L1 F_Cu `.gtl` / L2 In1_Cu `.gl2` (solid GND) / L3 In2_Cu `.gl3` (signals + power islands) / L4 B_Cu `.gbl`.
Stencil: 0.10 mm (TI's U1 stencil design assumes it).
The job file (`.gbrjob`) carries the same stackup: 1 oz outer, 0.5 oz inner, ENIG, 1.6 mm, revision fresh-1.

## Panelisation (please follow, the board is 24 mm wide)
- Routed slots (>= 2 mm) with stamp-hole (mouse-bite) tabs. **No V-score.**
- Rails on the two long edges only (top and bottom, Y = 0 and Y = 24); put the panel fiducials and tooling holes on the
  rails. The board's own fiducials FID1-FID3 sit 0.9-1.5 mm from the long edges.
- **Leave the left edge (X = 0) free:** the XIAO's USB-C sticks out 1.6 mm past it. No neighbour board or rail
  within 3 mm there.
- No tabs within 3 mm of C2, C16, DS1, DS2, J3 or MOD1: these parts are 0.4-0.7 mm from the long edges.

## Notes for Seeed's review
- **MOD1 is a XIAO nRF54LM20A (Seeed SKU 100023651) V1.0, reflowed flat on its underside pads.** The carrier uses
  the V1.0 back pads (BAT+, SHPHLD, SWD, reset). A V2.0 ships under the same SKU with different back pads: please
  confirm in writing that you will place V1.0, or send the V2.0 pad drawing and hold MOD1 until we answer.
- J4 (DORABO DB125-3.5-4P) is the only through-hole part. Insert it with the **wire entry toward the board edge**
  (right-hand edge, see the assembly drawing): the footprint is nearly symmetric. Hand or selective solder after
  reflow, **no wave** (the bottom has 11 bare test pads).
- Solder mask openings are 1:1 with the copper (0 expansion in the files): please apply your standard expansion and
  keep >= 0.1 mm mask dams at U1 (TPS63070) and U3 (SOT-583).
- Please bake the XIAO modules before reflow (large module, no vent path under it), and X-ray U1, U2 and MOD1.
- L1 sits 0.35-0.45 mm from U1, C4a and C18 (tight loop, intended): rework of U1 means lifting L1 first.
- ShenZhen OPL parts: U1, U2, U4, DN1, DS1/DS2, F1, J3, J4, TVS1.
- Annular ring 0.15 mm on all vias (0.6/0.3, U2 thermal vias 0.5/0.2); 4 vias touch pads (R6.2, R18.2, R7.1, R15.1);
  0.18 mm pad gap C9 (GND) to C15 (VINT): please flag anything outside your capability.
- Rotations are KiCad's (counter-clockwise, IPC-7351 zero orientation); please check polarity in the DFM review.
