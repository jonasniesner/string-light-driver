"""Opus layout review (2026-12-08): ISEN_A U2 -> R16 on In2 had ~15 mOhm (0.6 mm x 9.4 mm), lowering the DRV8833 trip
~5.5 %. The two short segments by U2 go 0.6 -> 1.0 mm; the long run at y 18.2 sits between U2's thermal vias (y 17.3)
and the PWR_EN / nFAULT vias (y 19), so a parallel 0.8 mm strip at y 18.1 widens it to 0.8 mm (all that fits).
Run from hardware-fresh: python3 route/hand/37_isen_a_wide.py"""
import pcbnew
F = 'string-light-driver-fresh.kicad_pcb'; B = pcbnew.LoadBoard(F); mm = pcbnew.FromMM
P = lambda x, y: pcbnew.VECTOR2I(mm(100 + x), mm(100 + y))
N = '/C String driver/ISEN_A'
for t in B.GetTracks():
    if t.GetNetname() == N and t.GetClass() == 'PCB_TRACK' and t.GetLayer() == pcbnew.In2_Cu and t.GetStart().x >= P(50.39, 0).x:
        t.SetWidth(mm(1.0))
t = pcbnew.PCB_TRACK(B); t.SetStart(P(43.1, 18.1)); t.SetEnd(P(50.4, 18.1)); t.SetWidth(mm(0.8)); t.SetLayer(pcbnew.In2_Cu)
t.SetNet(B.FindNet(N)); t.SetLocked(True); B.Add(t)
pcbnew.SaveBoard(F, B)
