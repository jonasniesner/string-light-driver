# 3D models

`XIAO_ESP32C6_Model` (the 3D-only XIAO footprint) points at `XIAO_ESP32C6_Seeed_v1.0.stpZ` in this folder. It is not
in the repo because Seeed's model has no stated licence. Get the XIAO ESP32-C6 KiCad/STEP files from Seeed's wiki
(XIAO ESP32C6 page, "Resources"), export or rename the board STEP to `XIAO_ESP32C6_Seeed_v1.0.stpZ` (a gzipped STEP;
a plain `.step` works too if you edit the path in the footprint) and drop it here. Without it the board opens and
exports fine; only the 3D view and renders lose the XIAO.

All other 3D models come from KiCad's own library (`${KICAD9_3DMODEL_DIR}`).
