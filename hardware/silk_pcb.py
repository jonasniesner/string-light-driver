#!/usr/bin/env python3
"""Silkscreen redesign (Home Assistant hardware style: matte black mask, white Greybeard pixel-font labels, lots of air).

Reads the DRC-clean fairy-light-driver.kicad_pcb, drops its board-level silk texts, sets a black-mask / white-silk
stackup, and writes fairy-light-driver.silk.kicad_pcb with the new silkscreen. The original board is not touched.
Usage: python3 silk_pcb.py [--minimal]      (--minimal: no block diagram on the bottom)
Needs the Greybeard 11px font (Medium + Bold) installed: copy fonts/Greybeard-11px*.ttf to
~/.local/share/fonts/ and run fc-cache; KiCad embeds the outlines in the Gerbers. Then run j3_vertical.py.
"""
import os, re, sys, uuid
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'fairy-light-driver.kicad_pcb')
MINIMAL = '--minimal' in sys.argv
OUT = os.path.join(HERE, 'fairy-light-driver.silk%s.kicad_pcb' % ('-minimal' if MINIMAL else ''))
OX, OY, W, H = 100.0, 100.0, 55.0, 30.0
FONT = 'Greybeard 11px'         # pixel font, 8 px cap height: 1 px = size / 8
MIN = 1.25                      # 1 px = 0.156 mm >= JLC's 0.15 mm silk line
LW = 0.15                       # JLC min silk line
items = []


def _u():
    return str(uuid.uuid4())


def text(s, x, y, size=MIN, side='F', bold=False, just='left', rot=0):
    """Board coords for 'F'. For 'B', x is the bottom VIEW coordinate (from the left as seen from below).
    size = cap height in mm. Greybeard 11px is a monospaced pixel font (advance 6 px = 0.75 x size, cap 8 px), so every
    stroke is one pixel = size / 8: never below MIN (1.25 mm -> 0.156 mm pixels) and never condensed."""
    size = max(size, MIN)
    if side == 'B':
        x = W - x
    j = [] if just == 'center' else [just]
    if side == 'B':
        j.append('mirror')
    jj = '(justify %s)' % ' '.join(j) if j else ''
    items.append('(gr_text "%s" (at %.3f %.3f %g) (layer "%s.SilkS") (uuid "%s") (effects (font (face "%s") '
                 '(size %.2f %.2f) (thickness %.2f)%s) %s))'
                 % (s, OX + x, OY + y, rot, side, _u(), FONT, size, size, LW, ' (bold yes)' if bold else '', jj))


def tw(s, size=MIN):
    """Text width in mm (monospaced)."""
    return len(s) * 0.75 * max(size, MIN)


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
    text('USB-C', 4.4, 1.6)          # right of the H3 mounting hole (2.8, 2.8, d 2.2)
    bolt(4.6 + tw('USB-C'), 0.85)
    line(4.0, 1.6, 1.0, 1.6)
    arrow(1.0, 1.6, 1.0, 5.6)
    text('LiPo 3.7 V', 22.0, 1.6, just='right')
    # XIAO pin names, vertical, beside both socket rows (pitch 2.54, rows y 7.38 / 22.62)
    xc = 10.55
    for i, n in enumerate(['5V', 'GND', '3V3', 'D10', 'D9', 'D8', 'D7']):
        text(n, xc - 7.62 + 2.54 * i, 4.95 if n == '5V' else 4.0, just='center', rot=90)   # 5V: below H3
    for i, n in enumerate(['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6']):
        text(n, xc - 7.62 + 2.54 * i, 25.4, just='center', rot=90)
    # XIAO USB end (shows where it goes and which way round) with its USB-C port
    # (the socket outlines are its long sides; the USB end is drawn here, the antenna end is left open for ALT+/-)
    line(0.4, 6.1, 0.4, 23.9)
    poly([(0.4, 11.0), (1.6, 11.0), (1.6, 19.0), (0.4, 19.0)], fill=False)
    text('XIAO ESP32-C6', 1.0, 28.4)
    # battery polarity either side of J3 (vertical JST-PH: pin 2 + at x 25.8, pin 1 - at x 27.8; pads y 1.75-7.25)
    text('+', 23.7, 3.6, 1.5, just='center')
    text('−', 29.6, 3.0, 1.5, just='center')
    # alternative XIAO battery feed pads
    text('ALT+', 22.3, 11.3, just='center')
    text('ALT−', 22.3, 18.7, just='center')
    # switch + LEDs
    text('ON', 28.6, 24.1, just='center')
    text('OFF', 35.6, 24.1, just='center')
    text('STAT', 21.7, 28.75, just='center')
    text('CHG', 25.5, 28.75, just='center')
    # string terminals (J5 top: B2 B1, J4: A2 A1)
    for n, y in (('B2', 9.75), ('B1', 13.25), ('A2', 16.75), ('A1', 20.25)):   # vertical: D4 leaves 1.77 mm
        text(n, 45.55, y, just='center', rot=90)
    # (string wiring legend: bottom side only)


# ---------------------------------------------------------------- bottom -------------------------------------------
def fairy_icon(x0, y0, wdt, side='B'):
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
    text('Fairy Light Driver', 7.6, 2.9, 1.75, S, bold=True)
    text('v0.2', 8.4 + tw('Fairy Light Driver', 1.75), 3.1, side=S)
    text('XIAO ESP32-C6 CARRIER', 7.6, 5.5, side=S)
    text('github.com/mrdarrengriffin', 7.6, 7.4, side=S)
    fairy_icon(39.5, 1.7, 11.5)

    if not MINIMAL:   # power path: USB -> charger (+ cell) -> boost -> driver -> strings; VSYS -> LDO -> XIAO
        y1, y2, y3 = 11.5, 15.0, 18.5
        ch, u = [], 7.6
        for t in ('USB', 'CHARGER', 'BOOST', 'DRIVER'):
            ch.append((t, u, tw(t))); u += tw(t) + 2.6
        for t, u, _ in ch:
            text(t, u, y1, side=S)
        for (_, u0, w0), (_, u1, _) in zip(ch, ch[1:]):
            arrow(u0 + w0 + 0.4, y1, u1 - 0.4, y1, S)
        cx = ch[1][1] + ch[1][2] / 2          # charger <-> cell
        line(cx, y1 + 1.2, cx, y2 - 1.0, S)
        poly([(cx, y1 + 1.0), (cx - 0.28, y1 + 1.55), (cx + 0.28, y1 + 1.55)], S)
        poly([(cx, y2 - 0.85), (cx - 0.28, y2 - 1.4), (cx + 0.28, y2 - 1.4)], S)
        text('LiPo', cx, y2, side=S, just='center')
        dx = ch[3][1] + ch[3][2] / 2          # driver -> strings
        arrow(dx, y1 + 1.0, dx, y2 - 0.85, S)
        text('A · B', dx, y2, side=S, just='center')
        jx = ch[2][1] - 1.3                   # VSYS branch, between CHARGER and BOOST
        line(jx, y1, jx, y3, S)
        arrow(jx, y3, jx + 1.1, y3, S, head=0.5)
        text('3V3 LDO', jx + 1.5, y3, side=S)
        lx = jx + 1.5 + tw('3V3 LDO')
        arrow(lx + 0.4, y3, lx + 1.9, y3, S)
        text('XIAO', lx + 2.3, y3, side=S)

    # XIAO socket pads labelled by their job on this board (vertical, just inside each row; bottom view x = 55 - x)
    top_row = ['5V', 'GND', '3V3', 'USB', 'SWITCH', 'FAULT', 'BOOST']          # J2: XIAO 5V GND 3V3 D10 D9 D8 D7
    bot_row = ['STR A1', 'STR A2', 'BATT', 'SLEEP', 'STR B1', 'STR B2', 'LED']  # J1: XIAO D0 .. D6
    for i, (a, b) in enumerate(zip(top_row, bot_row)):
        u = W - (2.93 + 2.54 * i)
        text(a, u, 8.7 + tw(a) / 2, side=S, just='center', rot=90)
        text(b, u, 21.3 - tw(b) / 2, side=S, just='center', rot=90)

    # string wiring, by the real terminal names
    text('2-WIRE  A1+A2 OR B1+B2', 9.4, 21.0, side=S)    # starts clear of J4's pads
    text('3-WIRE COM→A1 SETS→B1 B2', 9.4, 22.7, side=S)   # ends clear of J1 pin 7

    # test point names, vertical above each TP (TPs on the bottom edge, board x = 4 + 3 i)
    for i, n in enumerate(['VBUS', 'VSYS', 'VBAT', '3V3', 'VM', 'GND', 'SW', 'LED', 'BST']):
        text(n, W - (4.0 + 3.0 * i + (0.7 if i == 0 else 0)), 26.95, side=S, just='right', rot=90)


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
    top(); bottom()
    s = open(OUT).read()
    s = re.sub(r'\(stackup.*?\n\t\t\)\n', '', s, flags=re.S)
    s = s.replace('\t(setup\n', '\t(setup\n' + STACKUP, 1)
    s = s.rstrip()
    assert s.endswith(')')
    s = s[:-1] + '\n'.join('\t' + i for i in items) + '\n)\n'
    open(OUT, 'w').write(s)
    print(OUT, len(items), 'silk items')


main()
