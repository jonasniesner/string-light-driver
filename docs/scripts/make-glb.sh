#!/usr/bin/env bash
# Regenerates public/3d/board.glb from the board of record (without the XIAO model, which isn't in the repo),
# Draco-compressed. Needs kicad-cli 9 with pcbnew Python and Node (npx). Greybeard must be installed (hardware/fonts).
set -euo pipefail
cd "$(dirname "$0")/../../hardware"
P=fairy-light-driver; T=$(mktemp -d)
cp $P.silk.kicad_pro $T/$P.kicad_pro; ln -s "$PWD/lib" $T/lib
python3 -c "import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); b.FindFootprintByReference('MOD1').Models().clear(); pcbnew.SaveBoard(sys.argv[2], b)" \
  $P.silk.kicad_pcb $T/$P.kicad_pcb
kicad-cli pcb export glb -f -o $T/board.glb --include-tracks --include-pads --include-zones --include-silkscreen \
  --include-soldermask --subst-models $T/$P.kicad_pcb
python3 ../docs/scripts/glb_blackmask.py $T/board.glb $T/black.glb   # opaque black mask, like the real board
# --instance false: model-viewer frames GPU-instanced meshes wrongly
npx -y @gltf-transform/cli@4.5.1 optimize $T/black.glb ../docs/public/3d/board.glb --compress draco --instance false \
  --texture-compress false --simplify-error 0.0005
rm -rf $T
