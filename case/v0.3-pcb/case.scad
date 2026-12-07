// String Light Driver v0.3: case for the PCB. Parametric OpenSCAD 2021.
// The board hangs from the LID on 4 M2 standoffs (its holes sit inside the LiPo's footprint, so they can't come up
// from the floor); the BASE is a tray with the LiPo bay under the board, the USB-C, switch and string-lead openings,
// a zip-tie anchor for the string leads and 3 screw bosses. Board numbers come from board.scad (generated from the
// KiCad board by export_board.py); nothing about the board is typed in here.
//   openscad -D 'part="base"' -o base.stl case.scad      (part = base | lid | assembly | exploded)
// Modelled in KiCad board coordinates (x right, y DOWN, z up from the board's top surface, origin = the board's
// top-left corner); the printable parts are mirrored in y at the end so they come out right-handed.
include <board.scad>

part = "assembly";      // base | lid | assembly | exploded; KiCad-frame parts for make_glb.py: base_k | lid_k | battery_k | board_k
show_base = true;       // assembly views: false = lid + board only

/* [Case] */
wall = 2.0;             // walls, floor and lid
tol = 0.3;              // clearance between printed parts and the board / cell / each other
r_out = 3.0;            // outer corner radius (vertical edges)
lid_edge = 0.8;         // lid top-edge rounding

/* [LiPo: The Pi Hut 2000 mAh, 60 x 38 x 8, ~100 mm lead with JST-PH] */
bat = [60, 38, 8];
bat_z_tol = 0.4;        // above the cell (it has some swell)
bat_gap = 0.6;          // between the deepest through-hole pin under the board and the cell

/* [Clearances] */
lid_gap = 2.6;          // above the tallest part (the XIAO's USB-C shell / module) to the lid underside
cable_zone = 8.3;       // board's right edge (terminal face) to the inner right wall: zip-tie anchor + lead bend
usb_pocket = [12.6, 7.0];   // outer pocket for the USB-C plug's overmould (USB-IF max overmould 12.35 x 6.5)
usb_web = 0.8;          // wall left at the USB-C face, so the plug mates fully (face 0.3 + 0.8 behind the outside)
sw_web = 0.7;           // wall left at the switch window
m2_pilot = 1.7;         // M2 self-tapping into plastic
m2_clear = 2.4;
m2_csk = 4.4;           // countersunk M2 head (DIN 965: 3.8 mm) + margin
standoff_d = 4.2;       // must stay inside each hole's copper keep-out (B_holes[i][2], radius to the nearest pad)
boss_d = 5.0;
pipe_od = 3.4;          // LED light pipes: 1.75 mm clear filament in a 1.9 mm bore
pipe_id = 1.9;
pipe_end = 0.8;         // pipe end above the LED top (0603 LED ~1.1 mm tall)
$fn = 48;

// ---------- derived (board coordinates) ----------
cx0 = B_usb_face_x - tol;                        // inner left wall: USB-C face + tol
cy1 = B_switch_act_tip_y + tol;                  // inner front wall: switch actuator tip + tol
cy0 = cy1 - (bat[1] + 2 * tol);                  // inner back wall: the cell's width sets the depth
cx1 = max(B_board_w + cable_zone, cx0 + bat[0] + 2 * tol + 4);
z_board_bot = -B_board_t;
z_bat_top = z_board_bot - B_below - bat_gap;
z_floor = z_bat_top - bat_z_tol - bat[2];        // inner floor
z_rim = B_xiao_z_top + lid_gap;                  // base rim = lid underside
z_lid = z_rim + wall;
inner = [cx1 - cx0, cy1 - cy0];
outer = [inner[0] + 2 * wall, inner[1] + 2 * wall, z_lid - (z_floor - wall)];
bosses = [[cx0 + boss_d / 2 + 0.1, cy0 + boss_d / 2 + 0.1], [cx1 - boss_d / 2 - 0.1, cy0 + boss_d / 2 + 0.1],
          [cx1 - boss_d / 2 - 0.1, cy1 - boss_d / 2 - 0.1]];
cable_y = (B_terminals_xy0[1] + B_terminals_xy1[1]) / 2;
cable_z = (B_terminals_entry_z[0] + B_terminals_entry_z[1]) / 2;
cable_win = [11, 4.6];
sw_win_x = [B_switch_act_x[0] - 0.6, B_switch_act_x[1] + B_switch_travel + 0.6];
sw_win_z = [B_switch_act_z[0] - 0.7, B_switch_act_z[1] + 0.7];
boss_z0 = z_bat_top + boss_d + 1.6;               // corbel bosses: their 45 deg underside ends just above the cell
tie_x = [cx0 + tol + bat[0] + tol + 0.2, cx1];   // anchor zone: past the cell's end
echo(str("CASE outer ", outer[0], " x ", outer[1], " x ", outer[2], " mm; inner ", inner[0], " x ", inner[1],
         "; base ", z_rim - z_floor + wall, " mm tall, lid ", wall, " mm + standoffs ", z_rim, " mm"));
assert(standoff_d / 2 < min([for (h = B_holes) h[2]]), "standoff wider than the copper keep-out round a hole");
assert(cy0 < -boss_d - 0.5, "no room for the battery lead / back bosses beside the board's top edge");
assert(tie_x[1] - tie_x[0] > 3, "no room for the zip-tie anchor past the cell");
for (b = bosses) assert(b[0] + boss_d / 2 < 0 || b[0] - boss_d / 2 > B_board_w || b[1] + boss_d / 2 < 0 ||
                        b[1] - boss_d / 2 > B_board_h, "boss over the board");

module rrect(size, r, h, c = false) {   // rounded rectangle prism, corner at origin (or centred)
  r = min(r, size[0] / 2 - 0.01, size[1] / 2 - 0.01);
  translate(c ? [-size[0] / 2, -size[1] / 2, 0] : [0, 0, 0])
    hull() for (x = [r, size[0] - r], y = [r, size[1] - r]) translate([x, y, 0]) cylinder(r = r, h = h);
}
module outer_shape(z0, h) translate([cx0 - wall, cy0 - wall, z0]) rrect([outer[0], outer[1]], r_out, h);
module cavity(z0, h, grow = 0) translate([cx0 - grow, cy0 - grow, z0]) rrect([inner[0] + 2 * grow, inner[1] + 2 * grow], r_out - wall, h);

// a window through a wall with a chamfered (45 deg) pocket on the outside; axis = the wall normal (outward)
// win/pocket = [width along the wall, height]; zc = centre height; depth = pocket depth from the outside
module window(win, pocket, depth, r = 1) {
  rotate([90, 0, 90]) {   // local: x = along the wall, y = up, z = outward
    translate([0, 0, -10]) rrect(win, r, 20, c = true);
    hull() {
      translate([0, 0, wall - depth]) rrect([pocket[0] - 0.6, pocket[1] - 0.6], r + 0.5, 0.01, c = true);
      translate([0, 0, wall]) rrect([pocket[0] + 0.6, pocket[1] + 0.6], r + 0.8, 0.01, c = true);
      translate([0, 0, wall + 1]) rrect([pocket[0] + 0.6, pocket[1] + 0.6], r + 0.8, 0.01, c = true);
    }
  }
}

module base_k() {
  difference() {
    union() {
      difference() {
        outer_shape(z_floor - wall, z_rim - z_floor + wall);
        cavity(z_floor, 100);
      }
      // screw bosses: corbels from the walls, starting above the cell, 45 deg underside (no supports)
      for (b = bosses) {
        cx = b[0] < (cx0 + cx1) / 2 ? cx0 : cx1; cy = b[1] < (cy0 + cy1) / 2 ? cy0 : cy1;
        intersection() {
          cavity(z_floor, z_rim - z_floor);
          hull() {
            translate([b[0], b[1], boss_z0]) cylinder(d = boss_d, h = z_rim - boss_z0);
            translate([cx - 0.5, cy - 0.5, boss_z0]) cube([1, 1, z_rim - boss_z0]);
            translate([cx - 0.5, cy - 0.5, boss_z0 - boss_d - 1.5]) cube([1, 1, 1]);
          }
        }
      }
      // zip-tie anchor for the string leads: two posts and a bar just under the lead path (also stops the cell)
      tie_w = tie_x[1] - tie_x[0];
      for (s = [-1, 1]) translate([tie_x[0], cable_y + s * 4.5 - 1.25, z_floor]) cube([tie_w, 2.5, cable_z - cable_win[1] / 2 - 0.4 - z_floor]);
      translate([tie_x[0], cable_y - 5.75, cable_z - cable_win[1] / 2 - 2.4]) cube([tie_w, 11.5, 2]);
    }
    for (b = bosses) translate([b[0], b[1], z_rim - 9]) cylinder(d = m2_pilot, h = 10);
    // USB-C: shell + tol, plus the overmould pocket
    translate([cx0 - wall, B_usb_y_c, (B_usb_z[0] + B_usb_z[1]) / 2]) mirror([1, 0, 0]) translate([-wall, 0, 0])
      window([B_usb_w + 2 * tol + 0.4, B_usb_z[1] - B_usb_z[0] + 2 * tol + 0.4], usb_pocket, wall - usb_web, 1.2);
    // slide switch: actuator over its full travel; front wall (+y)
    translate([(sw_win_x[0] + sw_win_x[1]) / 2, cy1, (sw_win_z[0] + sw_win_z[1]) / 2]) rotate([0, 0, 90])
      window([sw_win_x[1] - sw_win_x[0], sw_win_z[1] - sw_win_z[0]], [sw_win_x[1] - sw_win_x[0] + 4, sw_win_z[1] - sw_win_z[0] + 3],
             wall - sw_web, 0.6);
    // string leads: right wall, level with the terminal entries
    translate([cx1, cable_y, cable_z]) window(cable_win, cable_win + [1.6, 1.6], 0.8, 1.5);
  }
}

module lid_k() {
  difference() {
    union() {
      // plate with a rounded top edge
      hull() {
        outer_shape(z_rim, wall - lid_edge);
        translate([0, 0, z_lid - lid_edge]) intersection() {
          translate([cx0 - wall + lid_edge, cy0 - wall + lid_edge, 0]) rrect([outer[0] - 2 * lid_edge, outer[1] - 2 * lid_edge], r_out - lid_edge, lid_edge);
        }
      }
      // board standoffs (the board screws up into them with M2 x 5 self-tappers)
      for (h = B_holes) translate([h[0][0], h[0][1], 0]) cylinder(d = standoff_d, h = z_rim + 0.01);
      // LED light pipes
      for (l = B_leds) translate([l[0][0], l[0][1], 1.1 + pipe_end]) cylinder(d = pipe_od, h = z_rim - 1.1 - pipe_end + 0.01);
      // locating lip inside the base walls (gaps at the bosses)
      difference() {
        cavity(z_rim - 2, 2.01, -tol);
        cavity(z_rim - 3, 4, -tol - 1.2);
        for (b = bosses) translate([b[0], b[1], z_rim - 3]) cylinder(d = boss_d + 2 * tol + 2, h = 4);
      }
    }
    for (h = B_holes) translate([h[0][0], h[0][1], -1]) cylinder(d = m2_pilot, h = 8);
    for (l = B_leds) translate([l[0][0], l[0][1], 0]) cylinder(d = pipe_id, h = 40);
    for (b = bosses) translate([b[0], b[1], 0]) {
      cylinder(d = m2_clear, h = 40);
      translate([0, 0, z_lid - (m2_csk - m2_clear) / 2]) cylinder(d1 = m2_clear, d2 = m2_csk, h = (m2_csk - m2_clear) / 2 + 0.01);
    }
  }
}

// simple stand-ins for the assembly check and the site preview (not printed)
module board_k() {
  color("#1b1b1d") translate([0, 0, -B_board_t]) rrect([B_board_w, B_board_h], B_board_corner_r, B_board_t);
  color("#2a2a2e") translate([B_xiao_pcb_xy0[0], B_xiao_pcb_xy0[1], B_xiao_z_under]) cube(B_xiao_pcb);
  color("#202022") for (y = [B_xiao_pcb_xy0[1], B_xiao_pcb_xy0[1] + B_xiao_pcb[1] - 2.54])
    translate([B_xiao_pcb_xy0[0] + 1.5, y, 0]) cube([17.8, 2.54, B_xiao_z_under]);
  color("#b9b9bc") translate([B_usb_face_x, B_usb_y_c - B_usb_w / 2, B_usb_z[0]]) cube([B_usb_len, B_usb_w, B_usb_z[1] - B_usb_z[0]]);
  color("#3f8f5c") translate([B_terminals_xy0[0], B_terminals_xy0[1], 0]) cube([B_terminals_xy1[0] - B_terminals_xy0[0], B_terminals_xy1[1] - B_terminals_xy0[1], B_terminals_z_top]);
  color("#e8e6df") translate([B_j3_xy0[0], B_j3_xy0[1], 0]) cube([B_j3_xy1[0] - B_j3_xy0[0], B_j3_xy1[1] - B_j3_xy0[1], B_j3_z_top]);
  color("#d9d9dc") translate([B_switch_act_x[0] - 2.3, 25.9, 0]) cube([7.7, 4.1, 1.5]);
}
module battery_k() color("#8a8f99") translate([cx0 + tol, cy0 + tol, z_floor]) rrect([bat[0], bat[1]], 2, bat[2]);

module kicad2print() mirror([0, 1, 0]) children();   // KiCad's y points down

if (part == "base") kicad2print() base_k();
if (part == "lid") kicad2print() translate([0, 0, z_lid]) mirror([0, 0, 1]) lid_k();   // top face on the bed
if (part == "base_k") base_k();
if (part == "lid_k") lid_k();
if (part == "board_k") board_k();
if (part == "battery_k") battery_k();
if (part == "assembly" || part == "exploded") kicad2print() {
  e = part == "exploded" ? 30 : 0;
  if (show_base) { color("#2b2b2e") base_k(); battery_k(); }
  translate([0, 0, e]) { color("#38383c") lid_k(); board_k(); }
}
