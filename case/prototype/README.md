# String-light controller case

> **For the hand-wired prototype** (XIAO ESP32-C6 + DRV8833 breakout + loose wires), not the PCB in `hardware/`.
> The v0.3 PCB's case is in [`../v0.3-pcb/`](../v0.3-pcb/); a v0.4 case will follow.

This is a parametric OpenSCAD case (`case.scad`) with two layers. The top layer holds the LiPo and the bottom layer holds the electronics.
Outer size: **71.6 x 42.6 x 23.1 mm**. The bottom layer is 10.6 mm tall and the top layer 12.5 mm.
The LiPo is held in a 7 mm end compartment rather than a side strip, because that came out narrower than the
68 x 46 target. Set `part` to `bottom` / `top` / `lid` / `assembly`:
`openscad -D 'part="top"' -o top.stl case.scad`.

## Part models / preview
`boards.scad` (included by `case.scad`) models the XIAO ESP32-C6, the DRV8833, the LiPo with its lead and JST plug, and the switch. Sources and any unverified dims are noted in the comments.
`preview/` holds every case part and board as an STL in **assembled coordinates**. Load them together in a slicer or viewer to check the fit. `preview/dims.json` lists the key dims and their source for each part.

## Parts and print orientation (no supports)
| File | Print | Notes |
|---|---|---|
| `bottom.stl` | floor on the bed | electronics bay. Has the USB-C window (wall thinned to 1 mm in a recess so the plug seats fully), a 1.9 mm charge-LED hole, the cable exit and strain-relief post, XIAO and DRV8833 cradles (no protoboard), 2 snap hooks and 2 M3 screw columns (3.2 mm clearance, 5.8 mm head recess 3.1 mm deep from below, flush) |
| `top.stl` | floor on the bed | LiPo pocket and end compartment. Has the slide-switch cradle, the actuator window in the far end wall, the JST pass-through, M3 bosses (2.8 mm self-tap hole, 8.5 mm engagement), and a dovetail channel for the lid with 45 degree overhangs |
| `lid.stl` | flat, grip ridges up | dovetail slide lid. Its detent tongue clicks over a ridge on the end wall |

Suggested material is PETG or PLA. Use 0.2 mm layers and at least 3 walls.

## Assembly order
1. Wire the boards with loose wires and no headers. The JST-PH pigtail goes to the XIAO BAT pads on the underside, with battery + running through the switch. Run the DRV8833 IN/VCC/GND wires to the XIAO castellations. The cradles hold the boards 1.5 mm off the floor so there's room for the solder blobs and wires underneath.
2. Joining is 2x **M3 x 16** socket head cap screws. The default `join="selftap"` cuts its own thread in the 2.8 mm hole. With `join="insert"`, heat-set 2x M3 inserts (4.0 mm hole, 6 mm deep) into the top layer from underneath first.
3. Push the switch actuator through the end-wall window, then rock the body down until the two back clips snap. Add a dab of hot glue if it's loose.
4. Fit the **XIAO** USB end first: tilt it so the USB-C shell enters the window (it sits 0.5 mm into the wall, which holds that end down). Then press the far end down until the two corner lips snap over it. A rigid stop behind the board takes the force when a cable is plugged in. Fit the **DRV8833** by tilting its side-A edge under the fixed lip, then pressing side B down until the snap lip clicks. To remove either board, flex its snap post back with a fingernail. Route the wires through the 4 mm channel between the cradles and on past them.
5. Run the light cable in through the end hole, take 1 to 2 turns round the post, and solder it to the DRV8833 outputs.
6. Feed the pigtail and switch wires down through the pass-through. Hook the USB end of the top layer onto the 2 snap hooks, close it, and drive the 2 M3 x 16 screws up from underneath. The heads sit flush in their recesses.
7. Put the LiPo in with its lead end towards the switch end, plug in the JST in the end compartment, and slide the lid in until it clicks.

## Re-measure before the final print
- **DRV8833 board** `drv` (18.5 x 16 x 1.6 assumed) and its pin-row layout.
- **XIAO:** PCB thickness `xiao[2]` (1.0 assumed) and how far the USB-C shell overhangs the PCB, `xiao_usb_ovh` (1.2 assumed). Both set where the USB-C lines up with the window.
- **Charge LED position** `led_dy`/`led_dz`. I couldn't find a drawing for the C6, so the value is a guess: beside the USB-C port, 6 mm off its centre line. Check it against the real board. A piece of 1.75 mm clear filament in the hole works as a light pipe.
- **Switch:** SS12D00G4 dimensions are typical values (body 8.6 x 3.6 x 3.5 mm, actuator 2 x 1.5 mm, 2 mm travel). For an eared switch, set `sw_screws=true`.
- **LiPo** actual size, and which end the lead exits from.
- **Screws:** recess depth = bottom height + `engage` - `screw_len`. If the bottom height changes, it updates itself; an assert warns if the head would stick out.
