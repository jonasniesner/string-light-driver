#!/usr/bin/env python3
"""Build string-light-driver-fresh.kicad_pcb from the schematic netlist + the PLACE table, hand pre-routes for the
power paths, Freerouting for the signals, planes, pours. Based on Darren's hardware/build_pcb.py (v0.4).

    python3 build_pcb.py --place     # placement only (check courtyards with DRC first)
    python3 build_pcb.py             # place + pre-routes + fan-out + Freerouting + planes + pours
    python3 build_pcb.py --import-ses route/string-light-driver-fresh.ses   # finish from a saved session

Board coordinates: mm from the board's top-left corner, top view, 60 x 24 mm, 4 layers:
  L1 F.Cu   parts, power pre-routes, GND pour
  L2 In1.Cu solid GND
  L3 In2.Cu VM and VIN_BB islands, signal runs elsewhere, GND fill
  L4 B.Cu   signals, test pads, GND pour
The XIAO sits at the left end (USB-C at the left edge, IPEX/RF end facing right; no copper keep-out: the module has
no PCB antenna, the IPEX only needs ~3 mm of mechanical room for the plug and its cable).
"""
import math
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

import sexp

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = 'string-light-driver-fresh'
PCB = os.path.join(HERE, NAME + '.kicad_pcb')
FPDIR = '/usr/share/kicad/footprints'
FREEROUTING = os.path.expanduser('~/.local/share/freerouting/freerouting-2.1.0.jar')
JAVA = os.path.expanduser('~/.local/share/jdk21/jdk-21.0.13.1+2/bin/java')
OX, OY = 100.0, 100.0
W, H = 60.0, 24.0
XC, YC = 10.48, 9.7

PLACE = {
    'MOD1': (XC, YC, 180, 'F'),
    # LiPo JST-PH, horizontal, opening at the top edge; reverse FET Q1 under pin 1 (CELL_N), 2S cut-off P-FET Q3 under
    # pin 2 (BAT_RAW), PTC F1 below Q3, detector U4 + gate parts R23/C20 and Q1's gate resistor R1 beside them
    'J3': (27.8, 5.14, 180, 'F'),
    'Q3': (25.6, 12.3, 180, 'F'), 'F1': (24.3, 17.3, 270, 'F'), 'Q1': (30.2, 12.3, 90, 'F'), 'R1': (29.0, 15.4, 90, 'F'),
    'U4': (28.5, 18.35, 90, 'F'), 'R23': (27.95, 15.4, 90, 'F'), 'C20': (26.95, 15.4, 90, 'F'),
    # power mux (TPS2116) + its control parts, BAT_P bulk cap C2
    'U3': (33.6, 19.8, 180, 'F'), 'C2': (29.6, 22.9, 0, 'F'), 'DN1': (33.75, 12.6, 90, 'F'), 'Q2': (37.1, 14.6, 180, 'F'),
    'R14': (36.8, 11.4, 0, 'F'), 'C12': (36.8, 12.6, 180, 'F'), 'R3': (39.0, 12.4, 90, 'F'), 'R24': (34.0, 15.8, 0, 'F'),
    'C3': (35.95, 18.4, 0, 'F'),
    # TPS63070 (TI SLVSC58 fig. 51): L1 above U1 (SW fingers up), VIN caps left, VOUT caps right, bulk + TVS beyond
    'L1': (40.0, 2.7, 0, 'F'), 'U1': (40.0, 6.4, 90, 'F'),
    'C4a': (37.25, 5.3, 90, 'F'), 'C4b': (35.6, 5.3, 90, 'F'),
    'C18': (42.75, 5.3, 90, 'F'), 'C6': (44.9, 3.2, 90, 'F'), 'C7': (47.4, 3.2, 90, 'F'), 'C8': (49.9, 3.2, 90, 'F'),
    'TVS1': (47.6, 7.6, 0, 'F'),
    'C5': (40.25, 9.1, 270, 'F'), 'R15': (39.2, 9.1, 90, 'F'), 'R5': (37.0, 7.9, 0, 'F'), 'R6': (37.0, 8.9, 0, 'F'),
    'R18': (37.0, 9.9, 0, 'F'),
    'R11': (42.9, 7.4, 0, 'F'), 'R7': (42.9, 8.4, 0, 'F'), 'R8': (42.9, 9.4, 0, 'F'), 'R9': (42.9, 10.4, 0, 'F'),
    'R10': (42.9, 11.4, 0, 'F'), 'C10': (41.3, 10.9, 90, 'F'),
    'R12': (45.4, 9.95, 90, 'F'), 'R13': (46.4, 9.95, 90, 'F'), 'TP8': (34.6, 8.45, 0, 'B'),
    # DRV8833 (pins 1-8 face J4), VM / VCP / VINT caps on its left, sense resistors + clamp Schottkys below it
    'U2': (47.0, 15.5, 180, 'F'), 'C19': (40.0, 15.1, 90, 'F'), 'C9': (42.5, 15.6, 270, 'F'),
    'C14': (42.0, 14.2, 0, 'F'), 'C15': (42.1, 16.85, 180, 'F'),
    'R16': (44.2, 19.5, 0, 'F'), 'R20': (49.35, 19.5, 180, 'F'),
    'DS1': (43.5, 22.25, 180, 'F'), 'DS2': (50.2, 22.25, 0, 'F'), 'R19': (40.4, 19.6, 90, 'F'), 'R22': (39.3, 19.6, 90, 'F'),
    'J4': (55.5, 16.25, 90, 'F'),
    # band below the XIAO: SHPHLD button, IMON / VM_SENSE filter caps at their XIAO pins
    'SW2': (15.0, 21.6, 0, 'F'), 'C11': (6.2, 20.3, 0, 'F'), 'C16': (22.2, 1.4, 90, 'F'), 'C17': (22.2, 3.3, 90, 'F'),
    'H1': (57.6, 1.75, 0, 'F'), 'H2': (W - 2.4, H - 1.9, 0, 'F'), 'H3': (2.4, H - 1.9, 0, 'F'),
}
# test pads on the bottom side: SWD + VBUS / 3V3 / GND under the XIAO's USB end, power nets by their parts
TPS = {'TP3': (2.2, 13.4), 'TP4': (2.2, 6.0), 'TP5': (4.7, 13.4), 'TP1': (4.7, 6.0), 'TP2': (7.2, 6.0),
       'TP9': (7.2, 13.4), 'TP6': (19.5, 21.6), 'TP7': (50.0, 10.0), 'TP10': (28.82, 21.75), 'TP11': (23.0, 9.5)}
for _r, (_x, _y) in TPS.items():
    PLACE[_r] = (_x, _y, 0, 'B')

# plane nets: GND on L2 (+ pours), VM and VIN_BB as L3 islands
GND, VM, VIN = 'GND', 'VM', 'VIN_BB'


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def bx(v):
    return round(pcbnew.ToMM(v.x) - OX, 4), round(pcbnew.ToMM(v.y) - OY, 4)


def read_netlist(path):
    tree = sexp.parse(open(path).read())[0]
    comps, nets = {}, {}
    for node in tree:
        if isinstance(node, list) and node and node[0] == 'components':
            for c in node[1:]:
                d = {k[0]: k for k in c[1:] if isinstance(k, list)}
                fields = {}
                for p in c[1:]:
                    if isinstance(p, list) and p[0] == 'property':
                        kv = {q[0]: sexp.val(q[1]) for q in p[1:]}
                        fields[kv['name']] = kv.get('value', '')
                comps[sexp.val(d['ref'][1])] = dict(value=sexp.val(d['value'][1]), fp=sexp.val(d['footprint'][1]),
                                                    tstamp=sexp.val(d['tstamps'][1]), fields=fields)
        if isinstance(node, list) and node and node[0] == 'nets':
            for n in node[1:]:
                name = sexp.val(next(q for q in n if isinstance(q, list) and q[0] == 'name')[1])
                nodes = [(sexp.val(q[1][1]), sexp.val(q[2][1])) for q in n if isinstance(q, list) and q[0] == 'node']
                nets[name] = nodes
    return comps, nets


def load_fp(fpid):
    lib, name = fpid.split(':')
    path = os.path.join(HERE, 'lib', lib + '.pretty') if lib == 'fresh' else os.path.join(FPDIR, lib + '.pretty')
    fp = pcbnew.FootprintLoad(path, name)
    assert fp, fpid
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def outline(board, rr=1.0):
    segs = [((rr, 0), (W - rr, 0)), ((W, rr), (W, H - rr)), ((W - rr, H), (rr, H)), ((0, H - rr), (0, rr))]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a)); s.SetEnd(pt(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05))
        board.Add(s)
    k = rr * (1 - math.cos(math.pi / 4))
    for st, md, en in (((0, rr), (k, k), (rr, 0)), ((W - rr, 0), (W - k, k), (W, rr)),
                       ((W, H - rr), (W - k, H - k), (W - rr, H)), ((rr, H), (k, H - k), (0, H - rr))):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(pt(*st), pt(*md), pt(*en))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05))
        board.Add(s)


CU = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


def rule_area(board, name, pts, tracks=True, vias=True, pour=True, layers=CU):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowZoneFills(pour)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    ol = z.Outline(); ol.NewOutline()
    for x, y in pts:
        ol.Append(mm(OX + x), mm(OY + y))
    z.SetZoneName(name)
    board.Add(z)
    return z


def edge_keepout(board, w=0.45):
    """No tracks/vias within 0.45 mm of the edge (the router otherwise hugs it; pads and pours are unaffected)."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for l in CU:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((-0.5, -0.5), (W + 0.5, -0.5), (W + 0.5, H + 0.5), (-0.5, H + 0.5)):
        ol.Append(mm(OX + x), mm(OY + y))
    hole = ol.NewHole()
    for x, y in ((w, w), (W - w, w), (W - w, H - w), (w, H - w)):
        ol.Append(mm(OX + x), mm(OY + y), 0, hole)
    z.SetZoneName('edge keepout')
    board.Add(z)


def via(board, net, p, size=0.6, drill=0.3, locked=True):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(*p) if isinstance(p, tuple) else p)
    v.SetWidth(pcbnew.F_Cu, mm(size)); v.SetDrill(mm(drill))
    v.SetNet(board.FindNet(net) if isinstance(net, str) else net); v.SetLocked(locked)
    board.Add(v)
    return v


def build():
    netfile = os.path.join(tempfile.mkdtemp(), NAME + '.net')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', netfile,
                    os.path.join(HERE, NAME + '.kicad_sch')], check=True, capture_output=True)
    comps, nets = read_netlist(netfile)
    assert set(comps) == set(PLACE), (set(comps) ^ set(PLACE))
    if os.path.exists(PCB):
        os.remove(PCB)
    board = pcbnew.NewBoard(PCB)
    bds = board.GetDesignSettings()
    bds.SetCopperLayerCount(4)
    bds.SetBoardThickness(mm(1.6))
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    netinfo = {}
    for name in sorted(nets):
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    padnet = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
    for ref, c in comps.items():
        fp = load_fp(c['fp'])
        x, y, rot, side = PLACE[ref]
        fp.SetReference(ref)
        fp.SetValue(c['value'])
        fp.Value().SetVisible(False)
        fp.SetPath(pcbnew.KIID_PATH('/' + c['tstamp']))
        board.Add(fp)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        if side == 'B':
            fp.Flip(fp.GetPosition(), False)
        for k in ('LCSC', 'MPN'):
            if c['fields'].get(k):
                fp.SetField(k, c['fields'][k])
                fp.GetField(k).SetVisible(False); fp.GetField(k).SetLayer(pcbnew.F_Fab)
        for pad in fp.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(netinfo[n])
        r = fp.Reference()
        r.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); r.SetTextThickness(mm(0.12))
        r.SetLayer(pcbnew.B_Fab if side == 'B' else pcbnew.F_Fab)
    outline(board)
    edge_keepout(board)
    pcbnew.SaveBoard(PCB, board)




# ---- hand pre-routes (locked) -------------------------------------------------------------------------------------
# (net, layer, width, [points]); layer F, B or 3 (In2.Cu). PREVIAS: (net, (x, y), size, drill).
SWL1, SWL2 = 'Net-(U1-L1)', 'Net-(U1-L2)'
ISA, ISB = '/C String driver/ISEN_A', '/C String driver/ISEN_B'
OA1, OA2, OB1, OB2 = ('/C String driver/OUT_' + s for s in ('A1', 'A2', 'B1', 'B2'))
RAW, PROT, CELL = '/A Battery input/BAT_RAW', '/A Battery input/BAT_PROT', '/A Battery input/CELL_N'
PREROUTE = [
    # TPS63070 (U1 at 40, 6.4, SW fingers up into L1). PGND finger runs on between L1's pads to two vias under L1;
    # two small vias under U1 tie the inner end of PGND and the GND pin 4 into the L2 plane next to the IC.
    (GND, 'F', 0.35, [(40.0, 5.0), (40.0, 4.6)]), (GND, 'F', 0.5, [(40.0, 4.6), (40.0, 2.4)]),
    (GND, 'F', 0.25, [(39.35, 6.85), (40.0, 6.6), (40.65, 6.85)]),
    (GND, 'F', 0.2, [(40.75, 7.35), (40.65, 6.85)]),
    # input caps C4a / C4b right at VIN (pins 12/13), their GND to two vias; VIN_BB into the L3 island by three vias
    (VIN, 'F', 0.8, [(34.6, 6.0), (35.6, 6.0), (37.25, 5.9), (38.6, 5.875)]),
    (VIN, 'F', 0.6, [(34.6, 5.3), (34.6, 7.1)]),
    (GND, 'F', 0.6, [(35.6, 3.55), (35.6, 4.525), (37.25, 4.525), (37.25, 3.55)]),
    # output: VOUT pins 7/8 -> C18 -> C6..C8 (47u bulk) on a wide strap, GND strap along the top edge
    (VM, 'F', 0.8, [(41.4, 5.875), (42.75, 5.9), (44.2, 5.9), (44.9, 5.2)]),
    (VM, 'F', 1.0, [(44.9, 4.675), (49.9, 4.675)]),
    (VM, 'F', 0.6, [(46.15, 4.675), (46.15, 7.0)]),
    (VM, 'F', 0.6, [(48.65, 4.675), (48.65, 5.6)]),
    (GND, 'F', 0.6, [(42.75, 4.525), (42.75, 3.5), (43.4, 2.85), (43.4, 1.725)]),
    (GND, 'F', 1.0, [(43.4, 1.725), (49.9, 1.725)]),
    # DRV8833 (U2 at 47, 15.5, rot 180): VCP / VM caps at their pins
    ('/C String driver/U2_VCP', 'F', 0.3, [(43.6, 14.525), (42.55, 14.45)]),
    (VM, 'F', 0.35, [(43.6, 15.175), (42.55, 15.3)]),
    (VM, 'F', 0.4, [(42.55, 15.33), (41.5, 15.58), (40.0, 15.875)]),
    ('/C String driver/U2_VINT', 'F', 0.3, [(43.6, 16.475), (42.58, 16.6)]),
    # outputs fan out to J4 (B1 B2 A2 A1 top to bottom); ISEN pins drop to L3 by a via between their neighbours
    (OA1, 'F', 0.35, [(49.9, 17.125), (51.7, 17.125)]), (OA1, 'F', 0.6, [(51.7, 17.125), (54.9, 17.125)]),
    (OA2, 'F', 0.35, [(49.9, 15.825), (51.7, 15.825)]),
    (OA2, 'F', 0.4, [(51.7, 15.825), (53.7, 15.825)]), (OA2, 'F', 0.6, [(53.7, 15.825), (53.7, 13.25), (54.2, 12.75), (55.0, 12.75)]),
    (OB2, 'F', 0.35, [(49.9, 15.175), (51.7, 15.175)]),
    (OB2, 'F', 0.5, [(51.7, 15.175), (52.9, 15.175), (52.9, 9.75), (53.4, 9.25), (55.0, 9.25)]),
    (OB1, 'F', 0.35, [(49.9, 13.875), (51.7, 13.875)]),
    (OB1, 'F', 0.6, [(51.7, 13.875), (52.0, 13.575), (52.0, 6.25), (52.5, 5.75), (55.0, 5.75)]),
    (ISB, 'F', 0.35, [(49.9, 14.525), (51.2, 14.525)]),
    (ISA, 'F', 0.35, [(49.9, 16.475), (51.2, 16.475)]),
    (ISB, '3', 0.6, [(51.2, 14.525), (52.3, 15.625), (52.3, 19.3)]),
    (ISB, 'F', 0.6, [(52.3, 19.3), (51.3, 19.9), (50.962, 19.9), (52.4, 21.4), (52.4, 22.65)]),
    (ISA, '3', 0.6, [(51.2, 16.475), (51.2, 17.4), (50.4, 18.2), (43.1, 18.2), (42.74, 18.55)]),
    (ISA, 'F', 0.6, [(42.74, 18.55), (42.74, 19.9), (41.3, 21.4), (41.3, 22.65)]),
    (GND, 'F', 0.8, [(45.662, 19.9), (45.7, 22.65)]),
    (GND, 'F', 0.8, [(48.038, 19.9), (48.0, 22.65)]),
    # battery: J3 -> 2S cut-off P-FET Q3 -> PTC F1; cell minus -> reverse FET Q1
    (RAW, 'F', 0.8, [(26.8, 9.4), (26.55, 11.35)]),
    (CELL, 'F', 0.8, [(28.8, 9.5), (30.2, 10.9)]),
    (PROT, 'F', 1.0, [(24.66, 12.3), (24.4, 15.0)]),
    # PTC -> BAT_P lane along the bottom to C2 and the mux U3 (rot 180: BAT_P pin 6 left; VIN_BB pins 7 / 2 joined
    # under the body, one 0.8 mm via into the L3 island; GND pin 1 to its via)
    ('BAT_P', 'F', 0.8, [(24.3, 19.8), (25.6, 21.5), (31.0, 21.5), (31.5, 21.0), (31.5, 19.55)]),
    ('BAT_P', 'F', 0.3, [(31.5, 19.55), (32.86, 19.55)]),
    ('BAT_P', 'F', 0.8, [(28.825, 21.5), (28.825, 22.9)]),
    (VIN, 'F', 0.3, [(32.86, 20.05), (34.34, 20.05)]), (VIN, 'F', 0.3, [(34.34, 20.05), (35.4, 20.05)]),
    (GND, 'F', 0.3, [(34.34, 20.55), (34.75, 21.35)]),
    # U1 EN from the R5 / R6 divider, between C4a and the VSEL pin; Q2's two drains joined under its body
    ('/B2 Buck-boost/U1_EN', 'F', 0.2, [(37.51, 7.9), (38.0, 7.4), (38.0, 6.625), (38.6, 6.625)]),
    (VIN, 'B', 0.4, [(34.6, 7.1), (34.6, 8.45)]),
    ('Net-(Q2A-D)', 'F', 0.2, [(36.65, 13.95), (37.1, 14.3), (37.1, 14.9), (36.65, 15.25)]),
]
PREVIAS = [(GND, (40.0, 3.9), 0.6, 0.3), (GND, (40.0, 2.8), 0.6, 0.3), (GND, (39.35, 6.85), 0.5, 0.2),
           (GND, (40.65, 6.85), 0.5, 0.2), (VIN, (34.6, 5.3), 0.6, 0.3), (VIN, (34.6, 6.2), 0.6, 0.3),
           (VIN, (34.6, 7.1), 0.6, 0.3), (GND, (35.6, 3.55), 0.6, 0.3), (GND, (37.25, 3.55), 0.6, 0.3),
           (VM, (46.15, 5.6), 0.6, 0.3), (VM, (48.65, 5.6), 0.6, 0.3), (GND, (42.75, 3.5), 0.6, 0.3),
           (GND, (46.15, 1.725), 0.6, 0.3), (GND, (48.65, 1.725), 0.6, 0.3),
           (ISB, (51.2, 14.525), 0.6, 0.3), (ISA, (51.2, 16.475), 0.6, 0.3), (ISB, (52.3, 19.3), 0.6, 0.3),
           (ISA, (42.74, 18.2), 0.6, 0.3), (VIN, (35.4, 20.05), 0.8, 0.4), (GND, (34.75, 21.35), 0.6, 0.3)]
# switch nodes as small copper zones between U1's fingers and L1's pads (the filler keeps 0.15 mm off PGND)
SW_ZONES = [(SWL1, [(38.33, 4.05), (39.675, 4.05), (39.675, 5.3), (38.33, 5.3)]),   # L1 0.3 mm up (Fable: body gap to U1)
            (SWL2, [(40.325, 4.05), (41.67, 4.05), (41.67, 5.3), (40.325, 5.3)])]
# pads the pre-routes already tie to their plane: no fan-out via of their own
NO_FANOUT = {'U1', 'U2:17', 'C4a', 'C4b', 'C18', 'C6', 'C7', 'C8', 'TVS1:1', 'C14:1', 'U3', 'TP8'}

LAYER = {'F': pcbnew.F_Cu, 'B': pcbnew.B_Cu, '3': pcbnew.In2_Cu}


def preroute(board):
    for net, layer, w, pts in PREROUTE:
        n = board.FindNet(net)
        assert n, net
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(w))
            t.SetLayer(LAYER[layer]); t.SetNet(n); t.SetLocked(True)
            board.Add(t)
    for net, p, s, d in PREVIAS:
        via(board, net, p, s, d)
    for net, poly in SW_ZONES:
        z = zone(board, net, pcbnew.F_Cu, poly, prio=5, clearance=0.15)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetMinThickness(mm(0.15))


def zone(board, net, layer, pts, prio=0, clearance=0.25):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(board.FindNet(net))
    z.SetLocalClearance(mm(clearance)); z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(prio)
    ol = z.Outline(); ol.NewOutline()
    for x, y in pts:
        ol.Append(mm(OX + x), mm(OY + y))
    board.Add(z)
    return z


FULL = [(0, 0), (W, 0), (W, H), (0, H)]
# L3 islands: VIN_BB from the mux (U3) up to U1's input caps; VM from U1's output caps over the bulk caps to U2's VM
VIN_ZONE = [(33.3, 3.0), (38.2, 3.0), (38.2, 8.4), (39.9, 8.4), (39.9, 10.4), (34.2, 10.4), (34.2, 18.9), (36.2, 18.9),
            (36.2, 21.0), (32.0, 21.0), (32.0, 7.0), (33.3, 5.7)]   # column x 32-34.2: In2 x 34.6-39 free for PR1/PWR_EN
VM_ZONE = [(41.3, 0.8), (51.5, 0.8), (51.5, 11.8), (43.2, 11.8), (43.2, 16.9), (39.3, 16.9), (39.3, 10.9), (41.3, 10.9)]   # full-width band y 10.9-11.8 joins the U2 decoupling part
PLANE_AREA = {GND: None, VM: VM_ZONE, VIN: VIN_ZONE}


def plane_zones(board):
    zone(board, GND, pcbnew.In1_Cu, FULL)
    zone(board, VIN, pcbnew.In2_Cu, VIN_ZONE, prio=2)
    zone(board, VM, pcbnew.In2_Cu, VM_ZONE, prio=2)


def fill_zones(board):
    zone(board, GND, pcbnew.F_Cu, FULL)
    zone(board, GND, pcbnew.B_Cu, FULL)
    zone(board, GND, pcbnew.In2_Cu, FULL, prio=0)


def _pip(x, y, poly):
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def fanout(board, clr=0.2, w=0.4):
    """Plane-net pads (GND -> L2, VM / VIN_BB -> L3): one short stub + via per pad, at the nearest spot that clears
    all other-net copper (a fixed ring search, not a router)."""
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    tracks = list(board.GetTracks())
    vias = [t for t in tracks if t.GetClass() == 'PCB_VIA']
    added = 0

    def free(net, c, a):
        for p in pads:
            if p.GetNetname() == net and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                continue
            extra = mm(0.15) if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else 0
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if not p.IsOnLayer(layer):
                    continue
                sh = p.GetEffectiveShape(layer)
                if sh.Collide(c, mm(0.3 + clr) + extra) or sh.Collide(pcbnew.SEG(a, c), mm(w / 2 + clr) + extra):
                    return False
        for t in tracks:
            if t.GetClass() == 'PCB_VIA':
                if (t.GetPosition() - c).EuclideanNorm() < mm(0.85):
                    return False
                continue
            if t.GetNetname() == net:
                continue
            if t.GetEffectiveShape().Collide(c, mm(0.3 + clr)) or t.GetEffectiveShape().Collide(pcbnew.SEG(a, c), mm(w / 2 + clr)):
                return False
        return True

    done = set()
    for p in pads:
        net = p.GetNetname()
        if net not in PLANE_AREA or not (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)):
            continue
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            continue
        fp = p.GetParentFootprint()
        ref = fp.GetReference()
        if ref in NO_FANOUT or '%s:%s' % (ref, p.GetNumber()) in NO_FANOUT:
            continue
        key = (ref, p.GetNumber())
        if key in done:
            continue
        layer = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        sh = p.GetEffectiveShape(layer)
        if any(v.GetNetname() == net and sh.Collide(v.GetPosition(), mm(0.3)) for v in vias):
            continue
        a = p.GetPosition()
        best = None
        for k in range(0, 24):
            d = 0.35 + 0.1 * k
            for j in range(16):
                ang = 2 * math.pi * j / 16
                c = pcbnew.VECTOR2I(a.x + mm(d * math.cos(ang)), a.y + mm(d * math.sin(ang)))
                x, y = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
                if not (0.9 < x < W - 0.9 and 0.9 < y < H - 0.9):
                    continue
                if PLANE_AREA[net] and not all(_pip(x + ox, y + oy, PLANE_AREA[net]) for ox, oy in
                                               ((0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5))):
                    continue
                if net != VIN and 37.6 < x < 40.5 and 7.8 < y < 11.0:
                    continue
                if free(net, c, a):
                    best = c
                    break
            if best:
                break
        if not best:
            print('fanout: no spot for', ref, p.GetNumber(), net)
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(a); t.SetEnd(best); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(p.GetNet()); t.SetLocked(True)
        board.Add(t); tracks.append(t)
        v = via(board, p.GetNet(), best)
        tracks.append(v); vias.append(v); done.add(key); added += 1
    print('fanout vias:', added)


def strip_planes(dsn):
    """Drop the plane nets from the DSN network (fanned out already): Freerouting routes only the signals."""
    s = open(dsn).read()
    for n in PLANE_AREA:
        s, k = re.subn(r'\(net "?%s"?\n\s*\(pins[^)]*\)\n\s*\)\n' % re.escape(n), '', s)
        assert k == 1, ('strip', n, k)
    s = re.sub(r'\n    \(plane [^\n]*\n(?:[ \d.-]+\n)*?[ \d.-]+\)\)', '', s)
    open(dsn, 'w').write(s)


def route(board, minutes=8):
    work = tempfile.mkdtemp()
    dsn, ses = os.path.join(work, NAME + '.dsn'), os.path.join(work, NAME + '.ses')
    tmp = []
    for poly in (VM_ZONE, VIN_ZONE):
        tmp.append(rule_area(board, 'tmp: L3 island', poly, tracks=True, vias=False, pour=False, layers=(pcbnew.In2_Cu,)))
    tmp.append(rule_area(board, 'tmp: L3 island', [(37.6, 7.8), (40.5, 7.8), (40.5, 11.0), (37.6, 11.0)],
                         tracks=False, vias=True, pour=False))
    assert pcbnew.ExportSpecctraDSN(board, dsn), 'DSN export failed'
    strip_planes(dsn)
    s = open(dsn).read()
    s = s.replace('(layer In2.Cu\n      (type power)', '(layer In2.Cu\n      (type signal)')
    s = re.sub(r'\(layer In1.Cu\n      \(type power\)', '(layer In1.Cu\n      (type power)', s)
    open(dsn, 'w').write(s)
    os.makedirs(os.path.join(HERE, 'route'), exist_ok=True)
    subprocess.run(['cp', dsn, os.path.join(HERE, 'route')])
    r = subprocess.run([JAVA, '-jar', FREEROUTING, '-de', dsn, '-do', ses, '-host', 'KiCad,9.0', '--gui.enabled=false',
                        '-mp', '20', '--router.job_timeout=00:%02d:00' % minutes],
                       capture_output=True, text=True, timeout=minutes * 60 + 180)
    print('\n'.join(l for l in r.stdout.splitlines() if 'unrouted' in l.lower())[-800:])
    assert os.path.exists(ses), 'no SES from Freerouting:\n' + r.stdout[-2000:] + r.stderr[-2000:]
    subprocess.run(['cp', ses, os.path.join(HERE, 'route')])
    assert pcbnew.ImportSpecctraSES(board, ses), 'SES import failed'
    for z in tmp:
        board.Remove(z)


if __name__ == '__main__':
    if '--second-pass' in sys.argv:      # Freerouting again on the routed board: finishes what the first pass left
        b = pcbnew.LoadBoard(PCB)
        keep = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == GND and z.GetLayer() != pcbnew.In1_Cu]
        for z in keep:
            b.Remove(z)
        route(b, minutes=4)
        fill_zones(b)
    elif '--import-ses' in sys.argv:
        b = pcbnew.LoadBoard(PCB)
        for z in [z for z in b.Zones() if z.GetZoneName() == 'tmp: L3 island']:
            b.Remove(z)
        assert pcbnew.ImportSpecctraSES(b, sys.argv[sys.argv.index('--import-ses') + 1]), 'SES import failed'
    else:
        build()
        b = pcbnew.LoadBoard(PCB)          # reload so the project's net classes / rules apply
        preroute(b)
        fanout(b)
        if '--place' not in sys.argv and '--dsn' not in sys.argv:
            route(b)
        if '--dsn' in sys.argv:
            assert pcbnew.ExportSpecctraDSN(b, sys.argv[-1])
    if not any(z.GetLayer() == pcbnew.In1_Cu for z in b.Zones()):
        plane_zones(b)
    if '--place' not in sys.argv and not any(z.GetLayer() == pcbnew.F_Cu and z.GetNetname() == GND for z in b.Zones()):
        fill_zones(b)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('saved', PCB)
