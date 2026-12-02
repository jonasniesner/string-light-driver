#!/usr/bin/env python3
"""J3 battery connector -> vertical top-entry JST-PH (B2B-PH-SM4-TB, LCSC C160352), plus a 3rd M2 hole (H3) at the
USB-C end, on the silk copy, in place.

The LiPo sits under the board in the case; its lead comes up over the top edge (y = 100) and plugs in from above.
J3 sits at the top edge between the XIAO's antenna end and Q1/Q2, rotated 180: solder tails toward the board edge;
pin 1 = BAT- (right, x 127.8), pin 2 = BAT+ (left, x 125.8), same nets as before. OPEN: by the B2B-PH-K stand-in model
the lock slot is on the hold-down (MP) side, i.e. it faces INTO the board here; latch-to-edge needs rotation 0 (pin 2 then
on the right) and a fresh BAT_IN / VBAT_SW route. Check against JST's B2B-PH-SM4-TB drawing first.
Re-routes only BAT_IN, the left VBAT_SW branch, BAT_P's via and J3's GND (explicit waypoints, route_fix.py style),
adds M2 hole H3 at the USB-C end, refills.
Run after silk_pcb.py:  python3 silk_pcb.py && python3 j3_vertical.py
"""
import os, re, sys
import pcbnew
import route_fix as rf

PCB = sys.argv[1] if len(sys.argv) > 1 else 'fairy-light-driver.silk.kicad_pcb'
FP_LIB = '/usr/share/kicad/footprints/Connector_JST.pretty'
FP = 'JST_PH_B2B-PH-SM4-TB_1x02-1MP_P2.00mm_Vertical'
POS, ROT = (126.8, 105.0), 180     # pads y 101.75-107.25, MPs x 122.6-124.2 / 129.4-131.0, body y 104.25-109.25

rf.RIP = [
    # BAT_IN: old J3.2 (125, 107.95) -> Q1.3, all of it
    ('/BAT_IN', (125.0, 107.95), (125.0, 107.3724)), ('/BAT_IN', (125.0, 107.3724), (127.0179, 105.3545)),
    ('/BAT_IN', (127.0179, 105.3545), (129.614, 105.3545)), ('/BAT_IN', (129.614, 105.3545), (131.4193, 103.5492)),
    ('/BAT_IN', (131.4193, 103.5492), (134.9883, 103.5492)),
    # VBAT_SW left branch (R1/TP3 side) ran through the new J3 footprint
    ('/VBAT_SW', (123.458, 112.431), (123.458, 106.862)), ('/VBAT_SW', (123.458, 106.862), (125.577, 104.744)),
    ('/VBAT_SW', (125.577, 104.744), (129.586, 104.744)), ('/VBAT_SW', (129.586, 104.744), (131.232, 103.097)),
    ('/VBAT_SW', (131.232, 103.097), (134.028, 103.097)),
    # old J3.1 GND link to C1's via
    ('/GND', (127.0, 107.95), (128.3, 109.25)), ('/GND', (128.3, 109.25), (132.55, 109.25)),
    # GND stitching via in the new VBAT_SW path (re-added left of it, see STITCH)
    ('/GND', (124.5, 102.5), None),
    # BAT_P's top->bottom hop (Q2 side -> B.Cu to R8) sat under J3's right MP: via moved to the B track's end
    ('/BAT_P', (132.2069, 106.8944), (131.2933, 107.808)), ('/BAT_P', (131.2933, 107.808), (130.4057, 107.808)),
    ('/BAT_P', (130.4057, 107.808), None), ('/BAT_P', (128.8161, 106.2184), (130.4057, 107.808)),
]
STITCH = [(123.5, 102.6)]
HOLES = {'H3': (102.8, 102.8)}   # 2.8 mm from the top/left edges (H1/H2: 3.5) to clear J2's courtyard

ROUTES = [
    # BAT_IN: J3.2 -> up -> along y 101.25 over J3.1 -> down x 131.05 -> between Q1's pins -> Q1.3 (as before)
    ('/BAT_IN', 0.3, [(125.8, 104.5, 'F'), (125.8, 101.25, 'F'), (130.65, 101.25, 'F'), (131.05, 101.65, 'F'),
                      (131.05, 103.549, 'F'), (134.988, 103.549, 'F')]),
    # VBAT_SW: R1/TP3 via -> up -> between J3's MP and pin 2 -> along y 100.75 (outermost) -> down x 131.55 -> Q1 gap
    ('/VBAT_SW', 0.3, [(123.458, 112.431, 'F'), (123.458, 109.6, 'F'), (124.058, 109.0, 'F'), (124.35, 109.0, 'F'),
                       (124.75, 108.6, 'F'), (124.75, 101.15, 'F'), (125.15, 100.75, 'F'), (131.15, 100.75, 'F'),
                       (131.55, 101.15, 'F'), (131.55, 103.097, 'F'), (134.028, 103.097, 'F')]),
    # J3.1 (BAT-) -> GND via just below the pad (bottom pour), plus the top pour
    ('/GND', 0.3, [(127.8, 104.5, 'F'), (127.8, 107.85, 'F'), (127.8, 107.85, 'B')]),
    # BAT_P: Q1.2/Q2.2 junction -> above J3's right MP -> down between J3.1 and the MP -> via onto the old B track
    ('/BAT_P', 0.3, [(132.2069, 105.4063, 'F'), (131.601, 104.8, 'F'), (129.216, 104.8, 'F'), (128.8161, 105.2, 'F'),
                     (128.8161, 106.2184, 'F'), (128.8161, 106.2184, 'B')]),
]


def main():
    board = pcbnew.LoadBoard(PCB)
    gone = rf.rip(board)  # noqa: F841
    old = board.FindFootprintByReference('J3')
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads() if p.GetNumber() in ('1', '2')}
    fields = {f.GetName(): f.GetText() for f in old.GetFields()}
    new = pcbnew.FootprintLoad(FP_LIB, FP)
    new.SetParent(board)
    new.SetReference('J3'); new.SetValue(fields.get('Value', 'BAT JST-PH'))
    new.SetPath(old.GetPath())
    new.SetFPIDAsString('Connector_JST:' + FP)
    for k, v in (('LCSC', 'C160352'), ('MPN', 'JST B2B-PH-SM4-TB (vertical, top entry)')):
        new.SetField(k, v)
    # KiCad ships no 3D model for B2B-PH-SM4-TB: stand in the B2B-PH-K (THT twin, same housing family, 4.5 vs 5.0 mm
    # deep), moved so its contacts sit on the SM4-TB's (pin 1 at -1, -2.5). Its pins poke through in renders only.
    new.Models().clear()
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = '${KICAD9_3DMODEL_DIR}/Connector_JST.3dshapes/JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical.step'
    m.m_Offset = pcbnew.VECTOR3D(-1.0, 2.5, 0.0)
    new.Models().push_back(m)
    new.SetPosition(pcbnew.VECTOR2I(rf.mm(POS[0]), rf.mm(POS[1])))
    new.SetOrientationDegrees(ROT)
    for p in new.Pads():
        if p.GetNumber() in nets:
            p.SetNet(nets[p.GetNumber()])
    for fld in new.GetFields():          # no footprint text on the silk: board labels come from silk_pcb.py
        fld.SetLayer(pcbnew.F_Fab)
        fld.SetVisible(fld.GetName() in ('Reference', 'Value'))
    board.Remove(old)
    board.Add(new)
    # 4th corner: M2 hole at the XIAO's USB-C end (takes the plug-in force); same footprint as H1/H2. Top-left only: the
    # bottom-left corner holds TP1 (and the TP row), so no hole fits there without moving the test points.
    h1 = board.FindFootprintByReference('H1')
    for ref, (x, y) in HOLES.items():
        if board.FindFootprintByReference(ref):
            continue
        h = pcbnew.Cast_to_FOOTPRINT(h1.Duplicate())
        h.SetReference(ref)
        sch = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fairy-light-driver.kicad_sch')).read()
        i = sch.index('"Reference" "%s"' % ref)
        h.SetPath(pcbnew.KIID_PATH('/' + re.findall(r'\(uuid "([0-9a-f-]+)"\)', sch[:i])[-1]))   # schematic parity
        h.SetPosition(pcbnew.VECTOR2I(rf.mm(x), rf.mm(y)))
        board.Add(h)
    for net, width, pts in ROUTES:
        rf.add(board, net, width, pts)
    for x, y in STITCH:
        rf.add(board, '/GND', 0, [(x, y, 'F'), (x, y, 'B')])
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('j3_vertical: J3 ->', FP, POS, ROT, '| ripped', len(rf.RIP), '| added', len(ROUTES), 'paths ->', PCB)


if __name__ == '__main__':
    main()
