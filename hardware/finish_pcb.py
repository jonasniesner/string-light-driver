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

# explicit hand routes for what the router left open: (net, layer, width, [points]); FIX_VIAS: (net, (x, y))
FIXES = [
    ('/AOUT2', 'B', 0.3, [(50.35, 11.93), (48.8, 13.4), (48.8, 20.4), (44.3, 20.4), (44.3, 20.15)]),
    ('/AOUT2', 'F', 0.3, [(44.3, 20.15), (45.46, 20.15)]),
    ('/GND', 'F', 0.3, [(32.41, 11.85), (33.26, 11.85)]),
    ('/VM', 'F', 0.3, [(32.41, 12.9), (32.41, 13.65)]),
]
FIX_VIAS = [('/AOUT2', (44.3, 20.15)), ('/GND', (9.8, 13.6)), ('/GND', (10.2, 14.8))]   # GND vias: the pour island under the XIAO (pads 35/41/46)
# placement edits after the routing run (R11/R12 swapped so R11's VM pad meets the VM lane) and the router segments
# that the swap made wrong: footprint -> (x, y, rot); segments by end points
MOVES = {'R11': (31.9, 12.9, 180), 'R12': (31.9, 11.85, 0)}
DELETE = [((32.47, 12.9), (33.26, 12.11)), ((32.41, 12.9), (32.47, 12.9))]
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
            ok = not (kx0 - 0.5 <= x <= kx1 + 0.5 and ky0 - 0.5 <= y <= ky1 + 0.5) and (round(x, 2), round(y, 2)) not in banned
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


def stitch_islands(board, tracks):
    """One GND via in every small pour island (either layer) at a point that is also poured on the other layer, so
    no island hangs on a single pad."""
    gnd = board.FindNet('/GND')
    zones = {z.GetFirstLayer(): z for z in board.Zones() if not z.GetIsRuleArea()}
    polys = {l: z.GetFilledPolysList(l) for l, z in zones.items()}
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    added = 0
    for layer, other in ((pcbnew.F_Cu, pcbnew.B_Cu), (pcbnew.B_Cu, pcbnew.F_Cu)):
        ps = polys[layer]
        for i in range(ps.OutlineCount()):
            isl = ps.Outline(i)
            if isl.Area() / 1e12 > 200:      # the main pour
                continue
            bb = isl.BBox()
            big = [polys[other].Outline(k) for k in range(polys[other].OutlineCount())
                   if polys[other].Outline(k).Area() / 1e12 > 200]
            done = any(t.GetClass() == 'PCB_VIA' and t.GetNetname() == '/GND' and isl.PointInside(t.GetPosition())
                       and any(o.PointInside(t.GetPosition()) for o in big) for t in tracks)   # already stitched
            x = bb.GetLeft()
            while x < bb.GetRight() and not done:
                y = bb.GetTop()
                while y < bb.GetBottom() and not done:
                    c = pcbnew.VECTOR2I(int(x), int(y)); r = mm(0.5)
                    inside_other = any(polys[other].Outline(k).PointInside(c) and polys[other].Outline(k).Area() / 1e12 > 200
                                       for k in range(polys[other].OutlineCount()))
                    bx, by = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
                    kx0, ky0 = RF_KEEPOUT[0]; kx1, ky1 = RF_KEEPOUT[2]
                    in_board = 0.9 <= bx <= W - 0.9 and 0.9 <= by <= H - 0.9 and not (kx0 - 0.5 <= bx <= kx1 + 0.5 and ky0 - 0.5 <= by <= ky1 + 0.5)
                    if in_board and isl.PointInside(c) and inside_other and \
                            not any(p.GetEffectiveShape(pcbnew.F_Cu).Collide(c, r) or p.GetEffectiveShape(pcbnew.B_Cu).Collide(c, r) for p in pads) and \
                            not any(t.GetEffectiveShape().Collide(c, r) for t in tracks):
                        v = pcbnew.PCB_VIA(board)
                        v.SetPosition(c); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3))
                        v.SetNet(gnd); board.Add(v); tracks.append(v); added += 1; done = True
                    y += mm(0.2)
                x += mm(0.2)
    print('island vias:', added)


def main():
    rpt = drc(PCB)                      # before LoadBoard: a later LoadBoard in this process breaks the SWIG objects
    board = pcbnew.LoadBoard(PCB)
    tracks = [t for t in board.GetTracks()]     # collect once: board.Tracks() is unusable after a Remove()
    old = [t for t in tracks if t.GetClass() == 'PCB_VIA' and on_grid(t)]     # previous stitching (idempotent)
    for t in old:
        board.Remove(t)
    tracks = [t for t in tracks if t not in old]
    for ref, (x, y, r) in MOVES.items():
        fp = board.FindFootprintByReference(ref)
        fp.SetPosition(pt(x, y)); fp.SetOrientationDegrees(r)
    near = lambda a, b: abs(a.x - b.x) < 20000 and abs(a.y - b.y) < 20000
    dels = [t for t in tracks if t.GetClass() == 'PCB_TRACK' and any(
        (near(t.GetStart(), pt(*a)) and near(t.GetEnd(), pt(*b))) or (near(t.GetStart(), pt(*b)) and near(t.GetEnd(), pt(*a)))
        for a, b in DELETE)]
    for t in dels:
        board.Remove(t)
    tracks = [t for t in tracks if t not in dels]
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
            v.SetPosition(pt(*p)); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetWidth(pcbnew.B_Cu, mm(0.6)); v.SetDrill(mm(0.3))
            v.SetNet(board.FindNet(net)); board.Add(v); tracks.append(v)
    kill = remove_dangling(board, rpt, tracks)
    tracks = [t for t in tracks if t not in kill]
    if '--no-stitch' not in sys.argv:
        banned = {(round(float(x) - OX, 2), round(float(y) - OY, 2)) for x, y in
                  re.findall(r'\[via_dangling\].*?\n.*?\n\s+@\(([\d.]+) mm, ([\d.]+) mm\): Via \[/GND\]', rpt)}
        banned |= {(47.4, 9.0), (47.4, 10.6)}       # pockets between B.Cu tracks: a via there would float
        stitch(board, tracks, banned)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    if '--no-stitch' not in sys.argv:
        stitch_islands(board, tracks)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('saved', PCB)


if __name__ == '__main__':
    main()
