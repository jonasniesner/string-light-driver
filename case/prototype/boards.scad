// =====================================================================
// Reference models of the parts inside the string-light controller case.
// Included by case.scad. Every model is in its own local frame (see each
// module); case.scad places them. Dims marked [UNVERIFIED] are typical
// values, not from a drawing: measure the real part.
// =====================================================================

/* ---------- Seeed XIAO ESP32-C6 ----------
   PCB 21 x 17.8 mm, single-sided parts, 14 castellated pads (7 per long
   side, 2.54 mm pitch, rows 15.24 mm apart = standard XIAO footprint),
   ceramic antenna + U.FL, BOOT + RESET buttons, red charge LED, orange user LED.
   Source: Seeed wiki "Getting Started with XIAO ESP32C6" (spec table) and
   the Seeed XIAO KiCad footprint (pad grid).
   Local frame: x = 0 at the PCB USB-end edge (x+ away from USB), y = 0 at a
   long edge, z = 0 at the PCB underside. */
xiao_pcb      = [21, 17.8, 1.0];   // thickness [UNVERIFIED: 1.0 assumed]
xiao_pitch    = 2.54;
xiao_row      = 15.24;             // pad-row spacing
xiao_usb      = [7.35, 8.94, 3.26];// receptacle L x W x H (USB-C mid-size SMT)
xiao_usb_ovh  = 1.2;               // receptacle overhang past PCB edge [UNVERIFIED]
xiao_led_xy   = [2.0, 8.9 + 6.0];  // charge LED (red, 0603) [UNVERIFIED position]
xiao_uled_xy  = [2.0, 8.9 - 6.0];  // user LED (orange) [UNVERIFIED position]
xiao_btn      = [2.6, 1.6, 0.9];   // BOOT/RESET tact buttons [UNVERIFIED size/pos]

module xiao_model(with_header = true, lift = 2.5, below = 3.0 + 1.6) {
    yc = xiao_pcb[1] / 2;
    // PCB with castellated half-holes
    color("black") difference() {
        cube(xiao_pcb);
        for (i = [0 : 6], s = [-1, 1])
            translate([xiao_pcb[0]/2 + (i - 3) * xiao_pitch, yc + s * (yc), -1])
                cylinder(d = 1.0, h = 3, $fn = 12);
    }
    // gold pads round the half-holes
    color("gold") for (i = [0 : 6], s = [-1, 1])
        translate([xiao_pcb[0]/2 + (i - 3) * xiao_pitch - 0.8, s < 0 ? 0 : xiao_pcb[1] - 1.2, xiao_pcb[2]])
            cube([1.6, 1.2, 0.03]);
    // USB-C receptacle on top, overhanging the USB edge
    color("silver") translate([-xiao_usb_ovh, yc - xiao_usb[1]/2, xiao_pcb[2]])
        rotate([90, 0, 90]) linear_extrude(xiao_usb[0])
            translate([1.1, 1.1]) offset(r = 1.1) square([xiao_usb[1] - 2.2, xiao_usb[2] - 2.2]);
    // ESP32-C6 QFN-40 (5 x 5) + flash, crystal
    color("dimgray") translate([9.5, yc - 2.5, xiao_pcb[2]]) cube([5, 5, 0.9]);
    color("dimgray") translate([9.5, yc + 3.2, xiao_pcb[2]]) cube([2.0, 3.0, 0.8]);
    color("silver") translate([15.2, yc - 4.5, xiao_pcb[2]]) cube([2.0, 1.6, 0.6]);
    // ceramic antenna + U.FL at the far end
    color("white") translate([xiao_pcb[0] - 2.0, yc - 1.6, xiao_pcb[2]]) cube([1.6, 3.2, 1.1]);
    color("gold") translate([xiao_pcb[0] - 4.6, yc + 3.6, xiao_pcb[2]]) cube([2.6, 2.6, 1.25]);
    // BOOT + RESET buttons beside the USB connector
    for (s = [-1, 1]) color("whitesmoke")
        translate([4.0, yc + s * 6.3 - xiao_btn[1]/2, xiao_pcb[2]]) cube(xiao_btn);
    // LEDs
    color("red")    translate([xiao_led_xy[0] - 0.4, xiao_led_xy[1] - 0.8, xiao_pcb[2]]) cube([0.8, 1.6, 0.5]);
    color("orange") translate([xiao_uled_xy[0] - 0.4, xiao_uled_xy[1] - 0.8, xiao_pcb[2]]) cube([0.8, 1.6, 0.5]);
    // battery pads on the underside (BAT- near D8, BAT+ near D5)
    color("gold") for (s = [-1, 1]) translate([11.5, yc + s * 2.5 - 1, -0.03]) cube([2.2, 2, 0.03]);
    if (with_header) for (i = [0 : 6], s = [-1, 1])
        translate([xiao_pcb[0]/2 + (i - 3) * xiao_pitch, yc + s * xiao_row / 2, 0])
            header_pin(lift, below);
}

/* ---------- 2.54 mm male header: one pin with its plastic spacer ----------
   Standard 0.64 mm square pin, 2.5 mm black spacer. Local frame: pin axis at
   x = y = 0, z = 0 at the TOP of the spacer (= underside of the board on it). */
module header_pin(lift = 2.5, below = 4.6, above = 0.6) {
    color("black") translate([-1.27, -1.27, -lift]) cube([2.54, 2.54, lift]);
    color("gold") translate([-0.32, -0.32, -lift - below]) cube([0.64, 0.64, lift + below + above + 1.0]);
}

/* ---------- DRV8833 breakout (generic Amazon multi-pack, purple/blue) ----------
   PCB ~18.5 x 16 mm, 2 rows of 6 pins on the 16 mm edges (row spacing
   15.24 mm): IN1-IN4, VCC, GND / OUT1-OUT4, EEP, ULT (labels vary by seller).
   DRV8833 in HTSSOP-16 (5.0 x 4.4 mm). Source: TI DRV8833 datasheet
   (package); board size from the seller listing ("18.5 x 16 mm") and
   dmccreary learning-micropython DRV8833 page ("~18 x 16 mm, varies by
   manufacturer"). [UNVERIFIED: exact PCB size + pin rows, measure yours]
   Local frame: x along 18.5, y along 16, z = 0 PCB underside. */
drv_pcb   = [18.5, 16, 1.6];
drv_row   = 15.24;
module drv_model(with_header = true, lift = 2.5, below = 4.6) {
    color("mediumpurple") difference() {
        cube(drv_pcb);
        for (i = [0 : 5], s = [-1, 1])
            translate([drv_pcb[0]/2 + s * drv_row/2, drv_pcb[1]/2 + (i - 2.5) * 2.54, -1])
                cylinder(d = 1.0, h = 4, $fn = 12);
    }
    color("dimgray") translate([drv_pcb[0]/2 - 2.5, drv_pcb[1]/2 - 2.2, drv_pcb[2]]) cube([5.0, 4.4, 1.2]);
    // a few 0603 passives
    color("tan") for (p = [[4.5, 3], [4.5, 12], [13, 3], [13, 12]])
        translate([p[0], p[1], drv_pcb[2]]) cube([1.6, 0.8, 0.5]);
    if (with_header) for (i = [0 : 5], s = [-1, 1])
        translate([drv_pcb[0]/2 + s * drv_row/2, drv_pcb[1]/2 + (i - 2.5) * 2.54, 0])
            header_pin(lift, below);
}

/* ---------- cut-down 2.54 mm protoboard ----------
   FR4 1.6 mm, 1.0 mm holes on a 2.54 mm grid, first hole 1.27 mm from the
   edges. Size = what you cut (default 40 x 30). Local frame: corner at
   origin, z = 0 underside. */
module protoboard_model(s = [40, 30, 1.6], fn = 6) {
    nx = floor((s[0] - 0.5) / 2.54);
    ny = floor((s[1] - 0.5) / 2.54);
    ox = (s[0] - (nx - 1) * 2.54) / 2;
    oy = (s[1] - (ny - 1) * 2.54) / 2;
    color("burlywood") difference() {
        cube(s);
        for (i = [0 : nx - 1], j = [0 : ny - 1])
            translate([ox + i * 2.54, oy + j * 2.54, -1]) cylinder(d = 1.0, h = s[2] + 2, $fn = fn);
    }
}

/* ---------- The Pi Hut 2000 mAh 3.7 V LiPo ----------
   60 x 38 x 8 mm pouch (incl. protection PCB under tape at the lead end),
   ~100 mm lead, JST-PH 2-pin plug. Source: thepihut.com product page
   "2000mAh 3.7V LiPo Battery". JST PHR-2 housing 5.95 x 4.5 x 6.0 mm
   (JST PH datasheet). Local frame: x along 60 (lead end at x = 60),
   z = 0 underside. Lead shown cut short, plug parked beside the cell end. */
lipo     = [60, 38, 8];
jst_ph   = [5.95, 4.5, 6.0];   // W x D x H of PHR-2 housing
module lipo_model(lead_y = 22, plug_pos = [62, 22, -4]) {
    color("silver") hull() for (x = [1, lipo[0] - 1], y = [1, lipo[1] - 1])
        translate([x, y, 0]) cylinder(r = 1, h = lipo[2], $fn = 12);
    color("gold", 0.8) translate([lipo[0] - 6, 2, lipo[2]]) cube([5.5, lipo[1] - 4, 0.05]); // PCM tape
    // red + black lead out of the end, over the end-stop rib, down to the plug
    for (k = [0, 1]) color(k == 0 ? "red" : "black") {
        a = [lipo[0], lead_y + k * 1.4, lipo[2] / 2];
        b = [plug_pos[0] + jst_ph[1]/2, lead_y + k * 1.4, lipo[2] / 2];
        c = [plug_pos[0] + jst_ph[1]/2, plug_pos[1] + 2 + k * 2, plug_pos[2] + jst_ph[2]];
        hull() { translate(a) sphere(d = 1.2, $fn = 8); translate(b) sphere(d = 1.2, $fn = 8); }
        hull() { translate(b) sphere(d = 1.2, $fn = 8); translate(c) sphere(d = 1.2, $fn = 8); }
    }
    // JST-PH plug standing in the pass-through hole (wires up)
    color("white") translate(plug_pos) cube([jst_ph[1], jst_ph[0], jst_ph[2]]);
}

/* ---------- SS12D00G4 mini slide switch (SPDT) ----------
   Body 8.6 x 3.6 x 3.5 mm, actuator 2.0 x 1.5 mm x 4 mm (G4 = 4 mm handle),
   3 pins 0.5 x 0.3 mm, 3 mm long, pitch 3.0 mm.
   [UNVERIFIED: no maker drawing found for SS12D00; values from common
   listings / the C&K SS-12D family (3.5 mm frame, 2 mm travel)].
   Local frame: actuator face at x = 0 pointing -x, body back at x = +3.5,
   y centred, z = 0 body bottom (mounted on its side in the case). */
sw_m_body = [8.6, 3.6, 3.5];
module switch_model(throw = 0) {
    color("dimgray") translate([0, -sw_m_body[0]/2, 0]) cube([sw_m_body[2], sw_m_body[0], sw_m_body[1]]);
    color("silver") translate([0.01, -sw_m_body[0]/2 + 0.01, 0.01]) cube([0.4, sw_m_body[0] - 0.02, sw_m_body[1] - 0.02]);
    color("black") translate([-4, -1.0 + throw, sw_m_body[1]/2 - 0.75]) cube([4, 2.0, 1.5]);
    color("silver") for (i = [-1 : 1])
        translate([sw_m_body[2], i * 3.0 - 0.25, sw_m_body[1]/2 - 0.15]) cube([3, 0.5, 0.3]);
}
