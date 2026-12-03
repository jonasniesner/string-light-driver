#!/usr/bin/env bash
# Create (or update) a west workspace for this app from west.yml: the Zigbee add-on + the pinned nRF Connect SDK.
# Usage: ./setup.sh [workspace dir]   (default $NCS_WS or ~/ncs-sld). Needs west on PATH (the NCS v3.4.2 toolchain:
# `nrfutil sdk-manager toolchain launch --ncs-version v3.4.2 --shell`, or `pip install west`).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
ws="${1:-${NCS_WS:-$HOME/ncs-sld}}"
mkdir -p "$ws/manifest"
cp "$here/west.yml" "$ws/manifest/west.yml"
cd "$ws"
[ -d .west ] || west init -l manifest
west update --narrow -o=--depth=1
west zephyr-export >/dev/null
echo "Workspace ready: $ws  (build: ZEPHYR_BASE=$ws/zephyr $here/build.sh diy)"
