#!/usr/bin/env python3
"""After routing: give every GND SMD pad that the top pour can't reach a short stub + via to the bottom GND plane.
Tries via spots on rings around the pad and keeps the first one clear of all other copper. Run, then refill + DRC.
    python3 fix_gnd.py [ref:pad ...]     # explicit pads, else all F.Cu GND SMD pads not connected to the F.Cu pour
"""
import math
import sys

import pcbnew

PCB = 'string-light-driver.kicad_pcb'
mm = pcbnew.FromMM
CLR = mm(0.2)        # copper clearance kept around the new via/stub
VIA_R, VIA_D = mm(0.3), mm(0.3)
STUB_W = mm(0.3)


def blocked(board, gnd, shape, layers):
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() == gnd:
                continue
            for L in layers:
                if pad.IsOnLayer(L) and pad.GetEffectiveShape(L).Collide(shape, CLR):
                    return True
    for t in board.GetTracks():
        if t.GetNetCode() == gnd:
            continue
        for L in layers:
            if t.IsOnLayer(L) and t.GetEffectiveShape(L).Collide(shape, CLR):
                return True
    bb = board.GetBoardEdgesBoundingBox()
    c = shape.Centre() if hasattr(shape, 'Centre') else None
    return False


def main():
    board = pcbnew.LoadBoard(PCB)
    gnd = board.FindNet('/GND').GetNetCode()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    conn = board.GetConnectivity()
    want = set(a for a in sys.argv[1:])
    edge = board.GetBoardEdgesBoundingBox()
    added = 0
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() != gnd or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            key = '%s:%s' % (fp.GetReference(), pad.GetNumber())
            if want and key not in want:
                continue
            if not want:
                # connected to anything else on GND already (zone or track)? skip
                items = conn.GetConnectedItems(pad, [pcbnew.PCB_ZONE_T, pcbnew.PCB_TRACE_T, pcbnew.PCB_VIA_T])
                if len(items):
                    continue
            c = pad.GetPosition()
            done = False
            for r in (0.85, 1.05, 1.3, 1.6, 2.0):
                for k in range(24):
                    a = 2 * math.pi * k / 24
                    p = pcbnew.VECTOR2I(int(c.x + mm(r) * math.cos(a)), int(c.y + mm(r) * math.sin(a)))
                    if not (edge.GetLeft() + mm(0.8) < p.x < edge.GetRight() - mm(0.8) and
                            edge.GetTop() + mm(0.8) < p.y < edge.GetBottom() - mm(0.8)):
                        continue
                    via_shape = pcbnew.SHAPE_CIRCLE(p, VIA_R)
                    stub = pcbnew.SHAPE_SEGMENT(c, p, STUB_W)
                    if blocked(board, gnd, via_shape, (pcbnew.F_Cu, pcbnew.B_Cu)) or blocked(board, gnd, stub, (pcbnew.F_Cu,)):
                        continue
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(c); t.SetEnd(p); t.SetWidth(STUB_W); t.SetLayer(pcbnew.F_Cu); t.SetNetCode(gnd)
                    board.Add(t)
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(p); v.SetWidth(pcbnew.F_Cu, 2 * VIA_R); v.SetWidth(pcbnew.B_Cu, 2 * VIA_R); v.SetDrill(VIA_D)
                    v.SetNetCode(gnd)
                    board.Add(v)
                    added += 1
                    done = True
                    print('via for', key, 'at r=%.2f mm' % r)
                    break
                if done:
                    break
            if not done:
                print('NO SPOT for', key)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('added', added)


if __name__ == '__main__':
    main()
