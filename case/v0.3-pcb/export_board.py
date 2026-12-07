#!/usr/bin/env python3
"""Writes board.json for case.scad from the board of record (KiCad 9 pcbnew Python) and KiCad's own 3D models.

2D positions (outline, holes, parts) come from hardware/v0.3/string-light-driver.silk.kicad_pcb via pcbnew. Heights come from
hardware/v0.3/renders/board-noxiao.glb (export.sh: KiCad library models only). The XIAO isn't in that GLB (Seeed's model
has no stated licence), so its USB-C numbers are relative to MOD1 and were measured once from Seeed's model:
XIAO_* below. All coordinates in board.json are mm, origin = the board's top-left corner, x right, y down (KiCad),
z up from the board's top surface.
Usage: python3 export_board.py   (writes board.json, and board.scad = the same numbers for OpenSCAD 2021, which can't
read JSON; case.scad includes board.scad)
"""
import json, os, struct
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.join(HERE, '..', '..', 'hardware', 'v0.3')
PCB = os.path.join(HW, 'string-light-driver.silk.kicad_pcb')
GLB = os.path.join(HW, 'renders', 'board-noxiao.glb')

# Seeed XIAO ESP32-C6 (measured from Seeed's STEP, MOD1 rotated 180 deg, USB-C to the left): relative to the MOD1
# origin in x/y and to the XIAO PCB underside in z. The XIAO PCB underside sits at MOD1's model z offset (11.0 mm:
# 8.5 mm sockets + 2.5 mm male-header plastic).
XIAO_USB_FACE_DX = -11.91          # USB-C shell face, 1.36 mm proud of the carrier's left edge
XIAO_USB_LEN = 7.40                # shell length into the XIAO
XIAO_USB_W = 8.94
XIAO_USB_Z = (1.74, 4.90)          # shell bottom/top above the XIAO PCB underside
XIAO_PCB = (20.95, 17.78, 1.5)     # x, y, thickness
XIAO_TOP = 4.90                    # tallest XIAO part above its underside (the USB-C shell)

mm = lambda v: v / 1e6


def glb_boxes(path):
    """{footprint ref: [(min xyz, max xyz) per primitive]} in KiCad board mm; GLB is metres, y up, z = board y."""
    raw = open(path, 'rb').read()
    jl = struct.unpack('<I', raw[12:16])[0]
    j = json.loads(raw[20:20 + jl])

    def mat(n):
        import math
        if 'matrix' in n:
            m = n['matrix']; return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
        t = n.get('translation', [0, 0, 0]); x, y, z, w = n.get('rotation', [0, 0, 0, 1]); s = n.get('scale', [1, 1, 1])
        R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        return [[R[r][c] * s[c] for c in range(3)] + [t[r]] for r in range(3)] + [[0, 0, 0, 1]]

    def mul(A, B):
        return [[sum(A[r][k] * B[k][c] for k in range(4)) for c in range(4)] for r in range(4)]

    out = {}

    def walk(i, P, ref):
        n = j['nodes'][i]; M = mul(P, mat(n)); name = n.get('name', '')
        ref = ref or (name if name and not name.startswith('=>') else None)
        if 'mesh' in n and ref:
            for pr in j['meshes'][n['mesh']]['primitives']:
                a = j['accessors'][pr['attributes']['POSITION']]
                pts = [[M[r][0] * x + M[r][1] * y + M[r][2] * z + M[r][3] for r in range(3)]
                       for x in (a['min'][0], a['max'][0]) for y in (a['min'][1], a['max'][1]) for z in (a['min'][2], a['max'][2])]
                lo = [min(p[k] for p in pts) * 1000 for k in range(3)]; hi = [max(p[k] for p in pts) * 1000 for k in range(3)]
                # -> board coords: x, y (= GLB z), z (= GLB y)
                out.setdefault(ref, []).append(((lo[0], lo[2], lo[1]), (hi[0], hi[2], hi[1])))
        for k in n.get('children', []):
            walk(k, M, ref)
    I = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    for r in j['scenes'][0]['nodes']:
        walk(r, I, None)
    return out


def bbox(boxes):
    return [min(b[0][k] for b in boxes) for k in range(3)], [max(b[1][k] for b in boxes) for k in range(3)]


def main():
    b = pcbnew.LoadBoard(PCB)
    e = b.GetBoardEdgesBoundingBox()
    X0, Y0, X1, Y1 = mm(e.GetX()), mm(e.GetY()), mm(e.GetRight()), mm(e.GetBottom())
    T = mm(b.GetDesignSettings().GetBoardThickness())
    # KiCad's edge bbox includes half the 0.05 mm Edge.Cuts line: snap to the drawn outline
    X0, Y0, X1, Y1 = [round(v, 1) for v in (X0, Y0, X1, Y1)]
    radius = max([mm(d.GetRadius()) for d in b.GetDrawings()
                  if d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_ARC] or [0])
    rel = lambda x, y: [round(x - X0, 3), round(y - Y0, 3)]
    fp = {f.GetReference(): f for f in b.GetFootprints()}
    pos = lambda r: (mm(fp[r].GetPosition().x), mm(fp[r].GetPosition().y))
    g = glb_boxes(GLB)
    top = T   # GLB z of the board's top surface (board underside at 0)
    zrel = lambda z: round(z - top, 3)

    d = {'_source': 'case/v0.3-pcb/export_board.py from hardware/v0.3/string-light-driver.silk.kicad_pcb + renders/board-noxiao.glb',
         'board': {'w': round(X1 - X0, 3), 'h': round(Y1 - Y0, 3), 't': T, 'corner_r': round(radius, 3)}}
    holes = []
    for r in sorted(x for x in fp if x.startswith('H')):
        p = list(fp[r].Pads())[0]
        holes.append({'ref': r, 'xy': rel(*pos(r)), 'd': round(mm(p.GetDrillSize().x), 3)})
    d['holes'] = holes
    # keep-out around each hole on the top side: nearest copper pad edge (a standoff must not touch it)
    for h in holes:
        hx, hy = h['xy'][0] + X0, h['xy'][1] + Y0
        near = 99
        for f in b.GetFootprints():
            if f.GetReference().startswith('H'):
                continue
            for p in f.Pads():
                bb = p.GetBoundingBox()
                dx = max(mm(bb.GetX()) - hx, 0, hx - mm(bb.GetRight())); dy = max(mm(bb.GetY()) - hy, 0, hy - mm(bb.GetBottom()))
                if p.IsOnLayer(pcbnew.F_Cu):
                    near = min(near, (dx * dx + dy * dy) ** .5)
        h['clear_r'] = round(near, 2)
    # XIAO + USB-C
    mx, my = pos('MOD1')
    zoff = fp['MOD1'].Models()[0].m_Offset.z if len(fp['MOD1'].Models()) else 11.0
    zoff = zoff or 11.0
    d['xiao'] = {'pcb_xy0': rel(mx - XIAO_PCB[0] / 2, my - XIAO_PCB[1] / 2), 'pcb': list(XIAO_PCB), 'z_under': zoff,
                 'z_top': round(zoff + XIAO_TOP, 3)}
    d['usb'] = {'face_x': round(mx + XIAO_USB_FACE_DX - X0, 3), 'len': XIAO_USB_LEN, 'y_c': round(my - Y0, 3),
                'w': XIAO_USB_W, 'z': [round(zoff + XIAO_USB_Z[0], 3), round(zoff + XIAO_USB_Z[1], 3)]}
    # slide switch actuator: the SW1 model parts past the board edge
    act = [bx for bx in g['SW1'] if bx[1][1] > Y1 - 0.05]
    lo, hi = bbox(act)
    swx = pos('SW1')[0]
    d['switch'] = {'ref': 'SW1', 'x_c': round(swx - X0, 3), 'act_x': [round(lo[0] - X0, 3), round(hi[0] - X0, 3)],
                   'act_tip_y': round(hi[1] - Y0, 3), 'act_z': [zrel(lo[2]), zrel(hi[2])], 'travel': 1.5,
                   '_note': 'actuator shown in one end position; MSK12C02 travel 1.5 mm (datasheet), toward +x'}
    d['leds'] = [{'ref': r, 'xy': rel(*pos(r)), 'name': n} for r, n in (('D2', 'STAT'), ('D3', 'CHG'))]
    lo, hi = bbox(g['J3'])
    d['j3'] = {'xy0': rel(lo[0], lo[1]), 'xy1': rel(hi[0], hi[1]), 'z_top': zrel(hi[2])}
    lo, hi = bbox(g['J4'] + g['J5'])
    face = [bx for bx in g['J4'] + g['J5'] if bx[1][0] > hi[0] - 0.05 and bx[0][0] > hi[0] - 2.6]
    flo, fhi = bbox(face)
    d['terminals'] = {'refs': ['J4', 'J5'], 'xy0': rel(lo[0], lo[1]), 'xy1': rel(hi[0], hi[1]), 'z_top': zrel(hi[2]),
                      'entry_z': [zrel(flo[2]), zrel(fhi[2])], 'entry_face_x': round(hi[0] - X0, 3)}
    below = min(bx[0][2] for k, v in g.items() for bx in v if k in fp)
    d['below'] = round(-below, 3)   # deepest THT pin under the board's underside
    tall = max(bx[1][2] for k, v in g.items() for bx in v if k in fp and k != 'MOD1')
    d['tallest_part'] = zrel(tall)
    json.dump(d, open(os.path.join(HERE, 'board.json'), 'w'), indent=1)
    write_scad(d)
    print(json.dumps(d, indent=1))


def write_scad(d):
    """board.json flattened to OpenSCAD variables: B_<path> = value (lists stay lists)."""
    lines = ['// GENERATED by export_board.py from board.json: do not edit. Board coords: origin = board top-left corner,',
             '// x right, y down (KiCad), z up from the board top surface; mm.']

    def emit(k, v):
        if isinstance(v, dict):
            for kk, vv in v.items():
                if not kk.startswith('_'):
                    emit(k + '_' + kk, vv)
        elif isinstance(v, list) and v and isinstance(v[0], dict):
            keys = [kk for kk in v[0] if not kk.startswith('_') and kk not in ('ref', 'name')]
            lines.append('%s = [%s];  // %s' % (k, ', '.join('[' + ', '.join(json.dumps(e[kk]) for kk in keys) + ']' for e in v),
                                              ', '.join(keys) + ' per ' + ', '.join(e.get('ref', '') for e in v)))
        elif isinstance(v, str):
            lines.append('%s = "%s";' % (k, v))
        else:
            lines.append('%s = %s;' % (k, json.dumps(v)))
    for k, v in d.items():
        if not k.startswith('_'):
            emit('B_' + k, v)
    open(os.path.join(HERE, 'board.scad'), 'w').write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
