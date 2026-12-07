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
RIP = []
FIXES = [
    # AIN1: close the 0.6 mm gap between the B.Cu lane end and Freerouting's run into U1
    ('/AIN1', 'B', 0.2, [(35.8, 18.1), (36.225, 17.675)]),
    # D7 pin 5 (VM) to the VM via between its pins (fan-out found no spot of its own)
    ('/VM', 'F', 0.3, [(53.45, 19.4), (54.8, 19.4)]),
]
FIX_VIAS = []
# router vias to move (hole-to-hole), bridged on both outer layers: (net, from, to)
VIA_MOVES = []
# L3 runs Freerouting made for current-carrying nets: widen them (L3 is 0.5 oz): (net, width)
WIDEN_L3 = [('/BAT_P', 0.6), ('/BOUT2', 0.6)]
# split points on L3 runs (kept 0.4 mm from the segment start to here, next to the nFAULT via under the XIAO)
SPLIT_L3 = [('/BAT_P', (15.62, 12.28), (17.46, 14.12))]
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
            boost = 31.5 <= x <= 44.5 and 0.8 <= y <= 14.0 and not any(_pip(x, y, z) for z in (VM_ZONE, BOOST_IN_ZONE))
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
    for net, a, cut in SPLIT_L3:
        for t in list(tracks):
            if t.GetClass() == 'PCB_TRACK' and t.GetLayer() == pcbnew.In2_Cu and t.GetNetname() == net and \
                    (near(t.GetStart(), a) or near(t.GetEnd(), a)) and not (near(t.GetStart(), cut) or near(t.GetEnd(), cut)):
                far = t.GetEnd() if near(t.GetStart(), a) else t.GetStart()
                far = pcbnew.VECTOR2I(far.x, far.y)      # a copy: SWIG hands out the live member
                t.SetStart(pt(*a)); t.SetEnd(pt(*cut))
                u = pcbnew.PCB_TRACK(board); u.SetStart(pt(*cut)); u.SetEnd(far); u.SetWidth(t.GetWidth())
                u.SetLayer(pcbnew.In2_Cu); u.SetNet(t.GetNet()); board.Add(u); tracks.append(u)
                break
    for t in tracks:
        if t.GetClass() == 'PCB_TRACK' and any(t.GetNetname() == n and (near(t.GetStart(), a) or near(t.GetEnd(), a))
                                               for n, a, _ in SPLIT_L3):
            continue
        for net, w in WIDEN_L3:
            if t.GetClass() == 'PCB_TRACK' and t.GetLayer() == pcbnew.In2_Cu and t.GetNetname() == net:
                t.SetWidth(mm(w))
    if '--no-stitch' not in sys.argv:
        stitch(board, tracks)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    # second step, fresh process state: drop what DRC now flags as dangling (router stubs)
    # (repeated: removing one stub can leave the next one of a chain dangling; reloads in a subprocess each time)
    for _ in range(8):
        rpt = drc(PCB)
        if '[track_dangling]' not in rpt and '[via_dangling]' not in rpt:
            break
        subprocess.run([sys.executable, os.path.abspath(__file__), '--dangling-only'], check=True)
    print('saved', PCB)


def dangling_only():
    rpt = drc(PCB)
    board = pcbnew.LoadBoard(PCB)
    remove_dangling(board, rpt, [t for t in board.GetTracks()])
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)


if __name__ == '__main__':
    dangling_only() if '--dangling-only' in sys.argv else main()
