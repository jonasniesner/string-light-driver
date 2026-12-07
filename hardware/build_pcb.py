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
W, H = 64.0, 24.2              # 72 x 21.3 -> 54 x 21.2 -> 64 x 21.2 for the 6.3 V boost (TPS61089), its load switch + current sense
XC, YC = 10.48, 10.6           # XIAO centre; rotation 180: USB-C (+X of the footprint) at the left edge, RF end at x ~21

PLACE = {   # ref: (x, y, rotation, side)
    'MOD1': (XC, YC, 180, 'F'),
    # top band: NTC divider by the cell, LiPo JST-PH (latch to the top edge), battery chain, boost load switch + sense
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
    'R21': (45.5, 5.0, 0, 'F'),
    'C15': (45.5, 6.2, 0, 'F'),
    'Q3': (48.2, 2.3, 90, 'F'),
    'Q4': (48.2, 6.6, 90, 'F'),
    'R19': (50.6, 2.0, 90, 'F'),
    'C16': (51.9, 2.0, 90, 'F'),
    'R20': (53.9, 2.6, 90, 'F'),
    'U8': (52.6, 6.85, 0, 'F'),
    # middle band: TPS61089 boost (SW to the left, to L1), its caps; control parts in a block right of the output caps
    'L1': (25.4, 12.2, 0, 'F'),
    'U2': (29.7, 12.2, 90, 'F'),
    'C11': (28.9, 9.6, 0, 'F'),
    'C1': (33.2, 10.5, 270, 'F'),
    'C7': (33.8, 13.5, 0, 'F'),
    'C2': (33.8, 15.6, 0, 'F'),
    'C8': (37.4, 13.5, 0, 'F'),
    'D4': (37.8, 15.9, 0, 'F'),
    'R13': (28.4, 15.3, 90, 'F'),
    'C10': (29.9, 15.5, 270, 'F'),
    'R11': (30.2, 18.3, 0, 'F'),
    'R12': (32.3, 18.3, 0, 'F'),
    'R16': (34.4, 18.3, 0, 'F'),
    'R15': (30.2, 19.5, 0, 'F'),
    'C12': (32.3, 19.5, 0, 'F'),
    'C13': (34.4, 19.5, 0, 'F'),
    'R14': (36.6, 9.6, 0, 'F'),
    'R10': (39.4, 9.6, 0, 'F'),
    'C3': (45.0, 9.9, 90, 'F'),
    # DRV8833 (pins 1-8 face the terminal) + caps, sense resistors, ESD; terminal on the right edge
    'U1': (51.0, 11.4, 180, 'F'),
    'C4': (46.4, 10.85, 270, 'F'),
    'C5': (46.0, 12.375, 180, 'F'),
    'R3': (54.3, 15.4, 180, 'F'),
    'R17': (51.0, 15.4, 180, 'F'),
    'R18': (51.0, 17.5, 180, 'F'),
    'D7': (54.6, 22.0, 90, 'F'),
    'D8': (57.6, 22.0, 90, 'F'),
    'J4': (W - 3.65, 6.85, 270, 'F'),    # pins top to bottom: B2 (y 6.85), B1, A2, A1 (14.47); wires enter from the right
    # bottom band: POWER + PAIR buttons, button-sense diode, STRING V switch, status LED
    'D1': (25.0, 15.6, 0, 'F'),
    'SW1': (25.5, 22.1, 0, 'F'),
    'SW2': (32.2, 22.1, 0, 'F'),
    'SW3': (40.4, 22.3, 0, 'F'),
    'D2': (46.4, 22.2, 90, 'F'),
    'R7': (47.9, 22.2, 90, 'F'),
    # 3x M2: right corners + bottom left below the XIAO (its top-left corner is the module itself)
    'H1': (61.6, 2.2, 0, 'F'), 'H2': (61.6, 22.0, 0, 'F'), 'H3': (2.5, 22.6, 0, 'F'),
}
# test pads on the bottom side: SWD under the XIAO's USB end, the rest by their parts
TPS = {'TP6': (2.0, 14.9), 'TP8': (4.4, 14.9), 'TP7': (2.0, 6.2), 'TP5': (4.4, 6.2), 'TP3': (6.9, 4.0),
       'TP1': (1.6, 4.0), 'TP2': (44.0, 4.4), 'TP4': (41.0, 13.6), 'TP9': (23.6, 7.0)}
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
    # boost power loop: SW node to L1, VOUT to C7, GND pad to a via
    ('/BST_SW', F, 0.5, [(26.9, 12.2), (28.85, 12.2)]),
    ('/VM', F, 0.5, [(30.4, 11.85), (31.0, 11.6), (31.6, 11.6), (32.85, 12.85), (32.85, 13.5)]),
    ('/GND', F, 0.5, [(30.4, 12.55), (30.95, 12.55), (31.4, 13.0)]),
    ('/VCP', F, 0.2, [(48.14, 10.425), (46.4, 10.37)]),
    ('/VINT', F, 0.2, [(48.14, 12.375), (46.48, 12.375)]),
    ('/GND', F, 0.3, [(48.14, 11.725), (49.8, 11.725)]),
    ('/BIN1', F, 0.2, [(48.14, 9.125), (47.2, 9.125), (46.9, 8.85)]),
    ('/BIN2', F, 0.2, [(48.14, 9.775), (46.3, 9.775), (45.9, 9.55)]),
    ('/AIN2', F, 0.2, [(48.14, 13.025), (46.7, 13.025), (46.3, 13.6)]),
    ('/AIN1', F, 0.2, [(48.14, 13.675), (47.3, 13.675), (47, 14.0), (47, 14.4)]),
    ('/BOUT1', F, 0.3, [(53.86, 9.775), (58.5, 9.775), (60.35, 9.39)]),
    ('/BISEN', F, 0.3, [(53.86, 10.425), (55.2, 10.45)]),
    ('/BOUT2', F, 0.3, [(53.86, 11.075), (56.6, 11.075)]),
    ('/BOUT2', B, 0.3, [(56.6, 11.075), (56.6, 7.6), (57.35, 6.85), (60.35, 6.85)]),
    ('/AOUT2', F, 0.3, [(53.86, 11.725), (58.6, 11.725), (60.35, 11.93)]),
    ('/AISEN', F, 0.3, [(53.86, 12.375), (55.2, 12.4)]),
    ('/AISEN', B, 0.3, [(55.2, 12.4), (55.2, 14.6), (54.4, 15.4), (52.9, 15.4)]),
    ('/AISEN', F, 0.3, [(52.9, 15.4), (51.91, 15.4)]),
    ('/BISEN', B, 0.3, [(55.2, 10.45), (55.9, 11.15), (55.9, 16.8), (55.2, 17.5), (52.9, 17.5)]),
    ('/BISEN', F, 0.3, [(52.9, 17.5), (51.91, 17.5)]),
    ('/AOUT1', F, 0.3, [(53.86, 13.025), (57.5, 13.025), (59, 14.47), (60.35, 14.47)]),
    ('/nSLEEP', F, 0.2, [(53.86, 13.675), (54.66, 13.675), (55, 14.0), (55, 15.0), (54.81, 15.4)]),
    ('/SWDIO', F, 0.2, [(1.78, 11.83), (1.9, 13.3)]),
    ('/nRESET', F, 0.2, [(4.32, 11.83), (4.3, 13.4)]),
    ('/SWCLK', F, 0.2, [(1.78, 9.31), (1.9, 7.8)]),
]
PREVIAS = [(n, p) for n, p in [
    ('/GND', (31.4, 13.0)), ('/BIN1', (46.9, 8.85)), ('/BIN2', (45.9, 9.55)), ('/AIN2', (46.3, 13.6)), ('/AIN1', (47, 14.4)), ('/BISEN', (55.2, 10.45)), ('/BOUT2', (56.6, 11.075)), ('/AISEN', (55.2, 12.4)), ('/AISEN', (52.9, 15.4)), ('/BISEN', (52.9, 17.5)), ('/SWDIO', (1.9, 13.3)), ('/nRESET', (4.3, 13.4)), ('/SWCLK', (1.9, 7.8))]]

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
                        '--router.max_passes=150', '--router.job_timeout=00:15:00', '--router.optimizer.max_passes=0'],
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
