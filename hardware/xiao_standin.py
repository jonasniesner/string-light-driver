#!/usr/bin/env python3
"""Adds a generic XIAO stand-in (plain board, USB-C shell, module can) to a KiCad GLB of this board.

Seeed's XIAO 3D model has no stated licence, so the published GLBs never contain it. export.sh exports the board with
MOD1 reduced to the XIAO's two male headers (KiCad library models), then this script adds three boxes at the XIAO's
real position and height (measured from Seeed's model: PCB 11.0-12.5 mm above the carrier, USB-C 12.74-15.9 mm,
face 1.36 mm proud of the left edge). Usage: xiao_standin.py in.glb out.glb
"""
import json, struct, sys

TOP = 1.6   # carrier top surface (GLB y, mm)
# (name, x0, x1, y0, y1 above the carrier top, z0, z1 (= board y), RGBA, metallic, roughness); board coords in mm
BOXES = [
    ('xiao-pcb', 100.01, 120.96, 11.0, 12.5, 106.11, 123.89, (0.05, 0.06, 0.07, 1), 0.0, 0.8),
    ('xiao-usb-c', 98.64, 106.04, 12.74, 15.9, 110.53, 119.47, (0.75, 0.75, 0.76, 1), 1.0, 0.35),
    ('xiao-module', 108.5, 118.5, 12.5, 13.3, 108.6, 121.4, (0.62, 0.63, 0.65, 1), 0.9, 0.45),
]


def box(x0, x1, y0, y1, z0, z1):
    """24 vertices (flat normals) + 36 indices of an axis-aligned box, in metres."""
    pos, nor, idx = [], [], []
    faces = [((1, 0, 0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
             ((-1, 0, 0), [(x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (x0, y0, z0)]),
             ((0, 1, 0), [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)]),
             ((0, -1, 0), [(x0, y0, z1), (x0, y0, z0), (x1, y0, z0), (x1, y0, z1)]),
             ((0, 0, 1), [(x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (x0, y0, z1)]),
             ((0, 0, -1), [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)])]
    for n, quad in faces:
        b = len(pos)
        pos += [tuple(c / 1000 for c in p) for p in quad]; nor += [n] * 4
        idx += [b, b + 1, b + 2, b, b + 2, b + 3]
    return pos, nor, idx


def main(src, dst):
    raw = open(src, 'rb').read()
    jl = struct.unpack('<I', raw[12:16])[0]
    j = json.loads(raw[20:20 + jl])
    bl = struct.unpack('<I', raw[20 + jl:24 + jl])[0]
    binbuf = bytearray(raw[28 + jl:28 + jl + bl])
    j.setdefault('bufferViews', []); j.setdefault('accessors', []); j.setdefault('meshes', []); j.setdefault('materials', [])
    root = j['scenes'][0]['nodes']
    for name, x0, x1, y0, y1, z0, z1, rgba, met, rough in BOXES:
        pos, nor, idx = box(x0, x1, TOP + y0, TOP + y1, z0, z1)
        acc = []
        for data, fmt, comp, typ, target in ((pos, '<3f', 5126, 'VEC3', 34962), (nor, '<3f', 5126, 'VEC3', 34962),
                                             (idx, '<H', 5123, 'SCALAR', 34963)):
            while len(binbuf) % 4:
                binbuf.append(0)
            off = len(binbuf)
            for d in data:
                binbuf += struct.pack(fmt, *(d if isinstance(d, tuple) else (d,)))
            j['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(binbuf) - off, 'target': target})
            a = {'bufferView': len(j['bufferViews']) - 1, 'componentType': comp, 'count': len(data), 'type': typ}
            if typ == 'VEC3' and data is pos:
                a['min'] = [min(p[i] for p in pos) for i in range(3)]; a['max'] = [max(p[i] for p in pos) for i in range(3)]
            j['accessors'].append(a); acc.append(len(j['accessors']) - 1)
        j['materials'].append({'name': name, 'pbrMetallicRoughness': {'baseColorFactor': list(rgba), 'metallicFactor': met,
                                                                      'roughnessFactor': rough}})
        j['meshes'].append({'name': name, 'primitives': [{'attributes': {'POSITION': acc[0], 'NORMAL': acc[1]},
                                                          'indices': acc[2], 'material': len(j['materials']) - 1}]})
        j['nodes'].append({'name': name, 'mesh': len(j['meshes']) - 1})
        root.append(len(j['nodes']) - 1)
    while len(binbuf) % 4:
        binbuf.append(0)
    j['buffers'][0]['byteLength'] = len(binbuf)
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binbuf))
    out += struct.pack('<I', len(js)) + b'JSON' + js + struct.pack('<I', len(binbuf)) + b'BIN\x00' + bytes(binbuf)
    open(dst, 'wb').write(out)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
