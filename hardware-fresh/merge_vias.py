#!/usr/bin/env python3
"""Merge same-net vias closer than 0.8 mm (0.5 mm hole gap rule): the unlocked one is removed and the tracks that ended
on it get a short stub to the one kept. Writes an ed.py spec to stdout.   python3 merge_vias.py > route/hand/NN.py"""
import math
import pcbnew
from build_pcb import PCB, OX, OY

b = pcbnew.LoadBoard(PCB)
bx = lambda v: (round(pcbnew.ToMM(v.x) - OX, 4), round(pcbnew.ToMM(v.y) - OY, 4))
vias = [v for v in b.GetTracks() if v.GetClass() == 'PCB_VIA']
tr = [t for t in b.GetTracks() if t.GetClass() != 'PCB_VIA']
NAME = {pcbnew.F_Cu: 'F', pcbnew.B_Cu: 'B', pcbnew.In2_Cu: 'I'}
DEL, ADD, gone = [], [], set()
for i, a in enumerate(vias):
    for c in vias[i + 1:]:
        if a.GetNetname() != c.GetNetname() or id(a) in gone or id(c) in gone:
            continue
        if (a.GetPosition() - c.GetPosition()).EuclideanNorm() >= pcbnew.FromMM(0.8):
            continue
        drop, keep = (a, c) if not a.IsLocked() else (c, a)
        if drop.IsLocked():
            print('# both locked, nudge instead:', drop.GetNetname(), bx(drop.GetPosition()), bx(keep.GetPosition())); continue
        gone.add(id(drop))
        p, q = bx(drop.GetPosition()), bx(keep.GetPosition())
        DEL.append(('via1', drop.GetNetname(), p))
        for L in {t.GetLayer() for t in tr if t.GetNetname() == drop.GetNetname() and
                  (t.GetStart() == drop.GetPosition() or t.GetEnd() == drop.GetPosition())}:
            if p != q:
                ADD.append(('t', drop.GetNetname(), NAME[L], [p, q], 0.2))
print('DEL = %r\nADD = %r' % (DEL, ADD))
