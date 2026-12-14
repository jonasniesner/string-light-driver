#!/usr/bin/env bash
# Build the nRF54LM20A Zigbee firmware for one board variant and collect the images in dist/<variant>/:
#   string-lights-zigbee-nrf-<variant>.hex          MCUboot + app, merged: flash over USB-C (README "Flash")
#   string-lights-zigbee-nrf-<variant>-dfu.zip      DFU package (signed app), for nrfutil / mcumgr
#   string-lights-zigbee-nrf-<variant>-<ver>.ota    Zigbee OTA file for ZHA / Z2M (README "OTA")
#   info.json                                       version + OTA header fields (release workflow)
# Usage: ./build.sh [diy|pcb-v0.4|pcb-fresh|all] [--low-power]   Needs ZEPHYR_BASE (a workspace from setup.sh) and the
# NCS v3.4.2 toolchain on PATH (README "Toolchain").
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
variant="${1:-diy}"
shift || true
extra=""
for a in "$@"; do [ "$a" = --low-power ] && extra="overlay-low-power.conf"; done
if [ "$variant" = all ]; then "$0" diy "$@"; "$0" pcb-v0.4 "$@"; exec "$0" pcb-fresh "$@"; fi
[ -f "$here/variants/$variant.conf" ] || { echo "usage: $0 [diy|pcb-v0.4|pcb-fresh|all] [--low-power]" >&2; exit 2; }
: "${ZEPHYR_BASE:?set ZEPHYR_BASE to <workspace>/zephyr (setup.sh)}"
b="$here/build-$variant"
conf="variants/$variant.conf${extra:+;$extra}"
west build -p auto -b xiao_nrf54lm20a/nrf54lm20a/cpuapp -d "$b" "$here" -- \
  -DBOARD_ROOT="$here" -DEXTRA_CONF_FILE="$conf" -DEXTRA_DTC_OVERLAY_FILE="variants/$variant.overlay"
out="$here/dist/$variant"
rm -rf "$out"; mkdir -p "$out"
app="$(basename "$here")"   # sysbuild names the application image after its directory
python3 "$ZEPHYR_BASE/scripts/build/mergehex.py" -o "$out/string-lights-zigbee-nrf-$variant.hex" \
  "$b/mcuboot/zephyr/zephyr.hex" "$b/$app/zephyr/zephyr.signed.hex"
[ -f "$b/dfu_application.zip" ] && cp "$b/dfu_application.zip" "$out/string-lights-zigbee-nrf-$variant-dfu.zip"
python3 - "$b" "$out" "$variant" <<'PY'
import glob, json, os, re, shutil, struct, sys
b, out, variant = sys.argv[1:]
ota = [f for f in glob.glob(f"{b}/*.zigbee") if not f.endswith("_legacy.zigbee")]
assert len(ota) == 1, f"expected one .zigbee OTA file in {b}, got {ota}"
data = open(ota[0], "rb").read()
magic, hver, hlen, fc, manuf, itype, fver = struct.unpack_from("<IHHHHHI", data)
assert magic == 0x0BEEF11E, "not a Zigbee OTA file"
v = dict(re.findall(r"(VERSION_MAJOR|VERSION_MINOR|PATCHLEVEL)\s*=\s*(\d+)", open(os.path.join(os.path.dirname(b), "VERSION")).read()))
ver = f"{v['VERSION_MAJOR']}.{v['VERSION_MINOR']}.{v['PATCHLEVEL']}"
name = f"string-lights-zigbee-nrf-{variant}-{ver}.ota"
shutil.copy(ota[0], f"{out}/{name}")
model = {"diy": "StringLights-nRF", "pcb-v0.4": "StringLights-nRF-PCB", "pcb-fresh": "StringLights-nRF-Fresh"}[variant]
json.dump({"version": ver, "board": f"nrf-{variant}", "manufacturerCode": manuf, "imageType": itype,
           "fileVersion": fver, "ota": name, "model": model}, open(f"{out}/info.json", "w"), indent=2)
print(f"{name}: manuf 0x{manuf:04X} type 0x{itype:04X} version 0x{fver:08X} {len(data)} bytes")
PY
ls -l "$out"
