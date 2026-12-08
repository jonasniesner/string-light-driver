# Fable: DS1/DS2 (SOD-128 ISEN clamps) 0.5 mm up from the bottom edge (pad copper 0.3 -> 0.8 mm from the edge).
# Moves the parts and drags every track end / via sitting at y 22.65 (their pad row) to y 22.15. Run: python3 28_ds_up.py
import pcbnew, os
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/../..')
F = 'string-light-driver-fresh.kicad_pcb'; B = pcbnew.LoadBoard(F); mm = pcbnew.FromMM; O = 100
for r in ('DS1', 'DS2'):
    f = B.FindFootprintByReference(r); p = f.GetPosition(); f.SetPosition(pcbnew.VECTOR2I(p.x, p.y - mm(0.5)))
n = 0
for t in B.GetTracks():
    if t.GetNetname() not in ('GND', '/C String driver/ISEN_A', '/C String driver/ISEN_B'): continue
    for get, set_ in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
        q = get()
        if abs(q.y - mm(22.65 + O)) < mm(0.01) and mm(40 + O) < q.x < mm(53 + O):
            set_(pcbnew.VECTOR2I(q.x, mm(22.15 + O))); n += 1
    if t.GetClass() == 'PCB_VIA':
        q = t.GetPosition()
        if abs(q.y - mm(22.65 + O)) < mm(0.01): t.SetPosition(pcbnew.VECTOR2I(q.x, mm(22.15 + O)))
pcbnew.SaveBoard(F, B); print('moved ends', n)
