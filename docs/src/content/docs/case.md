---
title: Case
description: A two-part 3D-printed case for the v0.3 board, with the LiPo bay under the board.
---

The board hangs from the **lid** on four M2 standoffs and the LiPo lies in the **base** underneath it. The board's
corner holes sit inside the cell's footprint, so standoffs from the floor wouldn't work. Lift the lid off and the board
comes out with it, which leaves the terminal screws free to wire. The model above is the real case, with the lid lifted.

**Outer size 69.0 x 42.6 x 36.0 mm.** Wall 2 mm, tolerance 0.3 mm, printed in black with no supports.

## What's where
- **USB-C:** a window aligned to the XIAO's port. The XIAO sits on 8.5 mm sockets plus 2.5 mm of header plastic, so
  the port is centred 14.3 mm above the board. A chamfered outer pocket leaves 0.8 mm of wall, so a moulded plug seats
  fully.
- **Switch:** a window over the actuator's full travel. It sits a little under the surface: slide it with a fingernail.
- **STAT and CHG LEDs:** two light pipes in the lid. Push in 18.5 mm pieces of clear 1.75 mm filament.
- **String leads:** a window in the terminal end for two 2-wire leads or one 3-wire lead, with a zip-tie bar inside as
  strain relief.
- **Battery lead:** comes up a 7.6 mm gap along the board's top edge to the top-entry JST (J3).
- **Lid:** 3 countersunk M2 screws into bosses on the base walls.

## Printing and parts
- `base.stl` on its floor, `lid.stl` top face down, both as exported. PLA or PETG, 0.2 mm layers, 3 walls, 15-20 %
  infill, no supports.
- Hardware: 4x M2 x 6 pan-head self-tappers (board to lid), 3x M2 x 8 countersunk self-tappers (lid to base), a 2.5 mm
  zip tie, clear 1.75 mm filament, and Kapton tape for the top of the cell.

## Assembly
1. Push the light pipes into the lid.
2. Screw the board to the lid standoffs, components toward the lid.
3. Thread the string leads through the base's end window, zip-tie them to the bar and wire A1 A2 B1 B2.
4. Tape the top of the cell. Lay it in the bay with its lead toward the terminal end, check the polarity, and plug it
   into J3.
5. Lower the lid in and fit the three screws.

## Source
[`case/pcb/`](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/case/pcb): parametric OpenSCAD.
`export_board.py` reads every board position from the KiCad file (outline, holes, USB-C, switch, LEDs, connectors),
so the case follows the board when it changes. Print settings, the full assembly steps and what to measure before the
final print are in the
[README](https://github.com/mrdarrengriffin/fairy-light-driver/blob/main/case/pcb/README.md).

The earlier case for the hand-wired prototype is in
[`case/prototype/`](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/case/prototype).
