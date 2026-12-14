#!/usr/bin/env python3
"""Firmware release + web-flasher plumbing (used by .github/workflows/firmware.yml and docs.yml).

  release.py collect <artifacts> <out> --tag TAG --repo OWNER/REPO
      Flatten the CI build artifacts (zigbee-<board>/, esphome-<board>/, zigbee-nrf-<variant>/) into <out>: the
      .factory.bin / .ota.bin / Zigbee .ota files (+ the nRF54LM20A .hex / DFU .zip), release.json (what was built;
      the nRF builds under "nrf_builds", not in the web flasher), zigbee-ota-index.json (Koenkk/zigbee-OTA format,
      urls to the release assets of TAG) and SHA256SUMS.
  release.py site <assets> <public/firmware>
      From a release's assets (as written by `collect`, e.g. `gh release download`): the ESP Web Tools manifests +
      images at <fw>/<board>/, index.json (what the web flasher offers) and zigbee/ota/index.json.
  release.py notes <TAG> [CHANGELOG.md]
      Print the CHANGELOG section for TAG (the GitHub Release body).

Web flasher contract (docs/src/components/Flasher.astro): <site>/firmware/index.json =
  {"builds": [{"fw", "board", "version", "chip", "built", "notes", "manifest"}...]} with each manifest at
  <site>/firmware/<fw>/<board>/manifest.json and its images beside it (GitHub release downloads have no CORS).
"""
import argparse
import datetime
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

CHIP = "ESP32-C6"
BOARDS = {
    "diy": "Hand-wired: XIAO ESP32-C6 + DRV8833 module, one string",
    "pcb": "String Light Driver PCB v0.3: two strings or one 3-wire string, boost, battery and USB sensing",
}
FW = {
    "zigbee": "Zigbee end device for ZHA / Zigbee2MQTT (low power, no Wi-Fi)",
    "esphome": "ESPHome over Wi-Fi (set Wi-Fi right after installing)",
}
TITLE = {"zigbee": "String Lights Zigbee", "esphome": "String Lights ESPHome"}
# Zigbee firmware for the Seeed XIAO nRF54LM20A (firmware/zigbee-nrf): flashed over USB-C (.hex), not the web flasher
NRF_BOARDS = {
    "diy": "Hand-wired: XIAO nRF54LM20A + DRV8833 module, one string",
    "pcb-v0.4": "String Light Driver PCB v0.4 (provisional pin map)",
    "pcb-fresh": "String Light Driver hardware-fresh board (TPS63070 light supply, per-output current sense)",
}
BOARD_TITLE = {"diy": "hand-wired", "pcb": "PCB v0.3"}


def sha(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def ota_header(path):
    """The Zigbee OTA header fields (ZCL spec 11.4.2)."""
    import struct
    b = open(path, "rb").read(56)
    magic, _hv, _hl, _fc, manuf, itype, fver, _zs, hstr, total = struct.unpack("<IHHHHHIH32sI", b)
    assert magic == 0x0BEEF11E, f"{path}: not a Zigbee OTA file"
    return {"manufacturerCode": manuf, "imageType": itype, "fileVersion": fver,
            "otaHeaderString": hstr.rstrip(b"\0").decode(), "fileSize": total}


def collect(args):
    src, out = Path(args.artifacts), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    builds = []
    for fw in FW:
        for board in BOARDS:
            d = src / f"{fw}-{board}"
            if not d.is_dir():
                sys.exit(f"missing build artifact {d}")
            factory = f"string-lights-{fw}-{board}.factory.bin"
            ota_bin = f"string-lights-{fw}-{board}.ota.bin"
            for name in (factory, ota_bin):
                shutil.copy(d / name, out / name)
            info = json.loads((d / "info.json").read_text())
            b = {"fw": fw, "board": board, "version": info["version"], "chip": CHIP, "factory": factory,
                 "ota": ota_bin, "notes": BOARDS[board]}
            if fw == "zigbee":
                shutil.copy(d / info["ota"], out / info["ota"])
                b["zigbee_ota"] = info["ota"]
                b["model"] = info.get("model") or {"diy": "StringLights-C6", "pcb": "StringLights-PCB"}[board]
            builds.append(b)
    nrf_builds = []
    for variant in NRF_BOARDS:
        d = src / f"zigbee-nrf-{variant}"
        if not d.is_dir():
            sys.exit(f"missing build artifact {d}")
        info = json.loads((d / "info.json").read_text())
        hexf, dfu = f"string-lights-zigbee-nrf-{variant}.hex", f"string-lights-zigbee-nrf-{variant}-dfu.zip"
        for name in (hexf, dfu, info["ota"]):
            shutil.copy(d / name, out / name)
        nrf_builds.append({"fw": "zigbee-nrf", "board": variant, "version": info["version"], "chip": "nRF54LM20A",
                           "hex": hexf, "dfu": dfu, "zigbee_ota": info["ota"], "model": info["model"],
                           "notes": NRF_BOARDS[variant]})
    built = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    rel = {"tag": args.tag, "repo": args.repo, "built": built, "builds": builds, "nrf_builds": nrf_builds}
    (out / "release.json").write_text(json.dumps(rel, indent=2) + "\n")
    # Koenkk/zigbee-OTA index entries (https://github.com/Koenkk/zigbee-OTA), urls = this release's assets
    idx = []
    for b in builds + nrf_builds:
        if "zigbee_ota" not in b:
            continue
        p = out / b["zigbee_ota"]
        h = ota_header(p)
        idx.append({
            "fileName": b["zigbee_ota"],
            "fileVersion": h["fileVersion"],
            "fileSize": p.stat().st_size,
            "url": f"https://github.com/{args.repo}/releases/download/{args.tag}/{b['zigbee_ota']}",
            "imageType": h["imageType"],
            "manufacturerCode": h["manufacturerCode"],
            "sha512": sha(p, "sha512"),
            "otaHeaderString": h["otaHeaderString"],
            # no modelId: devices paired before the 1.2.1 rename still report FairyLights-* in ZHA / Z2M, so the
            # entry matches on manufacturer code + image type + manufacturerName instead (all unchanged)
            "manufacturerName": ["mrdarrengriffin"],
            "releaseNotes": f"https://github.com/{args.repo}/releases/tag/{args.tag}",
        })
    (out / "zigbee-ota-index.json").write_text(json.dumps(idx, indent=2) + "\n")
    files = sorted(p.name for p in out.iterdir() if p.is_file() and p.name != "SHA256SUMS")
    (out / "SHA256SUMS").write_text("".join(f"{sha(out / n, 'sha256')}  {n}\n" for n in files))
    print("\n".join(files + ["SHA256SUMS"]))


def site(args):
    src, dst = Path(args.assets), Path(args.out)
    rel = json.loads((src / "release.json").read_text())
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    index = []
    for b in rel["builds"]:
        fw, board = b["fw"], b["board"]
        d = dst / fw / board
        d.mkdir(parents=True)
        shutil.copy(src / b["factory"], d / b["factory"])
        build = {"chipFamily": CHIP, "parts": [{"path": b["factory"], "offset": 0}]}
        manifest = {"name": f"{TITLE[fw]} ({BOARD_TITLE[board]})", "version": b["version"],
                    "new_install_prompt_erase": True}
        if fw == "esphome":
            # ESPHome images speak Improv serial: ESP Web Tools offers Wi-Fi setup right after installing, and
            # "Add to Home Assistant" afterwards. The C6 needs a few seconds (Wi-Fi + BLE) before Improv answers.
            manifest["home_assistant_domain"] = "esphome"
            manifest["new_install_improv_wait_time"] = 15
            shutil.copy(src / b["ota"], d / b["ota"])
            build["ota"] = {"path": b["ota"], "sha256": sha(src / b["ota"], "sha256"),
                            "summary": f"{TITLE[fw]} {b['version']}"}
        else:
            manifest["new_install_improv_wait_time"] = 0   # Zigbee: no Improv, don't wait for it
        manifest["builds"] = [build]
        (d / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        index.append({"fw": fw, "board": board, "version": b["version"], "chip": b["chip"], "built": rel["built"],
                      "notes": b["notes"], "manifest": f"{fw}/{board}/manifest.json",
                      "release": f"https://github.com/{rel['repo']}/releases/tag/{rel['tag']}"})
    (dst / "index.json").write_text(json.dumps({"tag": rel["tag"], "built": rel["built"], "builds": index},
                                               indent=2) + "\n")
    ota = dst / "zigbee" / "ota"
    ota.mkdir(parents=True, exist_ok=True)
    shutil.copy(src / "zigbee-ota-index.json", ota / "index.json")
    print(f"{dst}: {len(index)} builds from {rel['tag']}")


def notes(args):
    text = Path(args.changelog).read_text()
    m = re.search(rf"^## \[?{re.escape(args.tag)}\]?[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        sys.exit(f"{args.changelog}: no section for {args.tag}")
    print(m.group(1).strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("artifacts")
    c.add_argument("out")
    c.add_argument("--tag", required=True)
    c.add_argument("--repo", required=True)
    s = sub.add_parser("site")
    s.add_argument("assets")
    s.add_argument("out")
    n = sub.add_parser("notes")
    n.add_argument("tag")
    n.add_argument("changelog", nargs="?", default="CHANGELOG.md")
    args = ap.parse_args()
    {"collect": collect, "site": site, "notes": notes}[args.cmd](args)


if __name__ == "__main__":
    main()
