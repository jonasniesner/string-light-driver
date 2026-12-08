#!/usr/bin/env python3
"""Find clean spots for a via serving one pad: >= 0.82 mm to every via, 0.17 mm to other-net copper on all layers
(island zones on In2 included), 0.1 mm off every SMD pad, and a straight F.Cu stub from the pad centre that clears
other-net copper.   python3 via_spot.py REF PAD [radius_mm]  -> best spots (distance, x, y)"""
import math
import sys
import pcbnew
from build_pcb import PCB, OX, OY, W, H, mm

ref, num = sys.argv[1], sys.argv[2]
R = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
b = pcbnew.LoadBoard(PCB)
P = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
pads = [p for f in b.GetFootprints() for p in f.Pads()]
items = list(b.GetTracks())
pad = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]
net = pad.GetNetname(); pp = pad.GetPosition()
px, py = pcbnew.ToMM(pp.x) - OX, pcbnew.ToMM(pp.y) - OY
zones = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() not in (net, 'GND') and z.GetLayer() == pcbnew.In2_Cu]
res = []
n = int(R / 0.05)
for dx in range(-n, n + 1):
    for dy in range(-n, n + 1):
        x, y = px + dx * 0.05, py + dy * 0.05
        if math.hypot(x - px, y - py) > R or min(x, y, W - x, H - y) < 0.9:
            continue
        c = P(x, y); seg = pcbnew.SEG(pp, c); ok = True
        for p in pads:
            smd = p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN)
            for L in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
                if not p.IsOnLayer(L):
                    continue
                sh = p.GetEffectiveShape(L)
                if p.GetNetname() != net and (sh.Collide(c, mm(0.47)) or (L == pcbnew.F_Cu and sh.Collide(seg, mm(0.125 + 0.17)))):
                    ok = False; break
                if p.GetNetname() == net and smd and sh.Collide(c, mm(0.4)):
                    ok = False; break
            if not ok:
                break
        if not ok:
            continue
        for t in items:
            if t.GetClass() == 'PCB_VIA':
                if (t.GetPosition() - c).EuclideanNorm() < mm(0.82):
                    ok = False; break
            elif t.GetNetname() != net and (t.GetEffectiveShape().Collide(c, mm(0.47)) or
                                            (t.GetLayer() == pcbnew.F_Cu and t.GetEffectiveShape().Collide(seg, mm(0.125 + 0.17)))):
                ok = False; break
        if ok and any(z.Outline().Collide(c, mm(0.5)) for z in zones):
            ok = False
        if ok:
            res.append((round(math.hypot(x - px, y - py), 2), round(x, 2), round(y, 2)))
res.sort()
print(net, (round(px, 3), round(py, 3)), res[:5])
