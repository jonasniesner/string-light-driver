#!/usr/bin/env python3
"""Silkscreen redesign (Home Assistant hardware style: matte black mask, white labels, lots of air).

Reads the DRC-clean string-light-driver.kicad_pcb, drops its board-level silk texts, sets a black-mask / white-silk
stackup, and writes string-light-driver.silk.kicad_pcb with the new silkscreen. The original board is not touched.
Usage: python3 silk_pcb.py [--minimal]      (--minimal: no block diagram on the bottom)
Labels use KiCad's built-in stroke font (no font dependency), >= 1.0 mm tall with 0.15 mm strokes (JLC minimums),
1.2 mm where there is room. Only the product name is Greybeard: it is placed as text and then converted to
silkscreen polygons, so the board opens and plots without the font. Regenerating needs the font installed
(fonts/Greybeard-11px*.ttf -> ~/.local/share/fonts/, fc-cache).
"""
import os, re, subprocess, sys, uuid
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'string-light-driver.kicad_pcb')
MINIMAL = '--minimal' in sys.argv
OUT = os.path.join(HERE, 'string-light-driver.silk%s.kicad_pcb' % ('-minimal' if MINIMAL else ''))
OX, OY, W, H = 100.0, 100.0, 58.0, 36.0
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


def bolt(x, y, h=1.5, side='F'):
    """Small lightning bolt (power / charge), top-left at (x, y), height h."""
    k = h / 1.6
    poly([(x + 0.55 * k, y), (x, y + 0.9 * k), (x + 0.36 * k, y + 0.9 * k), (x + 0.12 * k, y + 1.6 * k),
          (x + 0.8 * k, y + 0.6 * k), (x + 0.44 * k, y + 0.6 * k), (x + 0.75 * k, y)], side)


def top():
    # v0.4 top: functional labels only (the XIAO covers the top-left; legend, rules and product name are on the back).
    # battery: big polarity marks above J3's pins (pin 1 - at x 9.5, pin 2 + at 11.5) + cell type
    text('-', 9.5, 23.75, 1.2, just='center', bold=True)
    text('+', 11.5, 23.75, 1.2, just='center', bold=True)
    text('1S', 6.6, 23.75, MIN, just='center')
    # buttons: label left of each switch, vertical
    text('POWER', 26.35, 33.6, MIN, just='center', rot=90)
    text('PAIR', 33.25, 33.6, MIN, just='center', rot=90)
    # STRING V switch (one boost, both outputs): OFF = 4.7 V (3xAA strings), ON = 6.3 V (4xAA strings)
    text('V  OFF 4.7  ON 6.3', 44.5, 31.3, MIN, just='center')
    # string terminal (pins top to bottom B2 B1 A2 A1), labels between the DRV8833 and the terminal body
    for n, y in (('B2', 14.19), ('B1', 16.73), ('A2', 19.27), ('A1', 21.81)):
        text(n, 49.7, y, MIN, just='center')
    text('v0.4', 42.0, 1.3, MIN)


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
    S = 'B'      # bottom VIEW coordinates: u = 58 - board x (terminal on the left, the XIAO's USB-C end on the right)
    text('String Light Driver', 6.0, 3.8, 1.5, S, bold=True, face=TITLE_FONT)
    string_icon(33.0, 2.6, 9.0)
    text('XIAO nRF54LM20A CARRIER  v0.4', 6.0, 6.3, MIN, side=S)
    text('github.com/mrdarrengriffin', 6.0, 7.9, MIN, side=S)
    text('1S 3.7V LiPo ONLY  JST-PH 1=- 2=+', 7.5, 10.0, MIN, side=S)
    text('2-WIRE: A1+A2 OR B1+B2', 7.5, 11.6, MIN, side=S)
    text('3-WIRE: COM=A1  SETS=B1+B2', 7.5, 14.4, MIN, side=S)
    text('BOTH OUTPUTS: SAME STRING TYPE', 7.5, 16.0, MIN, side=S)
    text('STRING V: OFF 4.7 (3xAA)  ON 6.3 (4xAA)', 7.5, 17.6, MIN, side=S)
    text('LIGHTS ONLY: NO POWER IN', 7.5, 19.2, MIN, side=S)
    for n, y in (('B2', 14.19), ('B1', 16.73), ('A2', 19.27), ('A1', 21.81)):
        text(n, 5.6, y, MIN, side=S)
    # test pads (bottom side), named by function
    text('VM', 19.0, 13.0, MIN, side=S)
    text('BAT', 36.6, 21.3, MIN, side=S)
    text('NTC', 45.1, 34.4, MIN, side=S)
    for n, x, y0, up in (('5V', 1.6, 5.85, True), ('3V3', 6.9, 5.85, True), ('CLK', 2.0, 9.65, False),
                         ('GND', 4.4, 9.65, False), ('DIO', 2.0, 18.35, False), ('RST', 4.4, 18.35, False)):
        u = W - x
        L = tw(n, MIN)
        yc = y0 - L / 2 if up else y0 + L / 2
        text(n, u, yc, MIN, side=S, just='center', rot=90)


STACKUP = '''(stackup
	(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
	(layer "F.Paste" (type "Top Solder Paste"))
	(layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
	(layer "F.Cu" (type "copper") (thickness 0.035))
	(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
	(layer "In1.Cu" (type "copper") (thickness 0.0152))
	(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
	(layer "In2.Cu" (type "copper") (thickness 0.0152))
	(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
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
