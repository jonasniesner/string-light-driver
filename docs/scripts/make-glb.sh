#!/usr/bin/env bash
# Web GLBs for the site from hardware/renders/board-noxiao.glb and board.glb (made by hardware/export.sh):
# opaque black mask, then Draco-compressed. --instance false: model-viewer frames GPU-instanced meshes wrongly.
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d)
for pair in "board-noxiao:board" "board:board-xiao"; do
  src=${pair%%:*}; dst=${pair##*:}
  python3 scripts/glb_blackmask.py ../hardware/renders/$src.glb $T/$src.glb
  npx -y @gltf-transform/cli@4.5.1 optimize $T/$src.glb public/3d/$dst.glb --compress draco --instance false \
    --texture-compress false --simplify-error 0.0005
done
# the case preview (case/pcb/make_glb.py: case + board, lid lifted; needs openscad)
python3 ../case/pcb/make_glb.py >/dev/null
python3 scripts/glb_blackmask.py ../case/pcb/case.glb $T/case.glb && rm ../case/pcb/case.glb
npx -y @gltf-transform/cli@4.5.1 optimize $T/case.glb public/3d/case.glb --compress draco --instance false \
  --texture-compress false --simplify-error 0.0005
rm -rf $T
