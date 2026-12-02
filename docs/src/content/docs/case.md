---
title: Case
description: The OpenSCAD case for the hand-wired prototype; a PCB case is still to be designed.
---

<div class="callout note">

This case is for the **hand-wired prototype** (XIAO ESP32-C6 + DRV8833 breakout + loose wires). A case for the v0.2
PCB is **still to be designed**.

</div>

![The two-layer case assembled: electronics bay below, LiPo layer above, sliding lid](../../../../case/assembly.png)

Source: [`case/`](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/case) (OpenSCAD, parametric).

- Two layers: the **bottom** holds the electronics, the **top** holds the LiPo, closed by a **dovetail slide lid**.
  Outer size **71.6 x 42.6 x 23.1 mm**.
- Print with no supports: `bottom.stl` and `top.stl` floor on the bed, `lid.stl` flat with the grip ridges up. PETG
  or PLA, 0.2 mm layers, at least 3 walls.
- Joined with 2x **M3 x 16** socket-head screws, self-tapping (2.8 mm hole) or into heat-set inserts
  (`join="insert"`).
- USB-C window, charge-LED hole (a piece of clear 1.75 mm filament works as a light pipe), cable exit with a
  strain-relief post, a slide-switch cradle and a JST pass-through.
- `preview/` holds every part and board as STLs in assembled coordinates, to check the fit in a slicer.

Build a part: `openscad -D 'part="top"' -o top.stl case.scad` (`bottom`, `top`, `lid`, `assembly`). Re-measure your
boards, switch and LiPo before the final print; the variables are listed in the
[case README](https://github.com/mrdarrengriffin/fairy-light-driver/blob/main/case/README.md).
