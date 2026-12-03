#!/usr/bin/env python3
"""v0.3 changes on the silk copy, in place (run after j3_vertical.py):

1. DRV8833 current limit: AISEN / BISEN (U1 pads 3 and 6) leave GND and get their own 1R0 0603 sense resistors
   (R17, R18, 0R68 0805 250 mW) to GND, just below U1. I_trip = 200 mV / 0.68R = 294 mA per bridge (TI: 160-240 mV,
   so 235-353 mA), 50 kHz slow decay: a safety net that never dims a normal 3xAA string (20-150 mA).
   Also (v0.3 brightness): the boost divider R11/R12 = 470k/68k -> VOUT = 0.595 x (1 + 470/68) = 4.71 V, a fresh
   3xAA pack under load (fields only: same 0402 footprints).
   U1 moves to a local footprint whose exposed-pad copper is trimmed to the 2.46 mm PowerPAD width (was 3.4 mm), so
   both xISEN tracks run inward between the exposed pad and the right pin row (0.18 mm tracks, >= 0.15 mm gaps).
2. 4th M2 hole H4 at the bottom-left (USB-C end), mirroring H3 (2.8 mm in): TP1 (VBUS) moves out of that corner,
   up the left edge on the bottom side, and the GND stitching via in the corner goes.
Explicit waypoints (route_fix.py style), then the pours are refilled.
"""
import os, re, sys
import pcbnew
import route_fix as rf

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'string-light-driver.silk.kicad_pcb')
LIB = os.path.join(HERE, 'lib', 'string-light-driver.pretty')
U1_FP = 'HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP2.46x5mm_Mask2.46x2.31mm'
R_LIB, R_FP = '/usr/share/kicad/footprints/Resistor_SMD.pretty', 'R_0805_2012Metric'
R_VAL, R_LCSC, R_MPN = '0R68 1% 0805 250mW', 'C912570', 'RL10FTNR680'
# boost feedback divider (fields only): ref -> (value, LCSC, MPN)
FIELDS = {'R11': ('470k', 'C25790', '0402WGF4703TCE'), 'R12': ('68k', 'C36871', '0402WGF6802TCE')}
SENSE = {'R17': ((140.3, 121.0), '/AISEN'), 'R18': ((138.4, 121.0), '/BISEN')}   # rot -90: pad 1 (xISEN) on top
TP1 = (101.4, 117.6)          # bottom side, left edge, beside the XIAO's 5V corner
HOLES = {'H4': (102.8, 127.2)}

rf.RIP = [
    # U1 xISEN -> GND links (pad 6: inward to the EP via and out to D4's GND pad; pad 3: inward, then down to U5's GND)
    ('/GND', (141.262, 115.025), (139.625, 115.025)), ('/GND', (139.625, 115.025), (139.0, 114.4)),
    ('/GND', (142.775, 115.025), (141.262, 115.025)), ('/GND', (143.6, 114.2), (142.775, 115.025)),
    ('/GND', (140.418, 116.975), (141.262, 116.975)), ('/GND', (139.793, 117.6), (140.418, 116.975)),
    ('/GND', (139.793, 117.6), (139.0, 117.6)), ('/GND', (139.793, 117.6), (139.793, 122.512)),
    # TP1 (XIAO_5V) feed down the left edge into the bottom-left corner
    ('/XIAO_5V', (102.3417, 120.4429), (101.3266, 121.458)), ('/XIAO_5V', (101.3266, 121.458), (101.3266, 125.2266)),
    ('/XIAO_5V', (101.3266, 125.2266), (104.0, 127.9)),
    ('/GND', (101.5, 126.5), None),          # stitching via inside H4's clearance
]

ROUTES = [
    # BISEN: pad 6 -> inward -> down between the trimmed EP and the right pin row (inner lane) -> R18 top pad
    ('/BISEN', 0.18, [(141.262, 115.025, 'F'), (139.88, 115.025, 'F'), (139.88, 118.85, 'F'), (138.9, 119.83, 'F')]),
    ('/BISEN', 0.25, [(138.9, 119.83, 'F'), (138.4, 120.0875, 'F')]),
    # AISEN: pad 3 -> inward -> down the outer lane past pads 2/1 -> R17 top pad
    ('/AISEN', 0.18, [(141.262, 116.975, 'F'), (140.225, 116.975, 'F'), (140.225, 118.7, 'F'), (140.3, 118.775, 'F')]),
    ('/AISEN', 0.25, [(140.3, 118.775, 'F'), (140.3, 120.0875, 'F')]),
    # sense resistors' GND ends: joined, then into the old GND run to U5 (plus the top pour)
    ('/GND', 0.5, [(138.4, 121.9125, 'F'), (140.3, 121.9125, 'F')]),
    ('/GND', 0.4, [(139.793, 121.9125, 'F'), (139.793, 122.512, 'F')]),
    # TP1 (VBUS) feed: from the 5V via, up the left edge on B
    ('/XIAO_5V', 0.3, [(102.3417, 120.4429, 'B'), (101.4, 119.5013, 'B'), (TP1[0], TP1[1], 'B')]),
]


def sch_path(ref):
    sch = open(os.path.join(HERE, 'string-light-driver.kicad_sch')).read()
    i = sch.index('"Reference" "%s"' % ref)
    return pcbnew.KIID_PATH('/' + re.findall(r'\(uuid "([0-9a-f-]+)"\)', sch[:i])[-1])


def main():
    board = pcbnew.LoadBoard(PCB)
    gone = rf.rip(board)  # noqa: F841
    for name in ('/AISEN', '/BISEN'):
        if board.FindNet(name) is None:
            board.Add(pcbnew.NETINFO_ITEM(board, name))
    # U1 -> trimmed-EP footprint, same place, same nets except pads 3/6
    old = board.FindFootprintByReference('U1')
    nets = {p.GetNumber(): p.GetNetname() for p in old.Pads() if p.GetNumber()}
    nets['3'], nets['6'] = '/AISEN', '/BISEN'
    new = pcbnew.FootprintLoad(LIB, U1_FP)
    new.SetParent(board)
    new.SetFPIDAsString('string-light-driver:' + U1_FP)
    new.SetPath(old.GetPath())
    for f in old.GetFields():
        if new.GetFieldByName(f.GetName()) is None:
            new.SetField(f.GetName(), f.GetText())
        nf = new.GetFieldByName(f.GetName())
        nf.SetText(f.GetText()); nf.SetLayer(f.GetLayer()); nf.SetVisible(f.IsVisible())
    new.SetPosition(old.GetPosition()); new.SetOrientation(old.GetOrientation())
    for p in new.Pads():
        if p.GetNumber() in nets:
            p.SetNet(board.FindNet(nets[p.GetNumber()]))
    board.Remove(old); board.Add(new)
    # sense resistors
    gnd = board.FindNet('/GND')
    for ref, ((x, y), net) in SENSE.items():
        r = pcbnew.FootprintLoad(R_LIB, R_FP)
        r.SetParent(board)
        r.SetFPIDAsString('Resistor_SMD:' + R_FP)
        r.SetReference(ref); r.SetValue(R_VAL)
        r.SetField('LCSC', R_LCSC); r.SetField('MPN', R_MPN)
        r.SetPath(sch_path(ref))
        r.SetPosition(pcbnew.VECTOR2I(rf.mm(x), rf.mm(y))); r.SetOrientationDegrees(-90)
        for fld in r.GetFields():
            fld.SetLayer(pcbnew.F_Fab)
        board.Add(r)
        for p in r.Pads():   # 1 = xISEN (top), 2 = GND
            p.SetNet(board.FindNet(net) if p.GetNumber() == '1' else gnd)
    for ref, (val, lcsc, mpn) in FIELDS.items():
        f = board.FindFootprintByReference(ref)
        f.SetValue(val); f.SetField('LCSC', lcsc); f.SetField('MPN', mpn)
    # TP1 out of the corner
    tp = board.FindFootprintByReference('TP1')
    tp.SetPosition(pcbnew.VECTOR2I(rf.mm(TP1[0]), rf.mm(TP1[1])))
    # H4, a copy of H1 (same footprint as H1-H3)
    h1 = board.FindFootprintByReference('H1')
    for ref, (x, y) in HOLES.items():
        if board.FindFootprintByReference(ref):
            continue
        h = pcbnew.Cast_to_FOOTPRINT(h1.Duplicate())
        h.SetReference(ref); h.SetPath(sch_path(ref))
        h.SetPosition(pcbnew.VECTOR2I(rf.mm(x), rf.mm(y)))
        board.Add(h)
    for net, width, pts in ROUTES:
        rf.add(board, net, width, pts)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('isen_h4: U1 ->', U1_FP, '| R17/R18 sense | TP1 ->', TP1, '| H4', HOLES['H4'], '->', PCB)


if __name__ == '__main__':
    main()
