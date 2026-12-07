#!/usr/bin/env python3
"""v0.4 hand routing of the bottom strip (after Freerouting left AIN1, AIN2, BOOST_EN, BST_FB, PWR_BTN open):
rip the router's PAIR_BTN, STATUS_LED, nFAULT, nSLEEP, AIN1, AIN2, BOOST_EN, BST_FB, PWR_BTN wiring and the ESD
diodes, then lay explicit waypoint routes: the XIAO's bottom-row pads drop on F.Cu to a via row at y 20.6 and run east
on B.Cu lanes y 21.15-22.9 below the board (lane order = pad order, so nothing crosses), PAIR on F.Cu at y 22.1.
    python3 rework_bottom.py <in.kicad_pcb> <netlist> <out.kicad_pcb>"""
import sys
import pcbnew
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from build_pcb import read_netlist, OX, OY

RIP = {'/PAIR_BTN', '/STATUS_LED', '/nFAULT', '/nSLEEP', '/AIN1', '/AIN2', '/BOOST_EN', '/BST_FB', '/PWR_BTN', '/BST_VCC'}
ROUTES = {   # net: [(layer 'F'/'B', width, [points]) or ('V', (x, y))]
    '/AIN2': [('F', .2, [(13.02, 18.855), (13.02, 20.6)]), ('V', (13.02, 20.6)),
              ('B', .2, [(13.02, 20.6), (13.57, 21.15), (45.75, 21.15), (46.3, 20.6), (46.3, 13.6)])],
    '/AIN1': [('F', .2, [(10.48, 18.855), (10.48, 20.6)]), ('V', (10.48, 20.6)),
              ('B', .2, [(10.48, 20.6), (11.38, 21.5), (46.1, 21.5), (47.0, 20.6), (47.0, 14.4)])],
    '/BOOST_EN': [('F', .2, [(9.21, 19.255), (9.21, 20.6)]), ('V', (9.21, 20.6)),
                  ('B', .2, [(9.21, 20.6), (10.46, 21.85), (42.7, 21.85), (43.6, 20.95), (43.6, 9.6)]), ('V', (43.6, 9.6)),
                  ('F', .2, [(43.6, 9.6), (42.65, 8.65), (31.2, 8.65), (30.45, 9.4), (30.45, 11.025)]),
                  ('F', .2, [(38.6, 8.65), (38.89, 9.6)]),
                  ('F', .2, [(43.6, 9.6), (44.5, 8.7), (46.1, 8.7), (46.6, 8.2), (46.6, 7.54), (47.25, 7.54)])],
    '/BST_FB': [('F', .2, [(29.95, 13.375), (29.95, 13.95), (30.9, 13.95), (30.9, 17.7), (30.71, 18.3)]),
                ('F', .2, [(30.71, 18.3), (31.79, 18.3), (31.79, 18.9), (33.89, 18.9), (33.89, 18.3)])],
    '/BST_VCC': [('F', .2, [(29.45, 13.375), (29.45, 14.0), (29.9, 14.72)])],
    '/nSLEEP': [('F', .2, [(7.94, 18.855), (7.94, 20.6)]), ('V', (7.94, 20.6)),
                ('B', .2, [(7.94, 20.6), (9.54, 22.2), (55.7, 22.2), (56.6, 21.3), (56.6, 15.9)]), ('V', (56.6, 15.9)),
                ('F', .2, [(56.6, 15.9), (55.0, 15.0)])],
    '/nFAULT': [('F', .2, [(6.67, 19.255), (6.67, 20.6)]), ('V', (6.67, 20.6)),
                ('B', .2, [(6.67, 20.6), (8.62, 22.55), (57.5, 22.55), (58.4, 21.65), (58.4, 8.6)]), ('V', (58.4, 8.6)),
                ('F', .2, [(58.4, 8.6), (55.2, 8.6), (54.66, 9.125)])],
    '/STATUS_LED': [('F', .2, [(5.40, 18.855), (5.40, 20.6)]), ('V', (5.40, 20.6)),
                    ('B', .2, [(5.40, 20.6), (7.7, 22.9), (47.35, 22.9), (47.9, 23.45)]), ('V', (47.9, 23.45)),
                    ('F', .2, [(47.9, 23.45), (47.9, 22.71)])],
    '/PAIR_BTN': [('F', .2, [(2.86, 18.855), (2.86, 20.3), (4.0, 21.44), (4.0, 22.1), (29.0, 22.1), (30.12, 21.03)])],
}


def main(src, netfile, out):
    b = pcbnew.LoadBoard(src)
    comps, nets = read_netlist(netfile)
    padnet = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
    fps = [f for f in b.GetFootprints()]
    tracks = [t for t in b.GetTracks()]          # collect before any Remove(): the SWIG lists break after one
    for fp in fps:
        for p in fp.Pads():
            n = padnet.get((fp.GetReference(), p.GetNumber()))
            if n and p.GetNetname() != n:
                ni = b.FindNet(n)
                p.SetNet(ni)
    for t in tracks:
        t.SetLocked(False)
    def region(t):   # the router's wiring to the removed ESD diodes (bottom right, x > 52, y > 18)
        xs = [pcbnew.ToMM(p.x) - OX for p in (t.GetStart(), t.GetEnd())]
        ys = [pcbnew.ToMM(p.y) - OY for p in (t.GetStart(), t.GetEnd())]
        return min(xs) > 52 and max(ys) > 18 and t.GetNetname() in ('/AOUT1', '/AOUT2', '/BOUT1', '/BOUT2', '/VM', '/GND')
    def gnd_extra(t):   # GND links the pour does anyway: LED/SW3 to the old ESD diode, DRV8833 pad vias westwards on B
        if t.GetNetname() != '/GND' or t.GetClass() == 'PCB_VIA':
            return False
        xs = [pcbnew.ToMM(p.x) - OX for p in (t.GetStart(), t.GetEnd())]
        ys = [pcbnew.ToMM(p.y) - OY for p in (t.GetStart(), t.GetEnd())]
        return (min(ys) > 22.9 and max(xs) > 46.7) or (t.GetLayer() == pcbnew.B_Cu and ((47 < max(xs) < 52 and 9 < max(ys) < 14) or (min(ys) > 16.5 and max(ys) < 17.1 and min(xs) > 33)))
    kill = [t for t in tracks if t.GetNetname() in RIP or region(t) or gnd_extra(t)]
    for t in kill:
        b.Remove(t)
    for fp in fps:
        if fp.GetReference() in ('D7', 'D8'):      # string ESD now via the DRV8833 body diodes + the VM TVS
            b.Remove(fp)
    pt = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
    for net, steps in ROUTES.items():
        ni = b.FindNet(net)
        for st in steps:
            if st[0] == 'V':
                v = pcbnew.PCB_VIA(b); v.SetPosition(pt(*st[1])); v.SetDrill(pcbnew.FromMM(0.3))
                v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6)); v.SetWidth(pcbnew.B_Cu, pcbnew.FromMM(0.6)); v.SetNet(ni)
                v.SetLocked(True); b.Add(v)
                continue
            layer, w, pts = st
            for a, c in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b); t.SetStart(pt(*a)); t.SetEnd(pt(*c)); t.SetWidth(pcbnew.FromMM(w))
                t.SetLayer(pcbnew.F_Cu if layer == 'F' else pcbnew.B_Cu); t.SetNet(ni); t.SetLocked(True); b.Add(t)
    import build_pcb
    for net, layer, w, pts in build_pcb.PREROUTE:
        if net in RIP:
            ROUTES.setdefault('_pre', [])
            ni = b.FindNet(net)
            for a, c in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b); t.SetStart(pt(*a)); t.SetEnd(pt(*c)); t.SetWidth(pcbnew.FromMM(w))
                t.SetLayer(pcbnew.F_Cu if layer == 'F' else pcbnew.B_Cu); t.SetNet(ni); t.SetLocked(True); b.Add(t)
    for net, p in build_pcb.PREVIAS:
        if net in RIP:
            v = pcbnew.PCB_VIA(b); v.SetPosition(pt(*p)); v.SetDrill(pcbnew.FromMM(0.3))
            v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6)); v.SetWidth(pcbnew.B_Cu, pcbnew.FromMM(0.6)); v.SetNet(b.FindNet(net))
            v.SetLocked(True); b.Add(v)
    pcbnew.SaveBoard(out, b)
    print('ripped', len(kill), 'routed', len(ROUTES))


if __name__ == '__main__':
    main(*sys.argv[1:4])
