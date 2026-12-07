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
OX, OY, W, H = 100.0, 100.0, 60.0, 24.0
TITLE_FONT = 'Greybeard 11px'   # product name only; converted to polygons below
MIN = 1.0                       # JLC min text height
STD = 1.2                       # preferred label height
LW = 0.15                       # JLC min silk line
items = []
TEXTS = []          # for the label / pad clash check


def _u():
    return str(uuid.uuid4())


def text(s, x, y, size=STD, side='F', bold=False, just='left', rot=0, face=None, wf=1.0):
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
                 % (s, OX + x, OY + y, rot, side, _u(), f, size, size * wf, LW, ' (bold yes)' if bold else '', jj))
    TEXTS.append((s, x, y, size, side, just, rot, wf, face))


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
    """User side: every control and connector named where it is, in plain words (KiCad stroke font, 1.0-1.2 mm;
    wf < 1 = narrower characters where the space between parts is tight). Engineer labels are on the bottom."""
    # USB-C (charge / power), bottom-left under the XIAO's USB end
    bolt(0.7, 19.15, 1.1)
    text('USB-C', 1.7, 19.7, MIN, wf=0.8)
    # battery socket J3 (pin 1 = -, pin 2 = +): big polarity marks beside the pins, the name + cell type in the
    # copper-free strip left of it (the XIAO's RF keep-out), reading upwards
    text('-', 24.9, 7.0, 1.5, just='center', bold=True)
    text('+', 29.5, 7.0, 1.5, just='center', bold=True)
    text('BATTERY', 21.7, 12.1, MIN, just='center', rot=90, wf=0.9)
    text('3.7V LiPo ONLY', 22.75, 13.8, MIN, just='center', rot=90, wf=0.8)
    # buttons: names in the gaps beside them
    text('PAIR', 11.2, 21.9, MIN, just='center', rot=90, wf=0.9)
    text('POWER', 18.75, 21.6, MIN, just='center', rot=90, wf=0.8)
    text('LED', 31.35, 22.0, MIN, just='center', rot=90, wf=0.9)
    # LIGHT VOLTAGE switch (both levers together): OFF (levers left) = 3xAA lights, ON (right) = 4xAA lights
    text('LIGHT VOLTAGE', 47.3, 16.9, MIN, just='center', wf=0.8)
    text('3xAA', 43.6, 18.35, MIN, wf=0.8)
    text('4xAA', 51.1, 18.35, MIN, just='right', wf=0.8)
    text('OFF', 42.15, 21.5, MIN, just='center', rot=90, wf=0.8)
    text('ON', 52.6, 22.5, MIN, wf=0.8)
    # light outputs: heading above the terminal, pin names between the DRV8833 and the terminal body (reading up)
    text('LIGHTS', 54.1, 5.75, MIN, just='center', wf=0.8)
    for n, y in (('B2', 8.19), ('B1', 10.73), ('A2', 13.27), ('A1', 15.81)):
        text(n, 52.8, y, MIN, just='center', rot=90, wf=0.8)


# ---------------------------------------------------------------- bottom -------------------------------------------
def qr(u0, y0, url, mod=0.3, quiet=2, side='B'):
    """QR code as silkscreen: white silk = the light modules + quiet zone, black mask = the dark modules (reads as
    a normal, not inverted, code). One polygon per horizontal run of light modules. Top-left at (u0, y0), view coords."""
    import segno
    m = segno.make(url, error='m', micro=False, boost_error=False).matrix
    n = len(m) + 2 * quiet
    light = [[True] * n for _ in range(n)]
    for r, row in enumerate(m):
        for c, v in enumerate(row):
            light[r + quiet][c + quiet] = not v
    for r in range(n):
        c = 0
        while c < n:
            if light[r][c]:
                c1 = c
                while c1 < n and light[r][c1]:
                    c1 += 1
                x0, x1, ya, yb = u0 + c * mod, u0 + c1 * mod, y0 + r * mod, y0 + (r + 1) * mod
                items.append('(gr_poly (pts %s) (stroke (width 0) (type solid)) (fill yes) (layer "%s.SilkS") (uuid "%s"))'
                             % (' '.join('(xy %.3f %.3f)' % _p(x, y, side) for x, y in ((x0, ya), (x1, ya), (x1, yb), (x0, yb))),
                                side, _u()))
                c = c1
            else:
                c += 1
    return n * mod


def bottom():
    S = 'B'      # bottom VIEW coordinates: u = 60 - board x (terminal on the left, the XIAO's USB-C end on the right)
    text('String Light Driver', 6.4, 2.7, 1.5, S, bold=True, face=TITLE_FONT)
    text('v0.4', 28.4, 2.7, MIN, side=S)
    # terminal pin names next to the pins, then the wiring guide
    for n, y in (('B2', 8.19), ('B1', 10.73), ('A2', 13.27), ('A1', 15.81)):
        text(n, 5.6, y, STD, side=S)
    text('LIGHTS', 9.0, 5.4, STD, side=S, bold=True)
    text('2-wire: A1+A2 and B1+B2', 9.0, 7.6, MIN, side=S, wf=0.85)
    text('3-wire: shared wire A1,', 9.0, 9.4, MIN, side=S, wf=0.85)
    text('others B1 + B2', 15.4, 11.0, MIN, side=S, wf=0.85)
    text('Same type of lights on A and B', 9.0, 12.8, MIN, side=S, wf=0.85)
    text('LIGHT VOLTAGE (set both levers)', 9.0, 15.0, MIN, side=S, wf=0.85)
    text('OFF = 3xAA lights  ON = 4xAA', 9.0, 16.6, MIN, side=S, wf=0.85)
    text('BATTERY: 3.7V LiPo only, 1 cell', 9.0, 19.9, MIN, side=S, wf=0.8)
    text('POWER: press = on, hold 3s = off', 6.2, 21.9, MIN, side=S, wf=0.75)
    # QR to the repository (>= 8 mm, 2-module quiet zone), credit + licence beside it
    q = qr(37.6, 6.2, 'HTTPS://GITHUB.COM/MRDARRENGRIFFIN/STRING-LIGHT-DRIVER', 0.3)
    text('CERN-OHL-P', 37.6 + q / 2, 6.2 + q + 1.1, MIN, side=S, just='center', wf=0.85)
    text('github.com/mrdarrengriffin', 37.6 + q / 2, 6.2 + q + 2.7, MIN, side=S, just='center', wf=0.8)
    # test pads (bottom side), named by function (engineer side)
    text('VM', 15.2, 18.4, MIN, side=S, wf=0.85)
    text('BAT', 31.3, 21.8, MIN, side=S, wf=0.85)
    text('NTC', 38.2, 4.1, MIN, side=S, just='center', wf=0.85)
    text('5V', W - 2.8, 3.1, MIN, side=S, just='right', wf=0.85)
    text('3V3', W - 8.1, 3.1, MIN, side=S, just='right', wf=0.85)
    for n, x, y0, up in (('CLK', 2.0, 6.1, False),
                         ('GND', 4.4, 6.1, False), ('DIO', 2.0, 14.8, False), ('RST', 4.4, 14.8, False)):
        u = W - x
        L = tw(n, MIN) * 0.85
        yc = y0 - L / 2 if up else y0 + L / 2
        text(n, u, yc, MIN, side=S, just='center', rot=90, wf=0.85)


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
