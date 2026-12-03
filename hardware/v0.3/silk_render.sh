#!/usr/bin/env bash
# Renders of the silkscreen copy (black mask) for review: renders/silk-*.png.
# Usage: ./silk_render.sh [board.kicad_pcb] [name-prefix]     (default: string-light-driver.silk.kicad_pcb, "silk")
set -euo pipefail
cd "$(dirname "$0")"
B=${1:-string-light-driver.silk.kicad_pcb}; N=${2:-silk}
OUT=renders; mkdir -p $OUT
R="--width 2400 --height 1500 --quality high --background opaque --floor"
T=$(mktemp -d); cp "${B%.kicad_pcb}.kicad_pro" $T/b.kicad_pro; ln -s "$PWD/lib" $T/lib
python3 -c "import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); b.FindFootprintByReference('MOD1').Models().clear(); pcbnew.SaveBoard(sys.argv[2], b)" \
  "$B" $T/b.kicad_pcb 2>/dev/null
kicad-cli pcb render $R --side top --zoom 1.25 -o $OUT/$N-top.png "$B" >/dev/null
kicad-cli pcb render $R --side top --zoom 1.25 -o $OUT/$N-top-noxiao.png $T/b.kicad_pcb >/dev/null
kicad-cli pcb render $R --side bottom --zoom 1.25 -o $OUT/$N-bottom.png "$B" >/dev/null
kicad-cli pcb render $R --side top --rotate '320,0,330' --perspective --zoom 0.9 -o $OUT/$N-iso.png "$B" >/dev/null
rm -rf $T; ls $OUT
