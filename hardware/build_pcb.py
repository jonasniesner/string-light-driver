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
W, H = 58.0, 36.0              # 4 layers; the footprint of the 60 x 38 mm 1S LiPo it stacks on (board <= 60 x 38)
XC, YC = 10.48, 13.25          # XIAO centre (top-left corner, an M2 hole above it); rotation 180: USB-C at the left edge


def _grp(d, dx, dy):
    return {r: (x + dx, y + dy, rot, side) for r, (x, y, rot, side) in d.items()}


# TPS61089 boost (top band, right of the XIAO): SW to the left (L1), input cap C1 on L1/VIN, output caps C7/C2 hard on
# VOUT/GND, FB divider (R12/R11/R16) next to FB and COMP network below it, all away from the SW node
BOOST_D = (0.0, -6.5)
BOOST = _grp({
    'L1': (25.4, 13.4, 0, 'F'), 'U2': (29.7, 13.4, 90, 'F'), 'C11': (28.3, 10.4, 90, 'F'), 'C1': (25.2, 10.09, 0, 'F'),
    'C7': (32.25, 13.4, 270, 'F'), 'C2': (34.3, 13.4, 270, 'F'), 'C8': (37.4, 14.7, 0, 'F'), 'D4': (37.8, 17.1, 0, 'F'),
    'R13': (27.6, 16.75, 90, 'F'), 'C10': (29.2, 16.7, 90, 'F'), 'R12': (30.65, 16.2, 90, 'F'),
    'R11': (31.65, 16.2, 90, 'F'), 'R16': (32.65, 16.2, 90, 'F'), 'R15': (30.4, 18.9, 0, 'F'),
    'C12': (32.4, 18.9, 0, 'F'), 'C13': (30.4, 20.0, 0, 'F'), 'R14': (36.6, 10.8, 0, 'F'), 'R26': (39.4, 10.8, 0, 'F'),
}, *BOOST_D)
# FB/COMP fan-out under U2 (absolute): FB divider in a row with all FB pads on top, COMP network to its right
BOOST.update({
    'C10': (29.0, 10.15, 270, 'F'),
    'R12': (30.65, 11.0, 270, 'F'), 'R11': (31.65, 11.0, 90, 'F'), 'R16': (32.65, 11.0, 270, 'F'),
    'R15': (33.6, 12.8, 270, 'F'), 'C13': (34.6, 12.8, 270, 'F'), 'C12': (33.6, 14.7, 270, 'F'),
})
# boost load switch (Q3/Q4) + 20 mOhm input sense (R20, U8 IN+/IN- right above its pads = kelvin), bottom middle
SENSE_D = (-19.2, 21.0)
SENSE = _grp({
    'C9': (44.8, 0.0, 0, 'F'), 'Q3': (48.2, 2.6, 90, 'F'), 'Q4': (48.2, 6.9, 90, 'F'), 'R19': (50.6, 2.3, 90, 'F'),
    'C16': (50.6, 4.9, 90, 'F'), 'R20': (53.2, 5.0, 0, 'F'), 'U8': (53.2, 2.2, 0, 'F'), 'R21': (56.4, 2.2, 90, 'F'),
    'C15': (57.5, 2.2, 90, 'F'),
    # Q3 soft turn-on: R25 (Q4 drain -> gate) + C17 (gate-source), Q4 gate pull-down R10
    'R25': (50.6, 7.3, 90, 'F'), 'C17': (48.2, 0.0, 0, 'F'), 'R10': (50.6, 9.6, 90, 'F'),
}, *SENSE_D)
# battery chain (reverse FET, OVP detector + FET, PTC) right of the battery socket, below the XIAO
BATT = _grp({
    'Q1': (34.4, 2.6, 90, 'F'), 'U6': (34.4, 6.9, 90, 'F'), 'R1': (37.0, 6.9, 90, 'F'), 'C6': (38.1, 6.9, 90, 'F'),
    'Q2': (40.7, 2.6, 90, 'F'), 'F1': (41.8, 7.0, 0, 'F'),
    # Q1 gate driver (follows the cell's polarity): Q5 + R22/R23/R24
    'Q5': (34.4, 10.8, 90, 'F'), 'R22': (37.0, 10.6, 90, 'F'), 'R23': (38.1, 10.6, 90, 'F'), 'R24': (39.2, 10.6, 90, 'F'),
}, -17.4, 22.4)
# DRV8833 (pins 1-8 face the terminal) + caps + sense resistors; terminal on the right edge; BAV99S output ESD
# steering diodes (to VM / GND) at the terminal's ends
DRV = _grp({
    'U1': (51.0, 13.99, 180, 'F'), 'C3': (45.0, 12.49, 90, 'F'), 'C4': (46.4, 13.44, 270, 'F'),
    'C5': (46.0, 14.965, 180, 'F'), 'R3': (54.3, 17.99, 180, 'F'), 'R17': (51.0, 17.99, 180, 'F'),
    'R18': (51.0, 20.45, 180, 'F'), 'J4': (60.35, 9.44, 270, 'F'), 'D8': (57.4, 5.2, 0, 'F'), 'D7': (57.4, 21.3, 0, 'F'),
}, -6.0, 4.75)
PLACE = {'MOD1': (XC, YC, 180, 'F'), **BOOST, **SENSE, **BATT, **DRV,
    # vertical LiPo JST-PH at the bottom-left, under the XIAO: the cell's lead end lies under the board's left (USB) edge
    'J3': (10.5, 29.6, 0, 'F'), 'TH1': (8.0, 34.6, 0, 'F'), 'R2': (11.0, 34.6, 0, 'F'),
    # POWER + PAIR buttons, STRING V switch and status LED along the bottom edge; button-sense diode by SHPHLD
    'D1': (24.2, 18.6, 0, 'F'),
    'SW1': (30.0, 33.6, 0, 'F'), 'SW2': (36.5, 33.6, 0, 'F'), 'SW3': (44.5, 33.8, 0, 'F'),
    'D2': (50.4, 33.7, 90, 'F'), 'R7': (51.9, 33.7, 90, 'F'),
    # 4x M2, one per corner (left pair above and below the XIAO; compact courtyard = M2 head <= 3.8 mm)
    'H1': (W - 2.4, 1.9, 0, 'F'), 'H2': (W - 2.4, H - 1.9, 0, 'F'), 'H3': (2.4, H - 1.9, 0, 'F'), 'H4': (2.4, 1.9, 0, 'F'),
}
# test pads on the bottom side: SWD under the XIAO's USB end, the rest by their parts
TPS = {'TP6': (2.0, 17.55), 'TP8': (4.4, 17.55), 'TP7': (2.0, 8.85), 'TP5': (4.4, 8.85), 'TP3': (6.9, 6.65),
       'TP1': (1.6, 6.65), 'TP2': (22.5, 21.3), 'TP4': (40.0, 13.0), 'TP9': (14.0, 34.4)}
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


CU = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


def rule_area(board, name, pts, tracks=True, vias=True, pour=True, layers=CU):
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


# RF end of the XIAO (IPEX4 connector at x ~19.4, y ~YC + 0.6): no copper on ANY layer (both planes included) from x 17
# to 23 (2 mm past the module edge, so the cable leaves clear), between the SHPHLD and NFC pads.
RF_KEEPOUT = [(17.0, YC - 3.0), (23.0, YC - 3.0), (23.0, YC + 3.4), (17.0, YC + 3.4)]


def edge_keepout(board, w=0.45):
    """No tracks/vias within 0.45 mm of the edge (the router otherwise hugs it; pads and pours are unaffected)."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowCopperPour(False); z.SetDoNotAllowFootprints(False)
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
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)     # L2 solid GND
    board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)     # L3 power (VM, BOOST_IN) + GND fill
    board.SetLayerName(pcbnew.In1_Cu, 'In1.Cu')
    board.SetLayerName(pcbnew.In2_Cu, 'In2.Cu')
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
    edge_keepout(board)
    # thermal vias: DRV8833 exposed pad 2x3 into the L2 GND plane
    u1 = board.FindFootprintByReference('U1')
    c = [p for p in u1.Pads() if p.GetNumber() == '17'][0].GetPosition()
    rot = u1.GetOrientationDegrees() % 180
    for a in (-0.6, 0.6):
        for b in (-1.6, 0.0, 1.6):
            dx, dy = (b, a) if rot else (a, b)
            via(board, netinfo['/GND'], pcbnew.VECTOR2I(c.x + mm(dx), c.y + mm(dy)))
    pcbnew.SaveBoard(PCB, board)


# Pre-routes (explicit waypoints, locked) before Freerouting finishes the rest: (net, layer, width, [points]);
# PREVIAS: (net, (x, y)). TPS61089 power loop per its datasheet layout: SW node L1 -> pin 11 as short and wide as
# it gets, boot cap across BOOT/SW, output caps C7/C2 right on VOUT (pin 6) / GND (pin 5) with GND vias into L2,
# kelvin sense from R20's pads to U8 IN+/IN-.
F, B = 'F', 'B'
def _sh(pts, d):
    return [(x + d[0], y + d[1]) for x, y in pts]


_PRE_BOOST = [
    ('/BST_SW', F, 1.0, [(26.9, 13.4), (28.9, 13.4)]),
    ('/BST_SW', F, 0.35, [(28.3, 9.92), (27.4, 10.2), (27.1, 11.6)]),
    ('/BST_BOOT', F, 0.25, [(28.95, 12.22), (28.95, 11.6), (28.3, 10.95)]),
    ('/VM', F, 0.45, [(30.6, 13.05), (31.4, 13.05), (32.25, 12.5)]),
    ('/VM', F, 0.6, [(32.25, 12.45), (34.3, 12.45)]),
    ('/GND', F, 0.45, [(30.6, 13.75), (31.4, 13.75), (32.25, 14.3)]),
    ('/GND', F, 0.6, [(32.25, 14.35), (34.3, 14.35)]),
    ('/BOOST_IN', F, 0.6, [(23.9, 11.7), (24.25, 10.6)]),
    ('/BOOST_IN', F, 0.25, [(29.45, 12.22), (29.45, 11.0)]),
]
_PRE_SENSE = [
    ('/BST_SUP', F, 0.2, [(52.06, 3.15), (52.29, 4.4)]),
    ('/BOOST_IN', F, 0.2, [(54.34, 3.15), (54.11, 4.4)]),
]
_PRE_FB = [    # absolute: U2 bottom pins (FSW 28.95, VCC 29.45, FB 29.95, COMP 30.45 at y 8.08) to their parts
    ('/BST_VCC', F, 0.25, [(29.45, 8.08), (29.45, 8.8), (29.0, 9.37)]),
    ('/BST_FB', F, 0.2, [(29.95, 8.08), (29.95, 10.2), (30.24, 10.49), (32.65, 10.49)]),
    ('/BST_COMP', F, 0.2, [(30.45, 8.08), (30.45, 9.0), (30.75, 9.3), (33.3, 9.3), (33.6, 9.6), (33.6, 12.29)]),
    ('/BST_COMP', F, 0.2, [(33.6, 11.9), (34.2, 11.9), (34.6, 12.29)]),
    ('/BST_RC', F, 0.2, [(33.6, 13.31), (33.6, 14.19)]),
]
PREROUTE = _PRE_FB + [(n, l, w, _sh(p, BOOST_D)) for n, l, w, p in _PRE_BOOST] + \
           [(n, l, w, _sh(p, SENSE_D)) for n, l, w, p in _PRE_SENSE]
PREVIAS = [(n, _sh([p], BOOST_D)[0]) for n, p in [
    ('/GND', (31.3, 14.9)), ('/GND', (33.3, 15.05)), ('/GND', (34.9, 15.05)), ('/VM', (33.27, 11.9)),
    ('/VM', (35.0, 11.75)), ('/BOOST_IN', (29.45, 11.0))]]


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
        via(board, net, p)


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
# L3 power islands (exported to Freerouting as planes; GND fills the rest of L3 after routing, at lower priority)
BOOST_IN_ZONE = [(23.3, 1.6), (30.8, 1.6), (30.8, 5.1), (27.6, 5.1), (27.6, 20.8), (37.0, 20.8), (37.0, 28.0),
                 (23.3, 28.0)]
VM_ZONE = [(31.2, 2.2), (40.5, 2.2), (40.5, 8.3), (53.0, 8.3), (53.0, 28.5), (37.6, 28.5), (37.6, 20.2), (31.2, 20.2)]


def plane_zones(board):
    """Before routing: L2 solid GND, L3 boost-input and VM islands."""
    zone(board, '/GND', pcbnew.In1_Cu, FULL)
    zone(board, '/BOOST_IN', pcbnew.In2_Cu, BOOST_IN_ZONE, prio=2)
    zone(board, '/VM', pcbnew.In2_Cu, VM_ZONE, prio=2)


def _pip(x, y, poly):
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


PLANE_AREA = {'/GND': None, '/VM': VM_ZONE, '/BOOST_IN': BOOST_IN_ZONE}


def fanout(board, clr=0.2, w=0.4):
    """Plane nets (GND on L2, VM / BOOST_IN on L3): one short stub + via per pad, at the nearest spot that clears all
    other-net copper. Not a router: a fixed ring search around each pad. Pads a pre-route already ties to a via skip."""
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    tracks = list(board.GetTracks())
    vias = [t for t in tracks if t.GetClass() == 'PCB_VIA']
    kx0, ky0 = RF_KEEPOUT[0]; kx1, ky1 = RF_KEEPOUT[2]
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
        key = (fp.GetReference(), p.GetNumber(), p.GetPosition().x, p.GetPosition().y)
        if key in done:
            continue
        layer = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        sh = p.GetEffectiveShape(layer)
        if any(v.GetNetname() == net and sh.Collide(v.GetPosition(), mm(0.3)) for v in vias):
            continue
        if fp.GetReference() == 'U2':       # its VOUT/GND pins are tied to the output caps' vias by the pre-route
            continue
        a = p.GetPosition()
        best = None
        for k in range(0, 24):
            d = 0.35 + 0.1 * k
            for j in range(16):
                ang = 2 * math.pi * j / 16
                c = pcbnew.VECTOR2I(a.x + mm(d * math.cos(ang)), a.y + mm(d * math.sin(ang)))
                bx, by = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
                if not (0.9 < bx < W - 0.9 and 0.9 < by < H - 0.9):
                    continue
                if kx0 - 0.5 < bx < kx1 + 0.5 and ky0 - 0.5 < by < ky1 + 0.5:
                    continue
                if PLANE_AREA[net] and not all(_pip(bx + ox, by + oy, PLANE_AREA[net]) for ox, oy in
                                               ((0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5))):
                    continue
                if free(net, c, a):
                    best = c
                    break
            if best:
                break
        if not best:
            print('fanout: no spot for', fp.GetReference(), p.GetNumber(), net)
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(a); t.SetEnd(best); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(p.GetNet()); t.SetLocked(True)
        board.Add(t); tracks.append(t)
        v = via(board, p.GetNet(), best)
        tracks.append(v); vias.append(v); done.add(key); added += 1
    print('fanout vias:', added)


def fill_zones(board):
    """After routing: GND fill on L1, L4 and the rest of L3 (lower priority than the L3 power islands)."""
    zone(board, '/GND', pcbnew.F_Cu, FULL)
    zone(board, '/GND', pcbnew.B_Cu, FULL)
    zone(board, '/GND', pcbnew.In2_Cu, FULL, prio=0)


def strip_planes(dsn):
    """Drop the plane nets (GND, VM, BOOST_IN) from the DSN network: they are already fanned out to the L2/L3 planes,
    so Freerouting sees their pads, stubs and vias as fixed obstacles and routes only the signals."""
    import re
    s = open(dsn).read()
    for n in PLANE_AREA:
        s = re.sub(r'\(net %s\n\s*\(pins[^)]*\)\n\s*\)\n' % re.escape(n), '', s)
    s = re.sub(r'\(class Plane [^\n]*\n(?:\s+[^\n(]*\n)?', '(class Plane\n', s)
    s = re.sub(r'\n    \(plane [^\n]*\n(?:[ \d-]+\n)*?[ \d-]+\)\)', '', s)    # pours: refilled after routing
    open(dsn, 'w').write(s)


def route(board, minutes=6):
    work = tempfile.mkdtemp()
    dsn, ses = os.path.join(work, NAME + '.dsn'), os.path.join(work, NAME + '.ses')
    assert pcbnew.ExportSpecctraDSN(board, dsn), 'DSN export failed'
    strip_planes(dsn)
    r = subprocess.run(['java', '-jar', FREEROUTING, '-de', dsn, '-do', ses, '-host', 'KiCad,9.0', '--gui.enabled=false',
                        '-mp', '20', '--router.job_timeout=00:%02d:00' % minutes],
                       capture_output=True, text=True, timeout=minutes * 60 + 120)
    print('\n'.join(l for l in r.stdout.splitlines() if 'unrouted' in l)[-600:])
    assert os.path.exists(ses), 'no SES from Freerouting'
    os.makedirs(os.path.join(HERE, 'route'), exist_ok=True)
    subprocess.run(['cp', ses, dsn, os.path.join(HERE, 'route')])
    assert pcbnew.ImportSpecctraSES(board, ses), 'SES import failed'


if __name__ == '__main__':
    if '--second-pass' in sys.argv:      # Freerouting again on the routed board: finishes what the first SES dropped
        b = pcbnew.LoadBoard(PCB)
        route(b, minutes=3)
    elif '--import-ses' in sys.argv:
        b = pcbnew.LoadBoard(PCB)
        assert pcbnew.ImportSpecctraSES(b, sys.argv[sys.argv.index('--import-ses') + 1]), 'SES import failed'
        if not any(z.GetLayer() == pcbnew.In1_Cu for z in b.Zones()):
            plane_zones(b)
    else:
        build()
        b = pcbnew.LoadBoard(PCB)          # reload so the project's net classes / rules apply
        preroute(b)
        fanout(b)
        # planes are added after routing: exported as Specctra planes they block Freerouting's signal vias
        if '--place' not in sys.argv and '--dsn' not in sys.argv:
            route(b)
        if '--dsn' in sys.argv:
            assert pcbnew.ExportSpecctraDSN(b, sys.argv[-1])
        plane_zones(b)
    if '--place' not in sys.argv and not any(z.GetLayer() == pcbnew.F_Cu and not z.GetIsRuleArea() for z in b.Zones()):
        fill_zones(b)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('saved', PCB)
