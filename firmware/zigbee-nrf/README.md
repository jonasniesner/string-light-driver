# String lights: Zigbee firmware for the XIAO nRF54LM20A

Zigbee firmware for the String Light Driver on a **Seeed XIAO nRF54LM20A** (nRF Connect SDK + Nordic's Zigbee R23
add-on). Same behaviour as the ESP32-C6 build in `../zigbee/` (dimmable light, 2 s fades, 24 effects, effect speed,
auto-off, identify / join = 3 flashes, Sleepy End Device, Zigbee OTA), plus the XIAO's **nPM1300** PMIC (battery
voltage, state of charge from the nRF Fuel Gauge, charging, USB-C input limit) and an optional on-device **dusk
mode** for USB-C solar panels.

**Status:** v1.3.0 (`VERSION`). Builds and passes its unit tests in CI; **not yet run on hardware**. The `pcb-v0.4`
pin map follows the final v0.4 `hardware/DESIGN.md` "Pin map" (see Boards).

## Zigbee on the nRF54LM20A
Supported: Nordic's **Zigbee R23 add-on v2.0.0** (ZBOSS 5.0.5.2) supports the nRF54LM20A and pins **nRF Connect SDK
v3.4.2** (`west.yml`). The add-on ships the nRF54LM20 DK as its reference board; the XIAO nRF54LM20A is not in NCS
v3.4.2's Zephyr tree yet, so `boards/seeed/xiao_nrf54lm20a/` carries Seeed's board definition (Apache-2.0, from
[Seeed-Studio/platform-seeedboards](https://github.com/Seeed-Studio/platform-seeedboards) `zephyr/nrf` at c9082e1b, unmodified, made for NCS
v3.3) and every build passes `BOARD_ROOT` (build.sh does). When an NCS release includes the board, drop the copy.

## Boards
One source, a devicetree overlay + a Kconfig fragment per board variant (`variants/<variant>.overlay|.conf`). The
pins are a devicetree node (`sld`, binding `dts/bindings/sld,string-light-driver.yaml`): a new pin map is an overlay
edit, no code change.

| Variant | Hardware | Outputs | Model id / OTA image type |
|---|---|---|---|
| `diy` | Hand-wired XIAO nRF54LM20A + DRV8833 breakout, same XIAO pads as the C6 DIY build | 1 | `StringLights-nRF` / 0x0F11 |
| `pcb-v0.4` | The v0.4 carrier (two strings or one 3-wire string, boost, PAIR + POWER buttons, NTC, nFAULT) | 2 | `StringLights-nRF-PCB` / 0x0F12 |

**`diy` pins:** D0 (P1.00) = AIN1, PWM (pwm21 OUT0); D1 (P1.31) = AIN2, held low; D2 (P1.30) = EEP / nSLEEP.

**`pcb-v0.4` pins** (`hardware/DESIGN.md` "Pin map", 60 x 24 mm strip; the pin map is the same as the 58 x 36 mm square): D0 = PAIR button, D1 = status LED,
D2 = BOOST_EN (boost-input load switch), D3/D4 = AIN1/AIN2, D6/D5 = BIN1/BIN2 (pwm21 OUT0-1 / OUT2-3), D7 = POWER button
sense, D8 (A6) = cell NTC, **D9 = LIGHT VOLTAGE switch sense** (pull-up, low = 6.3 V; an input only, so no firmware path can
select 6.3 V: the switch's other pole sets the boost), **D10 (A4) = ISNS** (boost-input current, 2 V/A), D20 (P0.01) =
nFAULT, D21 (P0.02) = nSLEEP, **D22 (P0.03) = BST_ON** (TPS61089 enable, its own GPIO), D25 (P3.09) = NTC_EN. The
XIAO's I2C / UART / SPI peripherals on those pads are disabled in the overlay.

The OTA image types differ per variant (and from the ESP32-C6 builds' 0x0F01/0x0F02), so an update never crosses
boards or chips.

## Toolchain
nRF Connect SDK **v3.4.2** toolchain + a west workspace from `west.yml` (the Zigbee add-on v2.0.0 and only the NCS
modules this app needs, ~1.7 GB):
```bash
nrfutil install sdk-manager
nrfutil sdk-manager toolchain install --ncs-version v3.4.2
eval "$(nrfutil sdk-manager toolchain env --ncs-version v3.4.2 --as-script sh)"   # west, cmake, Zephyr SDK on PATH
./setup.sh ~/ncs-sld          # west init + update from west.yml
```
CI uses Nordic's pinned image `ghcr.io/nrfconnect/sdk-nrf-toolchain:v3.4.2` with the same `setup.sh`.

## Build
```bash
export ZEPHYR_BASE=~/ncs-sld/zephyr
./build.sh diy                # or pcb-v0.4, or all; add --low-power for a build without the UART console
```
`dist/<variant>/`:
- `string-lights-zigbee-nrf-<variant>.hex`: MCUboot + the signed app, merged: what you flash over USB-C.
- `string-lights-zigbee-nrf-<variant>-dfu.zip`: the signed app as an nRF DFU package (nrfutil / mcumgr).
- `string-lights-zigbee-nrf-<variant>-<version>.ota`: the **Zigbee OTA file** (manufacturer code 0x127F, the
  variant's image type, file version 0xMMmmpp00 from `VERSION`), made by the add-on from the multi-image DFU package.
- `info.json`: version + OTA header fields (release workflow).

Images are signed with MCUboot's default development key (fine for a hobby device: anyone can make an image this
bootloader accepts). For your own key set `SB_CONFIG_BOOT_SIGNATURE_KEY_FILE`, and keep it: OTA images must be
signed with the key of the bootloader on the device.

Options (Kconfig, `Kconfig`; set them in `variants/<variant>.conf` or with `-- -DCONFIG_...` on `west build`): sleepy
on/off, poll intervals, max duty, PWM Hz, fade time, sensing period, fuel gauge on/off and battery model, USB-C input
limit, dusk confirm minutes.

## Tests
Hardware-independent logic lives in `lib/` (no Zephyr, no ZBOSS) and is unit-tested with **ztest on native_sim**:
effects engine (`fx`), fades / the string type x light voltage cap matrix / gamma / identify timing (`light`),
auto-off (`autooff`), battery %, the low-battery cut-off and ship mode (`battery`), USB-C input limit settings, wiring
routing (`route`), dusk mode (`dusk`), fault back-off, NTC charging window and the fuel-gauge string current
(`protect`), driver power sequencing and the 1.0 A input budget (`drive`), and the Zigbee attribute mapping (`zattr`: endpoint layout, Analog Output ranges and rounding). `sample.yaml` adds build
tests of every variant (with and without the console). Run everything with twister:
```bash
west twister -T . --board-root boards -x BOARD_ROOT=$PWD --disable-warnings-as-errors \
  -p native_sim/native/64 -p xiao_nrf54lm20a/nrf54lm20a/cpuapp
```
(`--disable-warnings-as-errors`: the Zigbee add-on v2.0.0 has an unused variable that twister's -Werror trips on.)

## Flash (USB-C)
The XIAO nRF54LM20A (v1.0) has an onboard SAMD11 CMSIS-DAP debugger on its USB-C; the full .hex (MCUboot + app)
goes on with OpenOCD or pyOCD. Flashing rewrites the whole RRAM: **it forgets the Zigbee network**, re-pair afterwards.
- **OpenOCD (tested, Windows, 2026-12-07):** use the board's OpenOCD config, which enables RRAM writes before loading
  (`boards/seeed/xiao_nrf54lm20a/support/openocd.cfg`, proc `nrf54lm20a-load`). With
  [xPack OpenOCD](https://github.com/xpack-dev-tools/openocd-xpack/releases) 0.12.0-7 (forward slashes in paths):
  ```
  openocd -f <path>/openocd.cfg -c "init" -c "reset halt" -c "nrf54lm20a-load <path>/string-lights-zigbee-nrf-diy.hex" -c "verify_image <path>/string-lights-zigbee-nrf-diy.hex" -c "reset run" -c "exit"
  ```
  Success = `verified <n> bytes`. Locked chip: `-c "init" -c "nrf54l_mass_erase" -c "exit"`, then flash again.
- **west** (from a build): `west flash -d build-diy --runner openocd` (uses the same board config).
- **pyOCD does not work** on this board (0.46.1): it erases, then times out on `flash program page` at 0x0 because it
  doesn't enable RRAM writes.
- **XIAO nRF54LM20A v2.0** (no SAMD11, native USB): Seeed's board has an MCUboot USB loader instead; this build is
  for v1.0 and is untested on v2.0.
- Console: uart20, 115200 baud, on the debugger's USB serial port (off in `--low-power` builds).

## Pairing in ZHA / Zigbee2MQTT
- Not joined: it searches by itself (network steering, the add-on's retry schedule) and the **blue LED blinks** (and
  the status LED on the PCB). HA: Settings > Devices & services > Zigbee > **Add device**. LED off once joined.
- Shows as **mrdarrengriffin StringLights-nRF** (or `StringLights-nRF-PCB`); on a successful join the string
  **flashes 3 times**, then stays off.
- **Re-pair / factory reset:** hold the PAIR button (`diy`: the XIAO's user button) **5 s** (LED flickers): it
  leaves the network, forgets it and pairs again. **Short press** (< 1.5 s) toggles the light. Removing it in ZHA
  also resets it.
- **POWER** (`pcb-v0.4`): hold **3 s** = off (nPM1300 ship mode, ~1.9 µA in total, estimated: hardware/SPEC.md section 8); press it (or plug in USB)
  to start again (a cold boot: the network and settings are kept).
- Zigbee2MQTT has no converter for it yet: the light works through Z2M's generic dimmable-light support; the
  Analog Outputs need an external converter.

## What ZHA shows
The prebuilt ZBOSS library allows **8 endpoints** (`ZB_MAX_EP_NUMBER`), so several clusters share an endpoint (ZHA
makes one entity per cluster). The OTA Upgrade client sits on endpoint 1 (it would otherwise take an endpoint of its
own; `src/zigbee.c` uses the Zigbee FOTA library's attribute list).

| Entity | Endpoint / cluster | Notes |
|---|---|---|
| Light | ep 1: On/Off + Level Control (Dimmable Light 0x0101) | brightness, transitions; plain on/off fades 2 s |
| Battery | ep 1: Power Configuration | BatteryVoltage (100 mV) + BatteryPercentageRemaining (fuel gauge SoC), every 30 s |
| Firmware (update) | ep 1: OTA Upgrade client | see OTA |
| Identify (button) | ep 1: Identify | 3 flashes |
| Dusk mode (number) | ep 1: Analog Output, 0..1 | 1 = lights on at dusk (USB-C solar panel), see Dusk mode. Persisted, default 0 |
| Charging (binary sensor) | ep 1: Binary Input | nPM1300 charging (trickle / CC / CV) |
| Effect (number) | ep 2: Analog Output, 0..24 | 0 = none, list in `../zigbee/README.md` "Effects". Persisted |
| USB power (binary sensor) | ep 2: Binary Input | VBUS present: USB charger or a USB-C solar panel |
| Effect speed (number) | ep 3: Analog Output, 0.25..4 step 0.25 | scales every effect. Persisted |
| Auto-off hours (number) | ep 4: Analog Output, 0..24 step 0.5, default 6 | restarts on every On; 0 = never. Also the dusk-mode on time. Persisted |
| USB input limit (number) | ep 5 (`diy`) / ep 8 (`pcb-v0.4`): Analog Output, 100..1500 mA | nPM1300 VBUS current limit (100, 500, 600..1500), default 500. Persisted |

**`pcb-v0.4` only:**

| Entity | Endpoint / cluster | Notes |
|---|---|---|
| Driver fault (binary sensor) | ep 3: Binary Input | DRV8833 nFAULT while the driver is awake (lights off, retried after 1, 2, 4 .. 60 s) |
| Light voltage (sensor) | ep 4: Analog Input, V, read-only | the LIGHT VOLTAGE switch: 4.69 (3xAA) or 6.27 (4xAA); read at boot, on every change and ~1 Hz while lit |
| Light voltage mismatch (binary sensor) | ep 4: Binary Input | on = the string type does not match the switch (see String types) |
| Light (2nd) | ep 5: On/Off + Level Control | string B, or set 2 of a 3-wire string |
| Effect B (number) | ep 5: Analog Output, 0..24 | effect on output B |
| String type (number) | ep 6: Analog Output, 1..4 | **one for both outputs** (strings are never mixed): **4** = 4xAA, **3** = 3xAA (default), **2** = resistorless 2xAA, **1** = resistorless CR2032 micro string. Persisted |
| Wiring (number) | ep 7: Analog Output, 0..2 | as `../zigbee/README.md`: two 2-wire strings / 3-wire common + / 3-wire common - |

Names follow the board's silkscreen (`hardware/DESIGN.md` "Silkscreen and naming"): the switch is **LIGHT VOLTAGE**
(OFF = 3xAA lights, ON = 4xAA lights). Firmware 1.3.0 builds before this rename called the two entities "String
voltage" / "String voltage mismatch": only their ZCL Description text changed, the endpoint, clusters and attribute
ids are the same, so existing pairings keep working (ZHA shows the new names after a re-configure or re-pair; entity
ids you already use stay). Internal names in the code (`rail`, `SLD_EP_RAIL`) are unchanged.

### String types
The duty cap of both outputs depends on the string type **and** the measured light voltage (`lib/src/light.c`,
cap matrix unit-tested): on its design rail a type gets its own cap; on a higher rail the cap also shrinks by the
headroom ratio (design - Vf) / (rail - Vf), Vf = 2.9 V, rails 4.69 / 6.27 V, so a mismatched string is never driven harder than stock; on a
lower rail it just runs dimmer.

| String type | Design rail | Cap at 4.7 V | Cap at 6.3 V |
|---|---|---|---|
| 4 = 4xAA (resistor) | 6.3 V | 100 % (dim: mismatch) | 100 % |
| 3 = 3xAA (resistor) | 4.7 V | 100 % | 53 % (mismatch) |
| 2 = 2xAA (no resistor) | 4.7 V | 72 % | 38 % (mismatch) |
| 1 = CR2032 micro string (no resistor) | 4.7 V | 22 % (~65 mA stock / v0.3's 294 mA chopper limit; v0.4 has one 588 mA trip for both outputs: re-check at bring-up) | 12 % (mismatch) |
Endpoints 1-4 match the ESP32-C6 build's layout. Settings persist (Zephyr settings, ZMS in the `storage` partition);
the light always boots off and remembers its last brightness.

Low battery (on battery only): below 3.4 V brightness is capped at 50 %; below 3.3 V (two readings in a row) the
lights turn off and an On is refused until the cell is above 3.5 V or USB power is back; below 3.0 V (two readings)
it enters ship mode (the POWER button or USB brings it back).

## Dusk mode (USB-C solar panel)
For a USB-C solar panel plugged into the XIAO's USB-C (no extra wiring): daylight = the panel powers VBUS. With
**Dusk mode** = 1: once power has been present for `CONFIG_SLD_DUSK_CONFIRM_MIN` (10 min) and then stays away for 10
min (dusk), the lights turn on, and turn off after **Auto-off hours** (0 = until dawn) or at dawn (power back for 10
min), whichever is first. Turning them off by hand ends that night's run; booting in the dark never turns them on.
It runs on the device: Home Assistant is not needed. Default off. With a USB charger instead of a panel, unplugging
it looks like dusk: leave dusk mode off. A panel pulled past its current collapses: set **USB input limit** to what
the panel can supply (100 mA for a small panel, 500 mA for a 5 W one).

## OTA (updates over Zigbee)
The Zigbee FOTA library (OTA Upgrade client, manufacturer code **0x127F** = Nordic Semiconductor, image type
0x0F11 `diy` / 0x0F12 `pcb-v0.4`) queries the coordinator every 12 h and when ZHA announces an image. During a
download it polls every 100 ms; the image goes to the second RRAM slot, MCUboot copies it over the running one
(overwrite-only) and it restarts. Pairing and settings survive. Interrupted downloads resume (settings).

Every release has `string-lights-zigbee-nrf-<variant>-<version>.ota`; give it to ZHA / Z2M the way
`../zigbee/README.md` "OTA" describes (zigpy local folder, or a Z2M local index). The release's
`zigbee-ota-index.json` has entries for these too (Koenkk/zigbee-OTA format, `manufacturerName` = `mrdarrengriffin`,
since 0x127F is Nordic's shared code). To release: bump `VERSION` (the OTA file version comes from it), add a
`CHANGELOG.md` section, push a `v*` tag.

## Power
- **Sleepy End Device** (`CONFIG_SLD_SLEEPY`): rx off when idle, polls every **1 s while off**, **250 ms while on**.
- **CPU sleep:** Zephyr's tickless idle puts the CPU to sleep whenever nothing runs. The light thread sleeps
  indefinitely at a static brightness (the nRF PWM peripheral keeps running on its own), wakes only for effect frames
  (each effect's own frame interval, 10-1000 ms) and fades; while off it blocks until a command. All-zero duty stops
  the PWM; the DRV8833 sleeps (nSLEEP low; PCB: boost off) after the fade-out.
- **nPM1300:** charges a 1S LiPo at **500 mA** (2000 mAh cell, 0.25 C) to 4.20 V; USB input limit 500 mA (setting
  above). On `pcb-v0.4` the module does not expose the nPM1300's NTC pin, so the firmware reads the carrier NTC (TH1,
  divider powered by NTC_EN only for the reading) every 30 s while USB is present and **stops charging below 0 °C or
  above 45 °C** (resumes 2 °C inside the window).
- **Battery %** is the nRF Fuel Gauge's SoC; the model is the NCS example LiPo (`CONFIG_SLD_BATTERY_MODEL` takes a
  model profiled for your cell with nPM PowerUP). The strings draw from the cell through the boost, past the
  nPM1300's current sense, so the firmware adds the string current to the battery current it gives the gauge:
  on `pcb-v0.4` the ISNS current integrated while lit (averaged over each 30 s reading), else estimated from the duties
  (`CONFIG_SLD_STRING_FULL_MA` = 150 mA per string at 100 %, hardware/SPEC.md section 8). Without the gauge: the
  resting-voltage curve.
- **Driver power sequence** (`lib/src/drive.c`, unit-tested): on = BOOST_EN (load switch) -> 10 ms -> BST_ON
  (TPS61089) -> 8 ms -> nSLEEP -> 1 ms -> PWM; off = PWM inputs low -> nSLEEP -> BST_ON -> BOOST_EN. VM is 0 V
  whenever the lights are off. Never PWM with nSLEEP low.
- **Input current budget <= 1.0 A** (`pcb-v0.4`): the output duties are scaled so the worst case (the 588 mA combined
  chop limit x VM / (Vbat x 88 %)) stays under 1.0 A for the current rail and cell voltage (both strings at 100 % on
  6.3 V get ~80 %), and a loop on the measured ISNS (sampled every 100 ms while lit) scales down further if the real
  input current goes over. The chop limit is fault protection, not the operating limit.
- **DRV8833 fault** (nFAULT: over-current, over-temperature, under-voltage): bridge and boost off, retry after 1 s,
  then 2, 4 .. 60 s; the back-off resets after 2 min without a fault.
- Unused RAM is powered down at boot. `--low-power` builds drop the UART console (~0.5 mA).
- `diy` max duty 88 % (5 V USB as VM); set `CONFIG_SLD_MAX_POWER_PCT=100` when VM is the LiPo.

## Files
`src/main.c` (state, light thread, button, auto-off), `src/zigbee.c` (endpoints, ZCL callbacks, commissioning, OTA),
`src/power.c` (nPM1300, fuel gauge, low battery, dusk mode), `src/board.c` (pins from the devicetree), `src/settings.c`,
`lib/` (tested logic), `tests/unit/` (ztest), `variants/`, `boards/` (Seeed's XIAO board), `dts/sld_partitions.dtsi`
(RRAM layout: MCUboot 64 K, two 960 K slots, settings, ZBOSS NVRAM), `sysbuild*` (MCUboot), `west.yml`, `setup.sh`,
`build.sh`, `sample.yaml` (build tests).

## Untested
Everything on hardware: pairing, sleepy polling, OTA through ZHA, the nPM1300 charger / fuel gauge readings, PWM on the
DRV8833, the pcb-v0.4 pin map, ship mode (register write), the NTC charging window, the fault back-off, flashing via
OpenOCD / pyOCD on the XIAO's debugger, dusk mode with a real panel, the LIGHT VOLTAGE sense on D9, the ISNS current sense and the input-current budget.
