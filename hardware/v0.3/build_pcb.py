#!/usr/bin/env python3
"""Build string-light-driver.kicad_pcb from the schematic netlist + the PLACE table below, then
autoroute with Freerouting and pour GND on both layers.

    python3 build_pcb.py            # place + route + pour (needs java + Freerouting jar, see FREEROUTING)
    python3 build_pcb.py --no-route # placement only (check courtyards with DRC first)

Board coordinates below are mm from the board's top-left corner, top view. USB-C end of the XIAO = left edge.
"""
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
W, H = 55.0, 30.0              # board size (v0.2: grown from 45 x 25 for the charger, ESD and 2x M2 holes)
XC, YC = 10.55, 15.0           # centre of the XIAO header holes; XIAO rotated 180 so its USB-C sits on the left edge
BX, BY = 22.8, 1.8             # boost cluster offset vs v0.1 (keeps the proven pre-routed power loop geometry)

# ref: (x, y, rotation deg, side)
PLACE = {
    # XIAO + its sockets
    'MOD1': (XC, YC, 180, 'F'),
    'J1': (XC - 7.62, YC + 7.62, 90, 'F'),     # XIAO pins 1-7 (D0..D6), pin 1 nearest USB
    'J2': (XC + 7.62, YC - 7.62, 270, 'F'),    # XIAO pins 8-14 (D7..5V), pin 14 (5V) nearest USB
    # under the XIAO: USB fuse, 3V3 LDO + injection jumper, soft-switch helpers, sensing
    'F1': (4.4, 10.6, 0, 'F'),
    'C13': (8.6, 10.6, 0, 'F'),
    'JP1': (12.2, 10.6, 0, 'F'),
    'C12': (15.0, 10.6, 90, 'F'),
    'U4': (17.6, 11.5, 90, 'F'),
    'C11': (17.6, 14.6, 0, 'F'),
    'Q4': (5.0, 14.0, 0, 'F'),
    'R8': (5.0, 16.8, 0, 'F'),
    'R15': (9.0, 13.5, 0, 'F'),
    'R1': (9.0, 18.5, 90, 'F'),
    'R2': (10.5, 18.5, 90, 'F'),
    'C6': (12.0, 18.5, 90, 'F'),
    # fallback pads beside the XIAO's BAT pads (XIAO underside TP9/TP10 sit at carrier x ~16, y ~14-17)
    'TP10': (22.5, 13.2, 0, 'F'),
    'TP11': (22.5, 16.8, 0, 'F'),
    # top band: battery connector, reverse-polarity + soft switch FETs, NTC, BQ24072 charger
    'J3': (26.0, 5.1, 180, 'F'),
    'TH1': (32.9, 0.95, 0, 'F'),
    'Q1': (34.2, 3.4, 0, 'F'),
    'Q2': (34.2, 7.0, 0, 'F'),
    'C8': (37.2, 1.2, 0, 'F'),
    'R13': (39.6, 1.2, 0, 'F'),
    'R14': (41.6, 1.2, 0, 'F'),
    'U3': (40.5, 5.0, 0, 'F'),
    'C10': (44.3, 5.5, 90, 'F'),
    'C9': (40.5, 8.9, 0, 'F'),
    # middle: boost (v0.1 cluster, shifted), DRV8833, VM TVS + string ESD
    'L1': (3.3 + BX, 11.2 + BY, 0, 'F'),
    'U2': (6.8 + BX, 11.2 + BY, 180, 'F'),
    'C7': (7.0 + BX, 14.6 + BY, 270, 'F'),
    'C1': (9.75 + BX, 9.2 + BY, 90, 'F'),
    'R11': (9.6 + BX, 11.8 + BY, 0, 'F'),
    'R12': (9.6 + BX, 12.9 + BY, 0, 'F'),
    'R10': (9.6 + BX, 15.3 + BY, 0, 'F'),
    'U1': (38.4, 16.0, 180, 'F'),
    'C3': (35.4, 12.0, 0, 'F'),
    'C4': (33.8, 15.35, 270, 'F'),
    'C5': (34.6, 19.5, 180, 'F'),
    'R3': (32.3, 19.6, 0, 'F'),
    'C2': (43.2, 11.0, 90, 'F'),
    'D4': (43.6, 15.6, 90, 'F'),
    'U5': (43.3, 22.6, 90, 'F'),
    # bottom band: power switch (lever out of the bottom edge), LEDs
    'SW1': (32.0, 27.6, 0, 'F'),
    'D2': (22.0, 26.9, 0, 'F'),
    'R7': (22.0, 25.4, 0, 'F'),
    'D3': (25.2, 26.9, 0, 'F'),
    'R16': (25.2, 25.4, 0, 'F'),
    # right edge: string terminals, wire entry facing +X
    'J4': (W - 5.29, 20.25, 90, 'F'),          # A1 (bottom), A2
    'J5': (W - 5.29, 13.25, 90, 'F'),          # B1, B2 (top): J4+J5 butt into one 4-way strip
    # 2x M2 mounting holes
    'H1': (W - 3.5, 3.5, 0, 'F'),
    'H2': (W - 3.5, H - 3.5, 0, 'F'),
}
# bring-up test points on the bottom side, one row along the bottom edge (net label printed above each)
TPS = [('TP1', 'VBUS'), ('TP2', 'VSYS'), ('TP3', 'VBAT'), ('TP4', '3V3'), ('TP5', 'VM'), ('TP6', 'GND'),
       ('TP7', 'SW'), ('TP8', 'TX'), ('TP9', 'RX')]
for i, (r, _) in enumerate(TPS):
    PLACE[r] = (4.0 + 3.0 * i, 27.9, 0, 'B')


# footprints whose library 3D model file isn't shipped: point them at the nearest model that is
MODEL_OVERRIDE = {
    'U1': '${KICAD9_3DMODEL_DIR}/Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.66x2.46mm.step',
    'J3': '${KICAD9_3DMODEL_DIR}/Connector_JST.3dshapes/JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal.step',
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


# Seeed-style silkscreen: name + version, XIAO pin map at both socket rows, polarity, string map, switch direction.
XIAO_TOP = ['5V', 'GND', '3V3', 'D10', 'D9', 'D8', 'D7']        # J2 row, left (USB end) to right
XIAO_BOT = ['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6']          # J1 row
FRONT = [  # text, (x, y), size mm, bold
    ('STRING LIGHT DRIVER', (10.0, 27.2), 1.0, True), ('for XIAO ESP32-C6  v0.2', (10.0, 28.6), 0.8, False),
    ('CHARGE VIA XIAO USB-C', (10.5, 2.0), 0.8, False),
    ('+', (25.0, 10.9), 1.2, True), ('-', (27.0, 10.9), 1.2, True), ('BAT', (27.0, 0.0), 0.0, False),
    ('ON', (28.2, 24.4), 0.8, True), ('OFF', (35.8, 24.4), 0.8, True),
    ('A1', (45.4, 20.25), 0.8, True), ('A2', (45.4, 16.75), 0.8, True), ('B1', (45.4, 13.25), 0.8, True), ('B2', (45.4, 9.75), 0.8, True),
    ('3-WIRE: COM=A1', (42.2, 25.9), 0.8, False), ('G1=B1   G2=B2', (42.2, 27.0), 0.8, False),
    ('STAT', (22.0, 28.6), 0.8, False), ('CHG', (25.0, 28.6), 0.8, False),
    ('ALT+', (22.5, 11.3), 0.8, False), ('ALT-', (22.5, 18.7), 0.8, False), ('JP1', (12.2, 8.6), 0.0, False),
]
BACK = [
    ('STRING LIGHT DRIVER v0.2', (35.5, 2.6), 1.0, True),
    ('XIAO ESP32-C6 carrier  2026-12', (35.5, 4.2), 0.8, False),
    ('D0 AIN1   D4 BIN1   D8 nFAULT', (35.5, 6.6), 0.8, False),
    ('D1 AIN2   D5 BIN2   D9 SW (L=OFF)', (35.5, 7.8), 0.8, False),
    ('D2 VBAT/2 D6 LED/TX D10 USB (L=on)', (35.5, 9.0), 0.8, False),
    ('D3 nSLEEP D7 BOOST/RX', (35.5, 10.2), 0.8, False),
    ('2-WIRE: A1/A2 + B1/B2', (35.5, 12.6), 0.8, False),
    ('3-WIRE: COM=A1 G1=B1 G2=B2', (35.5, 13.8), 0.8, False),
    ('CELL: 1S LiPo, JST-PH  1=- 2=+', (35.5, 16.2), 0.8, False),
    ('CHARGE 0.5 A via XIAO USB-C', (35.5, 17.4), 0.8, False),
    ('JP1 cut = 3V3 inject off;', (35.5, 19.8), 0.8, False),
    ('wire XIAO BAT pads to ALT+/-', (35.5, 21.0), 0.8, False),
]


def _text(board, txt, x, y, size, layer, bold=False, mirror=False, just=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt); t.SetPosition(pt(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(max(0.15, size * (0.2 if bold else 0.15))))
    if mirror:
        t.SetMirrored(True)
    if just is not None:
        t.SetHorizJustify(just)
    board.Add(t)


def silkscreen(board):
    for i, n in enumerate(XIAO_TOP):
        _text(board, n, XC - 7.62 + 2.54 * i, YC - 7.62 - 2.5, 0.8, pcbnew.F_SilkS, bold=True)
    for i, n in enumerate(XIAO_BOT):
        _text(board, n, XC - 7.62 + 2.54 * i, YC + 7.62 + 2.5, 0.8, pcbnew.F_SilkS, bold=True)
    for txt, (x, y), sz, bold in FRONT:
        if sz:
            _text(board, txt, x, y, sz, pcbnew.F_SilkS, bold)
    for txt, (x, y), sz, bold in BACK:
        _text(board, txt, x, y, sz, pcbnew.B_SilkS, bold, mirror=True)
    for r, lbl in TPS:
        x, y, _, _ = PLACE[r]
        _text(board, lbl, x, y - 1.6, 0.8, pcbnew.B_SilkS, True, mirror=True)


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
    for i, name in enumerate(sorted(nets), 1):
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
                f.SetText(c['fields'][k])
                f.SetVisible(False)
                f.SetLayer(pcbnew.F_Fab)
                fp.AddField(f)
        for pad in fp.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(netinfo[n])
        # silkscreen reference: small, on fab for parts hidden under the XIAO
        r = fp.Reference()
        r.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        r.SetTextThickness(mm(0.12))
        r.SetLayer(pcbnew.B_Fab if side == 'B' else pcbnew.F_Fab)

    # outline, 1 mm corner radius
    rr = 1.0
    segs = [((rr, 0), (W - rr, 0)), ((W, rr), (W, H - rr)), ((W - rr, H), (rr, H)), ((0, H - rr), (0, rr))]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a)); s.SetEnd(pt(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05))
        board.Add(s)
    import math
    k = rr * (1 - math.cos(math.pi / 4))
    for st, md, en in (((0, rr), (k, k), (rr, 0)), ((W - rr, 0), (W - k, k), (W, rr)),
                       ((W, H - rr), (W - k, H - k), (W - rr, H)), ((rr, H), (k, H - k), (0, H - rr))):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(pt(*st), pt(*md), pt(*en))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05))
        board.Add(s)

    silkscreen(board)

    # DRV8833 exposed pad: 2x3 GND vias (0.3/0.6 mm, JLC-friendly) to the bottom pour
    u1 = board.FindFootprintByReference('U1')
    ep = [p for p in u1.Pads() if p.GetNumber() == '17'][0]
    c = ep.GetPosition()
    for dx in (-0.6, 0.6):
        for dy in (-1.6, 0.0, 1.6):
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(c.x + mm(dy if u1.GetOrientationDegrees() % 180 else dx), c.y + mm(dx if u1.GetOrientationDegrees() % 180 else dy)))
            v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(netinfo['/GND'])
            board.Add(v)
    # BQ24072 thermal pad: 2x2 GND vias (0.3/0.6 mm) to the bottom pour (~0.65 W worst case)
    u3 = board.FindFootprintByReference('U3')
    c = [p for p in u3.Pads() if p.GetNumber() == '17'][0].GetPosition()
    for dx in (-0.4, 0.4):
        for dy in (-0.4, 0.4):
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(c.x + mm(dx), c.y + mm(dy)))
            v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(netinfo['/GND'])
            board.Add(v)
    pcbnew.SaveBoard(PCB, board)
    return board, netinfo


_PRE = [  # (net, width, [points]) on F.Cu: boost power loop (v0.1 coordinates, shifted by BX, BY), fixed before autorouting
    ('/BST_SW', 0.3, [(4.45, 11.2), (6.09, 11.2)]),
    ('/VSYS', 0.3, [(7.51, 10.7), (8.3, 10.7), (8.85, 10.15), (9.75, 10.15)]),
    ('/VM', 0.3, [(6.09, 11.7), (6.09, 12.3), (7.0, 13.21), (7.0, 13.65)]),
    ('/GND', 0.3, [(6.09, 10.7), (6.09, 9.9)]),
    ('/GND', 0.3, [(7.0, 15.55), (7.9, 15.55)]),
    ('/GND', 0.3, [(9.75, 8.25), (9.75, 7.45)]),
]
PREROUTE = [(n, w, [(x + BX, y + BY) for x, y in p]) for n, w, p in _PRE]
PREVIAS = [(n, (x + BX, y + BY)) for n, (x, y) in [('/GND', (6.09, 9.9)), ('/GND', (7.9, 15.55)), ('/GND', (9.75, 7.45))]]


def edge_keepout(board, w=0.45):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowCopperPour(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((-0.5, -0.5), (W + 0.5, -0.5), (W + 0.5, H + 0.5), (-0.5, H + 0.5)):
        ol.Append(mm(OX + x), mm(OY + y))
    hole = ol.NewHole()
    for x, y in ((w, w), (W - w, w), (W - w, H - w), (w, H - w)):
        ol.Append(mm(OX + x), mm(OY + y), 0, hole)
    z.SetZoneName('edge keepout')
    board.Add(z)


def preroute(board):
    for net, w, pts in PREROUTE:
        n = board.FindNet(net)
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(n); t.SetLocked(True)
            board.Add(t)
    for net, p in PREVIAS:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(*p)); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3))
        v.SetNet(board.FindNet(net)); v.SetLocked(True)
        board.Add(v)


def add_gnd_zones(board, layers=(pcbnew.F_Cu, pcbnew.B_Cu), fill=True):
    gnd = board.FindNet('/GND')
    for layer in layers:
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((0, 0), (W, 0), (W, H), (0, H)):
            ol.Append(mm(OX + x), mm(OY + y))
        board.Add(z)
    if fill:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def route(board):
    work = tempfile.mkdtemp()
    dsn, ses = os.path.join(work, NAME + '.dsn'), os.path.join(work, NAME + '.ses')
    assert pcbnew.ExportSpecctraDSN(board, dsn), 'DSN export failed'
    r = subprocess.run(['java', '-jar', FREEROUTING, '-de', dsn, '-do', ses, '-host', 'KiCad,9.0', '--gui.enabled=false',
                        '--router.max_passes=400', '--router.job_timeout=00:08:00', '--router.optimizer.max_passes=10'], capture_output=True, text=True, timeout=1800)
    print(r.stdout[-1500:], r.stderr[-1500:])
    assert os.path.exists(ses), 'no SES from Freerouting'
    assert pcbnew.ImportSpecctraSES(board, ses), 'SES import failed'


def sync_models(board):
    # refresh 3D models from the libraries (XIAO model footprint, overrides) without touching placement/routing
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        lib = fp.GetFPID()
        src = load_fp('%s:%s' % (lib.GetLibNickname(), lib.GetLibItemName()))
        fp.Models().clear()
        for m in src.Models():
            fp.Models().append(m)
        if ref in MODEL_OVERRIDE and len(fp.Models()):
            fp.Models()[0].m_Filename = MODEL_OVERRIDE[ref]


def reroute():
    # second Freerouting pass on the routed board: it keeps existing wiring and finishes what is left
    board = pcbnew.LoadBoard(PCB)
    for z in list(board.Zones()):
        if not z.GetIsRuleArea():
            board.Remove(z)
    route(board)
    add_gnd_zones(board, (pcbnew.F_Cu, pcbnew.B_Cu), fill=False)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('saved (reroute)', PCB)


if __name__ == '__main__' and '--models' in sys.argv:
    b = pcbnew.LoadBoard(PCB)
    sync_models(b)
    pcbnew.SaveBoard(PCB, b)
    sys.exit(0)

if __name__ == '__main__' and '--import-ses' in sys.argv:
    # finish from a Freerouting session run by hand (java -jar freerouting ... -de X.dsn -do X.ses): python3 build_pcb.py --import-ses X.ses
    b = pcbnew.LoadBoard(PCB)
    assert pcbnew.ImportSpecctraSES(b, sys.argv[sys.argv.index('--import-ses') + 1]), 'SES import failed'
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('saved (SES imported)', PCB)
    sys.exit(0)

if __name__ == '__main__' and '--reroute' in sys.argv:
    reroute()
    sys.exit(0)

if __name__ == '__main__':
    build()
    board = pcbnew.LoadBoard(PCB)      # reload so the project's net classes / rules apply
    # v0.2: no pour during routing. With the bottom GND pour in the DSN, Freerouting treats B.Cu as a plane layer and
    # won't route signals on it (v0.1: 2 unrouted; v0.2 placement: 9). Both layers are routed, then GND is poured on both.
    preroute(board)
    edge_keepout(board)
    if '--no-route' not in sys.argv:
        route(board)
    add_gnd_zones(board, (pcbnew.F_Cu, pcbnew.B_Cu), fill=False)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('saved', PCB)
