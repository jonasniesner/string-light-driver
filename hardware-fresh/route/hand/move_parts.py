# move_parts.py spec.py : apply the spec's MOVE list [(ref, x, y, rot)] to the board (board-relative mm)
import os, sys, pcbnew
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'string-light-driver-fresh.kicad_pcb')
ns = {}; exec(open(sys.argv[1]).read(), ns)
b = pcbnew.LoadBoard(F)
for ref, x, y, r in ns['MOVE']:
    f = b.FindFootprintByReference(ref)
    f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x + 100), pcbnew.FromMM(y + 100))); f.SetOrientationDegrees(r)
    print('moved', ref, x, y, r)
pcbnew.SaveBoard(F, b)
