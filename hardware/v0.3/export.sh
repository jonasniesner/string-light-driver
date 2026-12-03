#!/usr/bin/env bash
# Fab + review outputs for string-light-driver: Gerbers/drill/BOM/CPL for JLCPCB in fab/, renders + GLB in renders/.
# Board of record = the silk copy string-light-driver.silk.kicad_pcb (silk_pcb.py + j3_vertical.py + isen_h4.py; no font
# needed: labels use KiCad's stroke font, the product name is polygons). The plain string-light-driver.kicad_pcb is only
# its routing source.
# Usage: ./export.sh            (DRC report goes to drc.rpt)
set -euo pipefail
cd "$(dirname "$0")"
P=string-light-driver
B=$P.silk.kicad_pcb
mkdir -p fab/gerbers renders

# DRC with schematic parity: kicad-cli looks for <board name>.kicad_sch, so check a copy named like the schematic
D=$(mktemp -d); cp $B $D/$P.kicad_pcb; cp $P.silk.kicad_pro $D/$P.kicad_pro; cp $P.kicad_sch fp-lib-table sym-lib-table $D/
ln -s "$PWD/lib" $D/lib
kicad-cli pcb drc --severity-all --schematic-parity -o drc.rpt $D/$P.kicad_pcb | tail -1; rm -rf $D
# fab outputs only from a DRC-clean board (errors incl. unconnected items); renders/GLB/PDF are always made
FAB=1; grep -q '; error' drc.rpt && { echo "DRC has errors: skipping Gerbers/drill/BOM/CPL"; FAB=0; }
if [ $FAB = 1 ]; then

rm -f fab/gerbers/*
kicad-cli pcb export gerbers -o fab/gerbers/ \
  --layers F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask --use-drill-file-origin $B >/dev/null
kicad-cli pcb export drill -o fab/gerbers/ --format excellon --excellon-units mm \
  --excellon-separate-th --drill-origin plot $B >/dev/null
for f in fab/gerbers/$P.silk-*; do mv "$f" "${f/$P.silk-/$P-}"; done   # keep the JLC file names stable
rm -f fab/$P-gerbers.zip
python3 -c "import sys, zipfile, glob, os; z = zipfile.ZipFile(sys.argv[1], 'w', zipfile.ZIP_DEFLATED); [z.write(f, os.path.basename(f)) for f in sorted(glob.glob('fab/gerbers/*'))]" fab/$P-gerbers.zip

# CPL (JLC column names). Rotations are KiCad's: check them in JLC's placement preview.
kicad-cli pcb export pos -o fab/pos.csv --format csv --units mm --side both --exclude-dnp $B >/dev/null
python3 - <<'EOF'
import csv
rows = list(csv.DictReader(open('fab/pos.csv')))
with open('fab/%s-cpl.csv' % 'string-light-driver', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in rows:
        w.writerow([r['Ref'], r['PosX'] + 'mm', r['PosY'] + 'mm', 'Top' if r['Side'] == 'top' else 'Bottom', r['Rot']])
EOF
rm fab/pos.csv

# BOM (JLC columns) from the schematic
kicad-cli sch export bom -o fab/bom-raw.csv --fields 'Value,Reference,Footprint,LCSC' \
  --labels 'Comment,Designator,Footprint,LCSC Part #' --group-by 'Value,Footprint,LCSC' --ref-range-delimiter '' \
  --exclude-dnp $P.kicad_sch >/dev/null
python3 - <<'EOF'
import csv
rows = [r for r in csv.DictReader(open('fab/bom-raw.csv')) if r['LCSC Part #']]
with open('fab/string-light-driver-bom.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['Comment', 'Designator', 'Footprint', 'LCSC Part #']); w.writeheader()
    for r in rows:
        r['Footprint'] = r['Footprint'].split(':')[-1]; w.writerow(r)
EOF
rm fab/bom-raw.csv
fi

# 3D: renders (transparent, trimmed: board-*.png; these use Seeed's XIAO model if lib/3d has it) + GLBs: board.glb with
# a generic XIAO stand-in, board-noxiao.glb with the bare sockets
R="--width 2400 --height 1500 --quality high --background transparent"
T=$(mktemp -d); cp $P.silk.kicad_pro $T/$P.kicad_pro; ln -s "$PWD/lib" $T/lib
python3 -c "import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); b.FindFootprintByReference('MOD1').Models().clear(); pcbnew.SaveBoard(sys.argv[2], b)" \
  $B $T/$P.kicad_pcb 2>/dev/null
NX=$T/$P.kicad_pcb
# for the GLB: MOD1 keeps only the XIAO's male headers (KiCad models); Seeed's XIAO (no stated licence) never goes in a
# published GLB: xiao_standin.py adds a generic stand-in at the same place instead
mkdir -p $T/h; cp $P.silk.kicad_pro $T/h/$P.kicad_pro; ln -s "$PWD/lib" $T/h/lib
python3 -c "
import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); ms=b.FindFootprintByReference('MOD1').Models()
keep=[m for m in ms if 'XIAO' not in m.m_Filename]; ms.clear(); [ms.append(m) for m in keep]; pcbnew.SaveBoard(sys.argv[2], b)" \
  $B $T/h/$P.kicad_pcb 2>/dev/null
kicad-cli pcb render $R --side top --zoom 1.25 -o renders/board-top.png $B >/dev/null
kicad-cli pcb render $R --side top --zoom 1.25 -o renders/board-top-noxiao.png $NX >/dev/null
kicad-cli pcb render $R --side bottom --zoom 1.25 -o renders/board-bottom.png $B >/dev/null
kicad-cli pcb render $R --side top --rotate '320,0,330' --perspective --zoom 0.9 -o renders/board-iso.png $B >/dev/null
for f in renders/board-top.png renders/board-top-noxiao.png renders/board-bottom.png renders/board-iso.png; do
  convert "$f" -trim +repage "$f"; done
G="-f --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask --subst-models"
kicad-cli pcb export glb $G -o $T/hdr.glb $T/h/$P.kicad_pcb >/dev/null
python3 xiao_standin.py $T/hdr.glb renders/board.glb
kicad-cli pcb export glb $G -o renders/board-noxiao.glb $NX >/dev/null
rm -rf $T
kicad-cli sch export pdf -o schematic.pdf $P.kicad_sch >/dev/null

ls -la renders
