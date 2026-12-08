#!/usr/bin/env python3
"""Finish the routed string-light-driver-fresh.kicad_pcb (after build_pcb.py): apply explicit hand fixes for what the
router left open, drop tracks / vias the router left dangling, add GND stitching vias (edge band + around the buck-boost
and the H-bridge) into the L2 plane, refill the pours. Idempotent.
    python3 finish_pcb.py [--no-stitch]"""
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_pcb import PCB, OX, OY, W, H, VM_ZONE, VIN_ZONE, SW_ZONES, GND, VIN, VM, _pip, mm, pt  # noqa: E402

# explicit hand routes for what Freerouting left open: (net, layer, width, [points]); FIX_VIAS: (net, (x, y));
# RIP: router segments / vias to delete first: (net, a, b) by end points, b None = a via at a
RIP = []
FIXES = []
FIX_VIAS = []
CLR = 0.2          # via copper to other-net copper (rule 0.15 + margin)
PITCH, START = 1.6, 1.0
# stitching areas besides the 2.2 mm edge band: buck-boost / H-bridge surroundings (x0, y0, x1, y1)
STITCH_AREAS = [(33.0, 0.8, 53.0, 24.0)]


def drc(path):
    d = tempfile.mkdtemp()
    out = os.path.join(d, 'drc.rpt')
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--severity-all', '-o', out, path], capture_output=True)
    return open(out).read()


def remove_dangling(board, rpt, tracks):
    hits = re.findall(r'\[(?:track|via)_dangling\].*?\n.*?\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): (Track|Via)[^\n]*?(?:length ([\d.]+) mm)?\n', rpt)
    kill = []
    for x, y, kind, length in hits:
        p = pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y)))
        for t in tracks:
            if t in kill or (t.IsLocked() and '--dangling-locked' not in sys.argv):
                continue
            if kind == 'Via' and t.GetClass() == 'PCB_VIA' and t.GetPosition() == p:
                kill.append(t); break
            if kind == 'Track' and t.GetClass() != 'PCB_VIA' and t.HitTest(p, 1000) and length and \
                    abs(pcbnew.ToMM(t.GetLength()) - float(length)) < 0.002:
                kill.append(t); break
    for t in kill:
        board.Remove(t)
    print('removed', len(kill), 'dangling items')
    return kill


def on_grid(v):
    x, y = pcbnew.ToMM(v.GetPosition().x) - OX - START, pcbnew.ToMM(v.GetPosition().y) - OY - START
    return (v.GetNetname() == GND and not v.IsLocked() and abs(x / PITCH - round(x / PITCH)) < 1e-3
            and abs(y / PITCH - round(y / PITCH)) < 1e-3)


def stitch(board, tracks):
    gnd = board.FindNet(GND)
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    fps = list(board.GetFootprints())
    for fp in fps:
        fp.BuildCourtyardCaches()
    added = 0
    y = START
    while y < H - 1.0:
        x = START
        while x < W - 1.0:
            edge = min(x, y, W - x, H - y) < 2.2
            area = any(a <= x <= c and b <= y <= d for a, b, c, d in STITCH_AREAS)
            ok = (edge or area) and not any(_pip(x + dx, y + dy, z) for z in (VM_ZONE, VIN_ZONE)
                                            for dx, dy in ((0, 0), (0.8, 0), (-0.8, 0), (0, 0.8), (0, -0.8)))
            c = pt(x, y)
            r = mm(0.3 + CLR)
            if ok:
                for fp in fps:   # never under the XIAO or inside a part's courtyard
                    if fp.GetReference().startswith(('TP', 'H')):
                        continue
                    if fp.GetCourtyard(pcbnew.F_CrtYd).Contains(c) or fp.GetCourtyard(pcbnew.B_CrtYd).Contains(c):
                        ok = False; break
            if ok:
                for fp in fps:
                    if fp.GetReference().startswith('H') and (fp.GetPosition() - c).EuclideanNorm() < mm(1.1 + 0.3 + 0.65):
                        ok = False; break
            if ok:
                for p in pads:
                    if any(p.IsOnLayer(l) and p.GetEffectiveShape(l).Collide(c, r) for l in
                           (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)):
                        ok = False; break
            if ok:
                for t in tracks:
                    if t.GetClass() == 'PCB_VIA' and (t.GetPosition() - c).EuclideanNorm() < mm(0.9):
                        ok = False; break
                    if t.GetClass() != 'PCB_VIA' and t.GetEffectiveShape().Collide(c, r):
                        ok = False; break
            if ok:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(c); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetDrill(mm(0.3))
                v.SetNet(gnd)
                board.Add(v); tracks.append(v); added += 1
            x += PITCH
        y += PITCH
    print('stitching vias:', added)


def near(a, b, tol=0.02):
    return abs(pcbnew.ToMM(a.x) - OX - b[0]) < tol and abs(pcbnew.ToMM(a.y) - OY - b[1]) < tol


# pads that get a solid (not thermal-relief) connection to their pour: power-stage caps, sense path, H-bridge pad
SOLID = [('U2', '17'), ('C4a', '2'), ('C4b', '2'), ('C18', '2'), ('C6', '2'), ('C7', '2'), ('C8', '2'), ('C19', '2'),
         ('R16', '2'), ('R20', '2'), ('DS1', '1'), ('DS2', '1'), ('Q1', '2'), ('C2', '2'), ('U4', '2')]   # C15.2 back to thermal relief (tombstoning, Opus DFM review)


def tweaks(board):
    for ref, num in SOLID:
        for p in board.FindFootprintByReference(ref).Pads():
            if p.GetNumber() == num:
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for z in board.Zones():                 # keep the In2 islands in step with build_pcb.VIN_ZONE / VM_ZONE
        if z.GetNetname() in (VIN, VM) and z.GetLayer() == pcbnew.In2_Cu:
            o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
            for p in (VIN_ZONE if z.GetNetname() == VIN else VM_ZONE):
                o.Append(pt(*p))
        for net, poly in SW_ZONES:          # and U1's switch-node zones with build_pcb.SW_ZONES
            if z.GetNetname() == net and z.GetLayer() == pcbnew.F_Cu:
                o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
                for p in poly:
                    o.Append(pt(*p))


def silk_only():
    board = pcbnew.LoadBoard(PCB)
    l1 = board.FindFootprintByReference('L1')
    for it in list(l1.GraphicalItems()):   # L1's lower silk edge runs over U1's pins
        if it.GetLayer() == pcbnew.F_SilkS and min(pcbnew.ToMM(it.GetStart().y), pcbnew.ToMM(it.GetEnd().y)) - OY > 4.6:
            l1.Remove(it)
    pcbnew.SaveBoard(PCB, board)


def main():
    subprocess.run([sys.executable, os.path.abspath(__file__), '--silk-only'], check=True)
    board = pcbnew.LoadBoard(PCB)
    tracks = [t for t in board.GetTracks()]
    old = [t for t in tracks if t.GetClass() == 'PCB_VIA' and on_grid(t)]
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
    have = {(t.GetNetname(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y) for t in tracks}
    layers = {'F': pcbnew.F_Cu, 'B': pcbnew.B_Cu, '3': pcbnew.In2_Cu}
    for net, layer, w, pts in FIXES:
        for a, b in zip(pts, pts[1:]):
            if (net, pt(*a).x, pt(*a).y, pt(*b).x, pt(*b).y) in have:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(w)); t.SetLayer(layers[layer])
            t.SetNet(board.FindNet(net)); board.Add(t); tracks.append(t)
    vias = {(t.GetNetname(), t.GetPosition().x, t.GetPosition().y) for t in tracks if t.GetClass() == 'PCB_VIA'}
    for net, p in FIX_VIAS:
        if (net, pt(*p).x, pt(*p).y) not in vias:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pt(*p)); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetDrill(mm(0.3))
            v.SetNet(board.FindNet(net)); board.Add(v); tracks.append(v)
    tweaks(board)
    if '--no-stitch' not in sys.argv:
        stitch(board, tracks)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    for _ in range(8):
        rpt = drc(PCB)
        if '[track_dangling]' not in rpt and '[via_dangling]' not in rpt:
            break
        subprocess.run([sys.executable, os.path.abspath(__file__), '--dangling-only'] +
                       (['--dangling-locked'] if '--dangling-locked' in sys.argv else []), check=True)
        subprocess.run([sys.executable, os.path.abspath(__file__), '--fill-only'], check=True)
    print('saved', PCB)


def dangling_only():
    rpt = drc(PCB)
    board = pcbnew.LoadBoard(PCB)
    remove_dangling(board, rpt, [t for t in board.GetTracks()])
    zero = [t for t in board.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetLength() < pcbnew.FromMM(0.02)]
    for t in zero:                   # zero-length leftovers of hand edits / the router (Fable review)
        board.Remove(t)
    print('removed', len(zero), 'zero-length segments')
    pcbnew.SaveBoard(PCB, board)     # refill in a fresh process: filling after Remove() here segfaults (KiCad 10)


def fill_only():
    board = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)


if __name__ == '__main__':
    if '--dangling-only' in sys.argv:
        dangling_only()
    elif '--silk-only' in sys.argv:
        silk_only()
    elif '--fill-only' in sys.argv:
        fill_only()
    else:
        main()
