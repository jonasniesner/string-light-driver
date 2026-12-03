#!/usr/bin/env python3
"""Top view of the real board for the site: Edge.Cuts, F.Mask (pad openings) and F.Silkscreen exported by kicad-cli
from the board of record, in board coordinates (mm), plus an overlay with the XIAO socket pads (J1/J2) tagged with
their XIAO pin numbers so the pinout can highlight them. Writes docs/src/data/board-top.svg.
Needs kicad-cli 9 and its pcbnew Python module. Run from anywhere: python3 docs/scripts/board_svg.py
"""
import os, re, subprocess, sys, tempfile
import pcbnew

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PCB = os.path.join(ROOT, 'hardware', 'string-light-driver.silk.kicad_pcb')
OUT = os.path.join(ROOT, 'docs', 'src', 'data', 'board-top.svg')
# XIAO pin number by net (DESIGN.md pin map)
PIN = {'AIN1': 1, 'AIN2': 2, 'VBAT_SENSE': 3, 'nSLEEP': 4, 'BIN1': 5, 'BIN2': 6, 'STATUS_LED': 7, 'BOOST_CTL': 8,
       'nFAULT': 9, 'SW_SENSE': 10, 'USB_SENSE': 11, '3V3': 12, 'GND': 13, 'XIAO_5V': 14}


def layer(tmp, name):
    f = os.path.join(tmp, name + '.svg')
    subprocess.run(['kicad-cli', 'pcb', 'export', 'svg', '--mode-single', '-l', name, '--page-size-mode', '0',
                    '--exclude-drawing-sheet', '--black-and-white', '--drill-shape-opt', '0', '-o', f, PCB],
                   check=True, capture_output=True)
    s = open(f).read()
    body = s[s.index('<desc>'):s.rindex('</svg>')]
    body = re.sub(r'<desc>.*?</desc>', '', body, flags=re.S)
    def style(mt):                                                     # keep geometry, colours come from CSS
        st = mt.group(1); out = []
        sw = re.search(r'stroke-width:\s*([\d.]+)', st)
        if sw: out.append(f'stroke-width="{sw.group(1)}"')
        if re.search(r'fill:\s*none', st): out.append('fill="none"')
        return (' ' + ' '.join(out)) if out else ''
    body = re.sub(r'\sstyle="([^"]*)"', style, body)
    body = re.sub(r'(\d+\.\d{2})\d+', r'\1', body)                      # 0.01 mm is plenty
    body = re.sub(r'\s+', ' ', body)
    return body


b = pcbnew.LoadBoard(PCB)
bb = b.GetBoardEdgesBoundingBox()
x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
w, h = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
m = 0.6
with tempfile.TemporaryDirectory() as tmp:
    edge, mask, silk = (layer(tmp, n) for n in ('Edge.Cuts', 'F.Mask', 'F.Silkscreen'))

pins = []
for ref in ('J1', 'J2'):
    for p in b.FindFootprintByReference(ref).Pads():
        net = p.GetNetname().lstrip('/')
        n = PIN.get(net)
        if n is None:
            sys.exit(f'unmapped net {net} on {ref}.{p.GetNumber()}')
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        pins.append(f'<circle class="pin" data-pin="{n}" data-net="{net}" cx="{px:.2f}" cy="{py:.2f}" r="1.05" tabindex="0"><title>XIAO pin {n}: {net}</title></circle>')

mod = b.FindFootprintByReference('MOD1')
xb = mod.GetBoundingBox(False)
xiao = (f'<rect class="xiao" x="{pcbnew.ToMM(xb.GetX()):.2f}" y="{pcbnew.ToMM(xb.GetY()):.2f}" '
        f'width="{pcbnew.ToMM(xb.GetWidth()):.2f}" height="{pcbnew.ToMM(xb.GetHeight()):.2f}" rx="1" />')

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" class="board-svg" viewBox="{x0 - m:.2f} {y0 - m:.2f} {w + 2 * m:.2f} {h + 2 * m:.2f}" '
       f'role="img" aria-label="Top of the String Light Driver board, drawn from the KiCad file">'
       f'<rect class="pcb" x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" rx="1" />'
       f'<g class="l-edge">{edge}</g><g class="l-mask">{mask}</g><g class="l-silk">{silk}</g>'
       f'<g class="l-xiao">{xiao}</g><g class="l-pins">{"".join(pins)}</g></svg>\n')
open(OUT, 'w').write(svg)
print(OUT, len(svg), 'bytes')
