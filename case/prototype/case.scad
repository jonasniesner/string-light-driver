// =====================================================================
// Smart battery string-light controller: 2-layer case
//   TOP layer    = LiPo bay (sliding dovetail lid with click detent),
//                  slide switch in the far end wall, screw bosses,
//                  pass-through hole down to the electronics.
//   BOTTOM layer = XIAO ESP32-C6 and DRV8833 loose-wired (no protoboard,
//                  no headers), each in its own cradle: ledges (wire/solder
//                  room underneath), rigid back stop, snap lips. USB-C window
//                  (thinned wall for full plug insertion), charge-LED hole,
//                  open wire channel to the light-cable exit + strain post.
//   Joined by 2x M3x16 screws from underneath (heat-set insert or
//   self-tapping into the top layer) + a tongue/groove rim + 2 snap hooks.
//
// Frame (all parts): x = length (0 = USB end), y = width (0 = "side A"),
// z = up. Each part is modelled in its own print orientation (z=0 = bed).
// Select with `part` (or -D 'part="top"' on the command line).
// =====================================================================

include <boards.scad>

part = "assembly";   // "bottom" | "top" | "lid" | "assembly"
// assembled-coordinate exports: "case_bottom" | "case_top" | "case_lid" |
// "xiao" | "drv8833" | "lipo" | "switch"

/* ---------- general ---------- */
tol      = 0.3;     // clearance on every fit
wall     = 2.0;     // side walls
corner_r = 3.0;     // outer vertical corner radius
floor_t  = 1.6;     // bottom layer floor
sep_t    = 1.6;     // top layer floor (= ceiling of the electronics bay)
$fn      = 40;

/* ---------- LiPo (The Pi Hut 2000 mAh) ---------- */
bat           = [60, 38, 8];   // cell L x W x T (lead exits a short end)
bat_extra_dep = 0.2;           // extra pocket depth (puffing / foam pad)
comp_len      = 7.0;           // end compartment (far end): lead exit, switch,
                               // pass-through, screw bosses

/* ---------- XIAO + DRV8833 cradles (no protoboard, wires soldered direct) ---------- */
xiao       = [21, 17.8, 1.0];  // XIAO ESP32-C6 PCB L x W x T (T unverified)
under_gap  = 1.5;              // boards sit on edge ledges this high (BAT pads / solder under)
usb_in     = 0.5;              // USB-C shell sits this far into the window (holds the USB end down)
lip        = 0.6;              // snap-lip overlap onto the PCB top
clip_t     = 0.8;              // snap post thickness (flex direction)
clip_well  = 1.0;              // posts start in a floor well this deep (longer = more flex)
drv        = [18.5, 16, 1.6];  // DRV8833 breakout PCB (unverified, measure)
drv_gap_x  = 4.0;              // wire channel between the two cradles
top_clear  = 3.0;              // air above the USB-C shell (wires)

/* ---------- USB-C + charge LED ---------- */
usb        = [8.94, 3.26];     // receptacle width x height (USB-C spec)
usb_r      = 1.2;              // corner radius of the window
usb_wall   = 1.0;              // wall thickness left at the port (plug reaches fully)
usb_plug   = [12.6, 7.0];      // plug overmould clearance recess (outside)
led_dy     = 6.0;              // charge LED y offset from USB centre (+y) - MEASURE
led_dz     = 0.5;              // LED centre above XIAO PCB top
led_d      = 1.9;              // LED hole (fits 1.75 mm clear filament as light pipe)

/* ---------- slide switch SS12D00G4 (mounted on its side) ---------- */
sw_body    = [8.6, 3.6, 3.5];  // length (y) x width (z) x height/depth (x)
sw_act     = [2.0, 1.5];       // actuator y x z cross-section
sw_travel  = 2.0;              // actuator travel
sw_yc      = 12.5;             // switch centre, from inner side-A face
sw_grip    = 0.0;              // extra squeeze on the cradle (negative = tighter)
sw_screws  = false;            // true: 2 holes for an eared switch (SS12D07 type)
sw_screw_pitch = 15;           // hole spacing for the eared type
sw_screw_d = 1.8;

/* ---------- light cable ---------- */
cable_d    = 3.0;              // exit hole (2-core cable)
cable_yc   = 0.5;              // exit position across the end wall (fraction of width)
post_d     = 5.0;              // strain-relief post
post_h     = 6.5;
post_from_end = 11;            // post centre from the far inner wall

/* ---------- joining: 2x M3 x 16 socket head cap screws from underneath ---------- */
join       = "selftap";        // "selftap" (2.5 mm pilot) | "insert" (M3 heat-set)
screw_len  = 16;               // under-head length
engage     = 8.5;              // thread engagement in the top layer (>= 8)
pilot_d    = 2.8;              // M3 self-tap hole (proven size)
insert_d   = 4.0;  insert_dep = 6.0;   // M3 heat-set insert hole (M3 x 5.7)
insert_thru= 3.2;              // hole beyond the insert for the screw tip
screw_clear= 3.2;              // M3 clearance (proven)
head_d     = 5.8;              // head counterbore (proven, SHCS ~5.5 x 3)
head_h     = 3.0;
col_d      = 8.4;              // bottom-layer screw column
boss_d     = 7.0;              // top-layer boss (sits in the end compartment)
boss_in    = 3.3;              // boss centre from the inner walls
tongue_w   = 1.0;  tongue_h = 1.2;     // rim tongue (bottom) / groove (top)
hook_x     = 8;   hook_len = 6;        // snap hooks at the USB end, both sides
hook_gap   = 1.0; hook_t   = 1.2;      // gap to wall, arm thickness
hook_barb  = 0.8; hook_bh  = 0.6;      // barb overhang / height
hook_rec   = 0.8;              // recess in top floor that the barb sits in

/* ---------- lid ---------- */
lid_t      = 1.8;
lid_g      = 0.8;              // dovetail bite into each side wall
det_len    = 12;               // detent tongue length (slits)
det_w      = 12;               // detent tongue width
det_r      = 0.5;              // detent ridge radius (on the end wall)
grip_n     = 5;                // finger ridges

/* ================= derived ================= */
pocket_L = bat[0] + 2*tol;
in_W     = bat[1] + 2*tol;
in_L     = pocket_L + comp_len;
L        = in_L + 2*wall;
W        = in_W + 2*wall;
H_b      = max(floor_t + under_gap + xiao[2] + usb[1] + top_clear,   // parts
               screw_len - engage + head_h + 0.1);                  // flush screw head
pocket_d = bat[2] + 2*tol + bat_extra_dep;
z0       = sep_t + pocket_d;                // lid seat (top-part frame)
H_t      = z0 + lid_t + tol;                // top height
H_all    = H_b + H_t;

usb_face = wall - usb_in;                   // x of the USB-C shell face
xiao_x0  = usb_face + xiao_usb_ovh;         // XIAO PCB USB-end edge
xiao_x1  = xiao_x0 + xiao[0];
usb_y    = W / 2;
xiao_z   = floor_t + under_gap;             // XIAO PCB underside
xiao_top = xiao_z + xiao[2];
usb_z    = xiao_top + usb[1]/2;
drv_x0   = xiao_x1 + 1.2 + drv_gap_x;       // DRV PCB near edge
drv_y0   = W / 2 - drv[1] / 2;
led_z    = xiao_top + led_dz;
bosses   = [[L - wall - boss_in, wall + boss_in],
            [L - wall - boss_in, W - wall - boss_in]];
sw_y     = wall + sw_yc;
cb_depth = H_b + engage - screw_len;        // head recess depth from the underside
boss_h   = engage + 0.5;                    // top boss height (from top underside)
assert(cb_depth >= head_h, "screw too long for this bottom height: head would stick out");
assert(boss_h < z0 - 0.3, "top boss would hit the lid");
pass_y   = [sw_y + sw_body[0]/2 + 3, W - wall - boss_in - boss_d/2 - 1];
pass_x   = [wall + pocket_L + 1.2, L - wall - 0.5];

echo(str("OUTER  L x W x H = ", L, " x ", W, " x ", H_all,
         "  (bottom ", H_b, ", top ", H_t, ")"));
echo(str("Screw: M3x", screw_len, ", head recess ", cb_depth, " deep, ", engage, " mm thread in top"));
echo(str("USB-C centre: y=", usb_y, " z=", usb_z, " from case underside"));

/* ================= helpers ================= */
module rr2d(x, y, r) {            // rounded rectangle, origin at corner
    if (r <= 0) square([x, y]);
    else translate([r, r]) offset(r = r) square([x - 2*r, y - 2*r]);
}
module outer2d()   { rr2d(L, W, corner_r); }
module inset2d(d)  { offset(r = -d) outer2d(); }
module rcube(s, r) { linear_extrude(s[2]) rr2d(s[0], s[1], r); }
// extrude a y-z profile along x
module along_x(len) { rotate([90, 0, 90]) linear_extrude(len) children(); }

/* ================= BOTTOM ================= */
module hook(side) {                       // side 0 = A (y low), 1 = B
    catch_z = H_b + sep_t - hook_rec + 0.15;  // barb underside (in bottom frame), 0.15 play
    yi = side == 0 ? wall + hook_gap : W - wall - hook_gap - hook_t;
    dir = side == 0 ? 1 : -1;
    translate([wall + hook_x, 0, 0]) along_x(hook_len)
        polygon(side == 0 ?
          [[yi, floor_t - 0.01], [yi + hook_t, floor_t - 0.01],
           [yi + hook_t, catch_z], [yi + hook_t + hook_barb, catch_z],
           [yi + hook_t, catch_z + hook_bh], [yi, catch_z + hook_bh]]
        : [[yi + hook_t, floor_t - 0.01], [yi, floor_t - 0.01],
           [yi, catch_z], [yi - hook_barb, catch_z],
           [yi, catch_z + hook_bh], [yi + hook_t, catch_z + hook_bh]]);
}

// snap post: rises from a floor well, flexes in `dir` (unit x or y), lip at z_lip
// pointing opposite to dir over the board edge. p = [x, y] of the post face
// that touches the board edge, w = width along the edge.
module snap_post(p, dir, w, z_lip) {
    hgt = z_lip + tol + 1.2;
    // post footprint: from the edge face outward by clip_t
    fx = dir[0] != 0 ? (dir[0] > 0 ? p[0] : p[0] - clip_t) : p[0] - w/2;
    fy = dir[1] != 0 ? (dir[1] > 0 ? p[1] : p[1] - clip_t) : p[1] - w/2;
    sx = dir[0] != 0 ? clip_t : w;
    sy = dir[1] != 0 ? clip_t : w;
    translate([fx, fy, floor_t - clip_well]) cube([sx, sy, hgt - floor_t + clip_well]);
    // lip with a 45-degree lead-in on top
    ang = dir[0] > 0 ? 180 : dir[0] < 0 ? 0 : dir[1] > 0 ? 270 : 90;
    translate([p[0], p[1], z_lip + tol]) rotate([0, 0, ang])
        rotate([90, 0, 0]) translate([0, 0, -w/2]) linear_extrude(w)
            polygon([[0, 0], [lip + tol, 0], [0, lip + tol + 0.4]]);
}
// well (relief) in the floor round a snap post so it can bend
module snap_well(p, dir, w) {
    fx = dir[0] != 0 ? (dir[0] > 0 ? p[0] : p[0] - clip_t - 0.8) : p[0] - w/2 - 0.5;
    fy = dir[1] != 0 ? (dir[1] > 0 ? p[1] : p[1] - clip_t - 0.8) : p[1] - w/2 - 0.5;
    sx = dir[0] != 0 ? clip_t + 0.8 : w + 1;
    sy = dir[1] != 0 ? clip_t + 0.8 : w + 1;
    translate([fx, fy, floor_t - clip_well]) cube([sx, sy, clip_well + 0.01]);
}
xiao_clips = [ for (s = [-1, 1]) [[xiao_x1 + tol, usb_y + s * (xiao[1]/2 - 1.2)], [1, 0], 2.0] ];
drv_clips  = [[[drv_x0 + drv[0]/2, drv_y0 + drv[1] + tol], [0, 1], 4.0]];

module board_cradles() {
    t = xiao_top;
    yc = usb_y;
    // XIAO: edge ledges under both long edges (castellations stay free on top)
    for (s = [-1, 1]) translate([xiao_x0 + 0.8, yc + s * (xiao[1]/2 - 0.5) - 0.5 - (s < 0 ? 0.5 : 0), floor_t - .01])
        cube([xiao[0] - 1.6, 1.5, under_gap + .01]);
    // XIAO: side guides only at the ends (the castellated pads between stay open for wires)
    for (s = [-1, 1], gx = [[xiao_x0, 1.8], [xiao_x1 - 1.8, 1.8]])
        translate([gx[0], s < 0 ? yc - xiao[1]/2 - tol - 1.2 : yc + xiao[1]/2 + tol, floor_t - .01])
            cube([gx[1], 1.2, t - floor_t + 0.6]);
    // XIAO: rigid back stop behind the far edge, centre (plug push goes here)
    translate([xiao_x1 + tol, yc - 3, floor_t - .01]) cube([1.2, 6, t - floor_t]);
    // XIAO: two snap lips over the far corners (USB end is held by the window)
    for (c = xiao_clips) snap_post(c[0], c[1], c[2], t);
    // DRV8833: ledges under the two pin-free long edges, stops at the pin ends
    dt = xiao_z + drv[2];
    for (s = [0, 1]) translate([drv_x0 + 3, s == 0 ? drv_y0 : drv_y0 + drv[1] - 1.2, floor_t - .01])
        cube([drv[0] - 6, 1.2, under_gap + .01]);
    for (s = [0, 1], c = [0, 1]) translate([s == 0 ? drv_x0 - tol - 1.2 : drv_x0 + drv[0] + tol,
                                            c == 0 ? drv_y0 : drv_y0 + drv[1] - 1.2, floor_t - .01])
        cube([1.2, 1.2, dt - floor_t]);
    // DRV8833: fixed lip on side A (tilt the board under it), snap lip on side B
    translate([drv_x0 + drv[0]/2 - 2, drv_y0 - tol - 1.2, floor_t - .01]) cube([4, 1.2, dt + tol + 1.2 - floor_t]);
    translate([drv_x0 + drv[0]/2 - 2, drv_y0 - tol, dt + tol]) cube([4, tol + lip + 0.4, 1.2]);
    for (c = drv_clips) snap_post(c[0], c[1], c[2], dt);
}

module bottom() {
    difference() {
        union() {
            difference() {
                linear_extrude(H_b) outer2d();
                translate([0, 0, floor_t]) linear_extrude(H_b) inset2d(wall);
            }
            // rim tongue (inner part of the wall) -> groove in the top layer
            translate([0, 0, H_b - 0.01]) linear_extrude(tongue_h + 0.01)
                difference() { inset2d(wall - tol/2 - tongue_w); inset2d(wall - tol/2); }
            // screw columns
            for (b = bosses) translate([b[0], b[1], 0]) cylinder(d = col_d, h = H_b);
            hook(0); hook(1);
            board_cradles();
            // strain-relief post with a 45-degree cap lip
            translate([L - wall - post_from_end, wall + in_W * cable_yc, floor_t - .01]) {
                cylinder(d = post_d, h = post_h);
                translate([0, 0, post_h - 1]) cylinder(d1 = post_d, d2 = post_d + 2, h = 1);
                translate([0, 0, post_h]) cylinder(d = post_d + 2, h = 0.8);
            }
        }
        // screw clearance + counterbore from underneath
        for (b = bosses) translate([b[0], b[1], 0]) {
            translate([0, 0, -1]) cylinder(d = screw_clear, h = H_b + 5);
            translate([0, 0, -1]) cylinder(d = head_d, h = cb_depth + 1);
        }
        for (c = concat(xiao_clips, drv_clips)) snap_well(c[0], c[1], c[2]);
        // USB-C: window + outside recess for the plug overmould (with lead-in chamfer)
        translate([-1, usb_y - (usb[0] + 2*tol)/2, usb_z - (usb[1] + 2*tol)/2])
            rcube_x([wall + 2, usb[0] + 2*tol, usb[1] + 2*tol], usb_r);
        hull() {
            translate([-0.01, usb_y - usb_plug[0]/2 - 0.6, usb_z - usb_plug[1]/2 - 0.6])
                rcube_x([0.01, usb_plug[0] + 1.2, usb_plug[1] + 1.2], 2);
            translate([-0.01, usb_y - usb_plug[0]/2, usb_z - usb_plug[1]/2])
                rcube_x([wall - usb_wall, usb_plug[0], usb_plug[1]], 1.5);
        }
        // charge-LED window
        translate([-1, usb_y + led_dy, led_z]) rotate([0, 90, 0]) cylinder(d = led_d, h = wall + 2);
        // light-cable exit (far end wall)
        translate([L - wall - 1, wall + in_W * cable_yc, floor_t + cable_d/2 + 1])
            rotate([0, 90, 0]) cylinder(d = cable_d + tol, h = wall + 2);
    }
}
// rounded box whose rounded edges run along x (for holes in the x walls)
module rcube_x(s, r) {
    translate([0, 0, 0]) rotate([90, 0, 90]) linear_extrude(s[0]) rr2d(s[1], s[2], min(r, s[1]/2, s[2]/2));
}

/* ================= TOP ================= */
module dovetail_profile(extra) {          // y-z profile of the lid channel
    h = lid_t + tol;
    polygon([[wall - lid_g, z0], [W - wall + lid_g, z0],
             [W - wall + lid_g - h, z0 + h], [W - wall + lid_g - h, z0 + h + extra],
             [wall - lid_g + h, z0 + h + extra], [wall - lid_g + h, z0 + h]]);
}

module switch_mount() {
    xb = L - wall - sw_body[2] - tol;     // back face of the switch body
    ylo = sw_y - sw_body[0]/2 - tol/2 - sw_grip;
    yhi = sw_y + sw_body[0]/2 + tol/2 + sw_grip;
    hz = sw_body[1] + tol;
    // cradle end blocks (left/right of the body)
    for (yy = [ylo - 1.5, yhi]) translate([xb, yy, sep_t - .01])
        cube([L - wall - xb + .01, 1.5, hz + 1]);
    // two flexible back clips at the body ends (clear of the pins), each with a
    // lip that hooks over the body's back-top edge
    for (cy = [ylo, yhi - 1.0]) {
        translate([xb - 1.0, cy, sep_t - .01]) cube([0.8, 1.0, hz + 0.01]);
        translate([0, cy, 0]) rotate([90, 0, 0]) mirror([0, 0, 1]) linear_extrude(1.0)
            polygon([[xb - 1.0, sep_t + hz], [xb + 0.4, sep_t + hz],
                     [xb - 1.0, sep_t + hz + 1.4]]);
    }
}

module top() {
    difference() {
        union() {
            difference() {
                linear_extrude(H_t) outer2d();
                // battery pocket + end compartment
                translate([0, 0, sep_t]) linear_extrude(pocket_d + 0.01) inset2d(wall);
                // dovetail lid channel (open at the far end)
                translate([wall, 0, 0]) along_x(L) dovetail_profile(1);
            }
            // screw bosses
            for (b = bosses) translate([b[0], b[1], 0]) cylinder(d = boss_d, h = boss_h);
            // battery end-stop rib between pocket and compartment
            translate([wall + pocket_L, pass_y[0] - 1, sep_t - .01]) cube([1, pass_y[1] - pass_y[0] + 2, 3]);
            switch_mount();
            // detent ridge on the open-end wall top
            translate([L - wall/2, W/2 - (det_w - 2)/2, z0]) rotate([-90, 0, 0])
                cylinder(r = det_r, h = det_w - 2, $fn = 24);
        }
        // groove for the bottom's rim tongue
        translate([0, 0, -1]) linear_extrude(tongue_h + tol + 1)
            difference() { inset2d(wall - tol - tongue_w); inset2d(wall); }
        // insert / pilot holes from underneath
        for (b = bosses) translate([b[0], b[1], -1])
            if (join == "insert") { cylinder(d = insert_d, h = insert_dep + 1);
                                    cylinder(d = insert_thru, h = boss_h + 2); }
            else cylinder(d = pilot_d, h = boss_h + 2);
        // hook slots + barb recess
        for (s = [0, 1]) {
            yw = s == 0 ? wall : W - wall;
            d  = s == 0 ? 1 : -1;
            sx = wall + hook_x - tol;
            slot_w = hook_gap + hook_t + tol;
            translate([sx, s == 0 ? yw - 0.01 : yw - slot_w, -1])
                cube([hook_len + 2*tol, slot_w + 0.01, sep_t + 2]);
            translate([sx, s == 0 ? yw : yw - slot_w - hook_barb - tol, sep_t - hook_rec])
                cube([hook_len + 2*tol, slot_w + hook_barb + tol, hook_rec + 1]);
        }
        // pass-through to the electronics bay (fits a JST-PH plug)
        translate([pass_x[0], pass_y[0], -1])
            rcube([pass_x[1] - pass_x[0], pass_y[1] - pass_y[0], sep_t + 2], 1);
        // switch actuator window through the far end wall
        sz = sep_t + (sw_body[1] + tol)/2;
        translate([L - wall - 1, sw_y - (sw_act[0] + sw_travel)/2 - tol, sz - sw_act[1]/2 - tol])
            cube([wall + 2, sw_act[0] + sw_travel + 2*tol, sw_act[1] + 2*tol]);
        if (sw_screws) for (dy = [-1, 1])
            translate([L - wall - 1, sw_y + dy * sw_screw_pitch/2, sz]) rotate([0, 90, 0])
                cylinder(d = sw_screw_d, h = wall + 2);
    }
}

/* ================= LID ================= */
lid_len = L - wall - tol;          // from the closed end stop to the outer far face
lid_wb  = in_W + 2*lid_g - 2*tol;  // bottom width
module lid() {
    difference() {
        union() {
            along_x(lid_len) polygon([[0, 0], [lid_wb, 0], [lid_wb - lid_t, lid_t], [lid_t, lid_t]]);
            // finger grip ridges
            for (i = [0 : grip_n - 1])
                translate([lid_len - det_len - 3 - i * 2.5, lid_wb/2 - 10, lid_t - 0.01])
                    rotate([-90, 0, 0]) linear_extrude(20) polygon([[-0.6, 0], [0.6, 0], [0, -0.8]]);
        }
        // detent tongue: two slits from the open end
        for (s = [-1, 1]) translate([lid_len - det_len, lid_wb/2 + s * det_w/2 - 0.5, -1])
            cube([det_len + 1, 1, lid_t + 2]);
        // relief channel so the ridge passes under the lid
        translate([-1, lid_wb/2 - (det_w - 1)/2, -1]) cube([lid_len - det_len + 2 + 1, det_w - 1, 1 + det_r + 0.15]);
        // detent groove under the tongue tip (over the ridge when closed)
        translate([lid_len - wall/2, lid_wb/2 - det_w/2, 0]) rotate([-90, 0, 0])
            cylinder(r = det_r + 0.15, h = det_w, $fn = 24);
    }
}

/* ================= preview dummies ================= */
/* ================= placed part models (assembled coordinates) ================= */
module place_xiao()  translate([xiao_x0, usb_y - xiao_pcb[1]/2, xiao_z]) xiao_model(false);
module place_drv()   translate([drv_x0, drv_y0, xiao_z]) drv_model(false);
module place_lipo()  translate([wall + tol, wall + tol, H_b + sep_t])
                         lipo_model(22, [pass_x[0] + 0.3 - wall - tol, (pass_y[0] + pass_y[1])/2 - jst_ph[0]/2 - wall - tol, -4]);
module place_switch() translate([L - wall, sw_y, H_b + sep_t]) rotate([0, 0, 180]) switch_model();
module dummies() { place_xiao(); place_drv(); place_lipo(); place_switch(); }

module assembly() {
    color("lightgray") bottom();
    color("gold", 0.6) translate([0, 0, H_b]) top();
    color("tomato", 0.6) translate([wall + tol, wall - lid_g + tol, H_b + z0]) lid();
    dummies();
}

if      (part == "bottom")      bottom();
else if (part == "top")         top();
else if (part == "lid")         lid();
else if (part == "assembly")    assembly();
else if (part == "case_bottom") bottom();
else if (part == "case_top")    translate([0, 0, H_b]) top();
else if (part == "case_lid")    translate([wall + tol, wall - lid_g + tol, H_b + z0]) lid();
else if (part == "xiao")        place_xiao();
else if (part == "drv8833")     place_drv();
else if (part == "lipo")        place_lipo();
else if (part == "switch")      place_switch();
