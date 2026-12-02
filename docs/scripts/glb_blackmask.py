# Make the KiCad GLB's translucent solder mask (the only BLEND material) an opaque matte black, like the real board.
import json, struct, sys
b = open(sys.argv[1], 'rb').read()
l = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + l]); rest = b[20 + l:]
for m in j['materials']:
    if m.get('alphaMode') == 'BLEND':
        m['alphaMode'] = 'OPAQUE'; p = m.setdefault('pbrMetallicRoughness', {})
        p['baseColorFactor'] = [0.012, 0.012, 0.013, 1.0]; p['roughnessFactor'] = 0.75; p['metallicFactor'] = 0.0
js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + len(rest)) + struct.pack('<I', len(js)) + b'JSON' + js + rest
open(sys.argv[2], 'wb').write(out)
