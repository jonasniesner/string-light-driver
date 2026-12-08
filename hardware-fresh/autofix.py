#!/usr/bin/env python3
"""Finish the connections Freerouting left open (from a DRC report): a via next to each end (short F.Cu stub when the
end is on F.Cu), then a grid maze route (A*, 0.1 mm grid, 8 directions) on B.Cu or, failing that, on In2.Cu outside
the VM / VIN_BB islands. Signal nets only, 0.2 mm tracks, 0.2 mm clearance (rule 0.15). Run after build_pcb.py,
before finish_pcb.py.
    python3 autofix.py"""
import heapq
import math
import os
import re
import subprocess
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_pcb import PCB, OX, OY, W, H, VM_ZONE, VIN_ZONE, GND, VM, VIN, _pip, mm  # noqa: E402

G = 0.1            # grid, mm
TW, CL = 0.2, 0.2  # track width, clearance
VD = 0.6           # via diameter
PLANES = {GND, VM, VIN}
# keep-outs for new routes: (layers or None = all, (x0, y0, x1, y1), nets allowed inside or None = pads' own nets)
KEEPOUTS = [(None, (51.7, 3.7, 59.7, 18.8), 'J4'),                          # terminal block body / THT rings
            ({pcbnew.B_Cu}, (45.0, 13.3, 49.0, 17.7), {GND}),               # DRV8833 thermal pad copper on B (+ margin)
            ({pcbnew.B_Cu, pcbnew.In2_Cu}, (37.6, 0.6, 42.4, 8.2), {GND, VM, VIN, 'Net-(U1-L1)', 'Net-(U1-L2)'}),  # U1 / L1
            ({pcbnew.F_Cu}, (34.5, 0.0, 51.5, 5.6), {GND, VM, VIN, 'Net-(U1-L1)', 'Net-(U1-L2)'}),  # power stage, top side
            ({pcbnew.F_Cu}, (43.7, 10.7, 44.8, 12.4), {'TRIM', 'BIN1'}),     # R10 TRIM pad exit
            ({pcbnew.B_Cu, pcbnew.In2_Cu}, (30.0, 12.2, 31.95, 15.3), {GND})]   # Q1 source: room for GND vias
# unused XIAO underside pads (no net, but pasted like Seeed's footprint): F copper keeps >= 0.35 mm off them
KEEPOUTS += [({pcbnew.F_Cu}, (x0 - 0.15, y0 - 0.15, x1 + 0.15, y1 + 0.15), set()) for x0, y0, x1, y1 in
             [(6.01, 10.08, 7.71, 11.78), (6.01, 7.56, 7.71, 9.25), (8.55, 10.08, 10.25, 11.78), (8.55, 7.56, 10.25, 9.25),
              (18.58, 13.48, 20.88, 14.48), (18.58, 14.98, 20.88, 15.98)]]   # pads 36-39, 44, 45
# an entry's allow set may also be ('deny', {nets}): then only those nets are kept out
NO_VIA = [(39.3, 10.9, 43.4, 12.4)]   # VM island neck on In2 (U1 side <-> U2 decoupling): no signal vias


def drc_pairs():
    d = tempfile.mkdtemp(); out = os.path.join(d, 'drc.rpt')
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--severity-all', '-o', out, PCB], capture_output=True)
    rpt = open(out).read()
    pairs = []
    for blk in re.findall(r'\[unconnected_items\].*?\n(.*?\n.*?\n.*?)\n', rpt):
        pts = re.findall(r'@\(([\d.]+) mm, ([\d.]+) mm\): (.*?)\[(.*?)\](.*)', blk)
        if len(pts) == 2:
            pairs.append([(float(x) - OX, float(y) - OY, kind.strip(), net, rest) for x, y, kind, net, rest in pts])
    return pairs


class Grid:
    def __init__(self, board, layer, net, islands_ok=False):
        self.nx, self.ny = int(W / G) + 1, int(H / G) + 1
        self.block = bytearray(self.nx * self.ny)
        r = TW / 2 + CL
        items = []
        for fp in board.GetFootprints():
            for p in fp.Pads():
                if p.IsOnLayer(layer) and (p.GetNetname() != net or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH):
                    items.append((p.GetEffectiveShape(layer), p.GetBoundingBox()))
                elif p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    items.append((p.GetEffectiveHoleShape(), p.GetBoundingBox()))
        for t in board.GetTracks():
            if t.GetNetname() == net:
                continue
            if t.GetClass() == 'PCB_VIA' or t.GetLayer() == layer:
                items.append((t.GetEffectiveShape(layer if t.GetClass() == 'PCB_VIA' else t.GetLayer()), t.GetBoundingBox()))
        for z in board.Zones():
            if not z.GetIsRuleArea() and z.IsOnLayer(layer) and z.GetNetname() not in (GND, net) and \
                    z.GetLayer() != pcbnew.In1_Cu and not (islands_ok and z.GetLayer() == pcbnew.In2_Cu):
                items.append((z.Outline(), z.GetBoundingBox()))
        for sh, bb in items:
            x0 = max(0, int((pcbnew.ToMM(bb.GetLeft()) - OX - r) / G) - 1)
            x1 = min(self.nx - 1, int((pcbnew.ToMM(bb.GetRight()) - OX + r) / G) + 1)
            y0 = max(0, int((pcbnew.ToMM(bb.GetTop()) - OY - r) / G) - 1)
            y1 = min(self.ny - 1, int((pcbnew.ToMM(bb.GetBottom()) - OY + r) / G) + 1)
            for j in range(y0, y1 + 1):
                for i in range(x0, x1 + 1):
                    if not self.block[j * self.nx + i] and sh.Collide(self.pt(i, j), mm(r)):
                        self.block[j * self.nx + i] = 1
        edge = 0.65
        islands = [z for z in (VM_ZONE, VIN_ZONE)] if layer == pcbnew.In2_Cu and not islands_ok else []
        for j in range(self.ny):
            for i in range(self.nx):
                x, y = i * G, j * G
                if min(x, y, W - x, H - y) < edge or any(_pip(x, y, z) for z in islands):
                    self.block[j * self.nx + i] = 1
                if layer == pcbnew.In2_Cu and any(_pip(x + dx, y + dy, z) for z in islands
                                                  for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r))):
                    self.block[j * self.nx + i] = 1

        for lays, (x0, y0, x1, y1), allow in KEEPOUTS:
            if lays is not None and layer not in lays:
                continue
            if allow == 'J4':
                allow = {p.GetNetname() for p in board.FindFootprintByReference('J4').Pads()}
            if isinstance(allow, tuple):
                if net not in allow[1]:
                    continue
            elif net in allow:
                continue
            for j in range(max(0, int((y0 - r) / G)), min(self.ny, int((y1 + r) / G) + 1)):
                for i in range(max(0, int((x0 - r) / G)), min(self.nx, int((x1 + r) / G) + 1)):
                    self.block[j * self.nx + i] = 1

        self.strict = bytes(self.block)       # before the own-copper relief: via sites are checked against this
        for t in board.GetTracks():           # cells on the net's own copper stay usable (stubs squeezed between pins)
            if t.GetNetname() != net or not (t.GetClass() == 'PCB_VIA' or t.GetLayer() == layer):
                continue
            sh, bb = t.GetEffectiveShape(layer if t.GetClass() == 'PCB_VIA' else t.GetLayer()), t.GetBoundingBox()
            for j in range(int((pcbnew.ToMM(bb.GetTop()) - OY) / G), int((pcbnew.ToMM(bb.GetBottom()) - OY) / G) + 2):
                for i in range(int((pcbnew.ToMM(bb.GetLeft()) - OX) / G), int((pcbnew.ToMM(bb.GetRight()) - OX) / G) + 2):
                    if 0 <= i < self.nx and 0 <= j < self.ny and sh.Collide(self.pt(i, j), mm(G * 1.01)):
                        self.block[j * self.nx + i] = 0

        for fp in board.GetFootprints():      # cells inside own-net pads stay usable (exits from tight pins)
            for p in fp.Pads():
                if p.GetNetname() != net or not p.IsOnLayer(layer):
                    continue
                sh, bb = p.GetEffectiveShape(layer), p.GetBoundingBox()
                for j in range(int((pcbnew.ToMM(bb.GetTop()) - OY) / G), int((pcbnew.ToMM(bb.GetBottom()) - OY) / G) + 2):
                    for i in range(int((pcbnew.ToMM(bb.GetLeft()) - OX) / G), int((pcbnew.ToMM(bb.GetRight()) - OX) / G) + 2):
                        if 0 <= i < self.nx and 0 <= j < self.ny and sh.Collide(self.pt(i, j), mm(0.0)):
                            self.block[j * self.nx + i] = 0

    def pt(self, i, j):
        return pcbnew.VECTOR2I(mm(OX + i * G), mm(OY + j * G))

    def free(self, i, j):
        return 0 <= i < self.nx and 0 <= j < self.ny and not self.block[j * self.nx + i]

    def astar(self, a, b):
        sx, sy = a; gx, gy = b
        openq = [(0, sx, sy)]
        came, cost = {(sx, sy): None}, {(sx, sy): 0}
        moves = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
        while openq:
            _, x, y = heapq.heappop(openq)
            if (x, y) == (gx, gy):
                path = []
                n = (x, y)
                while n:
                    path.append(n); n = came[n]
                return path[::-1]
            for dx, dy, c in moves:
                nx, ny = x + dx, y + dy
                if not self.free(nx, ny) and (nx, ny) != (gx, gy):
                    continue
                if dx and dy and (not self.free(x + dx, y) or not self.free(x, y + dy)):
                    continue
                nc = cost[(x, y)] + c + (0.4 if came[(x, y)] and (x - came[(x, y)][0], y - came[(x, y)][1]) != (dx, dy) else 0)
                if nc < cost.get((nx, ny), 1e9):
                    cost[(nx, ny)] = nc; came[(nx, ny)] = (x, y)
                    heapq.heappush(openq, (nc + math.hypot(gx - nx, gy - ny), nx, ny))
        return None


def simplify(path):
    out = [path[0]]
    for k in range(1, len(path) - 1):
        d1 = (path[k][0] - path[k - 1][0], path[k][1] - path[k - 1][1])
        d2 = (path[k + 1][0] - path[k][0], path[k + 1][1] - path[k][1])
        if d1 != d2:
            out.append(path[k])
    out.append(path[-1])
    return out


def via_spot(board, net, x, y, end_layer):
    """Nearest via spot to (x, y) that clears all other-net copper on every layer and keeps 0.9 mm to other vias;
    the stub from (x, y) to it (on end_layer) must clear too."""
    a = pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    tracks = list(board.GetTracks())
    for k in range(0, 30):
        d = 0.0 if k == 0 else 0.3 + 0.1 * k
        for s in range(1 if k == 0 else 24):
            ang = 2 * math.pi * s / 24
            c = pcbnew.VECTOR2I(a.x + mm(d * math.cos(ang)), a.y + mm(d * math.sin(ang)))
            bx, by = pcbnew.ToMM(c.x) - OX, pcbnew.ToMM(c.y) - OY
            if min(bx, by, W - bx, H - by) < 0.9 or any(_pip(bx, by, z) for z in (VM_ZONE, VIN_ZONE)) or \
                    any(x0 - 0.4 <= bx <= x1 + 0.4 and y0 - 0.4 <= by <= y1 + 0.4 for x0, y0, x1, y1 in NO_VIA):
                continue
            ok = True
            for p in pads:
                same = p.GetNetname() == net and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
                for L in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
                    if not p.IsOnLayer(L) or same:
                        continue
                    sh = p.GetEffectiveShape(L)
                    if sh.Collide(c, mm(VD / 2 + CL)) or (L == end_layer and sh.Collide(pcbnew.SEG(a, c), mm(TW / 2 + CL))):
                        ok = False; break
                if not ok:
                    break
            if ok:
                for t in tracks:
                    if t.GetClass() == 'PCB_VIA':
                        if (t.GetPosition() - c).EuclideanNorm() < mm(0.9) and not (t.GetNetname() == net and d == 0):
                            ok = False; break
                        continue
                    if t.GetNetname() == net:
                        continue
                    sh = t.GetEffectiveShape()
                    if sh.Collide(c, mm(VD / 2 + CL)) or (t.GetLayer() == end_layer and sh.Collide(pcbnew.SEG(a, c), mm(TW / 2 + CL))):
                        ok = False; break
            if ok:
                return bx, by
    return None


def add_track(board, net, layer, pts):
    n = board.FindNet(net)
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(mm(OX + a[0]), mm(OY + a[1]))); t.SetEnd(pcbnew.VECTOR2I(mm(OX + b[0]), mm(OY + b[1])))
        t.SetWidth(mm(TW)); t.SetLayer(layer); t.SetNet(n)
        board.Add(t)


def add_via(board, net, p):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(mm(OX + p[0]), mm(OY + p[1]))); v.SetWidth(pcbnew.F_Cu, mm(VD)); v.SetDrill(mm(0.3))
    v.SetNet(board.FindNet(net)); board.Add(v)


def end_layer(board, x, y, kind):
    if 'B.Cu' in kind:
        return pcbnew.B_Cu
    return pcbnew.F_Cu


def rip(nets):
    board = pcbnew.LoadBoard(PCB)
    kill = [t for t in board.GetTracks() if t.GetNetname() in nets and not t.IsLocked()]
    for t in kill:
        board.Remove(t)
    pcbnew.SaveBoard(PCB, board)
    print('ripped', len(kill), 'items of', ', '.join(nets))


def main():
    if '--rip' in sys.argv:      # in a child process: a board edited and saved here cannot be reloaded cleanly
        subprocess.run([sys.executable, os.path.abspath(__file__), '--rip-only', sys.argv[sys.argv.index('--rip') + 1]],
                       check=True)
    for rnd in range(6):
        pairs = sorted(drc_pairs(), key=lambda pr: math.hypot(pr[0][0] - pr[1][0], pr[0][1] - pr[1][1]))
        if '--only' in sys.argv:
            pairs = [pr for pr in pairs if pr[0][3] in sys.argv[sys.argv.index('--only') + 1].split(',')]
        print('round', rnd, 'open:', len(pairs))
        if not pairs or not one_pass(pairs):
            break


def route_direct(board, net, a, b):
    """Both ends on F.Cu: try a maze route on F.Cu straight between them (no vias)."""
    g = Grid(board, pcbnew.F_Cu, net)
    s = (round(a[0] / G), round(a[1] / G)); t = (round(b[0] / G), round(b[1] / G))
    for q in (s, t):
        g.block[q[1] * g.nx + q[0]] = 0
    path = g.astar(s, t)
    if not path:
        return False
    pts = [(i * G, j * G) for i, j in simplify(path)]
    add_track(board, net, pcbnew.F_Cu, [(a[0], a[1])] + pts + [(b[0], b[1])])
    pcbnew.SaveBoard(PCB, board)
    print('routed', net, 'on F.Cu directly', len(pts) + 1, 'segments')
    return True


def escape(board, net, x, y, gF, gB, g3):
    """Maze on F.Cu from (x, y) to the nearest cell where a via fits (2 cells of room on F, B and In2)."""
    from collections import deque
    s = (round(x / G), round(y / G))
    gF.block[s[1] * gF.nx + s[0]] = 0
    prev = {s: None}
    q = deque([s])
    vias = [bx(v.GetPosition()) for v in board.GetTracks() if v.GetClass() == 'PCB_VIA']

    def roomy(i, j):
        if math.hypot(i * G - x, j * G - y) < 0.5:
            return False
        if any(math.hypot(i * G - vx, j * G - vy) < 0.9 for vx, vy in vias):
            return False
        for g in (gF, gB, g3):
            for dj in range(-2, 3):
                for di in range(-2, 3):
                    if di * di + dj * dj <= 5 and not g.free(i + di, j + dj):
                        return False
        return True
    while q:
        c = q.popleft()
        if roomy(*c):
            path = []
            while c:
                path.append(c); c = prev[c]
            return [(i * G, j * G) for i, j in simplify(path[::-1])]
        if len(prev) > 6000:
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            n = (c[0] + dx, c[1] + dy)
            if n not in prev and gF.free(*n) and (not (dx and dy) or (gF.free(c[0] + dx, c[1]) and gF.free(c[0], c[1] + dy))):
                prev[n] = c; q.append(n)
    return None


def route3d(board, net, a, b, via_cost=12):
    """One A* over F.Cu, In2.Cu and B.Cu together; a via may be dropped wherever it fits on all three layers."""
    Ls = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
    gs = [Grid(board, L, net) for L in Ls]
    gv = [gs[0], Grid(board, pcbnew.In2_Cu, net, islands_ok=True), gs[2]]   # a via may punch through an island
    nx, ny = gs[0].nx, gs[0].ny
    vias = [bx(v.GetPosition()) for v in board.GetTracks() if v.GetClass() == 'PCB_VIA' and v.GetNetname() != net]
    own = [bx(v.GetPosition()) for v in board.GetTracks() if v.GetClass() == 'PCB_VIA' and v.GetNetname() == net]
    vok = {}
    smd = [p for f in board.GetFootprints() for p in f.Pads()
           if p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN)]
    smd_bb = [(p, p.GetBoundingBox()) for p in smd]

    def off_pads(i, j):     # no via within 0.1 mm of any SMD pad, own net included (open hole in a pad)
        c = pcbnew.VECTOR2I(mm(OX + i * G), mm(OY + j * G)); r = mm(VD / 2 + 0.1)
        for p, bb in smd_bb:
            if bb.GetLeft() - r <= c.x <= bb.GetRight() + r and bb.GetTop() - r <= c.y <= bb.GetBottom() + r:
                if any(p.IsOnLayer(L) and p.GetEffectiveShape(L).Collide(c, r) for L in (pcbnew.F_Cu, pcbnew.B_Cu)):
                    return False
        return True

    def via_ok(i, j):
        k = (i, j)
        if k not in vok:
            ok = min(i * G, j * G, W - i * G, H - j * G) >= 0.9 and \
                (net in PLANES or not any(x0 - 0.4 <= i * G <= x1 + 0.4 and y0 - 0.4 <= j * G <= y1 + 0.4 for x0, y0, x1, y1 in NO_VIA)) and \
                not any(abs(i * G - vx) < 0.82 and abs(j * G - vy) < 0.82 and math.hypot(i * G - vx, j * G - vy) < 0.82
                        for vx, vy in vias) and \
                not any(0.06 < math.hypot(i * G - vx, j * G - vy) < 0.82 for vx, vy in own)   # reuse an own via or keep 0.5 mm hole gap
            ok = ok and off_pads(i, j)
            if ok:
                for g in gv:
                    if any(not (0 <= i + di < nx and 0 <= j + dj < ny) or g.strict[(j + dj) * nx + i + di]
                           for dj in range(-2, 3) for di in range(-2, 3) if di * di + dj * dj <= 5):
                        ok = False; break
            vok[k] = ok
        return vok[k]
    ends = []
    for x, y, kind, _, rest in (a, b):
        c = (round(x / G), round(y / G))
        if kind.startswith('Via'):
            lays = (0, 1, 2)
        else:
            lays = tuple(k for k, L in enumerate(Ls) if (' B.Cu' in rest) == (L == pcbnew.B_Cu) and L != pcbnew.In2_Cu)
        for k in lays:
            for dj in range(-1, 2):
                for di in range(-1, 2):
                    if 0 <= c[0] + di < nx and 0 <= c[1] + dj < ny:
                        gs[k].block[(c[1] + dj) * nx + c[0] + di] = 0
        ends.append((c, lays, (x, y)))
    (s, sl, sp), (t, tl, tp) = ends
    goal = {(t[0], t[1], k) for k in tl}
    openq = []
    came, cost = {}, {}
    for k in sl:
        n = (s[0], s[1], k); came[n] = None; cost[n] = 0; heapq.heappush(openq, (0, n))
    moves = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    end = None
    while openq:
        _, n = heapq.heappop(openq)
        if n in goal:
            end = n; break
        x, y, k = n
        g = gs[k]
        if len(cost) > 1500000:
            break
        nb = []
        for dx, dy, c in moves:
            m = (x + dx, y + dy, k)
            if not g.free(x + dx, y + dy) and m not in goal:
                continue
            if dx and dy and (not g.free(x + dx, y) or not g.free(x, y + dy)):
                continue
            p = came[n]
            nb.append((m, c + (0.4 if p and p[2] == k and (x - p[0], y - p[1]) != (dx, dy) else 0)))
        if via_ok(x, y):
            for k2 in range(3):
                if k2 != k:
                    nb.append(((x, y, k2), via_cost))
        for m, c in nb:
            nc = cost[n] + c
            if nc < cost.get(m, 1e9):
                cost[m] = nc; came[m] = n
                heapq.heappush(openq, (nc + math.hypot(t[0] - m[0], t[1] - m[1]), m))
    if not end:
        if cost:
            m = min(cost, key=lambda m: math.hypot(t[0] - m[0], t[1] - m[1]))
            print('  3D: explored', len(cost), 'cells, got closest at', round(m[0] * G, 1), round(m[1] * G, 1),
                  Ls[m[2]] and pcbnew.LayerName(Ls[m[2]]), 'to', round(t[0] * G, 1), round(t[1] * G, 1))
        return False
    path = []
    n = end
    while n:
        path.append(n); n = came[n]
    path = path[::-1]
    runs, cur = [], [path[0]]
    for n in path[1:]:
        if n[2] != cur[-1][2]:
            runs.append(cur); cur = [n]
        else:
            cur.append(n)
    runs.append(cur)
    for r_i, run in enumerate(runs):
        pts = [(i * G, j * G) for i, j, _ in simplify(run)] if len(run) > 1 else [(run[0][0] * G, run[0][1] * G)]
        if r_i == 0:
            pts[0] = sp
        if r_i == len(runs) - 1:
            pts[-1] = tp
        if len(pts) > 1:
            add_track(board, net, Ls[run[0][2]], pts)
        if r_i < len(runs) - 1 and not any(math.hypot(pts[-1][0] - vx, pts[-1][1] - vy) < 0.06 for vx, vy in own):
            add_via(board, net, pts[-1])
    pcbnew.SaveBoard(PCB, board)
    print('routed', net, '3D,', len(runs) - 1, 'vias')
    return True


def bx(v):
    return pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY


def one_pass(pairs):
    done = 0
    seen = set()
    for a, b in pairs:
        net = a[3]
        if net in seen:
            continue
        seen.add(net)
        if net in PLANES:
            print('skip plane net', net); continue
        board = pcbnew.LoadBoard(PCB)
        if '--3d' in sys.argv and route3d(board, net, a, b, via_cost=20):
            done += 1
            continue
        board = pcbnew.LoadBoard(PCB)
        if not any(' B.Cu' in e[4] or e[2].startswith('Via') for e in (a, b)) and \
                math.hypot(a[0] - b[0], a[1] - b[1]) < 12 and route_direct(board, net, a, b):
            done += 1
            continue
        ends = []
        grids = None
        myvias = [bx(v.GetPosition()) for v in board.GetTracks() if v.GetClass() == 'PCB_VIA' and v.GetNetname() == net]
        for x, y, kind, _, rest in (a, b):
            la = pcbnew.B_Cu if ' B.Cu' in rest or kind.startswith('Via') else pcbnew.F_Cu
            if kind.startswith('Via'):
                ends.append(((x, y), None)); continue
            near_v = [v for v in myvias if math.hypot(v[0] - x, v[1] - y) < 1.0]
            if near_v and kind.startswith('Track'):
                ends.append((near_v[0], None)); continue
            s = via_spot(board, net, x, y, la)
            if s:
                ends.append((s, (x, y, la))); continue
            if la != pcbnew.F_Cu:
                break
            if grids is None:
                grids = [Grid(board, L, net) for L in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu)]
            path = escape(board, net, x, y, *grids)
            if not path:
                break
            ends.append((path[-1], ('esc', path)))
        if len(ends) < 2:
            if route3d(pcbnew.LoadBoard(PCB), net, a, b):
                done += 1
            else:
                print('no via spot for', net, a[:2], b[:2])
            continue
        routed = False
        for layer in (pcbnew.B_Cu, pcbnew.In2_Cu):
            g = Grid(board, layer, net)
            (p1, _), (p2, _) = ends
            s = (round(p1[0] / G), round(p1[1] / G)); t = (round(p2[0] / G), round(p2[1] / G))
            for q in (s, t):
                for j in range(-3, 4):
                    for i in range(-3, 4):
                        if i * i + j * j <= 9 and 0 <= q[0] + i < g.nx and 0 <= q[1] + j < g.ny:
                            g.block[(q[1] + j) * g.nx + q[0] + i] = 0
            path = g.astar(s, t)
            if path:
                pts = [(i * G, j * G) for i, j in simplify(path)]
                pts[0], pts[-1] = p1, p2
                add_track(board, net, layer, pts)
                for (pv, stub) in ends:
                    if stub and stub[0] == 'esc':
                        add_via(board, net, pv)
                        add_track(board, net, pcbnew.F_Cu, stub[1])
                    elif stub:
                        add_via(board, net, pv)
                        if (stub[0], stub[1]) != pv:
                            add_track(board, net, stub[2], [(stub[0], stub[1]), pv])
                pcbnew.SaveBoard(PCB, board)
                print('routed', net, 'on', board.GetLayerName(layer), len(pts) - 1, 'segments')
                routed = True; done += 1
                break
        if not routed and route3d(pcbnew.LoadBoard(PCB), net, a, b):
            routed = True; done += 1
        if not routed:
            print('FAILED', net, a[:2], b[:2])
    print('fixed', done, 'of', len(pairs))
    return done


if __name__ == '__main__':
    if '--rip-only' in sys.argv:
        rip(sys.argv[-1].split(','))
    else:
        main()
