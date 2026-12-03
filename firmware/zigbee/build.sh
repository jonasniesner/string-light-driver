#!/usr/bin/env bash
# Build the Zigbee string-lights firmware for one board and write the images to dist/<board>/:
#   string-lights-zigbee-<board>.factory.bin   merged bootloader + partition table + app, flash at 0x0 (ESP Web Tools)
#   string-lights-zigbee-<board>.ota.bin       the app image alone (0x20000), for esptool app-only updates
#   string-lights-zigbee-<board>-<ver>.ota     Zigbee OTA file (manufacturer code / image type / file version from
#                                             main/version.h) for ZHA / Z2M local OTA (README "OTA")
#   info.json                                 version, OTA header fields (used by the release workflow)
# Usage: ./build.sh [diy|pcb|all]   (default diy). Needs ESP-IDF v5.5.1 at $IDF_PATH or ~/esp/esp-idf (README "Build").
set -euo pipefail
cd "$(dirname "$0")"
board="${1:-diy}"
if [ "$board" = all ]; then "$0" diy; exec "$0" pcb; fi
case "$board" in diy|pcb) ;; *) echo "usage: $0 [diy|pcb|all]" >&2; exit 2 ;; esac
if ! command -v idf.py >/dev/null; then
  # shellcheck disable=SC1091
  . "${IDF_PATH:-$HOME/esp/esp-idf}/export.sh" >/dev/null
fi
b="build-$board"
idf.py -B "$b" -D SDKCONFIG="$b/sdkconfig" -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.board.$board" \
  -D IDF_TARGET=esp32c6 build
out="dist/$board"
rm -rf "$out"; mkdir -p "$out"
idf.py -B "$b" -D SDKCONFIG="$b/sdkconfig" merge-bin -o "$PWD/$out/string-lights-zigbee-$board.factory.bin"
cp "$b/string-lights-zigbee.bin" "$out/string-lights-zigbee-$board.ota.bin"
# Zigbee OTA file: 56-byte OTA header + one Upgrade Image sub-element (tag 0x0000) holding the app image
python3 - main/version.h "$b/string-lights-zigbee.bin" "$out" "$board" <<'PY'
import json, re, struct, sys
h = open(sys.argv[1]).read()
v = lambda k: int(re.search(rf"#define {k}\s+(0x[0-9A-Fa-f]+)", h).group(1), 16)
ver = re.search(r'#define FW_VERSION_STR\s+"([^"]+)"', h).group(1)
board = sys.argv[4]
itype = v(f"FW_OTA_IMAGE_TYPE_{board.upper()}")
app = open(sys.argv[2], "rb").read()
elem = struct.pack("<HI", 0x0000, len(app)) + app
hdr_len = 56
hdr = struct.pack("<IHHHHHIH32sI", 0x0BEEF11E, 0x0100, hdr_len, 0, v("FW_OTA_MANUF_CODE"), itype,
                  v("FW_OTA_FILE_VERSION"), 0x0002, f"StringLights-{board} {ver}".encode().ljust(32, b"\0"),
                  hdr_len + len(elem))
assert len(hdr) == hdr_len
name = f"string-lights-zigbee-{board}-{ver}.ota"
open(f"{sys.argv[3]}/{name}", "wb").write(hdr + elem)
json.dump({"version": ver, "board": board, "manufacturerCode": v("FW_OTA_MANUF_CODE"), "imageType": itype,
           "fileVersion": v("FW_OTA_FILE_VERSION"), "ota": name,
           "model": {"diy": "StringLights-C6", "pcb": "StringLights-PCB"}[board]}, open(f"{sys.argv[3]}/info.json", "w"), indent=2)
print(f"{name}: manuf 0x{v('FW_OTA_MANUF_CODE'):04X} type 0x{itype:04X} "
      f"version 0x{v('FW_OTA_FILE_VERSION'):08X} {len(hdr) + len(elem)} bytes")
PY
ls -l "$out"
