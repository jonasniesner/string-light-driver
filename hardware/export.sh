#!/usr/bin/env bash
# v0.4 fab + review outputs. Board of record = string-light-driver.silk.kicad_pcb (silk_pcb.py on the routed
# string-light-driver.kicad_pcb). DRC with schematic parity -> drc.rpt; Gerbers/drill/JLC BOM+CPL -> fab/ (only from a
# DRC-clean board); renders + GLB -> renders/; schematic.pdf.   Usage: ./export.sh   (exit 1 if DRC is not clean)
set -euo pipefail
cd "$(dirname "$0")"
P=string-light-driver
B=$P.silk.kicad_pcb
mkdir -p fab/gerbers renders

# DRC with schematic parity: kicad-cli looks for <board name>.kicad_sch, so check a copy named like the schematic
D=$(mktemp -d); cp $B $D/$P.kicad_pcb; cp $P.silk.kicad_pro $D/$P.kicad_pro; cp $P.kicad_sch fp-lib-table sym-lib-table $D/
ln -s "$PWD/lib" $D/lib
kicad-cli pcb drc --severity-all --schematic-parity -o drc.rpt $D/$P.kicad_pcb | tail -1; rm -rf $D
CLEAN=1; grep '^\[' drc.rpt | grep -qv -e '^\[lib_footprint_issues\]' -e '^\[lib_footprint_mismatch\]' && CLEAN=0
grep -E '^\*\* Found' drc.rpt || true
if [ $CLEAN = 1 ]; then
  rm -f fab/gerbers/*
  kicad-cli pcb export gerbers -o fab/gerbers/ \
    --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
    --subtract-soldermask --use-drill-file-origin $B >/dev/null
  kicad-cli pcb export drill -o fab/gerbers/ --format excellon --excellon-units mm \
    --excellon-separate-th --drill-origin plot $B >/dev/null
  for f in fab/gerbers/$P.silk-*; do mv "$f" "${f/$P.silk-/$P-}"; done   # keep the JLC file names stable
  rm -f fab/$P-gerbers.zip
  python3 -c "import sys, zipfile, glob, os; z = zipfile.ZipFile(sys.argv[1], 'w', zipfile.ZIP_DEFLATED); [z.write(f, os.path.basename(f)) for f in sorted(glob.glob('fab/gerbers/*'))]" fab/$P-gerbers.zip
  # CPL (JLC column names). Rotations are KiCad's: check them in JLC's placement preview. MOD1 (the XIAO) is not
  # placed by JLC (no LCSC stock): it is excluded from the BOM, so JLC skips it; place it by hand or via Seeed Fusion.
  kicad-cli pcb export pos -o fab/pos.csv --format csv --units mm --side both --exclude-dnp $B >/dev/null
  python3 - <<'PY'
import csv
rows = list(csv.DictReader(open('fab/pos.csv')))
with open('fab/string-light-driver-cpl.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in rows:
        w.writerow([r['Ref'], r['PosX'] + 'mm', r['PosY'] + 'mm', 'Top' if r['Side'] == 'top' else 'Bottom', r['Rot']])
PY
  rm fab/pos.csv
  kicad-cli sch export bom -o fab/bom-raw.csv --fields 'Value,Reference,Footprint,LCSC' \
    --labels 'Comment,Designator,Footprint,LCSC Part #' --group-by 'Value,Footprint,LCSC' --ref-range-delimiter '' \
    --exclude-dnp $P.kicad_sch >/dev/null
  python3 - <<'PY'
import csv
rows = [r for r in csv.DictReader(open('fab/bom-raw.csv')) if r['LCSC Part #']]
with open('fab/string-light-driver-bom.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['Comment', 'Designator', 'Footprint', 'LCSC Part #']); w.writeheader()
    for r in rows:
        r['Footprint'] = r['Footprint'].split(':')[-1]; w.writerow(r)
PY
  rm fab/bom-raw.csv
else
  echo "DRC not clean: skipping Gerbers/drill/BOM/CPL"
fi

if [ "${FAB_ONLY:-0}" = 1 ]; then [ $CLEAN = 1 ]; exit; fi
# renders (transparent, trimmed) with the generic XIAO stand-in, + GLB
R="--width 2400 --height 1200 --quality high --background transparent"
kicad-cli pcb render $R --side top --zoom 1.2 -o renders/board-top.png $B >/dev/null
kicad-cli pcb render $R --side bottom --zoom 1.2 -o renders/board-bottom.png $B >/dev/null
kicad-cli pcb render $R --side top --rotate '320,0,330' --perspective --zoom 0.9 -o renders/board-iso.png $B >/dev/null
T=$(mktemp -d); cp $P.silk.kicad_pro $T/$P.kicad_pro; ln -s "$PWD/lib" $T/lib
python3 -c "import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); b.FindFootprintByReference('MOD1').Models().clear(); pcbnew.SaveBoard(sys.argv[2], b)" \
  $B $T/$P.kicad_pcb 2>/dev/null
kicad-cli pcb render $R --side top --zoom 1.2 -o renders/board-top-noxiao.png $T/$P.kicad_pcb >/dev/null
for f in renders/board-top.png renders/board-top-noxiao.png renders/board-bottom.png renders/board-iso.png; do
  convert "$f" -trim +repage "$f"; done
G="-f --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask --subst-models"
kicad-cli pcb export glb $G -o renders/board.glb $B >/dev/null
kicad-cli pcb export glb $G -o renders/board-noxiao.glb $T/$P.kicad_pcb >/dev/null
rm -rf $T
kicad-cli sch export pdf -o schematic.pdf $P.kicad_sch >/dev/null
pdftoppm -r 110 -png -singlefile schematic.pdf renders/schematic
for f in ovp hbridge_ilimit stock_vs_board; do cp sim/plots/$f.png renders/sim-${f//_/-}.png; done
cp sim/plots/boost89.png renders/sim-boost.png   # TPS61089 (v0.4); sim/plots/boost.png is the old TPS61023 run
ls renders
[ $CLEAN = 1 ]
