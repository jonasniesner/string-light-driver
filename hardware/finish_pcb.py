#!/usr/bin/env python3
"""Finish the routed string-light-driver.kicad_pcb (after build_pcb.py): drop tracks/vias the router left dangling,
add GND stitching vias wherever they fit on both layers, refill the pours. Idempotent.
    python3 finish_pcb.py"""
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_pcb import PCB, OX, OY, W, H, RF_KEEPOUT, mm, pt  # noqa: E402

# explicit segments re-added after the SES import (the router trimmed these pre-routes): (net, width, a, b)
FIXES = [('/VCP', 0.2, (55.17, 10.7975), (54.2, 10.77))]
CLR = 0.2          # via copper to other-net copper (rule 0.15 + margin)


def drc(path):
    d = tempfile.mkdtemp()
    out = os.path.join(d, 'drc.rpt')
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--severity-all', '-o', out, path], capture_output=True)
    return open(out).read()


def remove_dangling(board, rpt, tracks):
    """Delete the tracks/vias a DRC report (run before loading the board) flags as dangling."""
    hits = re.findall(r'\[(?:track|via)_dangling\].*?\n.*?\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): (Track|Via)', rpt)
    kill = []
    for x, y, kind in hits:
        p = pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y)))
        for t in tracks:
            if t in kill or t.GetNetname() in {f[0] for f in FIXES}:
                continue
            if kind == 'Via' and t.GetClass() == 'PCB_VIA' and t.GetPosition() == p:
                kill.append(t); break
            if kind == 'Track' and t.GetClass() != 'PCB_VIA' and t.HitTest(p, 1000):
                kill.append(t); break
    for t in kill:
        board.Remove(t)
    n = len(kill)
    print('removed', n, 'dangling items')
    return kill


PITCH, START = 2.0, 1.2


def on_grid(v):
    x, y = pcbnew.ToMM(v.GetPosition().x) - OX - START, pcbnew.ToMM(v.GetPosition().y) - OY - START
    return (v.GetNetname() == '/GND' and not v.IsLocked() and abs(x / PITCH - round(x / PITCH)) < 1e-3
            and abs(y / PITCH - round(y / PITCH)) < 1e-3)


def stitch(board, tracks, pitch=PITCH):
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
            ok = not (kx0 - 0.5 <= x <= kx1 + 0.5 and y <= ky1 + 0.5)
            c = pt(x, y)
            r = mm(0.3 + CLR)
            if ok:
                for fp in board.GetFootprints():   # never under the XIAO module or inside a part
                    if fp.GetReference().startswith(('TP', 'H')):
                        continue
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
                    if t.GetEffectiveShape().Collide(c, r + mm(0.0)):
                        ok = False; break
            if ok:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(c); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3))
                v.SetNet(gnd)
                board.Add(v); tracks.append(v); added += 1
            x += pitch
        y += pitch
    print('stitching vias:', added)


def main():
    rpt = drc(PCB)                      # before LoadBoard: a later LoadBoard in this process breaks the SWIG objects
    board = pcbnew.LoadBoard(PCB)
    tracks = [t for t in board.GetTracks()]     # collect once: board.Tracks() is unusable after a Remove()
    old = [t for t in tracks if t.GetClass() == 'PCB_VIA' and on_grid(t)]     # previous stitching (idempotent)
    for t in old:
        board.Remove(t)
    tracks = [t for t in tracks if t not in old]
    have = {(t.GetNetname(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y) for t in tracks}
    for net, w, a, b in FIXES:
        if (net, pt(*a).x, pt(*a).y, pt(*b).x, pt(*b).y) not in have:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(w)); t.SetLayer(pcbnew.F_Cu)
            t.SetNet(board.FindNet(net)); board.Add(t)
    kill = remove_dangling(board, rpt, tracks)
    tracks = [t for t in tracks if t not in kill]
    if '--no-stitch' not in sys.argv:
        stitch(board, tracks)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('saved', PCB)


if __name__ == '__main__':
    main()
