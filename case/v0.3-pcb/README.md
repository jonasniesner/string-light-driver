# Case for the v0.3 PCB

> **Out of date for v0.4.** This case fits the v0.3 board (XIAO ESP32-C6 carrier, 55 x 30 mm). The v0.4 board (60 x 24 mm strip, XIAO nRF54LM20A) needs a new case, which will follow once the v0.4 design has been reviewed.

A two-part 3D-printed case: a **base** with the LiPo bay, and a **lid** that the board hangs from on four M2
standoffs. The board's four corner holes sit inside the cell's 60 x 38 mm footprint, so the standoffs can't come up from
the floor. Hanging the board from the lid keeps it to two parts and puts the cell directly under it. Lift the lid off and
the board comes out with it, which leaves the terminal screws free to wire.

![Exploded view: base with the LiPo, the board hanging from the lid](assembly.png)

**Outer size: 69.0 x 42.6 x 36.0 mm** (base 34.0 mm, lid 2.0 mm). Wall 2 mm, fit tolerance 0.3 mm, rounded vertical
edges, no visible fasteners on the sides. Print it in black to match the board.

| File | What |
|---|---|
| `case.scad` | The case, parametric (OpenSCAD 2021). `part` = `base`, `lid`, `assembly`, `exploded`. |
| `board.json` | Board numbers read from KiCad: outline, the four holes, the USB-C, switch actuator, LEDs, J3, terminals, pin depth. |
| `board.scad` | The same numbers as OpenSCAD variables (OpenSCAD 2021 can't read JSON). Generated: don't edit. |
| `export_board.py` | Writes `board.json` + `board.scad` from `hardware/v0.3/string-light-driver.silk.kicad_pcb` (pcbnew) and the KiCad 3D models in `hardware/v0.3/renders/board-noxiao.glb`. |
| `base.stl`, `lid.stl` | Print files, already in print orientation. |
| `make_glb.py` | The site's 3D preview (case + board, lid lifted). |

```
python3 export_board.py                              # after any board change
openscad -D 'part="base"' -o base.stl case.scad
openscad -D 'part="lid"' -o lid.stl case.scad
```
`case.scad` prints the outer size and checks itself. It stops with an error if a standoff would touch copper, a screw
boss would land over the board, or there's no room left for the battery lead or the zip-tie anchor.

## What's where
- **Bay:** the LiPo lies on the floor, 0.3 mm clear all round, with 1.0 mm between its top and the deepest
  through-hole pin under the board (2.9 mm, the terminal blocks).
- **Board:** hangs on 4 standoffs (4.2 mm, M2 pilot) from the lid. The board sits against the USB-C end and the
  switch side, which leaves a 7.6 mm gap along its top edge for the battery lead to come up to J3.
- **USB-C:** window 9.9 x 4.2 mm (the shell + 0.3 mm), centred 14.3 mm above the board. The XIAO sits on 8.5 mm
  sockets plus its own 2.5 mm header plastic, measured from Seeed's model (`hardware/v0.3/DESIGN.md`). An outer pocket
  (12.6 x 7.0 mm, 45° chamfer) leaves 0.8 mm of wall at the receptacle face, so a moulded plug seats fully.
- **Switch:** window over the actuator's full travel, in a chamfered pocket. The actuator ends about 0.9 mm inside the
  outer surface: slide it with a fingernail or a pen tip.
- **LEDs:** two light-pipe tubes come down from the lid to 0.8 mm above STAT and CHG. Push a piece of clear 1.75 mm
  filament (18.5 mm long) into each.
- **String leads:** an 11 x 4.6 mm window in the terminal end, level with the terminal entries. It takes two 2-wire
  leads or one 3-wire lead. Inside there's a bar on two posts, just below the lead path, for a zip tie. The posts also
  stop the cell sliding into the cable end.
- **Lid:** 3 countersunk M2 screws into corbel bosses on the base walls. There's no fourth: the board's USB-C corner
  fills that corner. A 1.2 mm lip inside the walls locates the lid.

## Print settings
| | Base | Lid |
|---|---|---|
| Orientation | on its floor, as exported | top face on the bed, as exported (standoffs and tubes point up) |
| Supports | none. The windows bridge 4-11 mm, the bosses have 45° undersides, and the zip-tie bar bridges 11.5 mm. | none |

PLA or PETG (PETG if it lives in a warm window), 0.2 mm layers, 3 walls (the standoffs and bosses come out solid),
15-20 % infill, black. Print one standoff first if your printer runs tight: an M2 self-tapper wants a 1.7 mm pilot.

## Hardware
- 4x **M2 x 6** pan-head self-tapping screws (board to the lid standoffs).
- 3x **M2 x 8** countersunk self-tapping screws (lid to base).
- 1x zip tie, 2.5 mm.
- Clear 1.75 mm filament, 2 x 18.5 mm (light pipes).
- Kapton tape (a square on top of the cell, under the board's through-hole pins).

## Assembly
1. **Light pipes:** push the two filament pieces into the lid's holes until they're flush on top.
2. **Board to lid:** components toward the lid, XIAO fitted. Drive the 4 M2 x 6 screws from the board's underside into
   the standoffs. Snug, not tight: they cut their own thread.
3. **String leads:** thread them in through the window in the base's terminal end, zip-tie them to the bar (leave about
   6 cm to the terminals), then wire **A1 A2 B1 B2** with the lid upside down beside the base
   (see `docs/src/content/docs/guides/string-lights.mdx`).
4. **Cell:** tape over its top face, then lay it in the bay with the lead end toward the terminal end. Check the
   polarity (pin 1 −, pin 2 +, printed by J3) and plug the JST into **J3** (top entry). The lead runs up through the gap
   along the board's top edge.
5. **Close:** turn the lid over and lower it in. The USB-C and the switch drop into line with their windows. Fold the
   battery lead into the gap as it goes. Fit the 3 M2 x 8 countersunk screws.

## Check before the final print
- **Cell size.** 60 x 38 x 8 mm is The Pi Hut's listing. Pouch cells vary and swell, so measure yours and set `bat`.
  The bay has 0.3 mm each side and 1.0 mm on top.
- **Switch travel.** The window assumes the MSK12C02's 1.5 mm travel and allows 4.0 mm of length.
- **XIAO height.** The USB-C window comes from Seeed's model of the XIAO on 8.5 mm sockets. If your sockets or headers
  differ, edit `XIAO_*` and the MOD1 height in `export_board.py`.

The case for the hand-wired prototype is in [`../prototype/`](../prototype/).
