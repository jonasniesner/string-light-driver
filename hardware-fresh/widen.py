# widen.py NET [w1 w2 ...] -- give every track of NET the widest of the widths (default 0.5 0.4 0.3) that keeps
# 0.15 mm clearance to other-net copper on its layer (GND pours are refilled around it, so they do not count).
import sys, pcbnew
F = 'string-light-driver-fresh.kicad_pcb'; B = pcbnew.LoadBoard(F); mm = pcbnew.FromMM
net = sys.argv[1]; widths = [float(w) for w in sys.argv[2:]] or [0.5, 0.4, 0.3]
CL = 0.15
others = [t for t in B.GetTracks() if t.GetNetname() != net] + [p for f in B.GetFootprints() for p in f.Pads() if p.GetNetname() != net]
zones = [z for z in B.Zones() if not z.GetIsRuleArea() and z.GetNetname() not in (net, 'GND')]
holes = [p for f in B.GetFootprints() for p in f.Pads() if p.HasHole()] + [t for t in B.GetTracks() if t.GetClass() == 'PCB_VIA']
mine = [t for t in B.GetTracks() if t.GetNetname() == net and t.GetClass() == 'PCB_TRACK' and t.GetLength() > 0]
stats = {}
for t in mine:
    L = t.GetLayer(); w0 = t.GetWidth()
    for w in widths:
        if mm(w) <= w0:
            break
        seg = pcbnew.SHAPE_SEGMENT(t.GetStart(), t.GetEnd(), mm(w))
        bad = any(o.IsOnLayer(L) and o.GetEffectiveShape(L).Collide(seg, mm(CL)) for o in others)
        bad = bad or any(z.IsOnLayer(L) and z.GetFilledPolysList(L).Collide(seg, mm(CL)) for z in zones)
        bad = bad or any(h.GetEffectiveHoleShape().Collide(seg, mm(0.25)) for h in holes if h.GetNetname() != net)
        if not bad:
            t.SetWidth(mm(w)); break
    k = round(t.GetWidth() / 1e6, 2); stats[k] = stats.get(k, 0) + t.GetLength() / 1e6
pcbnew.SaveBoard(F, B)
print(net, {k: round(v, 1) for k, v in sorted(stats.items())}, '(mm of track per width)')
