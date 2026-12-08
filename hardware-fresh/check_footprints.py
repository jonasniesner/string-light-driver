"""Every component has a footprint that exists, and every connected symbol pin has a pad with that number."""
import os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sexp
V = sexp.val
HERE = os.path.dirname(os.path.abspath(__file__))
LIBS = {'fresh': os.path.join(HERE, 'lib', 'fresh.pretty')}
SYS = '/usr/share/kicad/footprints'
net = os.path.join(tempfile.mkdtemp(), 'n.net')
subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', net,
                os.path.join(HERE, 'string-light-driver-fresh.kicad_sch')], check=True, capture_output=True)
root = sexp.parse(open(net).read())[0]
kids = lambda n, k: [c for c in n if isinstance(c, list) and c and V(c[0]) == k]
fps, pins = {}, {}
for c in kids(kids(root, 'components')[0], 'comp'):
    ref = V(kids(c, 'ref')[0][1]); fp = kids(c, 'footprint')
    fps[ref] = V(fp[0][1]) if fp else ''
for n in kids(kids(root, 'nets')[0], 'net'):
    for nd in kids(n, 'node'):
        pins.setdefault(V(kids(nd, 'ref')[0][1]), set()).add(V(kids(nd, 'pin')[0][1]))
bad = 0
for ref in sorted(fps):
    fp = fps[ref]
    if not fp:
        print('NO FOOTPRINT', ref); bad += 1; continue
    lib, name = fp.split(':')
    path = os.path.join(LIBS.get(lib, os.path.join(SYS, lib + '.pretty')), name + '.kicad_mod')
    if not os.path.exists(path):
        print('MISSING', ref, fp); bad += 1; continue
    pads = set(re.findall(r'\(pad "([^"]*)"', open(path).read()))
    miss = sorted(pins.get(ref, set()) - pads)
    if miss:
        print('PIN WITHOUT PAD', ref, fp, miss); bad += 1
    extra = sorted(p for p in pads - pins.get(ref, set()) if p)
    print(f'{ref:6} {fp:70} pads {len(pads):3}  unused pads {extra if extra else "-"}')
print('footprint check:', len(fps), 'parts,', bad, 'problems')
sys.exit(1 if bad else 0)
