# String Light Driver v0.4: test plan

This plan is for Darren, who is new to electronics, and it uses only a small kit: a **Nordic PPK2**, a **basic
multimeter**, a **USB-C inline power meter** and a **9 V battery**. No bench power supply and no oscilloscope. Every
step says what to connect, what to look at, what "good" looks like, and when to stop.

Read the [AI design review (unverified)](AI-DESIGN-REVIEW-v0.4.md) first: it was produced by an AI model, not a
qualified engineer, and nobody has checked it, so its findings are leads to verify. Some tests below check specific
findings from it, and they're marked like this: **(review P1)**.

## 0. Shopping list (UK, Dec 2026, typical prices incl. VAT)

| Item | Why | £ |
|---|---|---|
| **Nordic Power Profiler Kit II (PPK2)** (Farnell, RS, Mouser, DigiKey) | Fake battery (0.8-5 V, up to 1 A) **and** current meter from 0.2 µA to 1 A | 85-110 |
| **Multimeter** with continuity beep, DC V, DC mA **and a 10 A range** (e.g. UNI-T UT89X, Aneng AN8008, UNI-T UT61E+) | Voltages, shorts, string current | 20-60 |
| **USB-C inline power meter** (e.g. FNIRSI FNB48S / C1, AVHzY C3) | Shows what the board draws from USB (charging) | 15-35 |
| **9 V PP3 battery + snap clip** | The 2S over-voltage test (the PPK2 stops at 5 V) | 3-6 |
| JST-PH 2.0 **2-pin pigtail leads**, pack of 10 | Connects the PPK2, the 9 V and the AA pack to J3 without touching the cell | 3-6 |
| 1S LiPo, 1000-2000 mAh, **with protection board (PCM)**, JST-PH 2.0 | The real battery. **Check its polarity** against the "+" on the board | 6-12 |
| Crocodile-clip leads (10) + a few male/female jumper wires | Connections | 4-8 |
| 2xAA battery holder + 2 AA cells | Safe "reversed battery" for one test | 3 |
| Dummy-load parts (section 2) | Fake string lights | 10-15 |
| A USB-C phone charger (wall plug) | Isolated USB power (you probably have one) | 0 |
| *Optional:* infrared thermometer | Takes the guesswork out of "is that too hot?" | 12-20 |

Total: about **£150-250**, mostly the PPK2. Everything here is useful for the next project too.

### How to use the PPK2 on this board (read this once)

The PPK2 has two modes, picked in nRF Connect for Desktop → **Power Profiler** app.

**Source meter mode = a fake battery that measures its own current.**
- Wiring: PPK2 **VOUT** → a JST-PH pigtail's **red/+** wire; PPK2 **GND** → the pigtail's **black/−** wire. Plug
  the pigtail into **J3** (the battery socket). Before plugging in, check with the multimeter that red really ends
  up on the "+" pin of J3.
- Set the voltage in the app (3.7 V for a "half-full LiPo"), turn on **Enable power output**, then **Start**. The
  graph shows the current, live.
- It **cannot sink current**. So **never plug USB into the board while the PPK2 is the battery**: the charger would
  try to charge the PPK2.
- It has no adjustable current limit (it trips at about 1 A). **Your safety net is your finger on the "Enable power
  output" button**: if the current isn't what the step says, switch it off at once.

**Ampere meter mode = a current meter in series with a real battery.**
- Wiring: LiPo **+** → PPK2 **VIN**; PPK2 **VOUT** → J3 **+** (via a pigtail); LiPo **−** → J3 **−**; and PPK2
  **GND** → board GND (the GND test point or J3 −). The PPK2 needs that GND wire to measure.
- Use it for sleep current with the real cell, and for the inrush check. It's still limited to ~1 A and 5 V.

**Ground warning:** the PPK2's GND is the same as your PC's USB ground. If the board's USB-C is plugged into the
same PC, the board's GND is tied to the PPK2's GND too. That's fine for normal wiring, **not** for any reversed
wiring. For the reversed-battery tests, use the AA pack and a wall charger (section 3, stage 7).

## 1. What to record

Make one sheet per board (write the board number on its back in marker: #1, #2...). Copy this table into a
spreadsheet or a markdown file and fill it in as you go:

| Stage | Test | Setup | Expected | Measured | Pass? | Notes / photo |
|---|---|---|---|---|---|---|
| 4 | Current at 3.7 V, first 5 s | PPK2 source 3.7 V into J3 | spike, then < 20 mA | | | |
| ... | | | | | | |

General rules:
- **Write the number down even when it passes.** The design side needs real numbers, not just ticks.
- If a step fails: **stop, power off, write down what you saw, take a photo**, and send it back before going on.
  Don't "try it again a bit harder".
- After any smell, smoke, crackle, or a part too hot to touch: power off and stop for that board.

## 2. Dummy loads ("fake string lights")

Real fairy lights are lots of tiny LEDs wired **side by side** (in parallel) on two thin wires, with one small resistor
in the battery box. You can copy that with a few 5 mm LEDs and a resistor on a bit of stripboard. They're cheap, you
can see them, and you know exactly what they should draw. Build each one with a 2-wire lead ending in bare tinned
ends for the screw terminal, and label it.

**Parts** (~£10-15): 50x 5 mm warm-white LEDs, resistors (0.5 W: 15 Ω x 4; 1 W: 27 Ω x 2; 1 Ω x 2), **power
resistors 5 W**: 33, 15, 10, 6.8, 4.7 Ω (one each), small stripboard, hook-up wire, heat-shrink.
(A white LED drops ~3 V. The long leg is +.)

| Name | Copies | Build | Should draw (approx.) |
|---|---|---|---|
| **L1 "3xAA one-way"** | 2x 2-wire, one-way strings | 8 LEDs side by side (all + together, all − together), 15 Ω in the + lead | ~100-115 mA at 4.7 V |
| **L2 "8-function"** | 2-wire, two-way (anti-parallel) strings | 2 groups of 6 LEDs; group 2 turned round (its + on the other wire); one 15 Ω in one lead | ~100 mA in each direction at 4.7 V |
| **L3 "3-wire"** | 3-wire, two-set strings | 3 wires: COM, S1, S2. 6 LEDs from COM (+) to S1 through 15 Ω; 6 LEDs from COM (+) to S2 through 15 Ω (common-anode) | ~100 mA per set at 4.7 V |
| **L4 "2xAA no resistor"** | resistor-less 2xAA strings | 10 LEDs side by side, **only** 1 Ω in series (stands in for the thin wire) | would draw far too much; the board must hold it down |
| **L5 "4xAA strip"** | 6 V strips | 8 LEDs side by side + 27 Ω 1 W (make a second one with half the LEDs reversed for two-way) | ~110 mA at 6.3 V |
| **R-set "trip sweep"** | not a light; measures the current limit | the 5 W resistors on their own: 33 / 15 / 10 / 6.8 / 4.7 Ω | 4.7 V ÷ R if not limited |
| **S "short"** | a dead short | a short piece of wire across the two terminals | board must survive |

Also buy **two or three cheap real strings** (a 3xAA copper-wire set, an "8-function" set, and if you can, a 4xAA
strip) for the final check.

Fairy-light wire is often **enamelled** (varnished) copper. Scrape or burn the varnish off the last 5 mm, otherwise
the screw terminal touches only varnish. Don't fully solder-tin ends that go into screw terminals (the solder creeps
and the screw loosens). Twisting is fine.

## 3. Bring-up, stage by stage

Do **board #1 alone** through every stage first. Only then do the others.

### Stage 1: look (10 min, no power)
Use a magnifier or your phone camera zoomed in. Check:
- Nothing missing or crooked compared with the render (`renders/board-top.png`). Small chips are the right way round:
  the dot or chamfer on U1 (DRV8833), U2 (TPS61089), U6 and U8 matches the silk.
- No solder blobs bridging the pins of U1 or U2, or the XIAO's edge pads.
- The XIAO sits flat; every edge pad is shiny and joined.
- J3's "+" marking. Then check **your LiPo's lead**: red wire to "+"? If not, **don't use that cell** (or swap its
  pins in the housing).
- **Record:** photos of the top and bottom, plus a close-up of the XIAO edges.

### Stage 2: short check (10 min, no power, multimeter on continuity/Ω)
Measure between each rail's test point and **GND**. A beep, or under ~10 Ω, means a short: **stop**.

| Points | Expected |
|---|---|
| BAT ↔ GND | no beep; reading climbs (capacitors charging), ends > 10 kΩ |
| VM ↔ GND | no beep; > 100 kΩ (the feedback divider is ~580 kΩ) |
| 3V3 ↔ GND | no beep; > 1 kΩ |
| VBUS ↔ GND | no beep |
| J3 + ↔ J3 − | no beep |
| Each J4 terminal ↔ GND | no beep |

### Stage 3: (only if you have a board **without** the XIAO fitted yet) test the power parts without risking the XIAO
If JLC or you can leave the XIAO off one board for now, do stages 6-7 (the over-voltage and reversed-battery tests) on
that bare board first. If the protection is wrong, you lose nothing expensive. Skip this stage if every board came
with the XIAO on.

### Stage 4: first power-up with the PPK2 as the battery (15 min)
1. PPK2 **source mode, 3.7 V**, output **off**. Pigtail into J3 (red to +). USB **not** plugged into the board.
2. Press **Start** (recording), then **Enable power output**. Watch the current.
3. Expected: a short spike (the capacitors filling, and the soft start), then the XIAO boots: a few mA for a moment,
   then it settles (lights off, not paired: blinking, a few mA). **Not expected:** a steady > 100 mA with nothing
   happening, or the PPK2 cutting out → **off immediately**, record it, stop.
4. Multimeter (DC V, black on GND test point): **BAT** = 3.70 V, **3V3** = 3.27-3.33 V, **VM = 0 V** (boost off).
5. Press **POWER for 3 s** (if the firmware is already flashed): the board should go "off". The current should drop
   to **a few µA** (target ~2-3 µA: stage 13). Press it again: it wakes.

### Stage 5: USB power (10 min)
1. Unplug the PPK2 from J3 (**no battery at all**).
2. Wall charger → **USB-C power meter** → the XIAO's USB-C.
3. Expected: 5.0-5.2 V on the meter, current < 50 mA. The XIAO boots. VBUS test point ≈ 5 V. 3V3 ≈ 3.3 V.
4. Flash the firmware (`firmware/zigbee-nrf/README.md` "Flash") with the board on your PC's USB instead. Record the
   firmware version.
5. Note BAT test point (it may sit at ~4 V or wander: that's the charger with nothing to charge, and it's OK).
   **Lights must not be expected to work on USB only** with this design (review 2.5: the boost runs from the cell).

### Stage 6: over-voltage ("2S") protection (20 min) **(review P2, P3)**
No USB during this stage. Multimeter on **BAT** (the protected side) vs GND.

1. PPK2 source into J3 at **4.20 V** → BAT = 4.20 V (passes).
2. In the app, raise the voltage slowly in 0.05 V steps: **4.40, 4.50, 4.60, 4.70, 4.80, 4.90, 5.00 V**. Wait 2 s at
   each step and record BAT.
   - Expected: BAT **follows** up to somewhere between **4.63 and 4.96 V**, then drops to **0 V** (blocked).
     Write down the voltage where it blocked. **Passing at 4.6 V is correct** (the detector has hysteresis: it blocks
     on the way *up* at ~4.7 V and lets go on the way *down* at ~4.5 V).
   - If it still passes at 5.0 V: the threshold is high but in tolerance. Note it and go on to step 4.
3. Now lower the voltage: it should come back on between **4.41 and 4.59 V**. Record it.
4. **2S hot plug with the 9 V battery.** First measure the 9 V battery with the multimeter. It must be **below
   9.6 V**. (A fresh one can be ~9.5 V. That's fine **only if** the XC61C turned out to be rated to 10 V: review P3.
   If unsure, put one 1N4001 diode in series to drop ~0.7 V.) Connect the 9 V clip to a JST pigtail (red to the
   battery's + snap), then plug it into J3 in one quick push.
   - Expected: **BAT stays at 0 V** (under 0.5 V). Then measure the current from the 9 V battery with the multimeter
     in µA (in series with the + wire): **under 3 µA** (sim 1.8-2.3 µA: U6 + Q1's gate bias).
   - Fail: BAT shows anything like 9 V → unplug **immediately** and stop.

### Stage 7: reversed battery (20 min) **(review P1)**
**7a, board unpowered:** swap the PPK2 wires (PPK2 VOUT to J3 **−**, PPK2 GND to J3 **+**), 3.7 V, **USB not
connected to the board.** Expected: current **≈ 0** (under 1 µA), BAT = 0 V. Then put the wires back the right way.

**7b, with USB connected (review P1: fixed in this board by Q5 driving Q1's gate from the cell; sim < 1 µA):**
- Use the **2xAA pack**, not the PPK2 (ground loop, see section 0). Wire the AA pack **reversed** to a pigtail with a
  **10 Ω resistor** in series.
- Power the board from the **wall charger** (through the USB meter).
- Plug the reversed AA pigtail into J3 for **5 seconds only**, with the multimeter (mV) across the 10 Ω resistor.
- Pass: under 10 mV (under 1 mA). Tens to hundreds of mV would mean the charger pushes current into the reversed
  battery (the P1 fault the fix is meant to prevent). Record the number either way.

### Stage 8: charging with the real LiPo (2-4 h, mostly waiting)
1. Real LiPo in J3 (polarity checked), wall charger → USB meter → XIAO.
2. Expected on the USB meter: 5 V, roughly **charge current + 20 %** (e.g. ~0.4-0.6 A at the 500 mA default). HA or the
   console shows "charging".
3. Every 30 min, record: USB meter current, cell voltage at the BAT test point, how warm the XIAO feels.
4. Expected end: cell **4.15-4.21 V**, charging stops, USB current falls to tens of mA. The XIAO is warm, not too hot to
   hold a finger on (under ~55 °C).
5. NTC: the battery temperature reading in the console/HA should be room temperature ±3 °C. Optional: a hair dryer
   on the board from 30 cm until it reads > 45 °C → charging must stop, then resume when cool.

### Stage 9: boost, both switch positions (20 min) **(review B1, B3, V1)**
Battery: PPK2 source 3.7 V (USB **unplugged**). Multimeter on **VM**.
1. **LIGHT VOLTAGE switch OFF (4.7 V):** turn the light on at 100 % with **no string connected**. VM = **4.53-4.85 V**
   (nominal 4.69). Record it.
2. Connect **L1** to A1/A2. Record VM and the PPK2 current. VM must not drop more than 0.1 V.
3. Raise the PPK2 to **4.20 V** (a full cell), light on, L1 connected: VM still 4.53-4.85 V. Listen closely
   (ear 10 cm away) for whine at 5 %, 30 % and 100 % brightness. Record what you hear.
4. Lights **off**, flip the switch **ON (6.3 V)**, lights on, no string: VM = **6.08-6.46 V**. Check HA shows
   "Light voltage" 6.27 (and "Light voltage mismatch" on until the string type is set to 4xAA). Then L5 connected: record VM and the current.
5. **Inrush/reset check (no scope needed):** with L1 connected, switch the light **off and on 50 times** (HA, a
   script, or the PAIR short press). Then check the console or HA for any **reboot** (uptime reset, "device
   rejoined", boot message). **Any reboot = fail** (review B1). Optional: run the same in PPK2 **ampere meter** mode
   with the real LiPo and zoom into the switch-on moment: record the peak current the PPK2 shows (it may hit its
   ~1 A ceiling).
6. Put the switch back to **OFF**.

### Stage 10: current limit and short circuit (30 min) **(review D1, D2, D3, D5)**
Battery: the **real LiPo** (the PPK2 can't supply some of these). Multimeter in **series with the load** on the
**10 A range** (red lead in the 10 A socket!). LIGHT VOLTAGE OFF, light at 100 %, output A only. The hardware limit is
**one 588 mA trip shared by both outputs** (466-714 mA with tolerances); the chopper folds back rather than
regulating (review D1), so above the trip expect a sudden drop.

| Load | If not limited (4.7 V ÷ R) | Expected | Record |
|---|---|---|---|
| 33 Ω | 142 mA | ~140 mA (not limited) | mA, resistor warm? |
| 15 Ω | 313 mA | ~310 mA (not limited) | |
| 10 Ω | 470 mA | ~470 mA, **or** a sudden drop if this board's trip is at the low end (466 mA) | which one? |
| 6.8 Ω | 690 mA | **either** ~690 mA **or** a sudden drop to well under it: this is the "cliff" | which one? |
| 4.7 Ω | 1000 mA | **limited**: fold-back, probably 150-350 mA | |
| L4 (2xAA, no resistor) with the string type set to "2xAA" | | LEDs bright but not blinding; under ~200 mA | |
| **S (short)** | | Driver fault reported in HA; board survives **1 minute**; nothing hot | |

- Touch R17/R18 (the sense resistors next to the driver) after 1 minute on 10 Ω and on the short: warm is fine,
  **too hot to touch = fail** (review D3).
- Repeat the **10 Ω** (630 mA unlimited), **4.7 Ω** rows and the **short** with LIGHT VOLTAGE **ON (6.3 V)**, string
  type "4xAA".
- **3-wire check (review D2, fixed by the shared sense node):** set the wiring to "3-wire common +", connect L3, check
  both sets work separately. Then replace set 1 with the **4.7 Ω** resistor (between COM/A1 and B1) and measure. It
  should fold back like the 4.7 Ω row above. **If the current is ~1000 mA (not limited) the limit isn't working in
  3-wire mode.** Record it, and don't leave it on more than 10 s.

### Stage 11: every string type (40 min)
Battery: real LiPo. For each dummy load and then each real string: connect, set the string type and wiring in HA,
then check:
- on/off, dimming 1 % → 100 % smooth (no steps or flashes at the low end), the 2 s fade;
- **L2 / 8-function:** both groups light (and effects that alternate them);
- **L3 / 3-wire:** set 1 and set 2 each controllable on their own;
- **two strings:** A and B dim independently;
- current at 100 % (multimeter 10 A range in series), against the table in section 2;
- **flicker:** film it with your phone's slow-motion mode. Visible banding or strobing = note it (firmware PWM setting).

### Stage 12: Zigbee (30 min)
1. Antenna attached to the XIAO's tiny antenna socket (press straight down; it only likes a few plug-ins).
2. Pair in ZHA (`firmware/zigbee-nrf/README.md` "Pairing"). Record: did it join first time, and the time to join.
3. ZHA device page → LQI and RSSI at **1 m, 5 m, and two walls away**. Record all three.
4. Check every entity responds: light, brightness, effect, battery %, light voltage, string type, auto-off.
5. One **OTA update** through ZHA. It must come back paired.

### Stage 13: sleep current (30 min)
PPK2 **source mode, 3.7 V** into J3, **USB unplugged**, nothing on J4.
1. **Ship mode (POWER held 3 s):** record the average over 60 s. Target: **under 3 µA** (design estimate 1.9 µA: board 1.6 + XIAO 0.33).
2. **Paired, lights off (sleepy end device):** record the average over **5 minutes**. Target: **under 30 µA**.
   Save the PPK2 file.
3. **Lights on, one L1, 50 %:** record the average over 60 s (expect ~60-90 mA).
4. Optional, real-cell check: same as 1-2 in **ampere meter** mode with the real LiPo.

### Stage 14: run-time (overnight)
1. LiPo fully charged (stage 8). USB unplugged. One L1 at 50 %, auto-off at 0 (never).
2. Note the start time. Let HA record the battery % and voltage.
3. Record: the time until the lights turn off on low battery, the battery % reported at that moment (ideally 0-10 %),
   and the cell voltage measured right after (rested, ~1 min later).

### Stage 15: thermal soak (1 h)
Worst realistic case, in open air at room temperature (then repeat in the case if you have one):
- LIGHT VOLTAGE ON (6.3 V), **L5 on both outputs at 100 %**, real LiPo, **and** USB charging at the same time.
- After 30 min, touch-test (or IR thermometer) and record: **U2** (boost chip) and **L1** (the square inductor),
  **U1** (driver), **R17/R18**, **F1** (fuse), the XIAO, the cell.
- Pass: you can keep a finger on every part for 5 s (roughly under 55-60 °C). The cell is never more than warm.
  Lights stay on (if they cut out, the fuse may have tripped: review P4; record it).

## 4. Pass/fail summary

| Must pass before more boards are built | Should pass (or the design side fixes it) |
|---|---|
| Stage 2 no shorts; stage 4 sane current; stage 5 USB boot and flash | Stage 7b reversed + USB, no current (P1 fix) |
| Stage 6 blocks 9 V; threshold 4.6-5.0 V | Stage 9 no reboots over 50 switch-ons |
| Stage 7a reversed battery, no current | Stage 10 3-wire limit folds back (D2 fix) |
| Stage 8 charges and stops at 4.2 V | Stage 11 no visible flicker or audible whine |
| Stage 9 VM in range in both positions | Stage 13 sleep under 30 µA |
| Stage 10 short: board survives, fault reported | Stage 14 battery % ≈ 0-10 % at cut-off |
| Stage 12 pairs, OTA works | Stage 15 nothing too hot, no fuse trip |

## 5. What to send back to the AI / firmware side

Put these in a folder per board (e.g. `hardware/bringup/board1/`) or just paste them in chat:
1. **The filled table** (markdown or CSV), with the board number and the firmware version.
2. **Photos**: top, bottom, the XIAO edges close up, and anything odd.
3. **PPK2 files** (`.ppk2`) from stages 4, 9.5 and 13.
4. **Console log** (USB serial, 115200 baud) from boot until the end of a test, especially any fault, reboot or
   charger message.
5. **ZHA**: the device's "Download diagnostics" JSON, and the LQI/RSSI numbers.
6. **Current numbers for your real strings** (stage 11), with the string's original box type (2xAA/3xAA/4xAA/USB),
   the LED count, and one-way or two-way.
7. Anything that smelt, crackled, got hot, or didn't do what this plan said, with what you were doing at the time.

## 6. Prototyping now, before the boards arrive

You can learn most of the "what do real strings need?" answers this week, on a breadboard. Those answers set the
board's voltages, current limit and firmware caps, so this is the most useful thing to do while you wait.

**Buy:** a **XIAO nRF54LM20A** (~£9-12), a **DRV8833 breakout** (Adafruit 3297 or Pololu 2130, ~£5-10; a cheap
red DRV8833 module works too, ~£2-3), a **MT3608 adjustable boost module** (~£2 for a few), a half-size breadboard
and jumper wires (~£5).

**A. String census with the PPK2 (no XIAO needed):**
1. PPK2 **source mode** → DRV8833 breakout **VM** and **GND**. Tie the breakout's **nSLEEP/EEP** to its own VM or 3.3 V
   pin (check the breakout's docs) and **AIN1 high** (to VM via 10 kΩ, or to 3.3 V), **AIN2 to GND**. A1/A2 to the string.
2. For each real string, set the PPK2 to **4.0, 4.5, 4.7, 5.0 V** and record the current from the PPK2 graph. Swap the
   two wires to see if it's two-way.
3. Most cheap DRV8833 breakouts tie the sense pins (ISEN) **straight to ground**, which means **no current limit**.
   So: no resistor-less strings above 3.5 V, and keep it to a few seconds each.
4. For **6.3 V** (4xAA strips): power the **MT3608** from the PPK2 at 4 V or a USB 5 V lead, turn its little screw
   **with the multimeter on its output** until it reads **6.3 V**, *then* connect it to VM. Measure the current with
   the multimeter (10 A range) in series with the string.
5. Send back: a table of string (type/box/LED count) → current at each voltage. That settles the 4.7/6.3 V setpoints
   and whether the shared 588 mA limit is in the right place (review D1).

**B. Firmware on the real chip (the `diy` variant):**
- Wire it as `firmware/zigbee-nrf/README.md` "Boards → diy": XIAO **D0 → AIN1**, **D1 → AIN2**, **D2 → nSLEEP**,
  GND → GND. Breakout VM from the XIAO's **5 V pin** (USB) to begin with, or from the MT3608 set to 4.7 V.
- Flash `diy`, pair it with ZHA, and try a real string: dimming, effects, two-way strings.
- **Sleep current** of the XIAO on its own: PPK2 source mode 3.7 V into the XIAO's **BAT+/BAT−** pads (underside), USB
  unplugged, DRV8833 VM disconnected. Record the paired-and-idle average over 5 minutes: it tells us the real SED
  current that SPEC section 8 only estimates.
- Listen for whine at different brightnesses, and film slow-motion for flicker. Both depend on the PWM frequency,
  which is a firmware setting you can change now.
