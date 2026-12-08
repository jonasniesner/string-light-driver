"""Silkscreen labels and fiducials (Fable review): test-point names, J4 pin names, J3 polarity, board name + revision,
three F-side fiducials. Each label goes to the first candidate spot whose text box is clear of exposed copper (pads),
vias, holes, the board edge and the other silk; fiducials to the free spot nearest to three far-apart targets.
Run before finish_pcb.py (its stitching keeps out of the fiducial courtyards). Idempotent:
    python3 silk_fid.py --clear     (own process: removes what an earlier run added)
    python3 silk_fid.py
    python3 silk_fid.py --fab-note  (only the J4 wire-entry note on F.Fab)
"""
import sys, math, pcbnew

PCB = 'string-light-driver-fresh.kicad_pcb'
O = 100.0; W, H = 60.0, 24.0
mm = pcbnew.FromMM
TAG = 'silk_fid'                                   # kept in each added text's / fiducial's "Note"-less marker: see is_ours
BOARD_NAME = ('STRING LIGHT DRIVER', 'fresh-1  XIAO nRF54LM20A')
J4_NAMES = {'1': 'A1', '2': 'A2', '3': 'B2', '4': 'B1'}
# assembly drawing only (F.Fab): J4 is near-symmetric and hand-inserted; its wire entry faces the right board edge
J4_FAB = (('WIRE ENTRY', 55.6, 10.6), ('TO EDGE  >', 55.6, 11.5))
# test-point labels checked by hand (x, y, rotation); others: first clean spot around the pad
LABEL_AT = {'TP4': (2.2, 2.8, 90), 'TP1': (4.7, 3.2, 90), 'TP2': (7.2, 3.6, 90), 'TP3': (2.2, 16.4, 90), 'TP5': (4.7, 16.0, 90),
            'TP9': (7.2, 15.77, 90), 'TP11': (19.1, 9.9, 0), 'TP6': (19.5, 19.3, 0), 'TP10': (25.8, 21.75, 0),
            'TP7': (47.85, 10.6, 0), 'TP8': (30.75, 8.45, 0)}
FID_TARGETS = [(1.5, 22.5), (58.5, 22.5), (45.0, 0.8)]   # the XIAO courtyard fills the left half
FID_LIB = '/usr/share/kicad/footprints/Fiducial.pretty'


def P(x, y):
    return pcbnew.VECTOR2I(mm(x + O), mm(y + O))


def ours(text):
    return text in OURS


OURS = set(BOARD_NAME) | set(J4_NAMES.values()) | {'+', '-'} | {t for t, *_ in J4_FAB}


def clear():
    b = pcbnew.LoadBoard(PCB)
    kill = [d for d in b.GetDrawings() if d.GetClass() == 'PCB_TEXT' and ours(d.GetText())]
    kill += [f for f in b.GetFootprints() if f.GetReference().startswith('FID')]
    for k in kill:
        b.Remove(k)
    pcbnew.SaveBoard(PCB, b); print('cleared', len(kill))


def main():
    b = pcbnew.LoadBoard(PCB)
    fps = list(b.GetFootprints())
    pads = [p for f in fps for p in f.Pads()]
    vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
    stitch = lambda v: v.GetNetname() == 'GND' and not v.IsLocked()   # finish_pcb re-lays these anyway
    placed = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for f in fps:                                   # existing footprint silk
        for g in f.GraphicalItems():
            if g.GetLayer() in placed:
                placed[g.GetLayer()].append(g.GetBoundingBox())

    def box_ok(bb, silk, silk_ok=False):
        cu = pcbnew.B_Cu if silk == pcbnew.B_SilkS else pcbnew.F_Cu
        x0, y0, x1, y1 = (pcbnew.ToMM(v) - O for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
        if x0 < 0.3 or y0 < 0.3 or x1 > W - 0.3 or y1 > H - 0.3:
            return False
        big = pcbnew.BOX2I(bb.GetOrigin(), bb.GetSize()); big.Inflate(mm(0.15))
        poly = pcbnew.SHAPE_RECT(big.GetOrigin(), big.GetWidth(), big.GetHeight())
        for p in pads:
            if p.IsOnLayer(cu) and p.GetEffectiveShape(cu).Collide(poly, 0):
                return False
            if p.HasHole() and p.GetEffectiveHoleShape().Collide(poly, mm(0.2)):
                return False
        for v in vias:                              # vias are tented: silk may cross the ring, not the drill
            if v.GetEffectiveHoleShape().Collide(poly, mm(0.1)):
                return False
        for o in placed[silk] if not silk_ok else placed[silk][n_fp[silk]:]:   # silk_ok: may cross part outlines
            if o.Intersects(big):
                return False
        return True

    n_fp = {k: len(v) for k, v in placed.items()}

    def text(s, x, y, silk, h=0.8, th=0.15, rot=0):
        t = pcbnew.PCB_TEXT(b)
        t.SetText(s); t.SetLayer(silk); t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(th))
        t.SetMirrored(silk == pcbnew.B_SilkS); t.SetTextAngleDegrees(rot); t.SetPosition(P(x, y))
        return t

    def place(s, cands, silk, silk_ok=False, **kw):
        for x, y, *r in cands:
            t = text(s, x, y, silk, rot=r[0] if r else 0, **kw)
            bb = t.GetBoundingBox()
            if box_ok(bb, silk, silk_ok):
                b.Add(t); placed[silk].append(bb); return (x, y)
        print('NO SPOT for', s); return None

    def around(x, y, d, w):            # candidate centres beside a pad: below, above, right, left, then rotated
        c = []
        for k in (1.0, 1.3):
            c += [(x, y + d * k), (x, y - d * k), (x + w / 2 + d * k, y), (x - w / 2 - d * k, y)]
        c += [(x, y + d / 2 + w / 2, 90), (x, y - d / 2 - w / 2, 90)]
        for k in (1.6, 2.0, 2.6):
            c += [(x, y + d * k), (x, y - d * k), (x + w / 2 + d * k, y), (x - w / 2 - d * k, y)]
        return c

    # J4 pin names on B, beside each pin (the block body covers the top side)
    j4 = b.FindFootprintByReference('J4')
    for p in j4.Pads():
        x, y = (pcbnew.ToMM(c) - O for c in (p.GetPosition().x, p.GetPosition().y))
        print('J4', J4_NAMES[p.GetNumber()], 'at', place(J4_NAMES[p.GetNumber()], [(x - 2.4, y), (x - 2.8, y), (x - 2.4, y + 0.6)], pcbnew.B_SilkS))
    # test points: show the Value field (signal name) on B silk instead of a new text
    for f in fps:
        if not f.GetReference().startswith('TP'):
            continue
        v = f.Value(); name = v.GetText(); x, y = (pcbnew.ToMM(c) - O for c in (f.GetPosition().x, f.GetPosition().y))
        w = len(name) * 0.75
        ok = False
        for cx, cy, *r in ([LABEL_AT[f.GetReference()]] if f.GetReference() in LABEL_AT else []) + around(x, y, 1.6, w):
            v.SetLayer(pcbnew.B_SilkS); v.SetVisible(True); v.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
            v.SetTextThickness(mm(0.15)); v.SetMirrored(True); v.SetTextAngleDegrees(r[0] if r else 0)
            v.SetPosition(P(cx, cy))
            bb = v.GetBoundingBox()
            if box_ok(bb, pcbnew.B_SilkS):
                placed[pcbnew.B_SilkS].append(bb); ok = True; print(f.GetReference(), name, 'at', cx, cy); break
        if not ok:
            v.SetVisible(False); print('NO SPOT for', f.GetReference(), name)

    # J3 polarity on F, under each pin
    j3 = b.FindFootprintByReference('J3')
    for p in j3.Pads():
        if not p.GetNetname():
            continue
        s = '+' if 'BAT_RAW' in p.GetNetname() else '-'; sg = 1 if s == '-' else -1   # outside each pin
        x, y = (pcbnew.ToMM(c) - O for c in (p.GetPosition().x, p.GetPosition().y))
        print('J3', s, 'at', place(s, [(x + sg * dx, y + dy) for dx, dy in ((1.4, 0), (1.35, 1.41), (1.35, 1.51))], pcbnew.F_SilkS, silk_ok=True))
    # board name + revision on B: scan for the first spot that takes both lines
    done = False
    for y in [i * 0.25 for i in range(8, 80)]:
        for x in [i * 0.5 for i in range(16, 100)]:
            t1 = text(BOARD_NAME[0], x, y, pcbnew.B_SilkS, h=1.0, th=0.18)
            t2 = text(BOARD_NAME[1], x, y + 1.4, pcbnew.B_SilkS, h=0.8, th=0.15)
            if box_ok(t1.GetBoundingBox(), pcbnew.B_SilkS) and box_ok(t2.GetBoundingBox(), pcbnew.B_SilkS):
                b.Add(t1); b.Add(t2); placed[pcbnew.B_SilkS] += [t1.GetBoundingBox(), t2.GetBoundingBox()]
                print('name at', x, y); done = True; break
        if done:
            break
    if not done:
        print('NO SPOT for board name')

    # fiducials (F): 1 mm copper, 2 mm mask, courtyard r 1.25 free of courtyards, copper and the edge
    for f in fps:
        f.BuildCourtyardCaches()
    tracks = [t for t in b.GetTracks() if t.GetClass() != 'PCB_VIA']
    used = []
    for i, (tx, ty) in enumerate(FID_TARGETS):
        best = None
        for yy in [j * 0.1 for j in range(14, int((H - 1.4) * 10) + 1)]:
            for xx in [j * 0.1 for j in range(14, int((W - 1.4) * 10) + 1)]:
                d = math.hypot(xx - tx, yy - ty)
                if best and d >= best[0]:
                    continue
                c = P(xx, yy); circ = pcbnew.SHAPE_CIRCLE(c, mm(1.25))
                if any(math.hypot(xx - ux, yy - uy) < 3 for ux, uy in used):
                    continue
                if any(f.GetCourtyard(pcbnew.F_CrtYd).Collide(circ, 0) for f in fps if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount()):
                    continue
                if any(p.IsOnLayer(pcbnew.F_Cu) and p.GetEffectiveShape(pcbnew.F_Cu).Collide(circ, mm(0.1)) for p in pads):
                    continue
                if any(t.IsOnLayer(pcbnew.F_Cu) and t.GetEffectiveShape().Collide(circ, mm(0.1)) for t in tracks):
                    continue
                if any((v.GetPosition() - c).EuclideanNorm() < mm(1.25 + 0.4) for v in vias if not stitch(v)):
                    continue
                best = (d, xx, yy)
        if not best:
            print('NO SPOT for fiducial', i + 1); continue
        fp = pcbnew.FootprintLoad(FID_LIB, 'Fiducial_1mm_Mask2mm')
        fp.SetReference('FID%d' % (i + 1)); fp.Reference().SetLayer(pcbnew.F_Fab); fp.SetValue('Fiducial')
        b.Add(fp); fp.SetPosition(P(best[1], best[2])); used.append((best[1], best[2]))
        print('FID%d at %.1f %.1f' % (i + 1, best[1], best[2]))
    fab_note(b)
    pcbnew.SaveBoard(PCB, b)


def fab_note(b):
    have = {d.GetText() for d in b.GetDrawings() if d.GetClass() == 'PCB_TEXT'}
    for s, x, y in J4_FAB:
        if s not in have:
            t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(pcbnew.F_Fab)
            t.SetTextSize(pcbnew.VECTOR2I(mm(0.7), mm(0.7))); t.SetTextThickness(mm(0.12)); t.SetPosition(P(x, y)); b.Add(t)


if __name__ == '__main__':
    if '--fab-note' in sys.argv:                    # J4 note alone, on a board that already has the silk
        b = pcbnew.LoadBoard(PCB); fab_note(b); pcbnew.SaveBoard(PCB, b)
    else:
        clear() if '--clear' in sys.argv else main()
