# After 28: R16/R20 (ISEN filter/sense 1206s) 0.25 mm up to clear the DS1/DS2 courtyards; drags track ends on their pad row.
import pcbnew, os
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/../..')
F = 'string-light-driver-fresh.kicad_pcb'; B = pcbnew.LoadBoard(F); mm = pcbnew.FromMM; O = 100; D = 0.25
pads = []
for r in ('R16', 'R20'):
    f = B.FindFootprintByReference(r); pads += [(p.GetPosition().x, p.GetPosition().y) for p in f.Pads()]
    p = f.GetPosition(); f.SetPosition(pcbnew.VECTOR2I(p.x, p.y - mm(D)))
n = 0
for t in B.GetTracks():
    if t.GetClass() == 'PCB_VIA': continue
    for get, set_ in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
        q = get()
        if any(abs(q.x - x) < mm(0.6) and abs(q.y - y) < mm(0.05) for x, y in pads):
            set_(pcbnew.VECTOR2I(q.x, q.y - mm(D))); n += 1
pcbnew.SaveBoard(F, B); print('moved ends', n)
# Then (final positions): python3 move_drag.py R16:0:-0.15 R20:-0.15:-0.15 DS1:0:0.1 DS2:0:0.1
