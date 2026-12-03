#!/usr/bin/env python3
"""Write lib/string-light-driver.pretty/XIAO_nRF54LM20A_SMD.kicad_mod: the XIAO nRF54LM20A soldered flat as an SMD
module (14 castellated edge pads, 9 half-pitch castellations, the underside pads).

Pad positions and sizes are measured from Seeed's own data (New_XIAO_Series_Footprints.zip, XIAO-nRF54LM20A-SMD, and
the XIAO nRF54LM20A V1.0 KiCad board, 2026-05-08), re-drawn here; pad numbers follow Seeed's footprint. Origin = module
centre, top view. USB-C end = +X (the receptacle overhangs the module edge by about 1.5 mm), IPEX/RF end = -X.
Pad functions (from Seeed's board netlist):
  1-7  D0..D6 (top row, D0 at the USB end)    8-14 D7..D10, 3V3, GND, VBUS (bottom row, VBUS at the USB end)
  23-28 D19..D24 (P0.00-P0.05), 29-31 D25..D27 (P3.09-P3.11): half-pitch castellations between the edge pads
  15-22 D11..D18 (P3.00-P3.07) underside       32 SWDIO  33 SWCLK  34 nRESET  35 GND  (nRF54 SWD, underside)
  36 SAMD11_SWDIO 37 SAMD11_SWCLK 38 SAMD11_nRESET 39 3V3        40 BAT+ (VBAT)  41 GND (battery pads)
  42 GND  43 SHPHLD  44 NFC1  45 NFC2 (RF end)                    46 exposed GND (three mask openings under the SoC)
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'lib', 'string-light-driver.pretty', 'XIAO_nRF54LM20A_SMD.kicad_mod')

PADS = []   # (num, x, y, w, h, shape)
for i in range(7):
    PADS.append((str(1 + i), 7.62 - 2.54 * i, -8.255, 0.95, 2.03, 'roundrect'))
    PADS.append((str(8 + i), -7.62 + 2.54 * i, 8.255, 0.95, 2.03, 'roundrect'))
for i, x in enumerate((6.35, 3.81, 1.27, -1.27, -3.81, -6.35)):
    PADS.append((str(23 + i), x, -8.655, 0.95, 1.23, 'rect'))
for i, x in enumerate((-6.35, -3.81, -1.27)):
    PADS.append((str(29 + i), x, 8.655, 0.95, 1.23, 'rect'))
for n, x, y in (('15', 3.862, 5.044), ('16', 1.322, 5.044), ('17', -1.217, 5.04), ('18', -3.754, 5.046),
                ('19', -3.76, -5.127), ('20', -1.266, -5.128), ('21', 1.322, -5.126), ('22', 3.862, -5.126),
                ('32', 8.703, -1.232), ('33', 8.703, 1.295), ('34', 6.163, -1.232), ('35', 6.163, 1.295),
                ('36', 3.623, -1.232), ('37', 3.623, 1.295), ('38', 1.083, -1.232), ('39', 1.077, 1.295)):
    PADS.append((n, x, y, 1.7, 1.7, 'circle'))
for n, x, y, w, h in (('40', -4.928, -0.961, 2.5, 1.1), ('41', -4.923, 1.039, 2.5, 1.1),
                      ('42', -9.248, 5.776, 2.3, 1.0), ('43', -9.248, 4.281, 2.3, 1.0),
                      ('44', -9.248, -4.276, 2.3, 1.0), ('45', -9.248, -5.778, 2.3, 1.0),
                      ('46', -1.75, -0.763, 3.3, 1.5), ('46', -1.632, -2.063, 2.65, 1.0), ('46', -1.023, 0.091, 2.0, 1.8)):
    PADS.append((n, x, y, w, h, 'roundrect'))

X0, X1, Y0, Y1 = -10.475, 10.48, -8.89, 8.89     # module PCB outline


def main():
    o = ['(footprint "XIAO_nRF54LM20A_SMD"\n\t(version 20241229)\n\t(generator "xiao_fp.py")\n\t(layer "F.Cu")\n'
         '\t(descr "Seeed XIAO nRF54LM20A soldered flat (SMD castellated + underside pads). USB-C at +X, IPEX/RF at -X. '
         'Pads measured from Seeed data, see xiao_fp.py")\n\t(tags "XIAO nRF54LM20A SMD castellated")\n\t(attr smd)\n',
         '\t(property "Reference" "MOD1" (at 0 -10.4 0) (layer "F.SilkS") (hide yes) (effects (font (size 1 1) (thickness 0.15))))\n',
         '\t(property "Value" "XIAO_nRF54LM20A" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n']
    for a, b in (((X0, Y0), (X1, Y0)), ((X1, Y0), (X1, Y1)), ((X1, Y1), (X0, Y1)), ((X0, Y1), (X0, Y0))):
        o.append('\t(fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width 0.1) (type solid)) (layer "F.Fab"))\n' % (a + b))
    # USB-C receptacle overhang (fab) and courtyard incl. the overhang
    o.append('\t(fp_rect (start 10.48 -4.5) (end 12.0 4.5) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n')
    o.append('\t(fp_rect (start -10.7 -9.4) (end 12.2 9.4) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n')
    o.append('\t(fp_text user "USB-C" (at 8.0 0 90) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))\n')
    o.append('\t(fp_text user "IPEX" (at -8.4 0 90) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))\n')
    for n, x, y, w, h, sh in PADS:
        extra = ' (roundrect_rratio 0.25)' if sh == 'roundrect' else ''
        o.append('\t(pad "%s" smd %s (at %.3f %.3f) (size %.3f %.3f) (layers "F.Cu" "F.Paste" "F.Mask")%s)\n'
                 % (n, sh, x, y, w, h, extra))
    o.append('\t(model "${KIPRJMOD}/lib/3d/XIAO_nRF54LM20A_standin.wrl" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n')
    o.append('\t(embedded_fonts no)\n)\n')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w').write(''.join(o))
    print('wrote', OUT, len(PADS), 'pads')


if __name__ == '__main__':
    main()
