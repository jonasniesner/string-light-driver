#!/usr/bin/env bash
# Build the Zigbee fairy-lights firmware and write the flasher images to dist/:
#   dist/fairy-lights-zigbee.factory.bin  merged bootloader + partition table + app, flash at 0x0 (ESP Web Tools)
#   dist/fairy-lights-zigbee.ota.bin      the app image alone (0x20000), for esptool app-only updates
#   dist/fairy-lights-zigbee-<ver>.ota    Zigbee OTA file (manufacturer code / image type / file version from
#                                         main/version.h) for ZHA's local OTA provider (README "OTA")
# Needs ESP-IDF v5.5 at $IDF_PATH or ~/esp/esp-idf (README.md "Build").
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v idf.py >/dev/null; then
  # shellcheck disable=SC1091
  . "${IDF_PATH:-$HOME/esp/esp-idf}/export.sh" >/dev/null
fi
[ -f sdkconfig ] || idf.py set-target esp32c6
idf.py build
mkdir -p dist
idf.py merge-bin -o "$PWD/dist/fairy-lights-zigbee.factory.bin"
cp build/fairy-lights-zigbee.bin dist/fairy-lights-zigbee.ota.bin
# Zigbee OTA file: 56-byte OTA header + one Upgrade Image sub-element (tag 0x0000) holding the app image
rm -f dist/*.ota
python3 - main/version.h build/fairy-lights-zigbee.bin dist <<'PY'
import re, struct, sys
h = open(sys.argv[1]).read()
v = lambda k: int(re.search(rf"#define {k}\s+(0x[0-9A-Fa-f]+)", h).group(1), 16)
ver = re.search(r'#define FW_VERSION_STR\s+"([^"]+)"', h).group(1)
app = open(sys.argv[2], "rb").read()
elem = struct.pack("<HI", 0x0000, len(app)) + app
hdr_len = 56
hdr = struct.pack("<IHHHHHIH32sI", 0x0BEEF11E, 0x0100, hdr_len, 0, v("FW_OTA_MANUF_CODE"), v("FW_OTA_IMAGE_TYPE"),
                  v("FW_OTA_FILE_VERSION"), 0x0002, f"FairyLights-C6 {ver}".encode().ljust(32, b"\0"),
                  hdr_len + len(elem))
assert len(hdr) == hdr_len
out = f"{sys.argv[3]}/fairy-lights-zigbee-{ver}.ota"
open(out, "wb").write(hdr + elem)
print(f"{out}: manuf 0x{v('FW_OTA_MANUF_CODE'):04X} type 0x{v('FW_OTA_IMAGE_TYPE'):04X} "
      f"version 0x{v('FW_OTA_FILE_VERSION'):08X} {len(hdr) + len(elem)} bytes")
PY
ls -l dist
