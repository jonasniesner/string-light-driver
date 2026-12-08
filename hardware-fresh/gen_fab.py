"""Seeed Fusion files into fab/: Gerber zip (+ drills), BOM (Seeed SKU / MPN), centroid, assembly drawing.
    python3 gen_fab.py
Board origin: KiCad (100, 100) mm = top-left corner of the 60 x 24 mm board; the centroid uses the bottom-left corner, Y up."""
import csv, glob, os, re, subprocess, sys, tempfile, zipfile
import pcbnew

PCB, SCH, OUT = 'string-light-driver-fresh.kicad_pcb', 'string-light-driver-fresh.kicad_sch', 'fab'
BASE = 'string-light-driver-fresh'
PDF = os.path.join(OUT, BASE + '-assembly-top.pdf')
X0, Y1 = 100.0, 124.0
INNER = {'.g1': '.gl2', '.g2': '.gl3'}               # In1.Cu = layer 2 (GND), In2.Cu = layer 3
ASCII = {'\u00b5': 'u', '\u03a9': 'R', '\u00b0': 'deg', '\u00b1': '+/-', '\u2013': '-', '\u2014': '-', '\u2264': '<=', '\u2265': '>=', '\u00d7': 'x', '\u2192': '->'}
NOTE_ADD = {'J4': 'insert with the wire entry toward the board edge (see assembly drawing); hand / selective solder after reflow, no wave'}
MPN_NOTE = {'302012041': '16 V X5R (Taiyo Yuden EMK316BBJ476ML-T); VM up to 7.3 V'}   # rating not in the Value column
GERBER_LAYERS = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts'


def run(*a):
    subprocess.run(a, check=True, capture_output=True)


def gerbers():
    g = os.path.join(OUT, 'gerber'); os.makedirs(g, exist_ok=True)
    for f in glob.glob(g + '/*'):
        os.remove(f)
    run('kicad-cli', 'pcb', 'export', 'gerbers', '--layers', GERBER_LAYERS, '--subtract-soldermask', '--check-zones', '-o', g + '/', PCB)
    for f in glob.glob(g + '/*'):                    # Protel names: inner layers .GL2/.GL3 (KiCad writes .g1/.g2)
        stem, ext = os.path.splitext(f)
        if ext in INNER:
            os.rename(f, stem + INNER[ext])
        elif ext == '.gbrjob':                       # keep the job file's paths in step
            t = open(f).read()
            for a, b in INNER.items():
                t = t.replace('_Cu' + a + '"', '_Cu' + b + '"')
            open(f, 'w').write(t)
    run('kicad-cli', 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th', '-o', g + '/', PCB)
    with zipfile.ZipFile(os.path.join(OUT, BASE + '-gerber.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(glob.glob(g + '/*')) + [PDF]:      # no designators on the silk: Seeed wants the drawing in the zip
            z.write(f, os.path.basename(f))


def ascii_(v):
    for a, b in ASCII.items():
        v = v.replace(a, b)
    assert v.isascii(), v
    return v


def expand(s):
    r = []
    for part in s.replace('?', '').split(','):
        m = re.fullmatch(r'([A-Z]+)(\d+)-[A-Z]+(\d+)', part)
        r += [f'{m[1]}{i}' for i in range(int(m[2]), int(m[3]) + 1)] if m else [part]
    return r


def bom():
    raw = tempfile.mktemp(suffix='.csv')
    run('kicad-cli', 'sch', 'export', 'bom', '--fields', 'Reference,Value,Footprint,MPN,Note', '--labels', 'Refs,Value,Footprint,MPN,Note',
        '--group-by', 'Value,Footprint,MPN', '--exclude-dnp', '-o', raw, SCH)
    out = []
    for r in csv.DictReader(open(raw, encoding='utf-8')):
        if not r['MPN']:
            continue                                     # mounting holes
        refs = expand(r['Refs']); note = r['Note']
        src = 'ShenZhen OPL' if 'ShenZhen OPL' in note else ('Seeed (XIAO)' if refs == ['MOD1'] else ('Seeed OPL' if r['MPN'].isdigit() else ''))
        note = '; '.join(x for x in [note.replace('ShenZhen OPL; ', '').replace('ShenZhen OPL', '')] + [NOTE_ADD[d] for d in refs if d in NOTE_ADD] + [MPN_NOTE.get(r['MPN'], '')] if x)
        out.append({'Designator': ','.join(refs), 'Manufacturer Part Number or Seeed SKU': r['MPN'], 'Qty': len(refs),
                    'Value': r['Value'], 'Package': r['Footprint'].split(':')[1], 'Source': src,
                    'Note': note})
    for r in out:                                    # plain ASCII for Seeed's tools
        for k, v in r.items():
            if isinstance(v, str):
                r[k] = ascii_(v)
    with open(os.path.join(OUT, BASE + '-bom.csv'), 'w', newline='', encoding='ascii') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    return {d for r in out for d in r['Designator'].split(',')}


def centroid(refs):
    b = pcbnew.LoadBoard(PCB); rows = []
    for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
        if f.GetReference() in refs:
            p = f.GetPosition()
            rows.append([f.GetReference(), f'{pcbnew.ToMM(p.x) - X0:.3f}', f'{Y1 - pcbnew.ToMM(p.y):.3f}',
                         'Bottom' if f.IsFlipped() else 'Top', f'{f.GetOrientationDegrees() % 360:.1f}', ascii_(f.GetValue())])
    missing = refs - {r[0] for r in rows}
    assert not missing, missing
    with open(os.path.join(OUT, BASE + '-centroid.csv'), 'w', newline='', encoding='ascii') as fh:
        w = csv.writer(fh); w.writerow(['Designator', 'Mid X(mm)', 'Mid Y(mm)', 'Layer', 'Rotation', 'Comment']); w.writerows(rows)
    return len(rows)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    run('kicad-cli', 'pcb', 'export', 'pdf', '--layers', 'F.Fab,F.Silkscreen,Edge.Cuts', '--mode-single', '-o', PDF, PCB)
    gerbers()
    refs = bom()
    n = centroid(refs)
    print(f'fab/: gerber zip, BOM ({len(refs)} placements), centroid ({n}), assembly drawing')
