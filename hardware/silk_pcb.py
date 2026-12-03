#!/usr/bin/env python3
"""Silkscreen redesign (Home Assistant hardware style: matte black mask, white labels, lots of air).

Reads the DRC-clean string-light-driver.kicad_pcb, drops its board-level silk texts, sets a black-mask / white-silk
stackup, and writes string-light-driver.silk.kicad_pcb with the new silkscreen. The original board is not touched.
Usage: python3 silk_pcb.py [--minimal]      (--minimal: no block diagram on the bottom)
Labels use KiCad's built-in stroke font (no font dependency), >= 1.0 mm tall with 0.15 mm strokes (JLC minimums),
1.2 mm where there is room. Only the product name is Greybeard: it is placed as text and then converted to
silkscreen polygons, so the board opens and plots without the font. Regenerating needs the font installed
(fonts/Greybeard-11px*.ttf -> ~/.local/share/fonts/, fc-cache). Then run j3_vertical.py and isen_h4.py.
"""
import os, re, subprocess, sys, uuid
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'string-light-driver.kicad_pcb')
MINIMAL = '--minimal' in sys.argv
OUT = os.path.join(HERE, 'string-light-driver.silk%s.kicad_pcb' % ('-minimal' if MINIMAL else ''))
OX, OY, W, H = 100.0, 100.0, 55.0, 30.0
TITLE_FONT = 'Greybeard 11px'   # product name only; converted to polygons below
MIN = 1.0                       # JLC min text height
STD = 1.2                       # preferred label height
LW = 0.15                       # JLC min silk line
items = []


def _u():
    return str(uuid.uuid4())


def text(s, x, y, size=STD, side='F', bold=False, just='left', rot=0, face=None):
    """Board coords for 'F'. For 'B', x is the bottom VIEW coordinate (from the left as seen from below).
    size = text height in mm (KiCad stroke font unless face is given), never below MIN."""
    size = max(size, MIN)
    if side == 'B':
        x = W - x
    j = [] if just == 'center' else [just]
    if side == 'B':
        j.append('mirror')
    jj = '(justify %s)' % ' '.join(j) if j else ''
    f = '(face "%s") ' % face if face else ''
    items.append('(gr_text "%s" (at %.3f %.3f %g) (layer "%s.SilkS") (uuid "%s") (effects (font %s'
                 '(size %.2f %.2f) (thickness %.2f)%s) %s))'
                 % (s, OX + x, OY + y, rot, side, _u(), f, size, size, LW, ' (bold yes)' if bold else '', jj))


_ADV = None
_MEASURE = r"""
import json, sys, pcbnew
b = pcbnew.BOARD(); out = {}
def w(s):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetTextSize(pcbnew.VECTOR2I(1000000, 1000000)); t.SetTextThickness(0)
    return pcbnew.ToMM(t.GetBoundingBox().GetWidth())
bar = w('||')
for c in sys.argv[1]:
    out[c] = w('|' + c + '|') - bar
print(json.dumps(out))
"""


def tw(s, size=STD, face=None):
    """Text width in mm: KiCad stroke font advances (measured once with pcbnew in a subprocess: measuring in this
    process upsets the SWIG bindings later), plus the stroke; face = monospaced Greybeard (0.75 x size per char)."""
    global _ADV
    if face:
        return len(s) * 0.75 * size
    if _ADV is None:
        import json, string, subprocess
        chars = string.printable.strip() + ' −→·'
        r = subprocess.run([sys.executable, '-c', _MEASURE, chars], capture_output=True, text=True, check=True)
        _ADV = json.loads(r.stdout.strip().splitlines()[-1])
    return sum(_ADV.get(c, 0.8) for c in s) * size + LW


def _p(x, y, side):
    return (OX + (W - x if side == 'B' else x), OY + y)


def line(x1, y1, x2, y2, side='F', w=LW):
    a, b = _p(x1, y1, side), _p(x2, y2, side)
    items.append('(gr_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (layer "%s.SilkS") '
                 '(uuid "%s"))' % (a + b + (w, side, _u())))


def poly(pts, side='F', fill=True):
    p = ' '.join('(xy %.3f %.3f)' % _p(x, y, side) for x, y in pts)
    items.append('(gr_poly (pts %s) (stroke (width %.2f) (type solid)) (fill %s) (layer "%s.SilkS") (uuid "%s"))'
                 % (p, LW, 'yes' if fill else 'no', side, _u()))


def circle(x, y, r, side='F', fill=False):
    c = _p(x, y, side)
    items.append('(gr_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (fill %s) '
                 '(layer "%s.SilkS") (uuid "%s"))' % (c + (c[0] + r, c[1], LW, 'yes' if fill else 'no', side, _u())))


def arrow(x1, y1, x2, y2, side='F', head=0.55):
    """Thin line from (x1,y1) to (x2,y2) with a small filled head at the end (axis-aligned only)."""
    dx, dy = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
    bx, by = x2 - dx * head, y2 - dy * head
    line(x1, y1, bx, by, side)
    hw = head * 0.5
    poly([(x2, y2), (bx - dy * hw, by - dx * hw), (bx + dy * hw, by + dx * hw)], side)


# ---------------------------------------------------------------- top ----------------------------------------------
def bolt(x, y, h=1.5, side='F'):
    """Small lightning bolt (power / charge), top-left at (x, y), height h."""
    k = h / 1.6
    poly([(x + 0.55 * k, y), (x, y + 0.9 * k), (x + 0.36 * k, y + 0.9 * k), (x + 0.12 * k, y + 1.6 * k),
          (x + 0.8 * k, y + 0.6 * k), (x + 0.44 * k, y + 0.6 * k), (x + 0.75 * k, y)], side)


def top():
    # USB-C + charge bolt; the arrow runs left then down to the XIAO's USB-C end (the port overhangs the left edge)
    text('USB-C', 4.4, 1.5)          # right of the H3 mounting hole (2.8, 2.8, d 2.2)
    bolt(4.8 + tw('USB-C'), 0.75)
    line(4.0, 1.5, 1.0, 1.5)
    arrow(1.0, 1.5, 1.0, 5.6)
    text('LiPo 3.7 V', 21.5, 1.5, MIN, just='right')   # ends left of J3's left hold-down (x 22.1), clear of the bolt
    # XIAO pin names, vertical, beside both socket rows (pitch 2.54, rows y 7.38 / 22.62)
    xc = 10.55
    for i, n in enumerate(['5V', 'GND', '3V3', 'D10', 'D9', 'D8', 'D7']):
        text(n, xc - 7.62 + 2.54 * i, 5.0 if n == '5V' else 4.35, just='center', rot=90)   # 5V: below H3
    for i, n in enumerate(['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6']):
        text(n, xc - 7.62 + 2.54 * i, 24.8 if n == 'D0' else 25.6, MIN if n == 'D0' else STD,
             just='center', rot=90)   # D0: above H4
    # XIAO USB end (shows where it goes and which way round) with its USB-C port
    # (the socket outlines are its long sides; the USB end is drawn here, the antenna end is left open for ALT+/-)
    line(0.4, 6.1, 0.4, 23.9)
    poly([(0.4, 11.0), (1.6, 11.0), (1.6, 19.0), (0.4, 19.0)], fill=False)
    text('XIAO ESP32-C6', 4.4, 28.6, 1.0)          # right of H4
    # battery polarity beside J3 (vertical JST-PH, latch to the top edge: pin 1 - at x 25.3, pin 2 + at x 27.3;
    # pads y 2.75-8.25, hold-downs y 1.75-4.75), under each hold-down
    text('−', 22.9, 6.6, 1.5, just='center')
    text('+', 29.7, 6.6, 1.5, just='center')
    # alternative XIAO battery feed pads
    text('ALT+', 22.3, 11.3, 1.0, just='center')
    text('ALT−', 22.3, 18.7, 1.0, just='center')
    # switch + LEDs
    text('ON', 28.6, 24.1, just='center')
    text('OFF', 35.6, 24.1, just='center')
    text('STAT', 21.4, 28.85, 1.0, just='center')
    text('CHG', 25.7, 28.85, 1.0, just='center')
    # string terminals (J5 top: B2 B1, J4: A2 A1)
    for n, y in (('B2', 9.75), ('B1', 13.25), ('A2', 16.75), ('A1', 20.25)):   # vertical: D4 leaves 1.77 mm
        text(n, 45.55, y, just='center', rot=90)
    # (string wiring legend: bottom side only)


# ---------------------------------------------------------------- bottom -------------------------------------------
def string_icon(x0, y0, wdt, side='B'):
    """A sagging light string with small bulbs (bottom view coords)."""
    n = 16
    pts = [(x0 + wdt * i / n, y0 + 1.0 * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], side)
    for k in (2, 6, 10, 14):
        x, y = pts[k]
        line(x, y, x, y + 0.45, side)
        circle(x, y + 0.85, 0.38, side, fill=True)


def bottom():
    S = 'B'
    # product name: Greybeard, converted to polygons in main(); ends at bottom view x 27.2 (J3 there is top-side SMD only)
    text('String Light Driver', 5.6, 2.75, 1.5, S, bold=True, face=TITLE_FONT)
    text('XIAO ESP32-C6 CARRIER', 5.6, 5.2, MIN, side=S)
    text('github.com/mrdarrengriffin', 5.6, 7.55, side=S)   # 1.2 mm, ends before the XIAO socket pins (x 36)
    string_icon(39.5, 1.7, 11.5)
    text('v0.3', 45.25, 5.0, MIN, side=S, just='center')

    if not MINIMAL:   # power path: USB -> charger (+ cell) -> boost -> driver -> strings; VSYS -> LDO -> XIAO
        y1, y2, y3 = 11.5, 15.0, 18.5
        ch, u = [], 7.4                       # 1.0 mm text: the chain fits between the terminals and the sockets
        for t in ('USB', 'CHARGER', 'BOOST', 'DRIVER'):
            ch.append((t, u, tw(t, MIN))); u += tw(t, MIN) + 1.9
        for t, u, _ in ch:
            text(t, u, y1, MIN, side=S)
        for (_, u0, w0), (_, u1, _) in zip(ch, ch[1:]):
            arrow(u0 + w0 + 0.4, y1, u1 - 0.4, y1, S)
        cx = ch[1][1] + ch[1][2] / 2          # charger <-> cell
        line(cx, y1 + 1.2, cx, y2 - 1.0, S)
        poly([(cx, y1 + 1.0), (cx - 0.28, y1 + 1.55), (cx + 0.28, y1 + 1.55)], S)
        poly([(cx, y2 - 0.85), (cx - 0.28, y2 - 1.4), (cx + 0.28, y2 - 1.4)], S)
        text('LiPo', cx, y2, MIN, side=S, just='center')
        dx = ch[3][1] + ch[3][2] / 2          # driver -> strings
        arrow(dx, y1 + 1.0, dx, y2 - 0.85, S)
        text('A  B', dx, y2, MIN, side=S, just='center')
        jx = ch[2][1] - 1.3                   # VSYS branch, between CHARGER and BOOST
        line(jx, y1, jx, y3, S)
        arrow(jx, y3, jx + 1.1, y3, S, head=0.5)
        text('3V3 LDO', jx + 1.5, y3, MIN, side=S)
        lx = jx + 1.5 + tw('3V3 LDO', MIN)
        arrow(lx + 0.4, y3, lx + 1.9, y3, S)
        text('XIAO', lx + 2.3, y3, MIN, side=S)

    # XIAO socket pads labelled by their job on this board (vertical, just inside each row; bottom view x = 55 - x)
    top_row = ['5V', 'GND', '3V3', 'USB', 'SWITCH', 'FAULT', 'BOOST']          # J2: XIAO 5V GND 3V3 D10 D9 D8 D7
    bot_row = ['A1', 'A2', 'BATT', 'SLEEP', 'B1', 'B2', 'LED']                  # J1: XIAO D0 .. D6
    for i, (a, b) in enumerate(zip(top_row, bot_row)):
        u = W - (2.93 + 2.54 * i)
        text(a, u, 8.7 + tw(a, MIN) / 2, MIN, side=S, just='center', rot=90)
        text(b, u, 21.3 - tw(b, MIN) / 2, MIN, side=S, just='center', rot=90)

    # string wiring, by the real terminal names
    text('2-WIRE: A1+A2 OR B1+B2', 7.4, 21.2, MIN, side=S)    # starts clear of J4's pins
    text('3-WIRE: COM=A1 SETS=B1+B2', 7.4, 22.9, MIN, side=S)   # ends clear of J1 pin 7

    # test point names, vertical above each TP (TP2-TP9 on the bottom edge, board x 107 + 3 i; 3 characters max so
    # they stay below the J1 socket pins); TP1 (VBUS) sits on the left edge beside the XIAO's 5V corner
    for i, n in enumerate(['SYS', 'BAT', '3V3', 'VM', 'GND', 'SW', 'LED', 'BST']):
        text(n, W - (7.0 + 3.0 * i), 27.0, MIN, side=S, just='right', rot=90)
    text('VBUS', W - 1.4, 16.95, MIN, side=S, just='right', rot=90)


STACKUP = '''(stackup
	(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
	(layer "F.Paste" (type "Top Solder Paste"))
	(layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
	(layer "F.Cu" (type "copper") (thickness 0.035))
	(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
	(layer "B.Cu" (type "copper") (thickness 0.035))
	(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))
	(layer "B.Paste" (type "Bottom Solder Paste"))
	(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
	(copper_finish "ENIG")
	(dielectric_constraints no)
)
'''


def main():
    top(); bottom()     # before loading the board (text measuring misbehaves in SWIG after the drawings are removed)
    b = pcbnew.LoadBoard(SRC)
    for d in list(b.GetDrawings()):
        if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            b.Remove(d)
    pcbnew.SaveBoard(OUT, b)
    # same design rules; SILK_CHECK=1 also reports silk-on-silk overlaps (off in the main project because the
    # butt-joined J4/J5 terminal outlines always overlap; use it while moving labels, ignore the J4/J5 hits)
    pro = open(SRC[:-10] + '.kicad_pro').read()
    if os.environ.get('SILK_CHECK'):
        pro = pro.replace('"silk_overlap": "ignore"', '"silk_overlap": "warning"')
    open(OUT[:-10] + '.kicad_pro', 'w').write(pro)
    s = open(OUT).read()
    s = re.sub(r'\(stackup.*?\n\t\t\)\n', '', s, flags=re.S)
    s = s.replace('\t(setup\n', '\t(setup\n' + STACKUP, 1)
    s = s.rstrip()
    assert s.endswith(')')
    s = s[:-1] + '\n'.join('\t' + i for i in items) + '\n)\n'
    open(OUT, 'w').write(s)
    # product name -> silkscreen polygons (no font needed to open or plot the board); in a fresh process, since a
    # second LoadBoard in this one returns a dead SWIG object
    subprocess.run([sys.executable, os.path.abspath(__file__), '--title-polys', OUT], check=True)
    print(OUT, len(items), 'silk items')


def title_polys(path):
    b = pcbnew.LoadBoard(path)
    n = 0
    for d in list(b.GetDrawings()):
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetFontName() == TITLE_FONT:
            ps = pcbnew.SHAPE_POLY_SET()
            d.TransformTextToPolySet(ps, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_INSIDE)
            ps.Simplify(); ps.Fracture()
            for i in range(ps.OutlineCount()):
                sh = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
                one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ps.Outline(i))
                sh.SetPolyShape(one); sh.SetFilled(True); sh.SetWidth(0); sh.SetLayer(d.GetLayer())
                b.Add(sh); n += 1
            b.Remove(d)
    pcbnew.SaveBoard(path, b)
    print('title ->', n, 'silk polygons')


if '--title-polys' in sys.argv:
    title_polys(sys.argv[-1])
else:
    main()
