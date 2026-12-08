"""Final Fable review: SWCLK / SWDIO vias >= 0.6 mm off the XIAO's USB-C shell tabs (module underside, through-hole
GND tabs 2.0 x 1.0 mm at (0.41, 5.34) and (0.41, 13.98)), VBUS via >= 0.6 mm off the shell peg at (3.91, 6.77).
Moves the vias and drags the track ends; run from hardware-fresh: python3 route/hand/35_swd_vias.py"""
import pcbnew
PCB = 'string-light-driver-fresh.kicad_pcb'
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(100 + x), pcbnew.FromMM(100 + y))
MOVES = {'SWCLK': {(1.075, 5.95): (1.075, 6.75), (1.125, 6.0): (1.825, 6.0)},
         'SWDIO': {(1.075, 12.965): (1.075, 12.55), (1.51, 13.4): (1.925, 13.4)},
         'VBUS': {(3.45, 5.95): (3.2, 5.7)}}
b = pcbnew.LoadBoard(PCB)
for t in b.GetTracks():
    m = MOVES.get(t.GetNetname().split('/')[-1], {})
    for get, put in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
        for old, new in m.items():
            if (get() - P(*old)).EuclideanNorm() < 2000:
                put(P(*new))
pcbnew.SaveBoard(PCB, b)
