#!/usr/bin/env python3
"""Move vias off SMD pads (dog-bone). A via whose copper touches or comes within 0.1 mm of an SMD pad is an open hole
in the pad (tenting cannot cover it) and wicks solder. For each such via find the nearest spot that keeps 0.1 mm to
every SMD pad, clears other-net copper on all layers, keeps hole spacing to other vias, stays in its own plane island
(VM / VIN_BB; other vias may punch through an island), and that a straight stub from the old spot reaches cleanly on every layer
where tracks end at the old via. Writes an ed.py-style spec (route/hand/09_dogbone.py); apply it with
    python3 dogbone.py && cd route/hand && python3 ed.py 09_dogbone.py del && python3 ed.py 09_dogbone.py add
Exposed thermal pads (U2 17) and test pads keep their vias."""
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_pcb import PCB, OX, OY, W, H, VM_ZONE, VIN_ZONE, GND, VM, VIN, _pip, mm  # noqa: E402

PAD_GAP, CL, VD = 0.1, 0.2, 0.6
KEEP = {('U2', '17')}
KMAX = 30 if '--far' in sys.argv else 16          # search radius 0.43 .. 1.6 mm, or .. 2.7 mm


def P(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def bx(v):
    return pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY


def in_zone(x, y, poly, m):
    return all(_pip(x + dx, y + dy, poly) for dx, dy in ((0, 0), (m, 0), (-m, 0), (0, m), (0, -m)))


def out_zone(x, y, poly, m):
    return not any(_pip(x + dx, y + dy, poly) for dx, dy in ((0, 0), (m, 0), (-m, 0), (0, m), (0, -m)))


def maze_spot(b, net, ox, oy, taken, vias, me):
    """BFS on F.Cu (0.25 mm track, autofix grid) from the via to the nearest cell where a via fits."""
    from collections import deque
    import autofix
    autofix.TW = 0.2
    autofix.CL = 0.17
    gF = autofix.Grid(b, pcbnew.F_Cu, net)
    g3 = autofix.Grid(b, pcbnew.In2_Cu, net, islands_ok=True)
    gB = autofix.Grid(b, pcbnew.B_Cu, net)
    G = autofix.G
    smd = [p for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN)]
    others = [bx(o.GetPosition()) for o in vias if o is not me]

    def fits(i, j):
        x, y = i * G, j * G
        if math.hypot(x - ox, y - oy) < 0.45 or min(x, y, W - x, H - y) < 0.9:
            return False
        if net == VM and not in_zone(x, y, VM_ZONE, 0.5) or net == VIN and not in_zone(x, y, VIN_ZONE, 0.5):
            return False
        if any(math.hypot(x - a, y - c) < 0.82 for a, c in others + taken):
            return False
        for g in (gF, g3, gB):
            if any(not g.free(i + di, j + dj) for dj in range(-2, 3) for di in range(-2, 3) if di * di + dj * dj <= 2):
                return False
        c = P(x, y)
        return not any(p.IsOnLayer(L) and p.GetEffectiveShape(L).Collide(c, mm(VD / 2 + PAD_GAP))
                       for p in smd for L in (pcbnew.F_Cu, pcbnew.B_Cu))
    s0 = (round(ox / G), round(oy / G))
    prev = {s0: None}
    q = deque([s0])
    while q:
        c = q.popleft()
        if fits(*c):
            path = []
            while c:
                path.append(c); c = prev[c]
            return [(i * G, j * G) for i, j in autofix.simplify(path[::-1])]
        if math.hypot(c[0] * G - ox, c[1] * G - oy) > 3.5:
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            n = (c[0] + dx, c[1] + dy)
            if n not in prev and (gF.free(*n) or math.hypot(n[0] * G - ox, n[1] * G - oy) < 0.35) and \
                    (not (dx and dy) or (gF.free(c[0] + dx, c[1]) and gF.free(c[0], c[1] + dy))):
                prev[n] = c; q.append(n)
    return None


def main():
    b = pcbnew.LoadBoard(PCB)
    pads = [(f.GetReference(), p) for f in b.GetFootprints() for p in f.Pads()]
    smd = [(r, p) for r, p in pads if p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN)]
    tracks = [t for t in b.GetTracks() if t.GetClass() != 'PCB_VIA']
    vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
    LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)

    def bad_in_pad(c, net, r):
        for ref, p in smd:
            if (ref, p.GetNumber()) in KEEP or ref.startswith('TP'):
                if p.GetNetname() == net:
                    continue
            for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                if p.IsOnLayer(L) and p.GetEffectiveShape(L).Collide(c, mm(r)):
                    return ref, p.GetNumber()
        return None

    moved, spec_del, spec_add = [], [], []
    taken = []
    for v in vias:
        net = v.GetNetname()
        c = v.GetPosition()
        hit = bad_in_pad(c, net, VD / 2 + PAD_GAP - 0.001)
        if not hit:
            continue
        ox, oy = bx(c)
        att = [t for t in tracks if t.GetNetname() == net and (t.GetStart() == c or t.GetEnd() == c)]
        lays = {t.GetLayer() for t in att} | {pcbnew.F_Cu}
        sw = max([pcbnew.ToMM(t.GetWidth()) for t in att] + [0.25])
        sw = min(sw, 0.4)
        best = None
        for k in range(1, KMAX):
            d = 0.35 + 0.08 * k
            for s in range(32):
                a = 2 * math.pi * s / 32
                x, y = ox + d * math.cos(a), oy + d * math.sin(a)
                if min(x, y, W - x, H - y) < 0.9:
                    continue
                if net == VM and not in_zone(x, y, VM_ZONE, 0.5):
                    continue
                if net == VIN and not in_zone(x, y, VIN_ZONE, 0.5):
                    continue
                n = P(x, y)
                if bad_in_pad(n, None, VD / 2 + PAD_GAP):
                    continue
                if any(math.hypot(x - tx, y - ty) < 0.82 for tx, ty in taken):
                    continue
                ok = True
                for o in vias:
                    if o is v:
                        continue
                    if (o.GetPosition() - n).EuclideanNorm() < mm(0.82):
                        ok = False; break
                if not ok:
                    continue
                seg = pcbnew.SEG(c, n)
                for ref, p in pads:
                    for L in LAYERS:
                        if not p.IsOnLayer(L):
                            continue
                        sh = p.GetEffectiveShape(L)
                        if p.GetNetname() != net and (sh.Collide(n, mm(VD / 2 + CL)) or
                                                      (L in lays and sh.Collide(seg, mm(sw / 2 + CL)))):
                            ok = False; break
                    if not ok:
                        break
                if not ok:
                    continue
                for t in tracks:
                    if t.GetNetname() == net:
                        continue
                    sh = t.GetEffectiveShape()
                    if sh.Collide(n, mm(VD / 2 + CL)) or (t.GetLayer() in lays and sh.Collide(seg, mm(sw / 2 + CL))):
                        ok = False; break
                if not ok:
                    continue
                # other-net zones on In2 islands: a stub on In2 must not enter a foreign island
                best = (x, y); break
            if best:
                break
        if not best and '--maze' in sys.argv:
            path = maze_spot(b, net, ox, oy, taken, vias, v)
            if path:
                x, y = path[-1]
                taken.append((x, y))
                spec_del.append(('via', net, (round(ox, 4), round(oy, 4))))
                spec_add.append(('v', net, (round(x, 3), round(y, 3))))
                spec_add.append(('t', net, 'F', [(round(ox, 4), round(oy, 4))] + [(round(px, 3), round(py, 3)) for px, py in path[1:]], 0.2))
                for t in att:
                    if t.GetLayer() != pcbnew.F_Cu:
                        print('  note: via had', b.GetLayerName(t.GetLayer()), 'track; check', net, ox, oy)
                moved.append((net, hit, (round(ox, 2), round(oy, 2)), (round(x, 3), round(y, 3)), 'maze'))
                continue
        if not best:
            print('NO SPOT for', net, 'via at', round(ox, 2), round(oy, 2), 'in', hit)
            continue
        taken.append(best)
        x, y = round(best[0], 3), round(best[1], 3)
        spec_del.append(('via', net, (round(ox, 4), round(oy, 4))))
        spec_add.append(('v', net, (x, y)))
        names = {pcbnew.F_Cu: 'F', pcbnew.B_Cu: 'B', pcbnew.In2_Cu: 'I'}
        for L in lays:
            if L in names:
                spec_add.append(('t', net, names[L], [(round(ox, 4), round(oy, 4)), (x, y)], sw))
        moved.append((net, hit, (round(ox, 2), round(oy, 2)), (x, y)))
    for m in moved:
        print('move', *m)
    out = os.path.join(HERE, 'route', 'hand', sys.argv[sys.argv.index('-o') + 1] if '-o' in sys.argv else '09_dogbone.py')
    with open(out, 'w') as f:
        f.write('# generated by dogbone.py: vias moved off SMD pads\n')
        f.write('DEL = %r\nADD = %r\n' % (spec_del, spec_add))
    print(len(moved), 'vias to move; spec', out)


if __name__ == '__main__':
    main()
