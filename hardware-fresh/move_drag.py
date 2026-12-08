# move_drag.py REF:dx:dy [...] -- move footprints by (dx, dy) mm and drag every track end / via that sits on one of their pads.
import sys, pcbnew
F = 'string-light-driver-fresh.kicad_pcb'; B = pcbnew.LoadBoard(F); mm = pcbnew.FromMM
for arg in sys.argv[1:]:
    ref, dx, dy = arg.split(':'); d = pcbnew.VECTOR2I(mm(float(dx)), mm(float(dy)))
    f = B.FindFootprintByReference(ref); pads = list(f.Pads()); n = 0
    def on(q): return any(p.HitTest(q) for p in pads)
    for t in B.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            if on(t.GetPosition()): t.SetPosition(t.GetPosition() + d); n += 1
            continue
        if on(t.GetStart()): t.SetStart(t.GetStart() + d); n += 1
        if on(t.GetEnd()): t.SetEnd(t.GetEnd() + d); n += 1
    f.SetPosition(f.GetPosition() + d); print('moved', ref, dx, dy, 'dragged', n)
pcbnew.SaveBoard(F, B)
