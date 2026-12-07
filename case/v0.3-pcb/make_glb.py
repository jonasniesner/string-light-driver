#!/usr/bin/env python3
"""Site preview: the case (base, LiPo, lid) merged with the board GLB (generic XIAO stand-in), lid + board lifted.

Usage: python3 make_glb.py [lift_mm]   -> case.glb (uncompressed; docs/scripts/make-glb.sh Draco-compresses it for the site)
Needs openscad. The case parts are exported in KiCad's frame (case.scad part=base_k/lid_k/battery_k) and mapped like
KiCad's own GLB export: x -> x, KiCad y -> glTF z, height -> glTF y, mm -> m, board top at 1.6 mm.
"""
import json, os, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_GLB = os.path.join(HERE, '..', '..', 'hardware', 'v0.3', 'renders', 'board.glb')
LIFT = float(sys.argv[1]) if len(sys.argv) > 1 else 28.0
X0, Y0, TOP = 100.0, 100.0, 1.6    # board top-left corner in KiCad coords, board top surface height
PARTS = [('case-base', 'base_k', (0.035, 0.035, 0.038, 1), 0.0), ('case-lipo', 'battery_k', (0.55, 0.57, 0.6, 1), 0.0),
         ('case-lid', 'lid_k', (0.045, 0.045, 0.05, 1), LIFT)]


def stl_tris(path):
    v = [tuple(map(float, m)) for m in re.findall(r'vertex\s+(\S+)\s+(\S+)\s+(\S+)', open(path).read())]
    return [v[i:i + 3] for i in range(0, len(v), 3)]


def main():
    raw = open(BOARD_GLB, 'rb').read()
    jl = struct.unpack('<I', raw[12:16])[0]
    j = json.loads(raw[20:20 + jl])
    bl = struct.unpack('<I', raw[20 + jl:24 + jl])[0]
    buf = bytearray(raw[28 + jl:28 + jl + bl])
    # lift the whole board (it hangs from the lid)
    j['nodes'].append({'name': 'pcb', 'children': list(j['scenes'][0]['nodes']), 'translation': [0, LIFT / 1000, 0]})
    j['scenes'][0]['nodes'] = [len(j['nodes']) - 1]
    tmp = tempfile.mkdtemp()
    for name, part, rgba, lift in PARTS:
        stl = os.path.join(tmp, part + '.stl')
        subprocess.run(['openscad', '-D', 'part="%s"' % part, '-o', stl, os.path.join(HERE, 'case.scad')],
                       check=True, capture_output=True)
        pos, nor = [], []
        for a, b, c in stl_tris(stl):
            # KiCad (x, y down, z up) -> glTF (x, y up, z): a reflection, so swap winding
            P = [((X0 + p[0]) / 1000, (TOP + p[2] + lift) / 1000, (Y0 + p[1]) / 1000) for p in (a, c, b)]
            u = [P[1][k] - P[0][k] for k in range(3)]; w = [P[2][k] - P[0][k] for k in range(3)]
            n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
            L = sum(x * x for x in n) ** .5 or 1
            pos += P; nor += [tuple(x / L for x in n)] * 3
        acc = []
        for data, target in ((pos, 34962), (nor, 34962)):
            while len(buf) % 4:
                buf.append(0)
            off = len(buf)
            for d in data:
                buf += struct.pack('<3f', *d)
            j['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(buf) - off, 'target': target})
            a = {'bufferView': len(j['bufferViews']) - 1, 'componentType': 5126, 'count': len(data), 'type': 'VEC3'}
            if data is pos:
                a['min'] = [min(p[k] for p in pos) for k in range(3)]; a['max'] = [max(p[k] for p in pos) for k in range(3)]
            j['accessors'].append(a); acc.append(len(j['accessors']) - 1)
        j['materials'].append({'name': name, 'pbrMetallicRoughness': {'baseColorFactor': list(rgba), 'metallicFactor': 0.0,
                                                                      'roughnessFactor': 0.72}})
        j['meshes'].append({'name': name, 'primitives': [{'attributes': {'POSITION': acc[0], 'NORMAL': acc[1]},
                                                          'material': len(j['materials']) - 1}]})
        j['nodes'].append({'name': name, 'mesh': len(j['meshes']) - 1})
        j['scenes'][0]['nodes'].append(len(j['nodes']) - 1)
    while len(buf) % 4:
        buf.append(0)
    j['buffers'][0]['byteLength'] = len(buf)
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(buf))
    out += struct.pack('<I', len(js)) + b'JSON' + js + struct.pack('<I', len(buf)) + b'BIN\x00' + bytes(buf)
    open(os.path.join(HERE, 'case.glb'), 'wb').write(out)
    print('case.glb', len(out) // 1024, 'KiB')


if __name__ == '__main__':
    main()
