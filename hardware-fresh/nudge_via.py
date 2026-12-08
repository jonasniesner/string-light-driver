#!/usr/bin/env python3
"""Print a nudge spec (ed.py format) for vias that violate clearance: the nearest offset (0.05 mm grid, up to 0.5 mm)
where the via clears every other-net pad, track and via by 0.17 mm on all copper layers (0.1 mm to any SMD pad edge of
its own net too), plus a short track on each layer from the old spot.   python3 nudge_via.py net:x:y ..."""
import math
import sys
import pcbnew
from build_pcb import PCB, OX, OY, mm

b = pcbnew.LoadBoard(PCB)
P = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
LAY = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
pads = [p for f in b.GetFootprints() for p in f.Pads()]
items = list(b.GetTracks())
DEL, ADD = [], []
for arg in sys.argv[1:]:
    net, x0, y0 = arg.rsplit(':', 2); x0, y0 = float(x0), float(y0)
    me = [t for t in items if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net and (t.GetPosition() - P(x0, y0)).EuclideanNorm() < mm(0.03)][0]
    att = {t.GetLayer() for t in items if t.GetClass() != 'PCB_VIA' and t.GetNetname() == net and
           (t.GetStart() == me.GetPosition() or t.GetEnd() == me.GetPosition())}
    cands = sorted(((dx * 0.05, dy * 0.05) for dx in range(-10, 11) for dy in range(-10, 11)), key=lambda d: math.hypot(*d))
    for dx, dy in cands:
        c = P(x0 + dx, y0 + dy); seg = pcbnew.SEG(me.GetPosition(), c); ok = True
        for p in pads:
            smd = p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN)
            for L in LAY:
                if not p.IsOnLayer(L):
                    continue
                sh = p.GetEffectiveShape(L)
                if p.GetNetname() != net and (sh.Collide(c, mm(0.3 + 0.17)) or (L in att and sh.Collide(seg, mm(0.1 + 0.17)))):
                    ok = False
                elif p.GetNetname() == net and smd and sh.Collide(c, mm(0.3 + 0.1)) and (dx, dy) != (0, 0):
                    ok = False
        if ok:
            for t in items:
                if t is me or t.GetNetname() == net:
                    continue
                if t.GetClass() == 'PCB_VIA':
                    if (t.GetPosition() - c).EuclideanNorm() < mm(0.82):
                        ok = False; break
                    continue
                sh = t.GetEffectiveShape()
                if sh.Collide(c, mm(0.3 + 0.17)) or (t.GetLayer() in att and sh.Collide(seg, mm(0.1 + 0.17))):
                    ok = False; break
        if ok:
            n = (round(x0 + dx, 3), round(y0 + dy, 3))
            print('#', net, (x0, y0), '->', n)
            if (dx, dy) != (0, 0):
                DEL.append(('via', net, (x0, y0))); ADD.append(('v', net, n))
                for L in att:
                    ADD.append(('t', net, {pcbnew.F_Cu: 'F', pcbnew.B_Cu: 'B', pcbnew.In2_Cu: 'I'}[L], [(x0, y0), n], 0.2))
            break
    else:
        print('# no spot for', arg)
print('DEL = %r\nADD = %r' % (DEL, ADD))
