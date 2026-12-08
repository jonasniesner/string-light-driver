"""Footprints drawn from the datasheets for the fresh design. Run: python3 gen_fp.py

U1  TI TPS63070 RNM0015A (VQFN-HR 15, 2.5 x 3 mm): TI drawing 4222000/B 03/2020,
    "EXAMPLE BOARD LAYOUT" and "EXAMPLE STENCIL DESIGN" (datasheet SLVSC58B, pages 39-41).
SW2 XKB TS-1185EC-B-D-B (3 x 4 mm, 4 SMD terminals): XKB drawing rev A1 2025-06-05, "PCB LAYOUT".
    Internal pairing (top row = one contact, bottom row = the other) from the LCSC/EasyEDA symbol of C2689696.
J4  DORABO DB125-3.5-4P-GN-S (3.5 mm screw terminal): DORABO drawing DB125-3.5-XXP-C-S T0-1 2022-04-06.
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib', 'fresh.pretty')
W = 0.1  # fab/silk line width


def f(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')


def txt(kind, value, x, y, layer, hide=False):
    h = ' (hide yes)' if hide else ''
    return (f'\t(property "{kind}" "{value}" (at {f(x)} {f(y)} 0) (layer "{layer}"){h}\n'
            f'\t\t(effects (font (size 1 1) (thickness 0.15))))\n')


def line(x1, y1, x2, y2, layer, w=W):
    return (f'\t(fp_line (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) '
            f'(stroke (width {f(w)}) (type solid)) (layer "{layer}"))\n')


def rect(x1, y1, x2, y2, layer, w=0.05):
    return (f'\t(fp_rect (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) '
            f'(stroke (width {f(w)}) (type solid)) (fill no) (layer "{layer}"))\n')


def poly(pts, layer):
    xy = ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts)
    return f'\t(fp_poly (pts {xy}) (stroke (width 0) (type solid)) (fill yes) (layer "{layer}"))\n'


def rpoly(x1, y1, x2, y2, layer):
    return poly([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], layer)


def circle(x, y, r, layer, fill=False, w=W):
    return (f'\t(fp_circle (center {f(x)} {f(y)}) (end {f(x + r)} {f(y)}) '
            f'(stroke (width {f(w)}) (type solid)) (fill {"yes" if fill else "no"}) (layer "{layer}"))\n')


def footprint(name, descr, tags, attr, body):
    return (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "gen_fp.py")\n\t(layer "F.Cu")\n'
            f'\t(descr "{descr}")\n\t(tags "{tags}")\n\t(attr {attr})\n' + body + ')\n')


# ---------------------------------------------------------------- U1 RNM0015A
def rnm0015a():
    # TI land pattern coordinates are given with +y up (pin 1 top-left); KiCad has +y down: Y(y) = -y.
    Y = lambda y: -y
    b = txt('Reference', 'REF**', 0, -2.6, 'F.SilkS') + txt('Value', 'TI_RNM0015A', 0, 2.6, 'F.Fab')
    # non-solder-mask-defined pads 1-6, 14, 15: 0.6 x 0.25, R0.05, mask 0.05 max all around
    nsmd = [('1', -1.15, 0.75, 0.6, 0.25), ('2', -1.15, 0.25, 0.6, 0.25), ('3', -1.15, -0.25, 0.6, 0.25),
            ('4', -1.15, -0.75, 0.6, 0.25), ('5', -0.725, -1.4, 0.25, 0.6), ('6', -0.225, -1.4, 0.25, 0.6),
            ('14', -0.225, 1.4, 0.25, 0.6), ('15', -0.725, 1.4, 0.25, 0.6)]
    for n, x, y, w, h in nsmd:
        b += (f'\t(pad "{n}" smd roundrect (at {f(x)} {f(Y(y))}) (size {f(w)} {f(h)}) '
              f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2) (solder_mask_margin 0.05))\n')
    # solder-mask-defined pads 7-13: copper 0.05 larger all around than the mask opening.
    # Copper = plain pads on F.Cu only; mask openings and paste are drawn as polygons below.
    cu = [('13', 0.10, 1.05, 0.525, 1.75), ('12', 0.525, 1.05, 0.95, 1.75),      # VIN, one U-shaped land
          ('7', 0.10, -1.75, 0.525, -1.05), ('8', 0.525, -1.75, 0.95, -1.05),    # VOUT, one U-shaped land
          ('11', 0.05, 0.325, 1.50, 0.675),                                     # L1
          ('10', -0.30, -0.175, 1.50, 0.175),                                   # PGND
          ('9', 0.05, -0.675, 1.50, -0.325)]                                    # L2
    for n, x1, y1, x2, y2 in cu:
        b += (f'\t(pad "{n}" smd rect (at {f((x1 + x2) / 2)} {f(Y((y1 + y2) / 2))}) '
              f'(size {f(x2 - x1)} {f(y2 - y1)}) (layers "F.Cu"))\n')
    # mask openings (= stencil apertures for 7/8 and 12/13)
    u_vin = [(0.15, 1.10), (0.40, 1.10), (0.40, 1.35), (0.65, 1.35), (0.65, 1.10), (0.90, 1.10), (0.90, 1.70), (0.15, 1.70)]
    u_vout = [(0.15, -1.10), (0.90, -1.10), (0.90, -1.70), (0.65, -1.70), (0.65, -1.35), (0.40, -1.35), (0.40, -1.70), (0.15, -1.70)]
    for u in (u_vin, u_vout):
        pts = [(x, Y(y)) for x, y in u]
        b += poly(pts, 'F.Mask') + poly(pts, 'F.Paste')
    for x1, y1, x2, y2 in [(0.10, 0.375, 1.45, 0.625), (-0.25, -0.125, 1.45, 0.125), (0.10, -0.625, 1.45, -0.375)]:
        b += rpoly(x1, Y(y1), x2, Y(y2), 'F.Mask')
    # paste for the exposed pads 9-11: two windows each, 85 % coverage (TI stencil example, 0.125 mm)
    for cx, w, y in [(0.388, 0.575, 0.5), (1.163, 0.575, 0.5), (0.14, 0.72, 0.0), (1.06, 0.72, 0.0),
                     (0.388, 0.575, -0.5), (1.163, 0.575, -0.5)]:
        b += rpoly(cx - w / 2, Y(y) - 0.125, cx + w / 2, Y(y) + 0.125, 'F.Paste')
    # body 2.5 x 3.0, pin 1 at top-left
    b += line(-1.25, -1.0, -0.75, -1.5, 'F.Fab') + line(-0.75, -1.5, 1.25, -1.5, 'F.Fab')
    b += line(1.25, -1.5, 1.25, 1.5, 'F.Fab') + line(1.25, 1.5, -1.25, 1.5, 'F.Fab') + line(-1.25, 1.5, -1.25, -1.0, 'F.Fab')
    b += circle(-1.75, -1.3, 0.1, 'F.SilkS', fill=True, w=0.05)
    b += rect(-1.65, -1.95, 1.70, 1.95, 'F.CrtYd')   # 0.2 mm: the VIN / VOUT caps sit right at the pins
    return footprint('TI_RNM0015A_VQFN-HR-15_2.5x3mm', 'TI RNM0015A VQFN-HR 15 pins 2.5x3 mm (TPS63070). Land pattern and stencil per TI 4222000/B. Pads 7-13 solder-mask defined',
                     'TPS63070 RNM0015A VQFN-HR', 'smd', b)


# ---------------------------------------------------------------- SW2 TS-1185EC-B-D-B
def ts1185():
    b = txt('Reference', 'REF**', 0, -2.4, 'F.SilkS') + txt('Value', 'TS-1185EC-B-D-B', 0, 2.4, 'F.Fab')
    # PCB layout: outer 5.10 x 2.40, inner gap 2.60 -> pads 1.25 x 0.60 at x +-1.925, y +-0.90
    for n, x, y in [('1', -1.925, -0.9), ('1', 1.925, -0.9), ('2', -1.925, 0.9), ('2', 1.925, 0.9)]:
        b += f'\t(pad "{n}" smd rect (at {f(x)} {f(y)}) (size 1.25 0.6) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
    b += rect(-1.825, -1.5, 1.825, 1.5, 'F.Fab', W) + circle(0, 0, 0.85, 'F.Fab')
    b += line(-1.0, -1.6, 1.0, -1.6, 'F.SilkS', 0.12) + line(-1.0, 1.6, 1.0, 1.6, 'F.SilkS', 0.12)
    b += rect(-2.8, -1.8, 2.8, 1.8, 'F.CrtYd')
    return footprint('SW_XKB_TS-1185EC-B-D-B_4x3mm', 'XKB TS-1185EC-B-D-B tact switch 4x3x2 mm, 4 SMD terminals. Top pair = contact 1, bottom pair = contact 2',
                     'tact switch 3x4 TS-1185', 'smd', b)


# ---------------------------------------------------------------- J4 DB125-3.5-4P
def db125(n=4):
    p = 3.5
    b = txt('Reference', 'REF**', p * (n - 1) / 2, -5.0, 'F.SilkS') + txt('Value', f'DB125-3.5-{n}P', p * (n - 1) / 2, 5.6, 'F.Fab')
    for i in range(n):
        shape = 'roundrect' if i == 0 else 'circle'
        rr = ' (roundrect_rratio 0.25)' if i == 0 else ''
        b += (f'\t(pad "{i + 1}" thru_hole {shape} (at {f(i * p)} 0) (size 2.2 2.2) (drill 1.2) '
              f'(layers "*.Cu" "*.Mask"){rr})\n')
    x1, x2 = -1.75, (n - 1) * p + 1.75
    y1, y2 = -3.5, 3.9            # 7.40 deep, pins 3.90 from the wire-entry face (assumed +y, as the Phoenix PT)
    b += rect(x1, y1, x2, y2, 'F.Fab', W) + line(x1, 3.3, x2, 3.3, 'F.Fab')
    b += rect(x1 - 0.12, y1 - 0.12, x2 + 0.12, y2 + 0.12, 'F.SilkS', 0.12)
    b += line(x1 - 0.5, 1.2, x1 - 0.5, -1.2, 'F.SilkS', 0.12)   # pin 1 marker
    b += rect(x1 - 0.75, -3.75, x2 + 0.25, 4.15, 'F.CrtYd')
    return footprint(f'TerminalBlock_DORABO_DB125-3.5-{n}P_P3.50mm', f'DORABO DB125-3.5-{n}P screw terminal, pitch 3.5 mm, drill 1.2 mm (pin 0.5x0.85), body 7.4 deep, pins 3.9 from the front face',
                     'terminal block DB125 3.5mm', 'through_hole', b)


if __name__ == '__main__':
    for fn, body in [('TI_RNM0015A_VQFN-HR-15_2.5x3mm', rnm0015a()), ('SW_XKB_TS-1185EC-B-D-B_4x3mm', ts1185()),
                     ('TerminalBlock_DORABO_DB125-3.5-4P_P3.50mm', db125())]:
        open(os.path.join(OUT, fn + '.kicad_mod'), 'w').write(body)
        print('wrote', fn)
