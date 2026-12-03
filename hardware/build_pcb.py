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
W, H = 54.0, 21.2              # shrunk from 72 x 21.3: 2.54 mm screw terminal, 4.2 x 3.2 mm buttons, 2 holes, tighter placement
XC, YC = 10.48, 10.6           # XIAO centre; rotation 180: USB-C (+X of the footprint) at the left edge, RF end at x ~21

PLACE = {   # ref: (x, y, rotation, side)
    'MOD1': (XC, YC, 180, 'F'),
    # top band: NTC divider by the cell, LiPo JST-PH (latch to the top edge), battery chain Q1, U6, R1/C6, Q2, PTC, C9
    'TH1': (22.2, 1.8, 90, 'F'),
    'R2': (22.2, 4.4, 90, 'F'),
    'J3': (27.6, 4.95, 0, 'F'),
    'Q1': (34.4, 2.3, 90, 'F'),
    'U6': (34.4, 6.6, 90, 'F'),
    'R1': (37.0, 6.6, 90, 'F'),
    'C6': (38.1, 6.6, 90, 'F'),
    'Q2': (40.7, 2.3, 90, 'F'),
    'F1': (42.0, 6.7, 0, 'F'),
    'C9': (45.0, 2.3, 90, 'F'),
    # middle band: boost from BAT_P, VM TVS + caps
    'L1': (25.35, 11.2, 0, 'F'),
    'U2': (28.9, 11.2, 180, 'F'),
    'C7': (28.25, 13.95, 270, 'F'),
    'C1': (32.2, 10.0, 0, 'F'),
    'R11': (31.9, 12.9, 180, 'F'),
    'R12': (31.9, 11.85, 0, 'F'),
    'R10': (34.5, 11.6, 270, 'F'),
    'D4': (24.9, 14.6, 180, 'F'),
    'C2': (37.2, 15.6, 0, 'F'),
    'C3': (37.2, 17.2, 0, 'F'),
    # DRV8833 (pins 1-8 face the terminal) + caps, sense resistors, ESD; terminal on the right edge
    'U1': (41.0, 11.4, 180, 'F'),
    'C4': (36.4, 10.85, 270, 'F'),
    'C5': (36.0, 12.375, 180, 'F'),
    'R3': (44.3, 15.4, 180, 'F'),
    'R17': (41.0, 15.4, 180, 'F'),
    'R18': (41.0, 17.5, 180, 'F'),
    'U5': (46.6, 19.2, 0, 'F'),
    'J4': (W - 3.65, 6.85, 270, 'F'),    # pins top to bottom: B2 (y 6.85), B1, A2, A1 (14.47); wires enter from the right
    # bottom band: POWER + PAIR buttons, button-sense diode, status LED
    'SW1': (26.0, 19.1, 0, 'F'),
    'D1': (31.2, 16.2, 0, 'F'),
    'SW2': (32.2, 19.1, 0, 'F'),
    'D2': (37.2, 20.2, 180, 'F'),
    'R7': (39.9, 20.2, 0, 'F'),
    # 2x M2 at the right end (the XIAO fills the full height at the left end)
    'H1': (51.6, 2.2, 0, 'F'), 'H2': (51.6, 19.1, 0, 'F'),
}
# test pads on the bottom side: SWD under the XIAO's USB end, the rest by their parts
TPS = {'TP6': (2.0, 14.9), 'TP8': (4.4, 14.9), 'TP7': (2.0, 6.2), 'TP5': (4.4, 6.2), 'TP3': (6.9, 4.0),
       'TP1': (1.6, 4.0), 'TP2': (47.0, 6.0), 'TP4': (33.6, 16.6), 'TP9': (23.6, 7.0)}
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


# RF end of the XIAO (IPEX4 connector at x ~19.4, y ~11.2): no copper on either layer from x 17 to 23 (2 mm past the
# module edge, so the cable leaves clear), between the SHPHLD and NFC pads.
RF_KEEPOUT = [(17.0, 7.6), (23.0, 7.6), (23.0, 14.0), (17.0, 14.0)]


def edge_keepout(board, w=0.45):
    """No tracks/vias within 0.45 mm of the edge (the router otherwise hugs it; pads and pours are unaffected)."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowCopperPour(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((-0.5, -0.5), (W + 0.5, -0.5), (W + 0.5, H + 0.5), (-0.5, H + 0.5)):
        ol.Append(mm(OX + x), mm(OY + y))
    hole = ol.NewHole()
    for x, y in ((w, w), (W - w, w), (W - w, H - w), (w, H - w)):
        ol.Append(mm(OX + x), mm(OY + y), 0, hole)
    z.SetZoneName('edge keepout')
    board.Add(z)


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
    edge_keepout(board)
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
    # boost power loop: SW node, VOUT -> C7, VIN <- C1, GND via at the IC; VM to the TVS and on to C2 + the DRV8833
    ('/BST_SW', F, 0.3, [(26.5, 11.2), (28.19, 11.2)]),
    ('/VM', F, 0.3, [(28.19, 11.7), (28.25, 13.0)]),
    ('/BAT_P', F, 0.3, [(29.61, 10.7), (30.3, 10.7), (30.75, 10.25), (31.25, 10.0)]),
    ('/GND', F, 0.3, [(28.19, 10.7), (27.55, 10.0)]),
    ('/BOOST_EN', F, 0.2, [(29.61, 11.2), (34.5, 11.2), (34.5, 11.09)]),
    ('/BST_FB', F, 0.2, [(29.61, 11.7), (30.6, 11.7), (30.8, 11.85), (31.39, 11.85), (31.39, 12.9)]),
    ('/VM', F, 0.5, [(28.25, 13.0), (27.5, 13.75), (26.3, 14.6)]),
    ('/VM', F, 0.5, [(28.25, 13.0), (29.6, 13.0), (30.25, 13.65), (33.6, 13.65), (35.4, 15.4), (36.25, 15.6)]),
    ('/VM', F, 0.4, [(36.25, 15.6), (36.72, 16.1), (36.72, 17.2)]),
    ('/VM', F, 0.4, [(35.8, 15.0), (36.25, 15.6)]),
    ('/VM', B, 0.5, [(35.8, 15.0), (35.3, 14.5), (35.3, 11.6)]),
    ('/VM', F, 0.3, [(35.3, 11.6), (36.4, 11.33), (36.9, 11.075), (38.14, 11.075)]),
    # DRV8833 left column: VCP, VINT, GND -> EP, inputs to vias
    ('/VCP', F, 0.2, [(38.14, 10.425), (36.4, 10.37)]),
    ('/VINT', F, 0.2, [(38.14, 12.375), (36.48, 12.375)]),
    ('/GND', F, 0.3, [(38.14, 11.725), (39.8, 11.725)]),
    ('/BIN1', F, 0.2, [(38.14, 9.125), (37.2, 9.125), (36.9, 8.85)]),
    ('/BIN2', F, 0.2, [(38.14, 9.775), (36.3, 9.775), (35.9, 9.55)]),
    ('/AIN2', F, 0.2, [(38.14, 13.025), (36.7, 13.025), (36.3, 13.6)]),
    ('/AIN1', F, 0.2, [(38.14, 13.675), (37.3, 13.675), (37.0, 14.0), (37.0, 14.4)]),
    # DRV8833 right column: outputs to the terminal, sense pins to vias, BOUT2 crosses on B.Cu, nSLEEP to R3
    ('/BOUT1', F, 0.3, [(43.86, 9.775), (48.5, 9.775), (50.35, 9.39)]),
    ('/BISEN', F, 0.3, [(43.86, 10.425), (45.2, 10.45)]),
    ('/BOUT2', F, 0.3, [(43.86, 11.075), (46.6, 11.075)]),
    ('/BOUT2', B, 0.3, [(46.6, 11.075), (46.6, 7.6), (47.35, 6.85), (50.35, 6.85)]),
    ('/AOUT2', F, 0.3, [(43.86, 11.725), (48.6, 11.725), (50.35, 11.93)]),
    ('/AISEN', F, 0.3, [(43.86, 12.375), (45.2, 12.4)]),
    ('/AISEN', B, 0.3, [(45.2, 12.4), (45.2, 14.6), (44.4, 15.4), (42.9, 15.4)]),
    ('/AISEN', F, 0.3, [(42.9, 15.4), (41.91, 15.4)]),
    ('/BISEN', B, 0.3, [(45.2, 10.45), (45.9, 11.15), (45.9, 16.8), (45.2, 17.5), (42.9, 17.5)]),
    ('/BISEN', F, 0.3, [(42.9, 17.5), (41.91, 17.5)]),
    ('/AOUT1', F, 0.3, [(43.86, 13.025), (47.5, 13.025), (49.0, 14.47), (50.35, 14.47)]),
    ('/nSLEEP', F, 0.2, [(43.86, 13.675), (44.66, 13.675), (45.0, 14.0), (45.0, 15.0), (44.81, 15.4)]),
    # BAT_P main (~1 A): XIAO BAT+ via -> B.Cu under the RF keep-out -> L1; L1 -> C1/U2 VIN on F.Cu; C1 -> B.Cu -> F1 + C9
    ('/BAT_P', B, 0.6, [(15.4, 13.4), (16.35, 14.35), (23.4, 14.35), (24.2, 13.55), (24.2, 13.05)]),
    ('/BAT_P', F, 0.6, [(24.2, 13.05), (24.2, 12.0)]),
    ('/BAT_P', F, 0.5, [(24.2, 10.4), (24.2, 9.2), (31.6, 9.2), (32.2, 8.85)]),
    ('/BAT_P', F, 0.4, [(31.25, 9.2), (31.25, 10.0)]),
    ('/BAT_P', B, 0.6, [(32.2, 8.85), (33.05, 8.0), (43.0, 8.0)]),
    ('/BAT_P', F, 0.6, [(43.0, 8.0), (43.4, 7.4), (43.4, 6.7)]),
    ('/BAT_P', F, 0.4, [(43.4, 6.7), (44.0, 6.1), (45.0, 4.0), (45.0, 3.25)]),
    # XIAO SWD pads -> vias (test pads on the bottom), BAT+ pad -> via
    ('/SWDIO', F, 0.2, [(1.78, 11.83), (1.9, 13.3)]),
    ('/nRESET', F, 0.2, [(4.32, 11.83), (4.3, 13.4)]),
    ('/SWCLK', F, 0.2, [(1.78, 9.31), (1.9, 7.8)]),
    ('/BAT_P', F, 0.6, [(15.41, 11.56), (15.4, 13.4)]),
]
PREVIAS = [(n, p) for n, p in [
    ('/GND', (27.55, 10.0)), ('/VM', (35.8, 15.0)), ('/VM', (35.3, 11.6)), ('/BIN1', (36.9, 8.85)),
    ('/BIN2', (35.9, 9.55)), ('/AIN2', (36.3, 13.6)), ('/AIN1', (37.0, 14.4)), ('/BISEN', (45.2, 10.45)),
    ('/BOUT2', (46.6, 11.075)), ('/AISEN', (45.2, 12.4)), ('/AISEN', (42.9, 15.4)), ('/BISEN', (42.9, 17.5)),
    ('/SWDIO', (1.9, 13.3)), ('/nRESET', (4.3, 13.4)), ('/SWCLK', (1.9, 7.8)), ('/BAT_P', (15.4, 13.4)),
    ('/BAT_P', (24.2, 13.05)), ('/BAT_P', (32.2, 8.85)), ('/BAT_P', (43.0, 8.0))]]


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
                        '--router.max_passes=200', '--router.job_timeout=00:12:00', '--router.optimizer.max_passes=4'],
                       capture_output=True, text=True, timeout=1500)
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
