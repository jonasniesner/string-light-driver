#!/usr/bin/env python3
"""Hand-finish the routing that Freerouting's SES import left incomplete (v0.2).

Run once on the board build_pcb.py --import-ses produced:  python3 route_fix.py
It (1) rips a few existing segments that boxed pads in, (2) adds explicit track/via paths
between known pad coordinates, (3) adds GND stitching vias, refills the GND pours and saves. Then run export.sh.
Paths are hard-coded waypoints (x, y, layer) in mm; a layer change between two consecutive
points at the same x, y is a via (0.6/0.3 mm). Planned by eye on copper plots, with a scratch
grid search used only to propose waypoints.
"""
import sys
import pcbnew

PCB = sys.argv[1] if len(sys.argv) > 1 else 'string-light-driver.kicad_pcb'
SIG, PWR = 0.25, 0.5  # track widths (mm)

# --- 1. segments / vias to remove: (net, (x1, y1), (x2, y2)); a via is (net, (x, y), None) -------------
RIP = [
    # U1 left side: VINT ran down between AIN2 (pad 15) and AIN1, boxing pad 15 in; moved left (see ROUTES)
    ('/VINT', (135.5375, 116.975), (134.902, 116.975)),
    ('/VINT', (134.902, 116.975), (134.4829, 117.3941)),
    ('/VINT', (134.4829, 117.3941), (134.4829, 118.9029)),
    ('/VINT', (134.4829, 118.9029), (135.08, 119.5)),
    # GND link pad 13 -> R10.2 is in the new VINT path; R10.2 keeps GND via C5.2/R3.2 and the pour
    ('/GND', (135.5375, 116.325), (134.5819, 116.325)),
    ('/GND', (134.5819, 116.325), (133.8069, 117.1)),
    ('/GND', (133.8069, 117.1), (132.91, 117.1)),
    # nSLEEP bottom diagonal passed too close to the new AIN2 via; shifted (see ROUTES)
    ('/nSLEEP', (141.0783, 119.1105), (136.3045, 119.1105)),
    ('/nSLEEP', (136.3045, 119.1105), (133.2976, 116.1036)),
    # VM via beside U1 pad 4 (AOUT2) moved 0.35 mm down so AOUT2 gets a via out
    ('/VM', (142.546, 117.0091), None),
    ('/VM', (142.546, 117.0091), (142.5551, 117.0)),
    ('/VM', (142.5551, 117.0), (143.6, 117.0)),
    ('/VM', (143.2776, 117.7407), (142.546, 117.0091)),
    ('/VM', (143.2776, 119.2165), (143.2776, 117.7407)),
    # AIN2: lone via left by the cut-off route; AIN2 is routed afresh
    ('/AIN2', (128.5584, 125.8441), None),
    ('/TS', (136.0976, 104.6642), None),
    ('/VBUS_F', (140.093, 107.5056), None),
    ('/VBUS_F', (139.4969, 106.9095), (140.093, 107.5056)),
]

# --- 2. paths: (net, width, [(x, y, layer), ...]) -----------------------------------------------------
ROUTES = [
    # VINT: U1.14 -> left -> down x=133.95 -> under pad 16 -> C5.1
    ('/VINT', 0.2, [(135.5375, 116.975, 'F'), (134.25, 116.975, 'F'), (133.95, 117.275, 'F'), (133.95, 118.53, 'F'),
                    (134.25, 118.83, 'F'), (134.8, 118.83, 'F'), (135.08, 119.11, 'F'), (135.08, 119.5, 'F')]),
    # nSLEEP bottom: via at U1.1 -> left -> diagonal 0.4 mm further right than before -> rejoin
    ('/nSLEEP', SIG, [(141.0783, 119.1105, 'B'), (136.86, 119.1105, 'B'), (133.85, 116.1, 'B'),
                      (133.2976, 116.1036, 'B')]),
    # VM: D4.1 -> via (142.6, 117.35) -> B -> existing via (143.2776, 119.2165) to U5.5
    ('/VM', PWR, [(143.6, 117.35, 'F'), (142.6, 117.35, 'F'), (142.6, 117.35, 'B'), (143.2776, 118.0276, 'B'),
                  (143.2776, 119.2165, 'B')]),
    # AIN2 escape: U1.15 -> via just left of the pad
    ('/AIN2', 0.2, [(135.5375, 117.625, 'F'), (134.5, 117.625, 'F'), (134.5, 117.625, 'B')]),
    # AOUT2 escape: U1.4 -> via just right of the pad
    ('/AOUT2', SIG, [(141.2625, 116.325, 'F'), (142.6, 116.325, 'F'), (142.6, 116.325, 'B')]),
    # TS: TH1.1 -> via -> B along under Q1 -> via -> U3.1
    ('/TS', SIG, [(132.39, 100.95, 'F'), (132.25, 101.2, 'F'), (132.25, 101.75, 'F'), (132.2, 101.8, 'F'), (132.2, 101.8, 'B'),
                  (135.0, 104.6, 'B'), (136.25, 104.6, 'B'), (136.85, 104.0, 'B'), (138.1, 104.0, 'B'), (138.1, 104.0, 'F'),
                  (138.5, 104.0, 'F'), (138.7, 104.2, 'F'), (139.0625, 104.25, 'F')]),
    # VBUS_F: U3.6 (IN) -> new via (the cut-off via moved 0.15 mm left, clear of the USB_SENSE via) -> B track
    ('/VBUS_F', 0.3, [(140.25, 106.4375, 'F'), (140.25, 106.95, 'F'), (139.95, 107.25, 'F'), (139.95, 107.45, 'F'),
                      (139.95, 107.45, 'B'), (139.4969, 106.9969, 'B'), (139.4969, 106.9095, 'B')]),
    # AOUT2: U1.4 via -> J4.2 on B
    ('/AOUT2', 0.3, [(142.6, 116.325, 'B'), (142.8, 116.4, 'B'), (148.65, 116.4, 'B'), (149.71, 116.75, 'B')]),
    # AIN2: U1.15 via -> J1.2 (XIAO D1)
    ('/AIN2', SIG, [(134.5, 117.625, 'B'), (134.3, 117.75, 'B'), (130.4, 121.65, 'B'), (129.1, 121.65, 'B'), (129.1, 121.65, 'F'), (128.75, 122.0, 'F'), (128.75, 125.0, 'F'), (126.8, 126.95, 'F'), (126.8, 127.4, 'F'), (125.3, 128.9, 'F'), (112.65, 128.9, 'F'), (110.4, 126.65, 'F'), (109.6, 126.65, 'F'), (106.05, 123.1, 'F'), (105.47, 122.62, 'F')]),
    # USB_SENSE: U3.7 (PGOOD) -> via -> B: under TS, then the top lane y=104.45 -> J2.4 (XIAO D10)
    ('/USB_SENSE', 0.2, [(140.75, 106.4375, 'F'), (140.7, 106.8, 'F'), (140.7, 108.0, 'F'), (140.6, 108.1, 'F'),
                         (140.6, 108.1, 'B'), (139.3, 108.1, 'B'), (136.2, 105.0, 'B'), (134.0, 105.0, 'B'),
                         (133.45, 104.45, 'B'), (113.75, 104.45, 'B'), (111.2, 107.0, 'B'), (110.55, 107.38, 'B')]),
    # nFAULT: cut-off via by U1.8 -> B, between SW_SENSE and BAT_P, lane y=105.3 under USB_SENSE -> via -> J2.2 (XIAO D8)
    ('/nFAULT', SIG, [(140.2769, 112.4915, 'B'), (135.8854, 108.1, 'B'), (131.55, 108.1, 'B'), (128.75, 105.3, 'B'),
                      (116.0, 105.3, 'B'), (116.0, 105.3, 'F'), (115.63, 105.67, 'F'), (115.63, 107.38, 'F')]),
    # PWR_G: Q4/R8 -> via -> left of J1 -> along the bottom edge (under AIN2) -> SW1.1 (the centre is full on both layers)
    ('/PWR_G', SIG, [(105.9375, 116.05, 'F'), (105.9375, 116.05, 'B'), (105.9375, 116.6, 'B'), (102.7, 119.8375, 'B'),
                     (102.7, 119.8375, 'F'), (101.75, 120.7875, 'F'), (101.75, 123.6, 'F'), (107.5, 129.35, 'F'),
                     (126.7, 129.35, 'F'), (128.5, 127.55, 'F'), (128.95, 127.55, 'F'), (129.75, 126.75, 'F')]),
    # CHG_K: D3.1 -> U3.9 (CHG)
    ('/CHG_K', SIG, [(124.15, 126.5, 'F'), (124.15, 126.05, 'F'), (124.05, 125.95, 'F'), (124.05, 125.95, 'B'), (127.05, 122.95, 'B'), (144.3, 122.95, 'B'), (149.0, 118.25, 'B'), (150.35, 118.25, 'B'), (151.25, 117.35, 'B'), (151.25, 112.1, 'B'), (150.4, 111.25, 'B'), (147.8, 111.25, 'B'), (142.75, 106.2, 'B'), (142.75, 106.2, 'F'), (142.3, 105.75, 'F'), (141.9375, 105.75, 'F')]),
    # VBUS_F: R16.1 (CHG LED) -> U3 IN via
    ('/VBUS_F', 0.3, [(124.85, 125.2, 'F'), (126.5, 123.55, 'F'), (127.45, 123.55, 'F'), (127.45, 123.55, 'B'), (127.75, 123.55, 'B'), (127.9, 123.4, 'B'), (144.7, 123.4, 'B'), (148.0, 120.1, 'B'), (148.0, 120.1, 'F'), (148.1, 120.0, 'F'), (148.1, 115.75, 'F'), (148.1, 115.75, 'B'), (148.1, 114.8, 'B'), (147.45, 114.15, 'B'), (142.85, 114.15, 'B'), (142.8, 114.2, 'B'), (142.3, 114.2, 'B'), (141.25, 113.15, 'B'), (141.25, 107.85, 'B'), (140.85, 107.45, 'B'), (139.95, 107.45, 'B')]),
    # BOOST_CTL: cut-off via by U2 -> B lane between BIN2 and nSLEEP -> F under TP10 -> B hop over VSYS -> F up past
    # U4 (x=121.8) -> J2.1 (XIAO D7). The middle is walled on both layers, hence the three hops.
    ('/BOOST_CTL', SIG, [(130.5071, 114.404, 'B'), (130.3, 114.45, 'B'), (122.7, 114.45, 'B'), (122.7, 114.45, 'F'),
                         (119.65, 114.45, 'F'), (119.0, 113.8, 'F'), (119.0, 113.8, 'B'), (120.35, 112.45, 'B'),
                         (120.35, 112.45, 'F'), (121.8, 111.0, 'F'), (121.8, 105.05, 'F'), (121.75, 105.0, 'F'),
                         (120.55, 105.0, 'F'), (118.95, 106.6, 'F'), (118.17, 107.38, 'F')]),
]


# --- 3. GND stitching vias (F and B pours), >= 4 mm from other vias, clear of the XIAO antenna end --------------
STITCH = [(101.5, 101.5), (105.5, 101.5), (109.5, 101.5), (146.5, 101.5), (150.5, 101.5), (119.5, 102.5), (124.5, 102.5),
          (153.5, 104.5), (101.5, 105.5), (111.5, 105.5), (147.5, 105.5), (151.5, 108.5), (101.5, 109.5), (147.5, 109.5),
          (152.5, 112.5), (101.5, 113.5), (152.5, 116.5), (111.5, 120.5), (152.5, 120.5), (136.5, 124.5), (140.5, 124.5),
          (149.5, 124.5), (153.5, 124.5), (144.5, 125.5), (101.5, 126.5), (105.5, 128.5), (139.5, 128.5), (147.5, 128.5),
          (151.5, 128.5)]

# --- 4. XIAO antenna keep-out (2026-12-02): no copper pour on either layer under the XIAO's antenna end ------------
# XIAO footprint spans x 99.95-120.98, y 106.05-123.95 (USB-C at x = 100); the ceramic antenna + its matching network
# (L5/C27/C28 in Seeed's model) sit in the last ~2 mm, x 119.2-121.0. Zone = that strip over the full XIAO width,
# + 2 mm past the XIAO end and each side; it starts at x = 119.3, just clear of the J1/J2 pin-7 pads.
# Pours only: 12 routed nets (XIAO -> DRV8833 / charger) cross here and the board has no other way through (DESIGN.md).
ANT = (119.3, 104.05, 123.0, 125.95)


def antenna_keepout(board):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    ol = z.Outline(); ol.NewOutline()
    x0, y0, x1, y1 = ANT
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(mm(x), mm(y))
    z.SetZoneName('XIAO antenna keepout')
    board.Add(z)


def mm(v):
    return pcbnew.FromMM(v)


def near(p, xy, tol=0.005):
    return abs(pcbnew.ToMM(p.x) - xy[0]) < tol and abs(pcbnew.ToMM(p.y) - xy[1]) < tol


def rip(board):
    items, gone = list(board.GetTracks()), []
    for net, a, b in RIP:
        hit = [t for t in items if t.GetNetname() == net and (
            (b is None and t.GetClass() == 'PCB_VIA' and near(t.GetPosition(), a)) or
            (b is not None and t.GetClass() == 'PCB_TRACK' and (
                (near(t.GetStart(), a) and near(t.GetEnd(), b)) or (near(t.GetStart(), b) and near(t.GetEnd(), a)))))]
        if len(hit) != 1:
            sys.exit(f'rip: {net} {a} {b}: matched {len(hit)} items')
        items.remove(hit[0]); gone.append(hit[0])
    for t in gone:  # remove only after matching: the bindings misbehave if the list changes mid-scan
        board.Remove(t)
    return gone


def add(board, net, width, pts):
    n = board.FindNet(net)
    if n is None:
        sys.exit(f'no net {net}')
    layer = {'F': pcbnew.F_Cu, 'B': pcbnew.B_Cu}
    for (x1, y1, l1), (x2, y2, l2) in zip(pts, pts[1:]):
        if l1 != l2:
            if (x1, y1) != (x2, y2):
                sys.exit(f'{net}: layer change must be at one point: {(x1, y1)} {(x2, y2)}')
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(mm(x1), mm(y1)))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(n)
            board.Add(v)
        else:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1))); t.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
            t.SetWidth(mm(width)); t.SetLayer(layer[l1]); t.SetNet(n)
            board.Add(t)


def main():
    board = pcbnew.LoadBoard(PCB)
    gone = rip(board)  # noqa: F841 (keep the Python wrappers alive until save)
    for net, width, pts in ROUTES:
        add(board, net, width, pts)
    for x, y in STITCH:
        add(board, '/GND', 0, [(x, y, 'F'), (x, y, 'B')])
    antenna_keepout(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print(f'route_fix: ripped {len(RIP)}, added {len(ROUTES)} paths + {len(STITCH)} GND stitching vias -> {PCB}')


if __name__ == '__main__':
    main()
