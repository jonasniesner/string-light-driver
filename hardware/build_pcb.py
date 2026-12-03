#!/usr/bin/env python3
"""Build string-light-driver.kicad_pcb (v0.4) from the schematic netlist + the PLACE table, add the RF keep-out,
route, pour GND on both layers and stitch it.

    python3 build_pcb.py --place     # placement only (check courtyards with DRC first)
    python3 build_pcb.py             # place + Freerouting (kept only if every net is complete) + pours + stitching
    python3 build_pcb.py --import-ses route/string-light-driver.ses   # finish from a saved Freerouting session

Board coordinates: mm from the board's top-left corner, top view. The XIAO sits on the left, soldered flat:
its RF/IPEX end at the top edge, its USB-C at the bottom edge (the receptacle overhangs the edge by ~1.5 mm).
"""
import math
import os
import subprocess
import sys
import tempfile

import pcbnew

import sexp

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = 'string-light-driver'
PCB = os.path.join(HERE, NAME + '.kicad_pcb')
FPDIR = '/usr/share/kicad/footprints'
FREEROUTING = os.path.expanduser('~/.local/share/freerouting/freerouting-2.1.0.jar')
OX, OY = 100.0, 100.0          # board origin on the KiCad sheet
W, H = 72.0, 21.3              # board size: H = the XIAO's length (20.95) + 0.33 mm so its RF-end pads clear the edge
XC, YC = 14.5, 10.8            # XIAO centre; rotation 270: USB-C (+X of the footprint) points down (+Y)

PLACE = {   # ref: (x, y, rotation, side)
    'MOD1': (XC, YC, 270, 'F'),
    # fan-out corridor right of the XIAO: NTC divider (by the cell), status LED
    'TH1': (25.6, 8.26, 0, 'F'),
    'R2': (25.6, 9.53, 0, 'F'),
    'R7': (25.5, 19.0, 0, 'F'),
    'D2': (25.6, 20.4, 180, 'F'),
    # left margin: power-button sense diode
    'D1': (3.9, 8.4, 90, 'F'),
    # top edge: LiPo JST-PH (latch to the edge), then the battery chain: Q1, U6 detector, R1/C6, Q2, PTC, C9
    'J3': (32.6, 4.95, 0, 'F'),
    'Q1': (39.6, 2.3, 90, 'F'),
    'U6': (39.6, 6.6, 90, 'F'),
    'R1': (42.2, 6.6, 90, 'F'),
    'C6': (43.3, 6.6, 90, 'F'),
    'Q2': (45.9, 2.3, 90, 'F'),
    'F1': (47.2, 6.7, 0, 'F'),
    'C9': (50.2, 2.3, 90, 'F'),
    # boost from BAT_P (middle band)
    'L1': (30.6, 12.0, 0, 'F'),
    'U2': (34.4, 12.0, 180, 'F'),
    'C7': (34.2, 14.55, 0, 'F'),
    'C1': (37.4, 10.2, 0, 'F'),
    'R11': (37.0, 12.5, 180, 'F'),
    'R12': (37.0, 13.55, 0, 'F'),
    'R10': (39.3, 12.9, 270, 'F'),
    'D4': (49.0, 11.5, 90, 'F'),
    'C2': (51.6, 11.5, 90, 'F'),
    'C3': (51.6, 14.25, 270, 'F'),
    # DRV8833 (pins 1-8 face the terminals) + its caps, sense resistors, ESD
    'U1': (59.0, 11.8, 180, 'F'),
    'C4': (54.2, 11.25, 270, 'F'),
    'C5': (54.0, 12.775, 180, 'F'),
    'R3': (61.0, 16.6, 0, 'F'),
    'R17': (57.5, 19.2, 180, 'F'),
    'R18': (57.5, 17.0, 180, 'F'),
    'U5': (64.4, 19.5, 0, 'F'),
    'J4': (W - 5.29, 14.5, 90, 'F'),     # A1 (y 14.5), A2 (11.0)
    'J5': (W - 5.29, 7.5, 90, 'F'),      # B1 (7.5), B2 (4.0)
    # bottom edge: POWER + PAIR buttons
    'SW1': (32.0, 18.45, 0, 'F'),
    'SW2': (40.6, 18.45, 0, 'F'),
    # M2 holes: left column beside the XIAO; top right inboard of the terminals, bottom right in the corner
    'H1': (2.4, 2.6, 0, 'F'), 'H4': (2.4, 18.7, 0, 'F'),
    'H2': (58.6, 2.5, 0, 'F'), 'H3': (W - 2.6, 18.9, 0, 'F'),
}
# test pads on the bottom side: SWD/3V3/GND column at the left edge between the holes, the rest by their parts
TPS = {'TP6': (2.2, 10.6), 'TP7': (2.2, 12.6), 'TP8': (2.2, 14.6), 'TP5': (2.2, 6.6), 'TP3': (2.2, 8.6),
       'TP1': (9.0, 20.4), 'TP2': (46.0, 10.0), 'TP4': (44.0, 13.2), 'TP9': (20.6, 9.6)}
for r, (x, y) in TPS.items():
    PLACE[r] = (x, y, 0, 'B')

MODEL_OVERRIDE = {
    'U1': '${KICAD9_3DMODEL_DIR}/Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.66x2.46mm.step',
}


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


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
    path = os.path.join(HERE, 'lib', lib + '.pretty') if lib == NAME else os.path.join(FPDIR, lib + '.pretty')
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


def rule_area(board, name, pts, tracks=True, vias=True, pour=True, layers=(pcbnew.F_Cu, pcbnew.B_Cu)):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowCopperPour(pour)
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


# RF end of the XIAO (IPEX4 connector + matching network on the module, top edge): no copper on either layer under
# the last ~4.2 mm of the module around the IPEX connector (x >= XC - 2.9: pads 42/43, GND + SHPHLD, stay outside).
RF_KEEPOUT = [(XC - 2.9, 0.0), (XC + 7.0, 0.0), (XC + 7.0, 4.2), (XC - 2.9, 4.2)]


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
    bds.SetCopperLayerCount(2)
    bds.SetBoardThickness(mm(1.6))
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
        fp.SetPath(pcbnew.KIID_PATH('/' + c['tstamp']))
        if ref in MODEL_OVERRIDE and len(fp.Models()):
            fp.Models()[0].m_Filename = MODEL_OVERRIDE[ref]
        board.Add(fp)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        if side == 'B':
            fp.Flip(fp.GetPosition(), False)
        for k in ('LCSC', 'MPN'):
            if c['fields'].get(k):
                f = pcbnew.PCB_FIELD(fp, fp.GetNextFieldId(), k)
                f.SetText(c['fields'][k]); f.SetVisible(False); f.SetLayer(pcbnew.F_Fab)
                fp.AddField(f)
        for pad in fp.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(netinfo[n])
        r = fp.Reference()
        r.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); r.SetTextThickness(mm(0.12))
        r.SetLayer(pcbnew.B_Fab if side == 'B' else pcbnew.F_Fab)
    outline(board)
    rule_area(board, 'XIAO RF end keep-out', RF_KEEPOUT)
    # DRV8833 exposed pad: 2x3 GND vias to the bottom pour
    u1 = board.FindFootprintByReference('U1')
    c = [p for p in u1.Pads() if p.GetNumber() == '17'][0].GetPosition()
    rot = u1.GetOrientationDegrees() % 180
    for a in (-0.6, 0.6):
        for b in (-1.6, 0.0, 1.6):
            v = pcbnew.PCB_VIA(board)
            dx, dy = (b, a) if rot else (a, b)
            v.SetPosition(pcbnew.VECTOR2I(c.x + mm(dx), c.y + mm(dy)))
            v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(netinfo['/GND'])
            board.Add(v)
    pcbnew.SaveBoard(PCB, board)


# Pre-routes (explicit waypoints, locked) before Freerouting finishes the rest: (net, layer, width, [points]);
# PREVIAS: (net, (x, y)). Boost power loop, DRV8833 pin escapes, XIAO pad escapes, SWD, SHPHLD, BAT_P and VM mains.
F, B = 'F', 'B'
PREROUTE = [
    # boost: SW node, VOUT -> C7, VIN <- C1, FB divider, EN escape -> R10
    ('/BST_SW', F, 0.3, [(31.75, 12.0), (33.69, 12.0)]),
    ('/VM', F, 0.3, [(33.69, 12.5), (33.4, 12.8), (33.25, 13.3), (33.25, 14.55)]),
    ('/BAT_P', F, 0.3, [(35.11, 11.5), (35.7, 11.5), (36.45, 10.75), (36.45, 10.2)]),
    ('/GND', F, 0.3, [(33.69, 11.5), (33.69, 10.45)]),
    ('/BST_FB', F, 0.2, [(35.11, 12.5), (36.49, 12.5), (36.49, 13.55)]),
    ('/BOOST_EN', F, 0.2, [(35.11, 12.0), (35.8, 12.0), (36.0, 11.85), (38.2, 11.85), (39.3, 12.39)]),
    ('/VM', F, 0.3, [(37.51, 12.5), (38.2, 13.2), (38.2, 15.75)]),
    # VM main: C7 -> D4 -> C2 -> C3, C4 -> DRV pin 12
    ('/VM', F, 0.5, [(33.25, 14.55), (33.25, 15.75), (44.0, 15.75), (46.0, 13.75), (48.15, 13.75), (49.0, 12.9)]),
    ('/VM', F, 0.5, [(49.0, 12.9), (51.6, 12.45), (51.6, 13.77)]),
    ('/VM', F, 0.4, [(51.6, 12.45), (52.3, 12.0), (53.6, 11.73), (54.2, 11.73), (56.14, 11.475)]),
    # DRV8833 left column: VCP, VINT, GND -> EP, inputs to vias
    ('/VCP', F, 0.2, [(56.14, 10.825), (54.2, 10.77)]),
    ('/VINT', F, 0.2, [(56.14, 12.775), (54.48, 12.775)]),
    ('/GND', F, 0.3, [(56.14, 12.125), (57.8, 12.125)]),
    ('/BIN1', F, 0.2, [(56.14, 9.525), (55.1, 9.525), (54.75, 9.0)]),
    ('/BIN2', F, 0.2, [(56.14, 10.175), (55.0, 10.175), (54.65, 9.95)]),
    ('/AIN2', F, 0.2, [(56.14, 13.425), (54.9, 13.425), (54.6, 13.75)]),
    ('/AIN1', F, 0.2, [(56.14, 14.075), (55.6, 14.4), (55.6, 15.0)]),
    # DRV8833 right column: outputs to the terminals, sense pins + BOUT2 to vias, nFAULT over the top, nSLEEP to R3
    ('/BOUT1', F, 0.3, [(61.86, 10.175), (63.9, 10.175), (65.6, 8.4), (66.71, 7.5)]),
    ('/BISEN', F, 0.3, [(61.86, 10.825), (63.4, 10.85)]),
    ('/BOUT2', F, 0.3, [(61.86, 11.475), (64.3, 11.475)]),
    ('/BOUT2', B, 0.3, [(64.3, 11.475), (64.3, 5.4), (65.7, 4.0), (66.71, 4.0)]),
    ('/AOUT2', F, 0.3, [(61.86, 12.125), (64.6, 12.125), (65.6, 11.6), (66.71, 11.0)]),
    ('/AISEN', F, 0.3, [(61.86, 12.775), (63.4, 12.8)]),
    ('/AISEN', B, 0.3, [(63.4, 12.8), (63.9, 13.3), (63.9, 19.2), (59.5, 19.2)]),
    ('/AISEN', F, 0.3, [(59.5, 19.2), (58.41, 19.2)]),
    ('/BISEN', B, 0.3, [(63.4, 10.85), (60.6, 10.85), (60.6, 16.4), (59.5, 17.0)]),
    ('/BISEN', F, 0.3, [(59.5, 17.0), (58.41, 17.0)]),
    ('/AOUT1', F, 0.3, [(61.86, 13.425), (65.0, 13.425), (66.71, 14.5)]),
    ('/nSLEEP', F, 0.2, [(61.86, 14.075), (62.6, 14.075), (63.0, 14.5), (63.0, 15.6), (61.2, 15.6), (60.49, 16.3), (60.49, 16.6)]),
    ('/nSLEEP', F, 0.2, [(60.49, 16.3), (59.6, 15.9)]),
    ('/nFAULT', F, 0.2, [(61.86, 9.525), (62.6, 9.525), (63.0, 9.1), (63.0, 8.3), (50.3, 8.3), (49.6, 9.0), (44.6, 9.0), (44.4, 9.2)]),
    # XIAO right column -> fan-out vias / NTC divider / status LED
    ('/BIN1', F, 0.2, [(22.75, 3.18), (24.7, 3.18)]),
    ('/BIN2', F, 0.2, [(22.75, 5.72), (24.7, 5.72)]),
    ('/NTC_SENSE', F, 0.2, [(22.75, 8.26), (25.09, 8.26), (26.11, 9.53)]),
    ('/NTC_EN', F, 0.2, [(23.16, 9.53), (25.09, 9.53)]),
    ('/AIN2', F, 0.2, [(22.75, 10.8), (24.7, 10.9)]),
    ('/nSLEEP', F, 0.2, [(23.16, 12.07), (25.6, 12.07)]),
    ('/AIN1', F, 0.2, [(22.75, 13.34), (24.7, 13.34)]),
    ('/nFAULT', F, 0.2, [(23.16, 14.61), (25.6, 14.61)]),
    ('/BOOST_EN', F, 0.2, [(22.75, 15.88), (24.7, 15.88)]),
    ('/PAIR_BTN', F, 0.2, [(23.16, 17.15), (25.6, 17.15)]),
    ('/STATUS_LED', F, 0.2, [(22.75, 18.42), (24.6, 18.42), (24.99, 19.0)]),
    ('/LED_A', F, 0.2, [(26.01, 19.0), (24.81, 20.4)]),
    # XIAO left column / underside: PWR_BTN -> D1, SHPHLD, SWD, 3V3, VBUS, BAT_P
    ('/PWR_BTN', F, 0.2, [(6.25, 3.18), (4.3, 3.18), (4.3, 6.7), (3.9, 7.35)]),
    ('/SHPHLD', F, 0.25, [(10.22, 1.55), (10.22, 3.2), (10.5, 3.9)]),
    ('/SHPHLD', F, 0.25, [(3.9, 9.45), (3.9, 10.5)]),
    ('/SWCLK', F, 0.2, [(13.2, 19.5), (11.3, 19.9)]),
    ('/SWDIO', F, 0.2, [(15.73, 19.5), (17.7, 20.2)]),
    ('/nRESET', F, 0.2, [(15.73, 16.96), (17.9, 16.96)]),
    ('/3V3', F, 0.3, [(6.25, 13.34), (4.4, 13.34)]),
    ('/VBUS', F, 0.3, [(6.25, 18.42), (7.6, 19.0), (7.6, 19.6)]),
    ('/BAT_P', F, 0.6, [(15.46, 5.87), (15.46, 6.8), (17.3, 6.8)]),
    ('/BAT_P', B, 0.6, [(17.3, 6.8), (48.6, 6.8), (48.6, 8.3)]),
    ('/BAT_P', F, 0.6, [(48.6, 8.3), (48.6, 6.7)]),
    ('/BAT_P', F, 0.5, [(29.45, 6.8), (29.45, 12.0)]),
    ('/BAT_P', F, 0.4, [(36.45, 6.8), (36.45, 10.2)]),
]
PREVIAS = [(n, p) for n, p in [
    ('/GND', (33.69, 10.45)), ('/BIN1', (54.75, 9.0)), ('/BIN2', (54.65, 9.95)), ('/AIN2', (54.6, 13.75)),
    ('/AIN1', (55.6, 15.0)), ('/BISEN', (63.4, 10.85)), ('/BOUT2', (64.3, 11.475)), ('/AISEN', (63.4, 12.8)),
    ('/AISEN', (59.5, 19.2)), ('/BISEN', (59.5, 17.0)), ('/nSLEEP', (59.6, 15.9)), ('/nFAULT', (44.4, 9.2)),
    ('/BIN1', (24.7, 3.18)), ('/BIN2', (24.7, 5.72)), ('/AIN2', (24.7, 10.9)), ('/nSLEEP', (25.6, 12.07)),
    ('/AIN1', (24.7, 13.34)), ('/nFAULT', (25.6, 14.61)), ('/BOOST_EN', (24.7, 15.88)), ('/PAIR_BTN', (25.6, 17.15)),
    ('/SHPHLD', (10.5, 3.9)), ('/SHPHLD', (3.9, 10.5)), ('/SWCLK', (11.3, 19.9)), ('/SWDIO', (17.7, 20.2)),
    ('/nRESET', (17.9, 16.96)), ('/3V3', (4.4, 13.34)), ('/VBUS', (7.6, 19.6)), ('/BAT_P', (17.3, 6.8)),
    ('/BAT_P', (48.6, 8.3)), ('/BAT_P', (29.45, 6.8)), ('/BAT_P', (36.45, 6.8))]]


def preroute(board):
    for net, layer, w, pts in PREROUTE:
        n = board.FindNet(net)
        assert n, net
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu if layer == 'F' else pcbnew.B_Cu); t.SetNet(n); t.SetLocked(True)
            board.Add(t)
    for net, p in PREVIAS:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(*p)); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3))
        v.SetNet(board.FindNet(net)); v.SetLocked(True)
        board.Add(v)


def add_gnd_zones(board):
    gnd = board.FindNet('/GND')
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer); z.SetNet(gnd)
        z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline(); ol.NewOutline()
        for x, y in ((0, 0), (W, 0), (W, H), (0, H)):
            ol.Append(mm(OX + x), mm(OY + y))
        board.Add(z)


def route(board):
    work = tempfile.mkdtemp()
    dsn, ses = os.path.join(work, NAME + '.dsn'), os.path.join(work, NAME + '.ses')
    assert pcbnew.ExportSpecctraDSN(board, dsn), 'DSN export failed'
    r = subprocess.run(['java', '-jar', FREEROUTING, '-de', dsn, '-do', ses, '-host', 'KiCad,9.0', '--gui.enabled=false',
                        '--router.max_passes=300', '--router.job_timeout=00:10:00', '--router.optimizer.max_passes=10'],
                       capture_output=True, text=True, timeout=1800)
    print(r.stdout[-800:], r.stderr[-800:])
    assert os.path.exists(ses), 'no SES from Freerouting'
    os.makedirs(os.path.join(HERE, 'route'), exist_ok=True)
    subprocess.run(['cp', ses, dsn, os.path.join(HERE, 'route')])
    assert pcbnew.ImportSpecctraSES(board, ses), 'SES import failed'


if __name__ == '__main__':
    if '--import-ses' in sys.argv:
        b = pcbnew.LoadBoard(PCB)
        assert pcbnew.ImportSpecctraSES(b, sys.argv[sys.argv.index('--import-ses') + 1]), 'SES import failed'
    else:
        build()
        b = pcbnew.LoadBoard(PCB)          # reload so the project's net classes / rules apply
        preroute(b)
        if '--place' not in sys.argv:
            route(b)
    if '--place' not in sys.argv:
        add_gnd_zones(b)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('saved', PCB)
