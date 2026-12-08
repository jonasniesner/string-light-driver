#!/usr/bin/env python3
"""Export KiCad's netlist of the generated schematic and compare it, pin by pin, with the SPEC tables in gen_sch.py."""
import collections
import os
import subprocess
import sys
import tempfile

import gen_sch
import sexp

HERE = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(tempfile.mkdtemp(), 'net.net')
subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', out,
                os.path.join(HERE, gen_sch.PROJECT + '.kicad_sch')], check=True, capture_output=True)
tree = sexp.parse(open(out).read())[0]
got = []
for sec in tree:
    if isinstance(sec, list) and sec and sec[0] == 'nets':
        for net in sec[1:]:
            name = next(sexp.val(c[1]) for c in net if isinstance(c, list) and c[0] == 'name')
            nodes = frozenset((sexp.val(c[1][1]), sexp.val(c[2][1])) for c in net if isinstance(c, list) and c[0] == 'node')
            got.append((name, nodes))
want = collections.defaultdict(set)
for sh in gen_sch.SHEETS.values():
    for ref, lib, val, fp, nets, mpn, note in sh['parts']:
        for pin, net in nets.items():
            if net:
                want[net].add((ref, pin))
want_sets = {frozenset(v): k for k, v in want.items()}
got_sets = {nodes: name for name, nodes in got if not (len(nodes) == 1 and name.startswith('unconnected'))}
bad = 0
for s_, k in want_sets.items():
    if s_ not in got_sets:
        bad += 1
        best = max(got_sets, key=lambda g: len(g & s_))
        print('MISMATCH %-10s want %s\n           got  %s (%s)' % (k, sorted(s_), sorted(best), got_sets[best]))
for g_, name in got_sets.items():
    if g_ not in want_sets:
        bad += 1
        print('EXTRA net %s: %s' % (name, sorted(g_)))
print('netlist check: %d spec nets, %d KiCad nets, %d problems' % (len(want_sets), len(got_sets), bad))
sys.exit(1 if bad else 0)
