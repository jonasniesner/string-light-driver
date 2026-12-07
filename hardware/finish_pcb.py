#!/usr/bin/env python3
"""Finish the routed string-light-driver.kicad_pcb (after build_pcb.py): drop tracks/vias the router left dangling,
apply the explicit hand routes for what the router left open, add GND stitching vias around the board edge and the
boost (into the L2 plane), refill the pours. Idempotent.
    python3 finish_pcb.py"""
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_pcb import PCB, OX, OY, W, H, RF_KEEPOUT, VM_ZONE, BOOST_IN_ZONE, _pip, mm, pt  # noqa: E402

# explicit hand routes for what Freerouting's sessions left open (pcbnew waypoints): (net, layer, width, [points]);
# FIX_VIAS: (net, (x, y)); RIP: router segments / vias to delete first, by end points (x, y)
RIP = [
    ('/NTC_EN', (7.94, 23.1), (7.94, 23.7)), ('/NTC_EN', (7.94, 23.7), (7.02, 24.62)),
    ('/NTC_EN', (7.02, 24.62), (6.51, 24.62)), ('/NTC_EN', (6.51, 24.62), (6.15, 24.26)),
    ('/NTC_EN', (10.65, 25.81), (7.94, 23.1)), ('/NTC_EN', (7.94, 23.1), None),
]
FIXES = [
    # BIN1 (D6): via just inside the XIAO edge above its pad (BIN2 wraps the pad on F.Cu), B.Cu lane y 19.4 to the DRV
    ('/BIN1', 'F', 0.2, [(17.85, 20.6), (17.6, 19.6)]),
    ('/BIN1', 'B', 0.2, [(17.6, 19.6), (17.8, 19.4), (37.8, 19.4), (38.48, 18.72)]),
    # NTC_EN drops to F.Cu lower down, so BOOST_EN (D2) can leave its pad straight down
    ('/NTC_EN', 'B', 0.2, [(6.15, 24.26), (6.15, 25.3)]),
    ('/NTC_EN', 'F', 0.2, [(6.15, 25.3), (10.14, 25.3), (10.65, 25.81)]),
    ('/BOOST_EN', 'F', 0.2, [(7.94, 21.5), (7.94, 23.3), (8.93, 24.29), (12.116, 24.289)]),
]
FIX_VIAS = [('/NTC_EN', (6.15, 25.3)), ('/BIN1', (17.6, 19.6))]
# router vias to move (hole-to-hole), bridged on both outer layers: (net, from, to)
VIA_MOVES = [('/VSEL', (28.959, 12.599), (29.15, 12.85))]
CLR = 0.2          # via copper to other-net copper (rule 0.15 + margin)


def drc(path):
    d = tempfile.mkdtemp()
    out = os.path.join(d, 'drc.rpt')
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--severity-all', '-o', out, path], capture_output=True)
    return open(out).read()


def remove_dangling(board, rpt, tracks):
    """Delete the tracks/vias a DRC report (run before loading the board) flags as dangling."""
    hits = re.findall(r'\[(?:track|via)_dangling\].*?\n.*?\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): (Track|Via)[^\n]*?(?:length ([\d.]+) mm)?\n', rpt)
    kill = []
    for x, y, kind, length in hits:
        p = pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y)))
        for t in tracks:
            if t in kill:
                continue
            if kind == 'Via' and t.GetClass() == 'PCB_VIA' and t.GetPosition() == p:
                kill.append(t); break
            if kind == 'Track' and t.GetClass() != 'PCB_VIA' and t.HitTest(p, 1000) and length and \
                    abs(pcbnew.ToMM(t.GetLength()) - float(length)) < 0.002:
                kill.append(t); break
    for t in kill:
        board.Remove(t)
    n = len(kill)
    print('removed', n, 'dangling items')
    return kill


PITCH, START = 1.6, 1.0


def on_grid(v):
    x, y = pcbnew.ToMM(v.GetPosition().x) - OX - START, pcbnew.ToMM(v.GetPosition().y) - OY - START
    return (v.GetNetname() == '/GND' and not v.IsLocked() and abs(x / PITCH - round(x / PITCH)) < 1e-3
            and abs(y / PITCH - round(y / PITCH)) < 1e-3)


def stitch(board, tracks, banned=(), pitch=PITCH):
    gnd = board.FindNet('/GND')
    obst = []   # (shape, net) on copper layers
    for fp in board.GetFootprints():
        for p in fp.Pads():
            obst.append(p)
    kx0, ky0 = RF_KEEPOUT[0]; kx1, ky1 = RF_KEEPOUT[2]
    added = 0
    y = START
    while y < H - 1.0:
        x = START
        while x < W - 1.0:
            edge = min(x, y, W - x, H - y) < 2.2
            boost = 22.5 <= x <= 36.5 and 1.0 <= y <= 16.0 and not any(_pip(x, y, z) for z in (VM_ZONE, BOOST_IN_ZONE))
            ok = (edge or boost) and not (kx0 - 0.5 <= x <= kx1 + 0.5 and ky0 - 0.5 <= y <= ky1 + 0.5) and \
                (round(x, 2), round(y, 2)) not in banned
            c = pt(x, y)
            r = mm(0.3 + CLR)
            if ok:
                for fp in board.GetFootprints():   # never under the XIAO module or inside a part
                    if fp.GetReference().startswith(('TP', 'H')):
                        continue
                    fp.BuildCourtyardCaches()
                    if fp.GetCourtyard(pcbnew.F_CrtYd).Contains(c) or fp.GetCourtyard(pcbnew.B_CrtYd).Contains(c):
                        ok = False; break
            if ok:
                for fp in board.GetFootprints():
                    if fp.GetReference().startswith('H') and (fp.GetPosition() - c).EuclideanNorm() < mm(1.1 + 0.3 + 0.65):
                        ok = False; break
            if ok:
                for p in obst:
                    if p.GetEffectiveShape(pcbnew.F_Cu).Collide(c, r) or p.GetEffectiveShape(pcbnew.B_Cu).Collide(c, r):
                        ok = False; break
            if ok:
                for t in tracks:
                    if t.GetClass() == 'PCB_VIA' and (t.GetPosition() - c).EuclideanNorm() < mm(0.9):
                        ok = False; break
                    if t.GetEffectiveShape().Collide(c, r + mm(0.0)):
                        ok = False; break
            if ok:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(c); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetDrill(mm(0.3))
                v.SetNet(gnd)
                board.Add(v); tracks.append(v); added += 1
            x += pitch
        y += pitch
    print('stitching vias:', added)


def near(a, b, tol=0.02):
    return abs(pcbnew.ToMM(a.x) - OX - b[0]) < tol and abs(pcbnew.ToMM(a.y) - OY - b[1]) < tol


def main():
    rpt0 = drc(PCB)
    board = pcbnew.LoadBoard(PCB)
    tracks = [t for t in board.GetTracks()]     # collect once: board.Tracks() is unusable after a Remove()
    old = [t for t in tracks if t.GetClass() == 'PCB_VIA' and on_grid(t)]     # previous stitching (idempotent)
    rip = []
    for net, a, b in RIP:
        for t in tracks:
            if t.GetNetname() != net or t in rip:
                continue
            if b is None and t.GetClass() == 'PCB_VIA' and near(t.GetPosition(), a):
                rip.append(t)
            elif b is not None and t.GetClass() == 'PCB_TRACK' and ((near(t.GetStart(), a) and near(t.GetEnd(), b)) or
                                                                     (near(t.GetStart(), b) and near(t.GetEnd(), a))):
                rip.append(t)
    for t in old + rip:
        board.Remove(t)
    print('ripped', len(rip), 'router items;', len(old), 'old stitching vias')
    tracks = [t for t in tracks if t not in old and t not in rip]
    for net, a, b in VIA_MOVES:
        for t in tracks:
            if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net and near(t.GetPosition(), a, 0.002):
                t.SetPosition(pt(*b))
                for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                    s = pcbnew.PCB_TRACK(board); s.SetStart(pt(*a)); s.SetEnd(pt(*b)); s.SetWidth(mm(0.2))
                    s.SetLayer(layer); s.SetNet(t.GetNet()); board.Add(s); tracks.append(s)
    have = {(t.GetNetname(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y) for t in tracks}
    for net, layer, w, pts in FIXES:
        for a, b in zip(pts, pts[1:]):
            if (net, pt(*a).x, pt(*a).y, pt(*b).x, pt(*b).y) in have:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu if layer == 'F' else pcbnew.B_Cu)
            t.SetNet(board.FindNet(net)); board.Add(t); tracks.append(t)
    vias = {(t.GetNetname(), t.GetPosition().x, t.GetPosition().y) for t in tracks if t.GetClass() == 'PCB_VIA'}
    for net, p in FIX_VIAS:
        if (net, pt(*p).x, pt(*p).y) not in vias:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pt(*p)); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetDrill(mm(0.3))
            v.SetNet(board.FindNet(net)); board.Add(v); tracks.append(v)
    if '--no-stitch' not in sys.argv:
        stitch(board, tracks)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    # second step, fresh process state: drop what DRC now flags as dangling (router stubs)
    rpt = drc(PCB)
    if '[track_dangling]' in rpt or '[via_dangling]' in rpt:
        board = pcbnew.LoadBoard(PCB)
        tracks = [t for t in board.GetTracks()]
        remove_dangling(board, rpt, tracks)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(PCB, board)
    print('saved', PCB)


if __name__ == '__main__':
    main()
